"""Network-free logic for People by Role. No I/O, no HTTP: easy to unit-test."""
import csv, io

ENDED = ("completed", "partial", "failed", "cancelled", "expired")
FAILED = ("failed", "cancelled", "expired")
UNKNOWN = "unknown"
COLUMNS = ["score", "fully_verified", "enrichment", "name", "headline", "company", "location", "url",
           "score_summary", "unconfirmed"]


def build_request(query, count, min_score=None, countries=None):
    """The body for POST /desearch/people/search/linkedin."""
    body = {"query": query, "count": count}
    if min_score is not None:
        body["min_score"] = min_score
    if countries:
        body["filters"] = {"countries": countries}
    return body


def known(value):
    """A missing or null value is unknown, never false or 0."""
    return UNKNOWN if value is None or value == "" else value


def task_ended(task):
    return isinstance(task, dict) and task.get("status") in ENDED


def task_problem(task):
    """Why an ended task gives no usable list, or None. A task with zero people is a problem too."""
    status = task.get("status")
    reason = task.get("completion_reason")
    errors = "; ".join(f"{e.get('code')}: {e.get('message')}" for e in task.get("errors") or [] if isinstance(e, dict))
    if status in FAILED:
        return f"task {status} (completion_reason {reason})" + (f", errors: {errors}" if errors else "")
    if not task.get("result_count"):
        hint = {"no_candidates": "its searches found nobody to check",
                "zero_qualified": "it checked the people it found and none fit"}.get(reason, "")
        return f"task {status} with 0 people (completion_reason {reason})" + (f": {hint}" if hint else "") + \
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
            409: "this order key was already used with a different body", 410: "results expired",
            422: "invalid request body", 429: "request or open-task limit reached, no charge"}.get(status, "")
    return f"HTTP {status}" + (f" ({hint})" if hint else "") + (f": {detail}" if detail else "")


def results_page(body):
    """GET .../results returns {results, next_cursor, has_more}."""
    if not isinstance(body, dict) or not isinstance(body.get("results"), list):
        raise ValueError("results page without a results list")
    return [r for r in body["results"] if isinstance(r, dict)], body.get("next_cursor"), bool(body.get("has_more"))


def unconfirmed(checks):
    """The checks that are not met (and disqualifiers that apply), as 'criterion: verdict (reason)'."""
    if not isinstance(checks, list) or not checks:
        return UNKNOWN
    out = []
    for c in checks:
        if not isinstance(c, dict):
            continue
        verdict = known(c.get("verdict"))
        if c.get("is_disqualifier"):
            if verdict == "not_met":
                continue
            verdict = "disqualifier applies" if verdict == "met" else "disqualifier " + verdict
        elif verdict == "met":
            continue
        reason = (c.get("reason") or "").strip()
        out.append(f"{known(c.get('criterion'))}: {verdict}" + (f" ({reason})" if reason else ""))
    return out


def person_row(person):
    """What helps judge a match. No contacts, photos or quotes are written."""
    score = person.get("score") if isinstance(person.get("score"), dict) else {}
    attrs = person.get("attributes") if isinstance(person.get("attributes"), dict) else {}
    location = person.get("location")
    if isinstance(location, dict):
        location = ", ".join(str(v) for v in location.values() if v)
    return {"score": known(score.get("value")), "fully_verified": known(score.get("fully_verified")),
            "enrichment": known(attrs.get("enrichment")), "name": known((person.get("name") or "").strip()),
            "headline": known(attrs.get("headline")), "company": known(attrs.get("company")),
            "location": known(location), "url": known(person.get("url")),
            "score_summary": known((score.get("summary") or "").strip()),
            "unconfirmed": unconfirmed(score.get("criteria_checks"))}


def people(results):
    """One row per person, best fit first; ties and unknown scores ordered by profile link."""
    rows, seen = [], set()
    for p in results:
        ident = p.get("id") or p.get("url") or p.get("handle")
        if ident in seen:
            continue
        seen.add(ident)
        rows.append(person_row(p))
    unknown = lambda r: not isinstance(r["score"], (int, float))
    return sorted(rows, key=lambda r: (unknown(r), -(0 if unknown(r) else r["score"]), str(r["url"])))


def to_csv(rows):
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=COLUMNS, lineterminator="\n")
    w.writeheader()
    for r in rows:
        u = r["unconfirmed"]
        w.writerow({**r, "unconfirmed": u if isinstance(u, str) else "; ".join(u) or "none"})
    return buf.getvalue()


def warning_lines(task):
    """One readable line per warning."""
    lines = []
    for w in task.get("warnings") or []:
        if not isinstance(w, dict):
            continue
        line = str(known(w.get("code")))
        if w.get("code") == "partial_enrichment":
            line += f": {known(w.get('failed'))} of {known(w.get('attempted'))} profiles could not be read"
        elif w.get("message"):
            line += f": {w['message']}"
        lines.append(line)
    return lines


def final_cost(task):
    """(cost, state): the settled charge, or None while settlement is pending."""
    s = task.get("settlement") or {}
    return (s.get("final_cost_usd") if s.get("state") == "settled" else None), s.get("state")
