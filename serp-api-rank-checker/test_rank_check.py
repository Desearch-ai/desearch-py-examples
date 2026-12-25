"""Offline tests of paging and failed searches: urlopen is replaced, nothing touches the network."""
import io, json, urllib.error, urllib.parse
import pytest
import rank_check


class Reply(io.BytesIO):
    status, headers = 200, {"X-Desearch-Cost-Usd": "0.001"}


@pytest.fixture
def api(monkeypatch):
    """api.answer(query, start) returns a list of URLs, an HTTP status to fail with, or an exception to raise."""
    class Api:
        calls = []
        answer = staticmethod(lambda q, start: [])

    a = Api()
    a.calls = []

    def urlopen(req, timeout):
        q = urllib.parse.parse_qs(urllib.parse.urlsplit(req.full_url).query)
        query, start = q["query"][0], int(q["start"][0])
        a.calls.append((query, start))
        r = a.answer(query, start)
        if isinstance(r, Exception):
            raise r
        if isinstance(r, int):
            raise urllib.error.HTTPError(req.full_url, r, "failed", {}, io.BytesIO(b'{"detail": "failed"}'))
        return Reply(json.dumps({"data": [{"link": u, "title": "t"} for u in r]} if isinstance(r, list) else r).encode())

    monkeypatch.setattr(rank_check.urllib.request, "urlopen", urlopen)
    monkeypatch.setenv("DESEARCH_API_KEY", "TESTKEY")
    return a


def urls(first, n):
    return [f"https://site{i}.example/" for i in range(first, first + n)]


def run(tmp_path, *extra, keywords="k", name="out"):
    (tmp_path / "kw.txt").write_text(keywords)
    out = tmp_path / name
    rank_check.main(["--keywords", str(tmp_path / "kw.txt"), "--domain", "me.dev", "--out", str(out), *extra])
    folder = next(out.iterdir())
    return folder, json.loads((folder / "summary.json").read_text()), json.loads((folder / "results.json").read_text())


def test_short_first_page_skips_nothing(api, tmp_path):
    # 30 results exist, the first page holds 14, our page is the 16th
    everything = urls(1, 15) + ["https://me.dev/"] + urls(17, 14)
    api.answer = lambda q, start: everything[start:start + (14 if start == 0 else 20)]
    _, s, _ = run(tmp_path)
    assert api.calls == [("k", 0), ("k", 14)]
    assert s["keywords"][0]["best_rank"] == 16 and s["keywords"][0]["depth"] == 30


def test_page_of_21_moves_start_by_21(api, tmp_path):
    api.answer = lambda q, start: urls(start, 21)
    run(tmp_path)
    assert api.calls == [("k", 0), ("k", 21)]


def test_empty_page_stops_without_error(api, tmp_path):
    api.answer = lambda q, start: urls(0, 5) if start == 0 else []
    _, s, _ = run(tmp_path, "--pages", "5")
    assert api.calls == [("k", 0), ("k", 5)]
    assert s["keywords"][0]["label"] == "not in top 5" and s["keywords"][0]["error"] is None


def test_start_never_passes_100(api, tmp_path):
    api.answer = lambda q, start: urls(start, 20)
    run(tmp_path, "--pages", "50")
    assert [start for _, start in api.calls] == [0, 20, 40, 60, 80, 100]
    api.calls.clear()
    api.answer = lambda q, start: urls(start, 21)
    run(tmp_path, "--pages", "50", name="out2")
    assert [start for _, start in api.calls] == [0, 21, 42, 63, 84]


@pytest.mark.parametrize("status", [401, 429, 503])
def test_failed_search_is_an_error(api, tmp_path, capsys, status):
    api.answer = lambda q, start: status
    _, s, r = run(tmp_path)
    assert api.calls == [("k", 0)]
    for k in (s["keywords"][0], r[0]):
        assert k["error"] == f"HTTP {status} at start 0" and k["best_rank"] is None
    out = capsys.readouterr().out
    assert f"error: HTTP {status} at start 0" in out and "not in top" not in out


@pytest.mark.parametrize("answer, error", [(TimeoutError("timed out"), "no response at start 0"),
                                           (urllib.error.URLError("refused"), "no response at start 0"),
                                           ({"detail": "x"}, "HTTP 200 without a data list at start 0")])
def test_no_usable_answer_is_an_error(api, tmp_path, answer, error):
    api.answer = lambda q, start: answer
    assert run(tmp_path)[1]["keywords"][0]["error"] == error


def test_failed_second_page(api, tmp_path, capsys):
    # "found" ranks on page one, so its rank is known. "lost" does not, so its rank is unknown.
    api.answer = lambda q, start: 503 if start else ["https://me.dev/" if q == "found" else "https://a.example/"]
    _, s, _ = run(tmp_path, keywords="found\nlost")
    found, lost = s["keywords"]
    assert found["best_rank"] == 1 and found["error"] == "HTTP 503 at start 1"
    assert lost["best_rank"] is None and lost["label"] == "error: HTTP 503 at start 1"
    assert "1 (then error: HTTP 503 at start 1)" in capsys.readouterr().out


def test_diff_does_not_compare_a_failed_keyword(api, tmp_path, capsys):
    ok, bad = (lambda q, start: [] if start else ["https://me.dev/"]), (lambda q, start: 429)
    api.answer = ok
    good_run = run(tmp_path, name="good")[0] / "summary.json"
    api.answer = bad
    bad_run, s, _ = run(tmp_path, "--diff", str(good_run), name="bad")
    assert s["diff"][0]["change"] == "not compared, search failed"
    api.answer = ok
    _, s, _ = run(tmp_path, "--diff", str(bad_run / "summary.json"), name="good2")
    assert s["diff"][0]["change"] == "not compared, search failed"
    out = capsys.readouterr().out
    assert "dropped out" not in out and "entered" not in out


def test_step_is_accepted_and_ignored(api, tmp_path, capsys):
    api.answer = lambda q, start: urls(start, 7)
    run(tmp_path, "--step", "20")
    assert api.calls == [("k", 0), ("k", 7)] and "--step is ignored" in capsys.readouterr().err
