"""CLI flow with a fake transport and invented people: no network."""
import json, pytest
import people

KEY = "test-key-not-real"
BODY = {"query": "Heads of data at fintech companies", "count": 5, "filters": {"countries": ["DE"]}}


def task(status="completed", reason="count_reached", n=3, settled=True, **extra):
    return {"task_id": "t1", "status": status, "stage": "finalizing", "completion_reason": reason,
            "coverage_limited": False, "warnings": [], "result_count": n, "reserved_cost_usd": 0.075,
            "settlement": {"state": "settled", "final_cost_usd": round(0.015 * n, 3)} if settled else {"state": "pending"},
            **extra}


def man(pid, score):
    return {"id": pid, "url": f"https://example.com/in/{pid}", "name": f"Person {pid}",
            "contacts": [{"type": "email", "value": pid + "@example.com"}],
            "attributes": {"headline": "Head of Data", "enrichment": "ok"},
            "score": {"value": score, "summary": "fits", "fully_verified": True, "criteria_checks": []}}


class Fake:
    """Answers by route. polls: task bodies returned in turn by GET /tasks/t1."""

    def __init__(self, post=(202, {"task_id": "t1", "status": "queued"}), polls=None, pages=None):
        self.post, self.polls, self.calls = post, list(polls or [task()]), []
        self.pages = pages or {"0": {"results": [man("b", 70), man("a", 90)], "next_cursor": 2, "has_more": True},
                               "2": {"results": [man("c", 80)], "next_cursor": 3, "has_more": False}}

    def __call__(self, method, url, headers, body):
        self.calls.append({"method": method, "url": url, "headers": headers, "body": body})
        if method == "POST":
            st, data = self.post
            return st, data, {"X-Desearch-Cost-Usd": "0.075"}
        if url.split("?")[0].endswith("/results"):
            cursor = dict(p.split("=") for p in url.split("?")[1].split("&"))["cursor"]
            return 200, self.pages[cursor], {}
        return 200, self.polls.pop(0) if len(self.polls) > 1 else self.polls[0], {}


def order(tmp_path):
    folder = tmp_path / "runs" / "o1"
    return folder, people.save_order(folder, BODY)


def api(folder, fake):
    return people.Api(KEY, folder / "calls.jsonl", send=fake)


def run(folder, fake):
    return people.run(api(folder, fake), folder, sleep=lambda s: None)


def test_order_key_saved_before_post_and_sent(tmp_path):
    folder, o = order(tmp_path)
    assert json.loads((folder / "order.json").read_text()) == o
    fake = Fake()
    run(folder, fake)
    post = fake.calls[0]
    assert post["method"] == "POST" and post["url"] == "https://api.desearch.ai/desearch/people/search/linkedin"
    assert post["body"] == BODY and post["headers"]["Idempotency-Key"] == o["idempotency_key"]


def test_save_order_refuses_to_overwrite(tmp_path):
    folder, _ = order(tmp_path)
    with pytest.raises(FileExistsError):
        people.save_order(folder, BODY)


def test_retry_reuses_the_same_key_and_body(tmp_path, capsys):
    folder, o = order(tmp_path)
    first, again = Fake(post=(0, {"detail": "timed out"})), Fake(post=(200, {"task_id": "t1", "status": "running"}))
    with pytest.raises(SystemExit, match="--resume"):
        run(folder, first)
    run(folder, again)
    assert first.calls[0]["headers"]["Idempotency-Key"] == again.calls[0]["headers"]["Idempotency-Key"] == o["idempotency_key"]
    assert first.calls[0]["body"] == again.calls[0]["body"] == BODY
    assert "replayed with the saved key" in capsys.readouterr().err


def test_polls_until_end_and_reads_every_page_with_cursor(tmp_path, capsys):
    folder, _ = order(tmp_path)
    fake = Fake(polls=[task(status="queued", n=0), task(status="running", n=1), task()])
    summary, rows = run(folder, fake)
    polls = [c["url"] for c in fake.calls if c["url"].endswith("/desearch/people/tasks/t1")]
    gets = [c["url"] for c in fake.calls if "/results" in c["url"]]
    assert len(polls) == 3 and len(gets) == 2 and "cursor=0" in gets[0] and "cursor=2" in gets[1]
    assert [r["score"] for r in rows] == [90, 80, 70]
    assert summary["final_cost_usd"] == 0.045 and summary["create_http_status"] == 202
    out = capsys.readouterr().out
    assert "completion_reason=count_reached coverage_limited=False warnings=none" in out
    csv = (folder / "people.csv").read_text()
    assert csv.splitlines()[0].startswith("score,fully_verified,enrichment") and "@" not in csv
    assert "contacts" not in (folder / "people.json").read_text()


