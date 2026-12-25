"""Monitor Results with a fake transport: no network."""
import csv, io, json, urllib.parse, urllib.request, pytest
import core, monitor_results as mr

KEY = "test-key-not-real"
MID = "11111111-2222-3333-4444-555555555555"


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    """Every test fails if anything opens a socket."""
    import socket
    def refuse(*a, **k):
        raise AssertionError("a test tried to use the network")
    monkeypatch.setattr(socket, "create_connection", refuse)
    monkeypatch.setattr(socket.socket, "connect", refuse)


def item(n, source="web", **extra):
    base = {"item_id": str(n), "source": source, "published_at": "2026-11-15T00:00:00+00:00",
            "found_at": "2026-11-16T08:47:43+00:00", "score": 80 + n, "title": f"Item {n}",
            "url": f"https://example.com/{n}", "text": "long text", "author": None,
            "signals": {"relevant": 0.9}, "data": {"domain": "example.com"}}
    base.update(extra)
    return base


class Fake:
    """Answers by route like the API. Records every call. pages: cursor -> (items, next_cursor)."""

    def __init__(self, pages=None, status=200, body=None, monitors=None):
        self.calls, self.status, self.body = [], status, body
        self.pages = pages if pages is not None else {None: ([item(1), item(2, "x")], "c2"),
                                                       "c2": ([item(3)], None)}
        self.monitors = monitors if monitors is not None else {None: ([{"monitor_id": MID, "status": "paused",
                                                                       "sources": ["web"], "name": "News"}], None)}

    def __call__(self, url, headers):
        u = urllib.parse.urlsplit(url)
        params = dict(urllib.parse.parse_qsl(u.query))
        self.calls.append({"path": u.path, "params": params, "headers": headers})
        if self.status != 200:
            return self.status, self.body
        if u.path == "/desearch/monitors":
            ms, nxt = self.monitors[params.get("cursor")]
            return 200, {"monitors": ms, "next_cursor": nxt}
        assert u.path == f"/desearch/monitors/{MID}/items"
        items, nxt = self.pages[params.get("cursor")]
        if params.get("source"):
            items = [i for i in items if i["source"] == params["source"]]
        return 200, {"items": items, "next_cursor": nxt}


def api(fake, monitor_id=MID):
    return mr.Api(KEY, send=fake, monitor_id=monitor_id)


def test_paging_follows_next_cursor_until_null(tmp_path):
    fake = Fake()
    rows, folder = mr.run(api(fake), MID, limit=2, out=tmp_path)
    assert [r["title"] for r in rows] == ["Item 1", "Item 2", "Item 3"]
    assert [c["params"].get("cursor") for c in fake.calls] == [None, "c2"]
    assert all(c["params"]["limit"] == "2" for c in fake.calls)


def test_three_pages(tmp_path):
    fake = Fake(pages={None: ([item(1)], "a"), "a": ([item(2)], "b"), "b": ([item(3)], None)})
    rows, _ = mr.run(api(fake), MID, limit=1, out=tmp_path)
    assert len(rows) == 3 and len(fake.calls) == 3


def test_source_filter_is_sent(tmp_path):
    fake = Fake()
    rows, _ = mr.run(api(fake), MID, source="x", out=tmp_path)
    assert all(c["params"]["source"] == "x" for c in fake.calls)
    assert [r["source"] for r in rows] == ["x"]


def test_no_source_param_when_not_given(tmp_path):
    fake = Fake()
    mr.run(api(fake), MID, out=tmp_path)
    assert all("source" not in c["params"] for c in fake.calls)


def test_rows_have_only_the_six_columns_and_files_are_written(tmp_path):
    rows, folder = mr.run(api(Fake()), MID, out=tmp_path)
    assert list(rows[0]) == core.COLUMNS
    assert json.loads((folder / "items.json").read_text()) == rows
    lines = (folder / "items.csv").read_text().splitlines()
    assert lines[0] == "source,published_at,found_at,score,title,url" and len(lines) == 4


def test_missing_fields_stay_empty_not_zero(tmp_path):
    bare = {"item_id": "9", "source": "web", "url": "https://example.com/9"}
    zero = item(4, score=0)
    fake = Fake(pages={None: ([bare, zero], None)})
    rows, folder = mr.run(api(fake), MID, out=tmp_path)
    assert rows[0]["score"] is None and rows[0]["title"] is None
    csv_rows = list(csv.DictReader(io.StringIO((folder / "items.csv").read_text())))
    assert csv_rows[0]["score"] == "" and csv_rows[0]["published_at"] == "" and csv_rows[0]["title"] == ""
    assert csv_rows[1]["score"] == "0"
    assert json.loads((folder / "items.json").read_text())[0]["score"] is None


