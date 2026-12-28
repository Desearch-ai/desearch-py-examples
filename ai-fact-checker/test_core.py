"""Offline tests (no key, no network): python3 -m pytest -q"""
import hashlib, io, json, pathlib, sys, time, urllib.error, urllib.request
import contextlib, os, tempfile, unittest
import pytest
import threading
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from factcheck import core, limits
from factcheck.service import Checker, client_ip, parse_query

KEY = "dsk-test-SECRET-1234567890"


def src(url, title="", snippet="", highlights=()):
    return {"link": url, "title": title, "snippet": snippet, "highlights": list(highlights)}


def test_clean_claim_rejects_bad_input():
    for bad in ("", "   ", "short", "x" * 201, "the of and is it"):
        with unittest.TestCase().assertRaises(core.FormError):
            core.clean_claim(bad)
    assert core.clean_claim("  Honey   never spoils ") == "Honey never spoils"


def test_cache_key_normalizes():
    assert core.cache_key("Honey never spoils!") == core.cache_key("  honey NEVER   spoils ")
    assert core.cache_key("honey never spoils", True).endswith("|wiki")


def test_bodies():
    b = core.search_body("Honey never spoils if stored sealed")
    assert b == {"query": "Honey never spoils if stored sealed", "summary": True, "count": 10}
    assert core.search_body("x y z", "wikipedia") == {
        "query": "x y z", "include_domains": ["en.wikipedia.org"], "count": 10}
    assert core.x_params("Honey never spoils if it is stored sealed") == {"query": "honey never spoils stored", "sort": "Top", "count": 10}


def test_wiki_pages_skipped_and_deduped():
    items = [src("https://en.wikipedia.org/wiki/Honey", "Honey"), src("https://en.m.wikipedia.org/wiki/Honey", "Honey"),
             src("https://en.wikipedia.org/wiki/File:Honey.jpg"), src("https://pt.wikipedia.org/wiki/Mel"),
             src("https://en.wikipedia.org/wiki/Talk:Honey"), src("https://example.org/honey", "Honey facts")]
    out, st = core.clean_sources(items, "Honey never spoils")
    assert [s["url"] for s in out] == ["https://en.wikipedia.org/wiki/Honey", "https://example.org/honey"]
    assert st["duplicates"] == 1 and st["skipped"] == {"wiki non-article page": 2, "wiki non-English page": 1}
    assert out[0]["type"] == "wikipedia" and out[1]["type"] == "web"


def test_citations_keep_only_returned_links():
    sources = [{"url": "https://a.org/x"}, {"url": "https://en.wikipedia.org/wiki/Science_(journal)"}]
    comp = ("Uncited verdict sentence. Fact one [1](https://a.org/x). Fact two [2](https://made.up/page). "
            "Fact three [3](https://en.wikipedia.org/wiki/Science_%28journal%29).")
    r = core.check_citations(comp, sources)
    assert [l["text"] for l in r["lines"]] == ["Fact one.", "Fact three."]
    assert r["hidden"] == 2


def test_no_strong_sources():
    s, _ = core.clean_sources([src("https://a.org", "Science news")], "Zorblaxian crystals cure qwintel fever")
    assert core.strength(s)["no_strong_sources"] is True


def test_posts_anonymized_and_filtered():
    body = [{"id": "123", "text": "Honey never spoils if stored well", "user": {"username": "someone"}, "like_count": 3},
            {"id": "456", "text": "unrelated", "user": {"username": "other"}},
            {"id": "789", "text": "@someone honey spoils? no", "user": {"username": "x"}}]
    posts, dropped = core.clean_posts(body, ["honey", "spoils"])
    assert dropped == 2 and len(posts) == 1 and posts[0]["author"] == "a user" and "someone" not in json.dumps(posts)
    assert posts[0]["url"] == "https://x.com/i/status/123"


def test_rate_limiter_and_cap():
    t = [0.0]
    rl = core.RateLimiter(per_ip=2, window=600, per_ip_day=3, global_window=10, clock=lambda: t[0])
    assert rl.allow("a") and rl.allow("a") and not rl.allow("a")
    t[0] = 700
    assert rl.allow("a") and not rl.allow("a")       # 3 per day
    assert rl.allow("b")
    cap = core.DailyCap(0.01, clock=lambda: t[0])
    cap.add(0.006); assert cap.ok(); cap.add(0.006); assert not cap.ok()
    t[0] = 86400 * 2
    assert cap.ok()                                  # new UTC day


def test_ttl_cache():
    t = [0.0]
    c = core.TTLCache(ttl=10, clock=lambda: t[0], max_items=2)
    c.put("a", 1); c.put("b", 2); c.put("c", 3)
    assert c.get("a") is None and c.get("c") == 3
    t[0] = 11
    assert c.get("c") is None


class FakeClient:
    """Stands in for the Desearch client; echoes the key nowhere."""
    key = KEY

    def __init__(self):
        self.calls, self.x_calls = 0, 0

    def search(self, payload, tag=""):
        self.calls += 1
        return 200, {"results": [{"url": "https://a.org/honey", "title": "Honey never spoils"}],
                     "summary": {"text": "Honey keeps for years [1].",
                                 "citations": [{"index": 1, "url": "https://a.org/honey"}]}}, {"cost": 0.004, "latency_s": 1}

    def x_search(self, params, tag=""):
        self.calls += 1
        self.x_calls += 1
        return 200, [{"id": "1", "text": "honey never spoils stored right", "user": {"username": "u"}}], {"cost": 0.0015, "latency_s": 1}


def mk(**kw):
    kw.setdefault("x_enabled", False)
    return Checker(client=FakeClient(), live=True, **kw)


