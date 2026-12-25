"""Network-free logic for the Company Shortlist. No I/O, no HTTP: easy to unit-test."""
import csv, io

ENDED = ("completed", "partial", "failed", "cancelled", "expired")
FAILED = ("failed", "cancelled", "expired")
COLUMNS = ["domain", "name", "country", "score", "score_summary"]


def build_request(query, count, countries, require, min_score):
    """The body for POST /desearch/companies/search."""
    return {
        "query": query,
        "count": count,
        "filters": {"countries": countries, "require": require},
        "min_score": min_score,
    }


def task_ended(task):
    return isinstance(task, dict) and task.get("status") in ENDED


def task_problem(task):
    """Why an ended task gives no usable shortlist, or None. A task with zero companies is a problem too."""
    status = task.get("status")
    reason = task.get("completion_reason")
    errors = "; ".join(f"{e.get('code')}: {e.get('message')}" for e in task.get("errors") or [] if isinstance(e, dict))
    if status in FAILED:
        return f"task {status} (completion_reason {reason})" + (f", errors: {errors}" if errors else "")
    if not task.get("result_count"):
        hint = {"no_candidates": "its searches found no company to check",
                "zero_qualified": "it checked the companies it found and none fit"}.get(reason, "")
        return f"task {status} with 0 companies (completion_reason {reason})" + (f": {hint}" if hint else "") + \
            (f", errors: {errors}" if errors else "")
    return None


def http_problem(status, body):
    """A clear message for a non-2xx answer, or None for 2xx."""
    if 200 <= status < 300:
        return None
    detail = body.get("detail") if isinstance(body, dict) else body
    if status == 0:
        return f"no response ({detail}). Run the same order again with --resume: the saved key stops a second task"
    hint = {401: "missing or invalid API key", 402: "not enough credits for the reservation",
            403: "malformed Authorization value", 404: "task not found",
            409: "this order key was already used with a different body", 422: "invalid request body",
            429: "request or open-task limit reached, no charge"}.get(status, "")
    return f"HTTP {status}" + (f" ({hint})" if hint else "") + (f": {detail}" if detail else "")


def results_page(body):
    """GET .../results returns {results, next_cursor, has_more}."""
    if not isinstance(body, dict) or not isinstance(body.get("results"), list):
        raise ValueError("results page without a results list")
    return [r for r in body["results"] if isinstance(r, dict)], body.get("next_cursor"), bool(body.get("has_more"))


def shortlist_row(company):
    """Only company fields: no emails, phones, people or profile links."""
    score = company.get("score") or {}
    location = company.get("location") or {}
    return {"domain": company.get("domain") or "", "name": (company.get("name") or "").strip(),
            "country": location.get("country") or "", "score": score.get("value"),
            "score_summary": (score.get("summary") or "").strip()}


def shortlist(companies):
    """One row per domain, best fit first; ties and missing scores ordered by domain."""
    rows, seen = [], set()
    for c in companies:
        row = shortlist_row(c)
        if row["domain"] and row["domain"] not in seen:
            seen.add(row["domain"])
            rows.append(row)
    return sorted(rows, key=lambda r: (r["score"] is None, -(r["score"] or 0), r["domain"]))


def to_csv(rows):
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=COLUMNS, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue()


def final_cost(task):
    """(cost, state): the settled charge, or None while settlement is pending."""
    s = task.get("settlement") or {}
    return (s.get("final_cost_usd") if s.get("state") == "settled" else None), s.get("state")