def test_unknown_monitor_message():
    fake = Fake(status=404, body={"detail": "Monitor not found"})
    with pytest.raises(SystemExit, match="HTTP 404: no monitor .* for this key. Run without an ID"):
        mr.run(api(fake), MID)


def test_invalid_key_message():
    fake = Fake(status=401, body={"detail": "Invalid API key"})
    with pytest.raises(SystemExit, match="HTTP 401: the API key is missing or not valid"):
        mr.run(api(fake), MID)


def test_other_http_error_message():
    fake = Fake(status=500, body={"detail": "Internal Server Error"})
    with pytest.raises(SystemExit, match="HTTP 500: Internal Server Error"):
        mr.run(api(fake), MID)


def test_no_response_message():
    fake = Fake(status=0, body={"detail": "timed out"})
    with pytest.raises(SystemExit, match="no response from the API"):
        mr.run(api(fake), MID)


def test_empty_monitor_message_and_no_files(tmp_path):
    fake = Fake(pages={None: ([], None)})
    with pytest.raises(SystemExit, match="kept no items yet") as e:
        mr.run(api(fake), MID, out=tmp_path)
    assert "from source" not in str(e.value)
    assert not any(tmp_path.iterdir())


def test_empty_source_message_names_the_source(tmp_path):
    fake = Fake(pages={None: ([item(1)], None)})
    with pytest.raises(SystemExit, match="kept no items from source reddit yet"):
        mr.run(api(fake), MID, source="reddit", out=tmp_path)


def test_failure_messages_differ():
    msgs = {core.http_problem(404, {"detail": "x"}, MID), core.http_problem(401, {"detail": "x"}, MID),
            core.http_problem(500, {"detail": "x"}, MID), core.no_items_message(None)}
    assert len(msgs) == 4


def test_list_monitors_when_no_id(monkeypatch, capsys):
    fake = Fake(monitors={None: ([{"monitor_id": "a", "status": "active", "sources": ["x"], "name": "A"}], "m2"),
                          "m2": ([{"monitor_id": "b", "status": "paused", "sources": ["web"], "name": "B"}], None)})
    monkeypatch.setenv("DESEARCH_API_KEY", KEY)
    monitors = mr.main([], send=fake)
    assert [m["monitor_id"] for m in monitors] == ["a", "b"]
    assert [c["path"] for c in fake.calls] == ["/desearch/monitors", "/desearch/monitors"]
    assert "2 monitors" in capsys.readouterr().out


def test_no_monitors_message(monkeypatch):
    fake = Fake(monitors={None: ([], None)})
    monkeypatch.setenv("DESEARCH_API_KEY", KEY)
    with pytest.raises(SystemExit, match="this key has no monitors yet"):
        mr.main([], send=fake)


def test_invalid_monitor_id_is_refused_before_any_request(monkeypatch):
    fake = Fake()
    monkeypatch.setenv("DESEARCH_API_KEY", KEY)
    with pytest.raises(SystemExit):
        mr.main(["../keys"], send=fake)
    assert fake.calls == []


def test_only_get_requests_are_sent(monkeypatch, tmp_path):
    """The real transport, with urlopen replaced: every request it builds is a GET with no body."""
    sent = []

    class Resp:
        status = 200
        def __init__(self, body): self.body = body
        def read(self): return json.dumps(self.body).encode()
        def __enter__(self): return self
        def __exit__(self, *a): return False

    def urlopen(req, timeout):
        sent.append(req)
        cursor = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(req.full_url).query)).get("cursor")
        return Resp({"items": [item(1)], "next_cursor": "c2"} if cursor is None else {"items": [item(2)], "next_cursor": None})

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    mr.run(mr.Api(KEY, monitor_id=MID), MID, out=tmp_path)
    assert len(sent) == 2
    assert all(r.get_method() == "GET" and r.data is None for r in sent)


def test_key_only_in_authorization_header_never_in_output(tmp_path, capsys):
    fake = Fake()
    _, folder = mr.run(api(fake), MID, out=tmp_path)
    assert all(c["headers"]["Authorization"] == KEY for c in fake.calls)
    assert all(KEY not in c["path"] and KEY not in json.dumps(c["params"]) for c in fake.calls)
    out = capsys.readouterr()
    assert KEY not in out.out + out.err
    assert all(KEY not in f.read_text() for f in folder.iterdir())


def test_status_lines_hide_the_monitor_id(tmp_path, capsys):
    mr.run(api(Fake()), MID, out=tmp_path)
    err = capsys.readouterr().err
    assert MID not in err and "GET /desearch/monitors/<monitor_id>/items: HTTP 200" in err