def test_handle_flow_cache_headers_and_no_key_leak():
    ch = mk()
    code, h, body = ch.handle({"claim": "Honey never spoils if stored sealed"}, "1.2.3.4")
    assert code == 200 and "s-maxage=21600" in h["Cache-Control"]
    d = json.loads(body)
    assert d["cached"] is False and d["cost_usd"] == 0.004 and d["x_enabled"] is False and "posts" not in d
    code2, _, body2 = ch.handle({"claim": "honey never   spoils if stored sealed!"}, "1.2.3.4")
    assert code2 == 200 and json.loads(body2)["cached"] is True and ch._client.calls == 1
    for b, hh in ((body, h), (body2, h)):
        assert KEY not in b and KEY not in json.dumps(hh) and KEY[:8] not in b


def test_handle_bad_input_makes_no_call():
    ch = mk()
    code, h, body = ch.handle({"claim": ""}, "ip")
    assert code == 400 and h["Cache-Control"] == "no-store" and ch._client.calls == 0


def test_kill_switch_cap_and_rate_limit():
    ch = Checker(client=FakeClient(), live=False)
    assert ch.handle({"claim": "Honey never spoils if stored"}, "ip")[0] == 503 and ch._client.calls == 0
    ch = mk(cap=core.DailyCap(0.0))
    assert ch.handle({"claim": "Honey never spoils if stored"}, "ip")[0] == 503 and ch._client.calls == 0
    ch = mk(limiter=core.RateLimiter(per_ip=1))
    assert ch.handle({"claim": "Honey never spoils if stored"}, "ip")[0] == 200
    code, h, _ = ch.handle({"claim": "Octopuses have three hearts"}, "ip")
    assert code == 429 and h["Cache-Control"] == "no-store"


class NoCostClient(FakeClient):
    """API answers 200 but sends no cost header and no body cost_usd."""
    def search(self, payload, tag=""):
        st, body, _ = super().search(payload, tag)
        return st, body, {"cost": 0.0, "cost_known": False, "latency_s": 1}

    def x_search(self, params, tag=""):
        st, body, _ = super().x_search(params, tag)
        return st, body, {"cost": 0.0, "cost_known": False, "latency_s": 1}


class ErrorClient(FakeClient):
    """Desearch answers every call with one HTTP status and a positive known cost."""
    def __init__(self, status):
        super().__init__()
        self.status = status

    def _err(self):
        self.calls += 1
        return self.status, {"detail": "error"}, {"cost": 0.004, "cost_known": True, "latency_s": 1}

    def search(self, payload, tag=""):
        return self._err()

    def x_search(self, params, tag=""):
        return self._err()


def test_key_or_balance_error_serves_paused_sample():
    for status in (401, 402, 403):
        ch = Checker(client=ErrorClient(status), live=True)
        code, headers, body = ch.handle({"claim": "Honey never spoils if stored"}, "ip")
        assert code == 503 and headers["Cache-Control"] == "no-store"
        assert json.loads(body) == {"error": "The live demo is paused. See the saved sample run.", "sample": "/sample.json"}
        assert ch.cap.spent == 0.0


def test_upstream_500_still_returns_502():
    ch = Checker(client=ErrorClient(500), live=True)
    code, _, body = ch.handle({"claim": "Honey never spoils if stored"}, "ip")
    assert code == 502 and json.loads(body) == {"error": "Search API returned 500. Try again later."}


def test_cap_still_trips_when_cost_headers_are_missing(monkeypatch):
    monkeypatch.setenv("DEMO_RESERVE_COST_USD", "0.01")
    ch = Checker(client=NoCostClient(), live=True, x_enabled=False, cap=core.DailyCap(0.01))
    assert ch.handle({"claim": "Honey never spoils if stored"}, "a")[0] == 200   # one full per-call reservation
    assert ch.cap.spent == pytest.approx(0.01)
    assert ch.handle({"claim": "Octopuses have three hearts"}, "b")[0] == 503 and ch._client.calls == 1
    assert ch.cap_cost(401, {"cost": 0.0, "cost_known": False}) == 0.0


def test_client_cost_header_then_body():
    import io, urllib.request
    from factcheck import client as fcm

    class R(io.BytesIO):
        status = 200
        def __init__(self, body, headers):
            super().__init__(body); self.headers = headers

    def run(body, headers):
        with patch.object(urllib.request, "urlopen", lambda req, timeout=0: R(body, headers)):
            return fcm.Client(KEY, quiet=True).search({"query": "x"})[2]
    assert run(b'{"cost_usd": 0.004}', {"X-Desearch-Cost-USD": "0.003"})["cost"] == 0.003
    r = run(b'{"cost_usd": 0.004}', {})
    assert r["cost"] == 0.004 and r["cost_known"] is True
    assert run(b'[]', {})["cost_known"] is False


def test_missing_key_is_500_without_details():
    with patch("factcheck.service.api_key", return_value=None):
        code, _, body = Checker(live=True).handle({"claim": "Honey never spoils if stored"}, "ip")
    assert code == 500 and "configured" in body


def test_client_ip_and_query():
    assert client_ip({"x-forwarded-for": "9.9.9.9, 10.0.0.1"}) == "9.9.9.9"
    assert client_ip({}, "127.0.0.1") == "127.0.0.1"
    assert parse_query("/api/check?claim=a+b&wiki=1") == {"claim": "a b", "wiki": "1"}


def test_client_refuses_to_log_key():
    from factcheck.client import Client
    with tempfile.TemporaryDirectory() as tmp:
        c = Client(KEY, log_dir=tmp)
        with unittest.TestCase().assertRaises(RuntimeError):
            c._write(pathlib.Path(tmp) / "x.json", "leak " + KEY)


def test_vercel_files():
    root = pathlib.Path(__file__).parent
    v = json.loads((root / "vercel.json").read_text())
    assert "api/check.py" in v["functions"]
    assert (root / "public" / "index.html").is_file() and (root / "api" / "check.py").is_file()
    assert "Made by Desearch" in (root / "public" / "index.html").read_text()