def test_unknown_task_fields_are_printed_as_unknown(tmp_path, capsys):
    folder, _ = order(tmp_path)
    t = task(warnings=[{"code": "partial_enrichment", "attempted": 4, "failed": 1}])
    t.pop("coverage_limited")
    run(folder, Fake(polls=[t]))
    assert "coverage_limited=unknown warnings=partial_enrichment: 1 of 4" in capsys.readouterr().out
    assert json.loads((folder / "summary.json").read_text())["coverage_limited"] == "unknown"


def test_waits_for_settlement(tmp_path):
    folder, _ = order(tmp_path)
    summary, _ = run(folder, Fake(polls=[task(settled=False), task(settled=False), task()]))
    assert summary["settlement_state"] == "settled"


@pytest.mark.parametrize("post,msg", [((401, {"detail": "bad key"}), "HTTP 401"),
                                      ((402, {"detail": "low"}), "not enough credits"),
                                      ((409, {"detail": "conflict"}), "different body"),
                                      ((422, {"detail": "count"}), "invalid request body"),
                                      ((500, "oops"), "HTTP 500: oops")])
def test_http_errors_stop_with_a_clear_message(tmp_path, post, msg):
    folder, _ = order(tmp_path)
    with pytest.raises(SystemExit, match=msg):
        run(folder, Fake(post=post))
    assert not (folder / "people.csv").exists()


def test_failed_task_is_an_error(tmp_path):
    folder, _ = order(tmp_path)
    fake = Fake(polls=[task(status="failed", reason="failed", n=0, errors=[{"code": "search_unavailable", "message": "down"}])])
    with pytest.raises(SystemExit, match="task failed.*search_unavailable"):
        run(folder, fake)
    assert not (folder / "people.csv").exists()
    assert json.loads((folder / "summary.json").read_text())["status"] == "failed"


def test_zero_people_is_an_error_not_an_empty_file(tmp_path):
    folder, _ = order(tmp_path)
    with pytest.raises(SystemExit, match="0 people.*no_candidates"):
        run(folder, Fake(polls=[task(reason="no_candidates", n=0)]))
    assert not (folder / "people.csv").exists()


def test_empty_results_list_is_an_error(tmp_path):
    folder, _ = order(tmp_path)
    with pytest.raises(SystemExit, match="results list is empty"):
        run(folder, Fake(pages={"0": {"results": [], "next_cursor": None, "has_more": False}}))
    assert not (folder / "people.csv").exists()


def test_timeout_says_task_keeps_running(tmp_path):
    folder, _ = order(tmp_path)
    ticks = iter(range(0, 10000, 100))
    a = api(folder, Fake(polls=[task(status="running", n=0)]))
    with pytest.raises(SystemExit, match="keeps running"):
        people.wait(a, "t1", 5, 150, sleep=lambda s: None, clock=lambda: next(ticks))


def test_key_never_written_to_files_or_output(tmp_path, capsys):
    folder, _ = order(tmp_path)
    run(folder, Fake())
    for f in folder.iterdir():
        assert KEY not in f.read_text()
    out = capsys.readouterr()
    assert KEY not in out.out + out.err


def test_new_order_needs_query(monkeypatch, tmp_path):
    monkeypatch.setenv("DESEARCH_API_KEY", KEY)
    with pytest.raises(SystemExit):
        people.main(["--count", "5", "--out", str(tmp_path)])
    assert not list(tmp_path.iterdir())


def test_cli_builds_the_body_from_flags(monkeypatch, tmp_path):
    monkeypatch.setenv("DESEARCH_API_KEY", KEY)
    sent = {}
    monkeypatch.setattr(people, "run", lambda api, folder, timeout: sent.update(json.loads((folder / "order.json").read_text())))
    people.main(["--query", "Heads of data", "--min-score", "60", "--country", "DE", "--country", "AT", "--out", str(tmp_path)])
    assert sent["body"] == {"query": "Heads of data", "count": 5, "min_score": 60, "filters": {"countries": ["DE", "AT"]}}
