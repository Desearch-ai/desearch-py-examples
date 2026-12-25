"""People by Role: describe a role in plain words and get the matching LinkedIn members with their fit score.

usage: python people.py --query "..." [--count 5] [--min-score 60] [--country DE]
       python people.py --resume runs/<order>     (retry the same order with its saved key)
Key: DESEARCH_API_KEY.
"""
import argparse, datetime as dt, json, os, pathlib, sys, time, urllib.error, urllib.parse, urllib.request, uuid
import core

BASE = "https://api.desearch.ai"
UA = "people-by-role/0.1 (+made-by-desearch)"


def api_key():
    k = os.environ.get("DESEARCH_API_KEY", "").strip()
    if not k:
        sys.exit("Set DESEARCH_API_KEY")
    return k


def http(method, url, headers, body=None):
    """One HTTP call. Returns (status, json_or_text, headers). Status 0 means no HTTP answer."""
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers=headers)
    try:
        r = urllib.request.urlopen(req, timeout=120)
        st, hd, raw = r.status, dict(r.headers), r.read().decode()
    except urllib.error.HTTPError as e:
        st, hd, raw = e.code, dict(e.headers), e.read().decode()
    except OSError as e:  # DNS, refused connection, timeout
        return 0, {"detail": str(e)}, {}
    try:
        return st, json.loads(raw), hd
    except ValueError:
        return st, raw[:2000], hd


class Api:
    def __init__(self, key, log, send=http):
        self.key, self.log, self.send = key, pathlib.Path(log), send

    def call(self, method, path, params=None, body=None, idem=None):
        url = BASE + path + ("?" + urllib.parse.urlencode(params) if params else "")
        headers = {"Authorization": self.key, "User-Agent": UA, "Content-Type": "application/json"}
        if idem:
            headers["Idempotency-Key"] = idem
        st, data, hd = self.send(method, url, headers, body)
        cost = {k: v for k, v in hd.items() if k.lower().startswith("x-desearch")}
        line = json.dumps({"time": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
                           "method": method, "url": url, "status": st, "desearch_headers": cost})
        if self.key in line:
            raise RuntimeError("refusing to log the API key")
        with open(self.log, "a") as f:
            f.write(line + "\n")
        return st, data


def save_order(folder, body):
    """Write the order key and body once, before the POST. Refuses to overwrite an earlier order."""
    folder.mkdir(parents=True, exist_ok=False)
    order = {"idempotency_key": str(uuid.uuid4()), "body": body}
    old = os.umask(0o077)
    try:
        with open(folder / "order.json", "x") as f:
            json.dump(order, f, indent=1)
    finally:
        os.umask(old)
    return order


def load_order(folder):
    path = folder / "order.json"
    if not path.exists():
        sys.exit(f"no order.json in {folder}")
    return json.loads(path.read_text())


def start_task(api, order):
    st, data = api.call("POST", "/desearch/people/search/linkedin", body=order["body"], idem=order["idempotency_key"])
    problem = core.http_problem(st, data)
    if problem:
        raise SystemExit(f"error: {problem}")
    if not isinstance(data, dict) or not data.get("task_id"):
        raise SystemExit(f"error: HTTP {st} without a task_id")
    note = "new task" if st == 202 else "existing task, replayed with the saved key, no new charge" if st == 200 else "task"
    print(f"HTTP {st}: {note} {data['task_id']}", file=sys.stderr)
    return st, data


def wait(api, task_id, every, timeout, sleep=time.sleep, clock=time.monotonic):
    end = clock() + timeout
    while True:
        st, task = api.call("GET", f"/desearch/people/tasks/{task_id}")
        problem = core.http_problem(st, task)
        if problem:
            raise SystemExit(f"error while polling: {problem}")
        print(f"status={task.get('status')} stage={task.get('stage')} found={task.get('result_count')}", file=sys.stderr)
        if core.task_ended(task):
            return task
        if clock() > end:
            raise SystemExit(f"error: task {task_id} still {task.get('status')} after {timeout}s. "
                             "It keeps running: run again with --resume to read it later")
        sleep(every)


