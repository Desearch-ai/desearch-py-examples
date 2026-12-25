"""Monitor Results: read the items a Desearch monitor has kept and write them as CSV and JSON.

usage: python monitor_results.py                       (list your monitors)
       python monitor_results.py MONITOR_ID [--source web] [--limit 50] [--out runs]
Key: DESEARCH_API_KEY. Read only: every request is a GET.
"""
import argparse, datetime as dt, json, os, pathlib, re, sys, urllib.error, urllib.parse, urllib.request
import core

BASE = "https://api.desearch.ai"
UA = "monitor-results/0.1 (+made-by-desearch)"


def api_key():
    k = os.environ.get("DESEARCH_API_KEY", "").strip()
    if not k:
        sys.exit("Set DESEARCH_API_KEY")
    return k


def http_get(url, headers):
    """One GET. Returns (status, json_or_text). Status 0 means no HTTP answer."""
    req = urllib.request.Request(url, method="GET", headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            st, raw = r.status, r.read().decode()
    except urllib.error.HTTPError as e:
        st, raw = e.code, e.read().decode()
    except OSError as e:  # DNS, refused connection, timeout
        return 0, {"detail": str(e)}
    try:
        return st, json.loads(raw)
    except ValueError:
        return st, raw[:2000]


class Api:
    """Sends GET requests only. The key goes in the Authorization header and nowhere else."""

    def __init__(self, key, send=http_get, monitor_id=None):
        self.key, self.send, self.monitor_id = key, send, monitor_id

    def get(self, path, params):
        query = urllib.parse.urlencode({k: v for k, v in params.items() if v is not None})
        st, body = self.send(BASE + path + "?" + query, {"Authorization": self.key, "User-Agent": UA})
        problem = core.http_problem(st, body, self.monitor_id)
        if problem:
            raise SystemExit(f"error: {problem}")
        shown = path.replace(self.monitor_id, "<monitor_id>") if self.monitor_id else path
        print(f"GET {shown}: HTTP {st}", file=sys.stderr)
        return body


def list_monitors(api):
    """GET /desearch/monitors, every page."""
    monitors, cursor = [], None
    while True:
        items, cursor = core.page(api.get("/desearch/monitors", {"limit": 100, "cursor": cursor}), "monitors")
        monitors.extend(items)
        if cursor is None:
            return monitors


def read_items(api, monitor_id, source=None, limit=50):
    """Every item the monitor kept, newest first: follow next_cursor until it is null."""
    items, cursor = [], None
    while True:
        body = api.get(f"/desearch/monitors/{monitor_id}/items", {"limit": limit, "source": source, "cursor": cursor})
        page, cursor = core.page(body, "items")
        items.extend(page)
        if cursor is None:
            return items


def write(rows, out):
    folder = pathlib.Path(out) / dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    folder.mkdir(parents=True, exist_ok=False)
    (folder / "items.csv").write_text(core.to_csv(rows))
    (folder / "items.json").write_text(json.dumps(rows, indent=1, ensure_ascii=False))
    return folder


def run(api, monitor_id, source=None, limit=50, out="runs"):
    rows = [core.item_row(i) for i in read_items(api, monitor_id, source, limit)]
    if not rows:
        raise SystemExit(core.no_items_message(source))
    folder = write(rows, out)
    for r in rows:
        score = "" if r["score"] is None else r["score"]
        print(f"{str(score):>4}  {r['source'] or '':<9} {(r['published_at'] or '')[:10]:<10}  {r['title'] or r['url'] or ''}")
    print(f"{len(rows)} items, output {folder}")
    return rows, folder


def main(argv=None, send=http_get):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("monitor_id", nargs="?", help="the monitor to read; leave out to list your monitors")
    ap.add_argument("--source", help="read one source only, for example web or x")
    ap.add_argument("--limit", type=int, default=50, help="items per page, 1 to 200 (default 50)")
    ap.add_argument("--out", default="runs", help="output folder (default runs/)")
    a = ap.parse_args(argv)
    if not 1 <= a.limit <= 200:
        ap.error("--limit must be 1 to 200")
    key = api_key()
    if not a.monitor_id:
        monitors = list_monitors(Api(key, send))
        if not monitors:
            raise SystemExit(f"this key has no monitors yet. Create one: {core.DOCS}")
        for m in monitors:
            print(core.monitor_line(m))
        print(f"{len(monitors)} monitors. Read one with: python monitor_results.py <monitor_id>")
        return monitors
    if not re.fullmatch(r"[0-9A-Za-z-]+", a.monitor_id):
        ap.error(f"{a.monitor_id!r} is not a valid monitor ID")
    return run(Api(key, send, a.monitor_id), a.monitor_id, a.source, a.limit, a.out)


if __name__ == "__main__":
    main()