NOW = 1700000100
TOKEN = "super-secret-token"
SALT = "test-salt"


def claim_n(i):
    return f"Honey never spoils in test case {i}"


class FakeRedis:
    """In-memory stand-in for the Upstash REST transaction endpoint. Speaks the HTTP layer."""

    def __init__(self, fail=None):
        self.fail, self.values, self.seen = fail, {}, []
        self.lock = threading.Lock()
        self.peak = 0.0

    def __call__(self, req, timeout=0):
        with self.lock:
            return self.execute(req, timeout)

    def execute(self, req, timeout=0):
        body = json.loads(req.data.decode())
        self.seen.append({"url": req.full_url, "body": body, "auth": req.get_header("Authorization")})
        if self.fail == "network":
            raise urllib.error.URLError("down")
        if self.fail == "redis":
            return io.BytesIO(b'{"error":"ERR down"}')
        out = []
        for cmd in body:
            op = cmd[0].upper()
            key = cmd[1]
            if op == "EVAL":
                script, count, key, *args = cmd[1:]
                assert count == "1" and all(isinstance(a, str) for a in args)
                spend = float(self.values.get(key, 0))
                if script == limits.RESERVE_SCRIPT:
                    amount, cap = map(float, args)
                    allowed = spend + amount <= cap + 1e-9
                    if allowed:
                        self.values[key] = spend + amount
                        self.peak = max(self.peak, spend + amount)
                    result = [int(allowed), str(self.values.get(key, 0))]
                elif script == limits.SETTLE_SCRIPT:
                    self.values[key] = max(0, spend + float(args[0]))
                    result = str(self.values[key])
                else:
                    raise AssertionError("unexpected script")
                out.append({"result": result})
            elif op == "INCR":
                self.values[key] = int(self.values.get(key, 0)) + 1
                out.append({"result": self.values[key]})
            elif op == "INCRBYFLOAT":
                self.values[key] = round(float(self.values.get(key, 0) or 0) + float(cmd[2]), 6)
                out.append({"result": str(self.values[key])})
            elif op == "GET":
                out.append({"result": None if key not in self.values else str(self.values[key])})
            elif op == "EXPIRE":
                out.append({"result": 1 if key in self.values else 0})
            else:
                out.append({"error": "unknown"})
        return io.BytesIO(json.dumps(out).encode())


def use_store(monkeypatch, fake, *, kv=True, **env):
    limits._warned = False
    if kv:
        monkeypatch.setenv("KV_REST_API_URL", "https://kv.example.upstash.io")
        monkeypatch.setenv("KV_REST_API_TOKEN", TOKEN)
        monkeypatch.setenv("UPSTASH_REDIS_REST_URL", "https://other.example.upstash.io")
        monkeypatch.setenv("UPSTASH_REDIS_REST_TOKEN", "other-token")
    else:
        monkeypatch.delenv("KV_REST_API_URL", raising=False)
        monkeypatch.delenv("KV_REST_API_TOKEN", raising=False)
        monkeypatch.setenv("UPSTASH_REDIS_REST_URL", "https://upstash.example.upstash.io")
        monkeypatch.setenv("UPSTASH_REDIS_REST_TOKEN", TOKEN)
    monkeypatch.setenv("DEMO_IP_SALT", SALT)
    for k, v in env.items():
        monkeypatch.setenv(k, str(v))
    monkeypatch.setattr(urllib.request, "urlopen", fake)


def pin(ch, now=NOW):
    clock = lambda: now
    ch.limiter.clock = clock
    ch.cap.clock = clock


def test_redis_sixth_request_from_one_ip_is_429(monkeypatch, capsys):
    fake = FakeRedis()
    use_store(monkeypatch, fake)
    ch = Checker(client=FakeClient(), live=True)
    assert limits._warned is False
    pin(ch)
    ip, other = "1.2.3.4", "5.6.7.8"
    for i in range(1, 6):
        code, _, _ = ch.handle({"claim": claim_n(i)}, ip)
        assert code == 200
    assert ch._client.calls == 5
    code, h, body = ch.handle({"claim": claim_n(6)}, ip)
    assert code == 429 and h["Cache-Control"] == "no-store" and ch._client.calls == 5
    assert "Too many checks" in body and TOKEN not in body and ip not in body
    code_b, _, _ = ch.handle({"claim": claim_n(7)}, other)
    assert code_b == 200 and ch._client.calls == 6

    hsh = hashlib.sha256(f"{SALT}\n{ip}".encode()).hexdigest()
    assert limits.ip_hash(ip) == hsh and ip not in hsh
    start = NOW // 600 * 600
    day = time.strftime("%Y-%m-%d", time.gmtime(NOW))
    first = [r["body"] for r in fake.seen[:5]]
    assert first[0] == [["GET", f"factcheck:usd:{day}"]]
    assert first[1] == [["INCR", f"factcheck:ip10:{hsh}:{start}"], ["EXPIRE", f"factcheck:ip10:{hsh}:{start}", 600, "NX"]]
    assert first[2][0][1] == f"factcheck:ipday:{hsh}:{day}" and first[2][1][2:] == [86400, "NX"]
    assert first[3] == [["INCR", f"factcheck:g10:{start}"], ["EXPIRE", f"factcheck:g10:{start}", 600, "NX"]]
    assert first[4][0][:3] == ["EVAL", limits.RESERVE_SCRIPT, "1"]
    blob = json.dumps(fake.seen)
    assert ip not in blob and other not in blob
    assert all(r["url"] == "https://kv.example.upstash.io/multi-exec" for r in fake.seen)
    assert all(r["auth"] == "Bearer " + TOKEN for r in fake.seen)
    assert all(TOKEN not in r["url"] for r in fake.seen)
    err = capsys.readouterr().err
    assert TOKEN not in err and ip not in err and "Honey never spoils" not in err


