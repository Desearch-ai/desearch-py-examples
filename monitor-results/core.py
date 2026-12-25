"""Network-free logic for Monitor Results. No I/O, no HTTP: easy to unit-test."""
import csv, io

COLUMNS = ["source", "published_at", "found_at", "score", "title", "url"]
DOCS = "https://www.desearch.ai/docs/guide/apis/monitors?utm_source=github&utm_medium=referral&utm_campaign=monitor-results"


def http_problem(status, body, monitor_id=None):
    """A clear message for an answer that is not 2xx, or None for 2xx."""
    if 200 <= status < 300:
        return None
    detail = body.get("detail") if isinstance(body, dict) else body
    if status == 0:
        return f"no response from the API ({detail}). Check your connection and run again"
    if status == 401:
        return "HTTP 401: the API key is missing or not valid. Check DESEARCH_API_KEY"
    if status == 403:
        return "HTTP 403: malformed Authorization value. DESEARCH_API_KEY must hold the raw key, not a placeholder"
    if status == 404 and monitor_id:
        return f"HTTP 404: no monitor {monitor_id} for this key. Run without an ID to list your monitors"
    if status == 422 and monitor_id:
        return f"HTTP 422: {monitor_id!r} is not a valid monitor ID. Run without an ID to list your monitors"
    if status == 400:
        return f"HTTP 400: the API refused the request, for example an unknown source or cursor: {detail}"
    return f"HTTP {status}: {detail}" if detail else f"HTTP {status}"


def page(body, key):
    """A list page: {<key>: [...], next_cursor}."""
    if not isinstance(body, dict) or not isinstance(body.get(key), list):
        raise ValueError(f"answer without a {key} list")
    return [x for x in body[key] if isinstance(x, dict)], body.get("next_cursor")


def item_row(item):
    """One row per item. A missing field stays empty (None), never 0."""
    return {c: item.get(c) for c in COLUMNS}


def to_csv(rows):
    """None becomes an empty cell; a real score of 0 stays 0."""
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=COLUMNS, lineterminator="\n")
    w.writeheader()
    w.writerows({c: ("" if r.get(c) is None else r[c]) for c in COLUMNS} for r in rows)
    return buf.getvalue()


def no_items_message(source):
    if source:
        return f"this monitor has kept no items from source {source}. Nothing was written"
    return "this monitor has kept no items yet. A new monitor keeps items after its first run. Nothing was written"


def monitor_line(m):
    sources = ",".join(m.get("sources") or [])
    return f"{m.get('monitor_id') or '':<36}  {m.get('status') or '':<7}  {sources:<20}  {m.get('name') or ''}"
