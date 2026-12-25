"""CLI flow with a fake transport: no network."""
import json, pathlib, pytest
import shortlist

KEY = "test-key-not-real"
BODY = {"query": "payments startups in Berlin", "count": 5,
        "filters": {"countries": ["DE"], "require": ["email"]}, "min_score": 60}


def task(status="completed", reason="count_reached", n=3, settled=True, **extra):
    return {"task_id": "t1", "status": status, "stage": "finalizing", "completion_reason": reason,
            "result_count": n, "reserved_cost_usd": 0.225,
            "settlement": {"state": "settled", "final_cost_usd": round(0.045 * n, 3)} if settled else {"state": "pending"},
            **extra}


def co(domain, score):
    return {"domain": domain, "name": domain, "location": {"country": "DE"},
            "score": {"value": score, "summary": "fits"}, "emails": [{"value": "a@" + domain}]}


class Fake:
    """Answers by route. polls: list of task bodies returned in turn by GET /tasks/t1."""

    def __init__(self, post=(202, {"task_id": "t1", "status": "queued"}), polls=None, pages=None):
        self.post, self.polls, self.calls = post, list(polls or [task()]), []
        self.pages = pages or {None: {"results": [co("b.com", 70), co("a.com", 90)], "next_cursor": "c2", "has_more": True},
                               "c2": {"results": [co("c.com", 80)], "next_cursor": "c3", "has_more": False}}

    def __call__(self, method, url, headers, body):
        self.calls.append({"method": method, "url": url, "headers": headers, "body": body})
        if method == "POST":
            st, data = self.post
            return st, data, {"X-Desearch-Cost-Usd": "0.225"}
        if url.split("?")[0].endswith("/results"):
            cursor = dict(p.split("=") for p in url.split("?")[1].split("&")).get("cursor")
            return 200, self.pages[cursor], {}
        return 200, self.polls.pop(0) if len(self.polls) > 1 else self.polls[0], {}


def order(tmp_path):
    folder = tmp_path / "runs" / "o1"
    return folder, shortlist.save_order(folder, BODY)


def api(folder, fake):
    return shortlist.Api(KEY, folder / "calls.jsonl", send=fake)


def test_order_key_saved_before_post_and_sent(tmp_path):
    folder, o = order(tmp_path)
    assert json.loads((folder / "order.json").read_text()) == o
    fake = Fake()
    shortlist.run(api(folder, fake), folder, sleep=lambda s: None)
    post = fake.calls[0]
    assert post["method"] == "POST" and post["url"].endswith("/desearch/companies/search")
    assert post["body"] == BODY and post["headers"]["Idempotency-Key"] == o["idempotency_key"]


def test_save_order_refuses_to_overwrite(tmp_path):
    folder, _ = order(tmp_path)
    with pytest.raises(FileExistsError):
        shortlist.save_order(folder, BODY)


def test_retry_reuses_the_same_key_and_body(tmp_path, capsys):
    folder, o = order(tmp_path)
    first, again = Fake(post=(0, {"detail": "timed out"})), Fake(post=(200, {"task_id": "t1", "status": "running"}))
    with pytest.raises(SystemExit, match="--resume"):
        shortlist.run(api(folder, first), folder, sleep=lambda s: None)
    shortlist.run(api(folder, again), folder, sleep=lambda s: None)
    assert first.calls[0]["headers"]["Idempotency-Key"] == again.calls[0]["headers"]["Idempotency-Key"] == o["idempotency_key"]
    assert first.calls[0]["body"] == again.calls[0]["body"] == BODY
    assert "replayed with the saved key" in capsys.readouterr().err


def test_polls_until_end_and_reads_every_page_with_cursor(tmp_path):
    folder, _ = order(tmp_path)
    fake = Fake(polls=[task(status="queued", n=0), task(status="running", n=1), task()])
    summary, rows = shortlist.run(api(folder, fake), folder, sleep=lambda s: None)
    gets = [c["url"] for c in fake.calls if "/results" in c["url"]]
    assert len(gets) == 2 and "cursor" not in gets[0] and "cursor=c2" in gets[1]
    assert [r["domain"] for r in rows] == ["a.com", "c.com", "b.com"]
    assert summary["final_cost_usd"] == 0.135 and summary["create_http_status"] == 202
    csv = (folder / "shortlist.csv").read_text()
    assert csv.splitlines()[0] == "domain,name,country,score,score_summary" and "@" not in csv


def test_waits_for_settlement(tmp_path):
    folder, _ = order(tmp_path)
    fake = Fake(polls=[task(settled=False), task(settled=False), task()])
    summary, _ = shortlist.run(api(folder, fake), folder, sleep=lambda s: None)
    assert summary["settlement_state"] == "settled"


@pytest.mark.parametrize("post,msg", [((401, {"detail": "bad key"}), "HTTP 401"),
                                      ((402, {"detail": "low"}), "not enough credits"),
                                      ((409, {"detail": "conflict"}), "different body"),
                                      ((422, {"detail": "count"}), "invalid request body")])
def test_http_errors_stop_with_a_clear_message(tmp_path, post, msg):
    folder, _ = order(tmp_path)
    with pytest.raises(SystemExit, match=msg):
        shortlist.run(api(folder, Fake(post=post)), folder, sleep=lambda s: None)
    assert not (folder / "shortlist.csv").exists()


def test_failed_task_is_an_error(tmp_path):
    folder, _ = order(tmp_path)
    fake = Fake(polls=[task(status="failed", reason="failed", n=0, errors=[{"code": "search_unavailable", "message": "down"}])])
    with pytest.raises(SystemExit, match="task failed.*search_unavailable"):
        shortlist.run(api(folder, fake), folder, sleep=lambda s: None)
    assert not (folder / "shortlist.csv").exists()
    assert json.loads((folder / "summary.json").read_text())["status"] == "failed"


def test_zero_companies_is_an_error_not_an_empty_file(tmp_path):
    folder, _ = order(tmp_path)
    with pytest.raises(SystemExit, match="0 companies.*no_candidates"):
        shortlist.run(api(folder, Fake(polls=[task(reason="no_candidates", n=0)])), folder, sleep=lambda s: None)
    assert not (folder / "shortlist.csv").exists()


def test_timeout_says_task_keeps_running(tmp_path):
    folder, _ = order(tmp_path)
    ticks = iter(range(0, 10000, 100))
    a = api(folder, Fake(polls=[task(status="running", n=0)]))
    with pytest.raises(SystemExit, match="keeps running"):
        shortlist.wait(a, "t1", 5, 150, sleep=lambda s: None, clock=lambda: next(ticks))


def test_key_never_written_to_files(tmp_path):
    folder, _ = order(tmp_path)
    shortlist.run(api(folder, Fake()), folder, sleep=lambda s: None)
    for f in folder.iterdir():
        assert KEY not in f.read_text()


def test_new_order_needs_query_country_and_require(monkeypatch, tmp_path):
    monkeypatch.setenv("DESEARCH_API_KEY", KEY)
    with pytest.raises(SystemExit):
        shortlist.main(["--query", "x y z", "--out", str(tmp_path)])
    assert not list(tmp_path.iterdir())