def test_redis_global_limit_and_upstash_env_names(monkeypatch):
    fake = FakeRedis()
    use_store(monkeypatch, fake, kv=False, DEMO_GLOBAL_10MIN=2)
    ch = Checker(client=FakeClient(), live=True)
    pin(ch)
    assert ch.handle({"claim": claim_n(1)}, "10.0.0.1")[0] == 200
    assert ch.handle({"claim": claim_n(2)}, "10.0.0.2")[0] == 200
    code, h, body = ch.handle({"claim": claim_n(3)}, "10.0.0.3")
    assert code == 429 and h["Cache-Control"] == "no-store" and "Too many checks" in body
    assert ch._client.calls == 2
    assert fake.seen[0]["url"] == "https://upstash.example.upstash.io/multi-exec"
    assert any(cmd[0] == "INCR" and cmd[1].startswith("factcheck:g10:") for r in fake.seen for cmd in r["body"])


def test_redis_cap_blocks_once_reached(monkeypatch):
    fake = FakeRedis()
    use_store(monkeypatch, fake, DEMO_DAILY_CAP_USD="0.004", DEMO_RESERVE_COST_USD="0.004", DEMO_FALLBACK_COST_USD="0.004")
    ch = Checker(client=FakeClient(), live=True)
    pin(ch)
    assert ch.handle({"claim": claim_n(1)}, "1.1.1.1")[0] == 200
    assert abs(ch.cap.spent - 0.004) < 1e-9
    before = len(fake.seen)
    code, h, body = ch.handle({"claim": claim_n(2)}, "2.2.2.2")
    assert code == 503 and h["Cache-Control"] == "no-store" and "used up" in body and '"sample": "/sample.json"' in body
    assert ch._client.calls == 1
    new = fake.seen[before:]
    assert len(new) == 1 and new[0]["body"][0][0] == "GET"


def test_redis_store_error_is_503_like_the_kill_switch(monkeypatch, capsys):
    for fail in ("network", "redis"):
        fake = FakeRedis(fail=fail)
        use_store(monkeypatch, fake)
        ch = Checker(client=FakeClient(), live=True)
        code, h, body = ch.handle({"claim": claim_n(1)}, "9.9.9.9")
        paused = Checker(client=FakeClient(), live=False).handle({"claim": claim_n(1)}, "9.9.9.9")
        assert code == 503 and h["Cache-Control"] == "no-store" and body == paused[2]
        assert '"sample": "/sample.json"' in body and ch._client.calls == 0
        bad, hb, _ = ch.handle({"claim": ""}, "9.9.9.9")
        assert bad == 400 and hb["Cache-Control"] == "no-store"
    err = capsys.readouterr().err
    assert TOKEN not in err and "9.9.9.9" not in err and "Honey never spoils" not in err
    assert "shared limit store error" in err