def read_all(api, task_id, limit=100):
    """Every person found: start with cursor=0, then pass each next_cursor until has_more is false."""
    out, cursor = [], 0
    while True:
        st, body = api.call("GET", f"/desearch/people/tasks/{task_id}/results", {"cursor": cursor, "limit": limit})
        problem = core.http_problem(st, body)
        if problem:
            raise SystemExit(f"error while reading results: {problem}")
        items, nxt, more = core.results_page(body)
        out.extend(items)
        if not more or nxt is None or nxt == cursor:
            return out
        cursor = nxt


def settle(api, task, tries=6, every=5, sleep=time.sleep):
    """The charge is final once settlement.state is settled; check a few more times if it is pending."""
    for _ in range(tries):
        if core.final_cost(task)[0] is not None:
            break
        sleep(every)
        st, fresh = api.call("GET", f"/desearch/people/tasks/{task['task_id']}")
        if core.http_problem(st, fresh) is None:
            task = fresh
    return task


def run(api, folder, every=5, timeout=1800, sleep=time.sleep):
    order = load_order(folder)
    st, created = start_task(api, order)
    task = wait(api, created["task_id"], every, timeout, sleep=sleep)
    task = settle(api, task, sleep=sleep)
    cost, state = core.final_cost(task)
    summary = {"task_id": task.get("task_id"), "create_http_status": st, "status": task.get("status"),
               "completion_reason": core.known(task.get("completion_reason")),
               "coverage_limited": core.known(task.get("coverage_limited")),
               "result_count": task.get("result_count"), "reserved_cost_usd": task.get("reserved_cost_usd"),
               "final_cost_usd": cost, "settlement_state": state, "warnings": core.warning_lines(task)}
    (folder / "summary.json").write_text(json.dumps(summary, indent=1))
    print(f"completion_reason={summary['completion_reason']} coverage_limited={summary['coverage_limited']} "
          f"warnings={'; '.join(summary['warnings']) or 'none'}")
    problem = core.task_problem(task)
    if problem:
        raise SystemExit(f"error: {problem}. Nothing written but summary.json")
    rows = core.people(read_all(api, task["task_id"]))
    if not rows:
        raise SystemExit(f"error: task {task.get('status')} reports {task.get('result_count')} people "
                         "but the results list is empty. Nothing written but summary.json")
    (folder / "people.csv").write_text(core.to_csv(rows))
    (folder / "people.json").write_text(json.dumps(rows, indent=1, ensure_ascii=False))
    for r in rows:
        print(f"{str(r['score']):>7}  verified={str(r['fully_verified']):<7} {r['name']}: {r['headline']}")
    if task.get("status") == "partial":
        print("note: the task ended as partial, so the list may be short", file=sys.stderr)
    print(f"{len(rows)} people, {summary['completion_reason']}, charge "
          f"{'$%s' % cost if cost is not None else 'pending (' + str(state) + ')'}, output {folder}")
    return summary, rows


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--query", help="the role you want, in plain words")
    ap.add_argument("--count", type=int, default=5, help="people to find, 5 to 200 (default 5)")
    ap.add_argument("--min-score", type=int, help="lowest fit score to deliver, 0 to 100 (optional)")
    ap.add_argument("--country", action="append", default=[], help="ISO code or name, repeat for more (optional)")
    ap.add_argument("--out", default="runs")
    ap.add_argument("--resume", help="folder of an earlier order: send it again with the same key and body")
    ap.add_argument("--timeout", type=int, default=1800, help="seconds to wait for the task (default 1800)")
    a = ap.parse_args(argv)
    key = api_key()
    if a.resume:
        folder = pathlib.Path(a.resume)
    else:
        if not a.query:
            ap.error("a new order needs --query (or --resume <folder>)")
        body = core.build_request(a.query, a.count, a.min_score, a.country)
        folder = pathlib.Path(a.out) / dt.datetime.now().strftime("%Y%m%d-%H%M%S")
        save_order(folder, body)
        print(f"order saved in {folder}; if the run stops, retry with --resume {folder}", file=sys.stderr)
    run(Api(key, folder / "calls.jsonl"), folder, timeout=a.timeout)


if __name__ == "__main__":
    main()