def test_limits_fallback_to_memory_when_store_unset(monkeypatch, capsys):
    for name in ("KV_REST_API_URL", "KV_REST_API_TOKEN", "UPSTASH_REDIS_REST_URL", "UPSTASH_REDIS_REST_TOKEN",
                 "DEMO_IP_SALT", "VERCEL"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("VERCEL_ENV", "development")  # not production or preview, and VERCEL is unset: local fallback
    monkeypatch.setenv("DEMO_PER_IP_10MIN", "1")
    limits._warned = False
    called = []
    monkeypatch.setattr(urllib.request, "urlopen", lambda *a, **k: called.append(1))
    ch = Checker(client=FakeClient(), live=True)
    assert isinstance(ch.limiter, core.RateLimiter) and isinstance(ch.cap, core.DailyCap)
    assert ch.handle({"claim": claim_n(1)}, "8.8.8.8")[0] == 200
    code, h, _ = ch.handle({"claim": claim_n(2)}, "8.8.8.8")
    assert code == 429 and h["Cache-Control"] == "no-store" and called == []
    digest = limits.ip_hash("8.8.8.8")
    assert digest == hashlib.sha256(f"{limits.FALLBACK_IP_SALT}\n8.8.8.8".encode()).hexdigest()
    assert "8.8.8.8" not in digest
    err = capsys.readouterr().err
    assert "in-memory counters" in err and "8.8.8.8" not in err and TOKEN not in err
    Checker(client=FakeClient(), live=True)
    assert "in-memory counters" not in capsys.readouterr().err


def test_vercel_without_store_fails_closed(monkeypatch, capsys):
    from factcheck.service import PAUSED
    for name in ("KV_REST_API_URL", "KV_REST_API_TOKEN", "UPSTASH_REDIS_REST_URL", "UPSTASH_REDIS_REST_TOKEN"):
        monkeypatch.delenv(name, raising=False)
    called = []
    monkeypatch.setattr(urllib.request, "urlopen", lambda *a, **k: called.append(1))
    for key, val in (("VERCEL", "1"), ("VERCEL_ENV", "production"), ("VERCEL_ENV", "preview")):
        monkeypatch.delenv("VERCEL", raising=False)
        monkeypatch.delenv("VERCEL_ENV", raising=False)
        monkeypatch.setenv(key, val)
        limits._closed_warned = False
        ch = Checker(client=FakeClient(), live=True)
        assert not isinstance(ch.limiter, core.RateLimiter) and not isinstance(ch.cap, core.DailyCap)
        code, h, body = ch.handle({"claim": claim_n(1)}, "1.2.3.4")
        assert code == 503 and h["Cache-Control"] == "no-store" and json.loads(body) == PAUSED
        assert ch._client.calls == 0 and called == []
        code2, h2, _ = ch.handle({"claim": claim_n(2)}, "9.9.9.9")
        assert code2 == 503 and h2["Cache-Control"] == "no-store" and ch._client.calls == 0
        bad, hb, _ = ch.handle({"claim": ""}, "1.2.3.4")
        assert bad == 400 and hb["Cache-Control"] == "no-store"
    err = capsys.readouterr().err
    assert "refusing live checks" in err and "in-memory counters" not in err
    assert "1.2.3.4" not in err and "9.9.9.9" not in err and "Honey never spoils" not in err and TOKEN not in err


def test_vercel_with_store_still_runs(monkeypatch):
    fake = FakeRedis()
    use_store(monkeypatch, fake)
    monkeypatch.setenv("VERCEL", "1")
    monkeypatch.setenv("VERCEL_ENV", "production")
    ch = Checker(client=FakeClient(), live=True)
    pin(ch)
    assert ch.handle({"claim": claim_n(1)}, "1.2.3.4")[0] == 200 and ch._client.calls == 1


def test_eiffel_berlin_sources_are_neutral():
    import app
    # Minimal excerpt of the actual failed QA output, copied into the repo.
    fixture = json.loads((pathlib.Path(__file__).parent / "samples/fixtures/eiffel-summary.json").read_text())
    lines = fixture["summary"]["lines"]
    assert "is true;" in lines[0]["text"]
    refs = []
    parts = []
    for line in lines:
        markers = []
        for url in line["cites"]:
            refs.append({"index": len(refs) + 1, "url": url})
            markers.append(f"[{len(refs)}]")
        parts.append(line["text"] + " " + " ".join(markers))
    ai = {"status": 200, "cost": 0.004, "latency_s": 10, "body": {
        "results": [dict(item, url=item.get("url") or item.get("link")) for item in fixture["sources"]],
        "summary": {"text": " ".join(parts), "citations": refs}}}
    res = core.build_result(fixture["claim"] + ".", ai)
    assert [l["text"] for l in res["summary"]["lines"]] == [l["text"] for l in lines[1:]]
    assert res["summary"]["verdict_hidden"] == 1 and res["summary"]["hidden"] == 0
    assert not any(core.is_verdict(l["text"]) for l in res["summary"]["lines"])
    assert lines[0]["cites"][0] not in res["summary"]["cited_urls"]
    assert res["x_enabled"] is False and "posts" not in res
    assert "labels" not in res and all("label" not in s for s in res["sources"])
    ch = mk()
    with patch.object(app, "api_key", return_value=KEY), patch.object(app, "Client", return_value=ch._client), \
         patch.object(app, "Checker", return_value=ch), patch.object(ch, "run", return_value=(200, res, {})), \
         contextlib.redirect_stdout(io.StringIO()) as output:
        assert app.main(["--cli", res["claim"]]) == 0
    for text in (output.getvalue(), core.render_html(res)):
        assert "supports" not in text.lower() and "contradicts" not in text.lower() and "unclear" not in text.lower()
        assert "Eiffel Tower" in text and "Berlin" in text
        assert "is true" not in text.lower() and lines[1]["text"] in text
        assert "key words" not in text.lower() and "contain most" not in text.lower()
        assert "3 sources returned." in text
        assert "1 summary sentence(s) that judged the claim were hidden." in text


def test_verdict_detection_positive_words_and_phrases():
    words = ("true", "false", "correct", "incorrect", "accurate", "inaccurate", "right", "wrong",
             "confirmed", "debunked", "myth", "misconception", "untrue", "indeed")
    phrases = ("is not", "isn't", "isn’t", "are not", "aren't", "was not", "wasn't", "were not",
               "the statement that the Eiffel Tower is in Berlin is", "the claim is",
               "this claim is", "the assertion is", "it is a fact")
    for phrase in words + phrases:
        for variant in (phrase, phrase.upper(), phrase.title()):
            text = f"({variant}) [1](https://a.org/source)."
            assert core.is_verdict(text), text
            r = core.check_citations(text, [{"url": "https://a.org/source"}])
            assert r["lines"] == [] and r["verdict_hidden"] == 1 and r["hidden"] == 0, text


def test_verdict_detection_negatives_and_word_boundaries():
    for text in ("The Funkturm was built in 1926.", "The Eiffel Tower opened in 1889.",
                 "Berlin has several towers inspired by the Eiffel Tower.",
                 "The museum displays the statement beside a photograph.",
                 "The bright tower rises above the rightmost building.",
                 "The catalogue includes mythical figures and falsehoods."):
        assert not core.is_verdict(text), text
        r = core.check_citations(text + " [1](https://a.org/true)", [{"url": "https://a.org/true"}])
        assert [l["text"] for l in r["lines"]] == [text]
        assert r["verdict_hidden"] == 0 and r["hidden"] == 0


def test_verdict_sentences_split_without_leaking_trailing_citations():
    url = "https://a.org/tower"
    completion = (f"The Funkturm was built in 1926 [1]({url}). "
                  f"this claim is correct. [2]({url}) "
                  f"berlin has observation decks [3]({url}). "
                  f"indeed [4]({url}). An uncited sentence.")
    r = core.check_citations(completion, [{"url": url}])
    assert [l["text"] for l in r["lines"]] == ["The Funkturm was built in 1926.", "berlin has observation decks."]
    assert r["verdict_hidden"] == 2 and r["hidden"] == 1
    r = core.check_citations(f"This is false. [1]({url}) A neutral uncited sentence.", [{"url": url}])
    assert r == {"lines": [], "hidden": 1, "verdict_hidden": 1, "cited_urls": []}
    assert core.check_citations("", []) == {"lines": [], "hidden": 0, "verdict_hidden": 0, "cited_urls": []}


def test_source_count_uses_returned_sources_only():
    for count in (0, 1, 2, 9):
        sources = [src(f"https://a.org/{n}", "General source") for n in range(count)]
        res = core.build_result("The Eiffel Tower is in Berlin.", {"body": {"results": sources}})
        # Legacy overlap metadata must have no effect on display copy.
        res.update(strong=99, no_strong_sources=True)
        for text in (core.render_text(res), core.render_html(res)):
            assert f"{count} sources returned." in text
            assert ("Few sources returned. Read them before you share anything." in text) == (count < 2)
            for forbidden in ("key words", "contain most", "No strong sources found", "keyword overlap"):
                assert forbidden not in text


def test_posts_need_two_meaningful_claim_terms():
    body = [{"text": "War is what happens when words fail."},
            {"text": "The Eiffel Tower is in Paris."}, {"text": "Berliners love towers."},
            {"text": "The tower looks lovely."}, {"text": "Eiffel tower Berlin city view"}]
    posts, dropped = core.clean_posts(body, core.key_terms("The Eiffel Tower is in Berlin"))
    assert [p["text"] for p in posts] == [body[1]["text"], body[4]["text"]] and dropped == 3
    posts, dropped = core.clean_posts([{"text": "honey"}, {"text": "the and"}], ["the", "honey", "and"])
    assert len(posts) == 1 and dropped == 1
    assert core.clean_posts([{"text": "anything"}], ["the", "and"])[0] == []


def test_posts_drop_profanity_and_simple_obfuscations():
    words = ("fuck", "FUCKING", "f*ck", "shit", "sh!t", "sh*t", "bitch", "b!tch", "asshole", "nigger", "faggot")
    body = [{"text": "Eiffel tower " + w} for w in words]
    body += [{"text": "Eiffel tower architecture classes in Scunthorpe"}]
    posts, dropped = core.clean_posts(body, ["eiffel", "tower"], limit=len(body))
    assert dropped == len(words) and len(posts) == 1 and "architecture" in posts[0]["text"]


def test_x_off_by_default_never_calls_twitter():
    with patch.dict(os.environ, {}, clear=True):
        ch = Checker(client=FakeClient(), live=True)
    code, _, text = ch.handle({"claim": "Honey never spoils if stored sealed"}, "ip")
    d = json.loads(text)
    assert code == 200 and ch._client.calls == 1 and ch._client.x_calls == 0
    assert d["calls"] == 1 and d["cost_usd"] == 0.004 and d["x_enabled"] is False
    assert "posts" not in d and "x_query" not in d and "How it is discussed on X" not in core.render_html(d)


def test_x_environment_flag_calls_twitter_only_when_truthy():
    for value in ("1", "true", "TRUE", "0", "false", "yes", ""):
        with patch.dict(os.environ, {"DEMO_X_ENABLED": value}):
            ch = Checker(client=FakeClient(), live=True)
        code, res, calls = ch.run("Honey never spoils if stored sealed")
        enabled = value.lower() in ("1", "true")
        assert code == 200 and ch._client.x_calls == int(enabled) and res["x_enabled"] == enabled
        assert ("x" in calls) == enabled
        assert res["cost_usd"] == (0.0055 if enabled else 0.004)
        if enabled:
            assert res["posts"][0]["author"] == "a user" and res["x_returned"] == 1


def test_wikipedia_cost_without_x():
    ch = mk()
    code, d, calls = ch.run("Honey never spoils if stored sealed", wiki=True)
    assert code == 200 and d["cost_usd"] == 0.008 and d["calls"] == 2
    assert set(calls) == {"ai", "wiki"} and ch._client.x_calls == 0


def test_cli_x_flag():
    import app
    for args, expected in (([], 0), (["--x"], 1)):
        client = FakeClient()
        with patch.object(app, "api_key", return_value=KEY), patch.object(app, "Client", return_value=client), \
             patch.dict(os.environ, {"DEMO_X_ENABLED": "true"}), contextlib.redirect_stdout(io.StringIO()):
            assert app.main(["--cli", "Honey never spoils if stored sealed"] + args) == 0
        assert client.x_calls == expected


def test_x_and_wiki_cache_entries_are_separate():
    cache = core.TTLCache()
    off, on = mk(cache=cache), mk(cache=cache, x_enabled=True)
    claim = {"claim": "Honey never spoils if stored sealed"}
    off.handle(claim, "ip")
    assert json.loads(on.handle(claim, "ip")[2])["x_enabled"] is True and on._client.x_calls == 1
    assert core.cache_key(claim["claim"]) != core.cache_key(claim["claim"], x=True)
    assert core.cache_key(claim["claim"], wiki=True) != core.cache_key(claim["claim"], x=True)


def test_html_is_stripped_from_all_display_text():
    url = "https://a.org/water"
    raw = "<p>Water &amp; salt</p>"
    encoded = "&lt;p&gt;x&lt;/p&gt;"
    ai = {"status": 200, "cost": 0.004, "latency_s": 10, "body": {
        "results": [dict(src(url, encoded, raw, [raw + " " + encoded + " " + "long highlight " * 4]), url=url)],
        "summary": {"text": raw + " [1].", "citations": [{"index": 1, "url": url}]}}}
    x = {"status": 200, "cost": 0.0015, "body": [{"id": "123", "text": raw, "created_at": encoded}]}
    d = core.build_result("Water contains salt", ai, x)
    assert core._txt(raw) == "Water & salt" and core._txt(encoded) == "x"
    assert core._txt("&amp;lt;p&amp;gt;x&amp;lt;/p&amp;gt;") == "x"
    assert d["sources"][0]["title"] == "x" and d["sources"][0]["snippet"] == "Water & salt"
    assert "<" not in d["sources"][0]["quote"] and "&amp;" not in d["sources"][0]["quote"]
    assert d["summary"]["lines"][0]["text"] == "Water & salt."
    assert d["posts"][0]["text"] == "Water & salt" and d["posts"][0]["created_at"] == "x"
    assert "Water &amp; salt" in core.render_html(d)


def test_summary_punctuation_and_duplicate_citations():
    url = "https://a.org/x"
    comp = "Water &amp; salt [1](" + url + "),,,. Salt [source] [source] [source] [2](" + url + ") [2](" + url + "),."
    r = core.check_citations(comp, [{"url": url}])
    assert [l["text"] for l in r["lines"]] == ["Water & salt.", "Salt [source]."]
    assert all(l["cites"] == [url] for l in r["lines"]) and r["cited_urls"] == [url]
    assert core.clean_summary("Text,,,. More,. End:.") == "Text. More. End."


def test_unsafe_urls_are_not_rendered_as_links():
    sources, stats = core.clean_sources([src("javascript:alert(1)", "Water salt"), src("https://a.org", "Water salt")], "Water contains salt")
    assert len(sources) == 1 and stats["skipped"] == {"invalid URL": 1}
    assert core.safe_url("javascript:alert(1)") == "" and core.safe_url("https://a.org") == "https://a.org"


def test_index_has_neutral_sources_and_safe_interpolation():
    text = (pathlib.Path(__file__).parent / "public/index.html").read_text()
    assert "Cue label" not in text and "9 seconds" not in text and "about 10 to 15 seconds" not in text
    for token in ("supports", "contradicts", "unclear", "s.label", "${s.rank}", "${d.summary.hidden}",
                  "key words", "contain most", "No strong sources found", "d.no_strong_sources", "d.strong"):
        assert token not in text
    assert "${esc(d.sources.length)} sources returned." in text and "d.sources.length < 2" in text
    assert "Few sources returned. Read them before you share anything." in text
    assert "${esc(d.summary.verdict_hidden)} summary sentence(s) that judged the claim were hidden." in text
    assert "d.x_enabled && d.posts?.length" in text
    for token in ("esc(s.rank)", "esc(s.title || s.url)", "esc(s.domain)", "esc(d.cost_usd)", "esc(d.calls)", "link(s.url)"):
        assert token in text


def load_tests(loader, tests, pattern):
    return unittest.TestSuite(unittest.FunctionTestCase(fn) for name, fn in sorted(globals().items()) if name.startswith("test_"))


if __name__ == "__main__":
    unittest.main()


@pytest.mark.parametrize("wiki,x,jobs", [(False, False, 1), (True, False, 2), (False, True, 2), (True, True, 3)])
def test_reserved_before_calls_and_refunded(monkeypatch, wiki, x, jobs):
    fake = FakeRedis()
    use_store(monkeypatch, fake)
    ch = Checker(client=FakeClient(), live=True, x_enabled=x)
    pin(ch)
    original = ch._client.search
    def inspect(*args):
        assert ch.cap.spent == pytest.approx(.01 * jobs)
        return original(*args)
    ch._client.search = inspect
    assert ch.handle({"claim": claim_n(1), "wiki": str(wiki)}, "ip")[0] == 200
    assert ch.cap.spent == pytest.approx(.004 * (1 + wiki) + .0015 * x)


@pytest.mark.parametrize("shared", [False, True])
def test_unknown_cost_keeps_full_reservation(monkeypatch, shared):
    fake = FakeRedis()
    use_store(monkeypatch, fake, VERCEL=1, DEMO_DAILY_CAP_USD=.02,
              DEMO_RESERVE_COST_USD=.01, DEMO_FALLBACK_COST_USD=.005)
    if not shared:
        for name in ("VERCEL", "VERCEL_ENV", "KV_REST_API_URL", "KV_REST_API_TOKEN",
                     "UPSTASH_REDIS_REST_URL", "UPSTASH_REDIS_REST_TOKEN"):
            monkeypatch.delenv(name, raising=False)
    client = NoCostClient()
    ch = Checker(client=client, live=True, x_enabled=False)
    pin(ch)
    assert ch.handle({"claim": claim_n(1)}, "10.0.0.1")[0] == 200
    assert ch.handle({"claim": claim_n(2)}, "10.0.0.2")[0] == 200
    code, headers, body = ch.handle({"claim": claim_n(3)}, "10.0.0.3")
    assert code == 503 and headers["Cache-Control"] == "no-store"
    assert json.loads(body)["sample"] == "/sample.json"
    assert client.calls == 2
    assert ch.cap.spent == pytest.approx(.02)
    if shared:
        assert float(fake.values[ch.cap._usd_key()]) == pytest.approx(.02)
    else:
        assert isinstance(ch.cap, core.DailyCap) and fake.seen == []


def test_mixed_parallel_costs_keep_unknown_job_reservation(monkeypatch):
    class MixedCostClient(NoCostClient):
        def search(self, payload, tag=""):
            status, body, rec = super().search(payload, tag)
            if tag == "check-ai":
                rec.update(cost=.002, cost_known=True)
            return status, body, rec

    fake = FakeRedis()
    use_store(monkeypatch, fake, VERCEL=1, DEMO_DAILY_CAP_USD=.02,
              DEMO_RESERVE_COST_USD=.01, DEMO_FALLBACK_COST_USD=.005)
    client = MixedCostClient()
    ch = Checker(client=client, live=True, x_enabled=False)
    pin(ch)
    assert ch.handle({"claim": claim_n(1), "wiki": "1"}, "ip")[0] == 200
    assert client.calls == 2
    assert float(fake.values[ch.cap._usd_key()]) == pytest.approx(.002 + .01)


@pytest.mark.parametrize("status", [200, 400, 401, 402, 403, 429, 500])
@pytest.mark.parametrize("known", [False, True])
def test_cap_cost_status_rules(status, known):
    ch = mk()
    expected = .004 if known else (.01 if status < 500 and status != 429 else 0)
    if status in (401, 402, 403):
        expected = 0
    assert ch.cap_cost(status, {"cost": .004, "cost_known": known}) == pytest.approx(expected)


def test_refused_reservation(monkeypatch):
    fake = FakeRedis()
    use_store(monkeypatch, fake, DEMO_DAILY_CAP_USD=.009)
    ch = Checker(client=FakeClient(), live=True)
    code, headers, body = ch.handle({"claim": claim_n(1)}, "ip")
    assert code == 503 and headers["Cache-Control"] == "no-store"
    assert json.loads(body)["sample"] == "/sample.json" and ch._client.calls == 0


@pytest.mark.parametrize("shared", [False, True])
def test_cap_settlement_boundaries(monkeypatch, shared):
    fake = FakeRedis()
    use_store(monkeypatch, fake)
    now = [NOW]
    cap = limits.SharedLimits("https://fake", TOKEN, 100, 100, 100, .01, clock=lambda: now[0]) if shared else core.DailyCap(.01, clock=lambda: now[0])
    token = cap.reserve(.01)
    assert token is not None and cap.reserve(.001) is None
    cap.settle(token, None)
    assert cap.spent == pytest.approx(.01)
    cap.settle(token, .004)
    assert cap.spent == pytest.approx(.004)
    cap.release(token)
    assert cap.spent == 0
    token = cap.reserve(.01)
    now[0] += 86400
    new = cap.reserve(.01)
    cap.release(token)
    assert cap.ok() is False  # today's reservation is unaffected
    if shared:
        assert fake.values[token[0]] == 0
    cap.release(new)


def test_connection_failure_and_partial_billing():
    ch = mk(x_enabled=True)
    ch._client.x_search = lambda *a: (_ for _ in ()).throw(OSError("offline"))
    assert ch.handle({"claim": claim_n(1)}, "ip")[0] == 500
    assert ch.cap.spent == pytest.approx(.004)
    ch = mk()
    ch._client.search = lambda *a: (_ for _ in ()).throw(OSError("offline"))
    assert ch.handle({"claim": claim_n(1)}, "ip")[0] == 500
    assert ch.cap.spent == 0


def test_settle_error_preserves_success(capsys):
    ch = mk()
    def fail(*args):
        raise limits.StoreError("offline")
    ch.cap.settle = fail
    assert ch.handle({"claim": claim_n(1)}, "ip")[0] == 200
    assert ch.cap.spent == .01
    assert capsys.readouterr().err.count("[check] shared limit store error on settle") == 1


def test_actual_above_reservation(capsys):
    ch = mk()
    original = ch._client.search
    def costly(*args):
        st, body, rec = original(*args)
        rec["cost"] = .02
        return st, body, rec
    ch._client.search = costly
    assert ch.handle({"claim": claim_n(1)}, "ip")[0] == 200
    assert ch.cap.spent == pytest.approx(.02)
    assert "[check] 0.02 0.01" in capsys.readouterr().err


def test_atomic_concurrent_reservations(monkeypatch):
    fake = FakeRedis()
    use_store(monkeypatch, fake, DEMO_DAILY_CAP_USD=.03, DEMO_GLOBAL_10MIN=100)
    gate = threading.Event()
    clients = []
    checkers = []
    for i in range(12):
        client = FakeClient()
        original = client.search
        def blocked(*args, original=original):
            gate.wait(5)
            st, body, rec = original(*args)
            rec["cost"] = .01
            return st, body, rec
        client.search = blocked
        clients.append(client)
        checkers.append(Checker(client=client, live=True))
    with ThreadPoolExecutor(max_workers=12) as pool:
        futures = [pool.submit(ch.handle, {"claim": claim_n(i)}, str(i)) for i, ch in enumerate(checkers)]
        # Release only after all reservation decisions have reached the fake store.
        for _ in range(1000):
            with fake.lock:
                attempts = sum(cmd[0] == "EVAL" and cmd[1] == limits.RESERVE_SCRIPT for r in fake.seen for cmd in r["body"])
            if attempts == 12:
                break
            time.sleep(.001)
        gate.set()
        codes = [f.result()[0] for f in futures]
    assert fake.peak <= .03 + 1e-9
    assert sum(c.calls for c in clients) <= 3
    assert codes.count(200) == 3


@pytest.mark.parametrize("raw", [None, [], [1], [2, "0"], [1, "nan"], [1, "bad"], [1, -1]])
def test_malformed_reservation_result(raw):
    cap = limits.SharedLimits("https://fake", TOKEN, 1, 1, 1, 1)
    with patch.object(cap, "_exec", return_value=[raw]):
        with pytest.raises(limits.StoreError):
            cap.reserve(.01)


@pytest.mark.parametrize("raw", [None, [], "nan", "bad", -1])
def test_malformed_settlement_result(raw):
    cap = limits.SharedLimits("https://fake", TOKEN, 1, 1, 1, 1)
    with patch.object(cap, "_exec", return_value=[raw]):
        with pytest.raises(limits.StoreError):
            cap.settle(("day", .01), .004)


def test_closed_store_reservations_fail():
    cap = limits.ClosedStore()
    for method, args in ((cap.reserve, (.01,)), (cap.settle, (("day", .01), None)), (cap.release, (("day", .01),))):
        with pytest.raises(limits.StoreError):
            method(*args)


def test_search_summary_uses_explicit_indices_and_fails_closed():
    url = "https://example.org/page"
    body = {"results": [{"url": url}], "summary": None}
    assert not core.build_result("A test claim", {"body": body})["summary"]["lines"]
    body["summary"] = {"text": "Keep this [7]. Unknown [7, 2]. No source. Unlisted [1].",
                       "citations": [{"index": 1, "url": "https://other.org"}, {"index": 7, "url": url}]}
    assert core.build_result("A test claim", {"body": body})["summary"]["lines"] == [
        {"text": "Keep this.", "cites": [url]}]
