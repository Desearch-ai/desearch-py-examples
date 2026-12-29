from pulse import tone


def test_tone_labels():
    assert tone("Bullish on solar") == "bull"
    assert tone("BEARS") == "bear"
    assert tone("bulls vs bears") == "both"
    assert tone("bullseye https://example.org/bear") == "unmarked"


def test_separate_sources_and_costs(tmp_path, monkeypatch):
    from datetime import timedelta
    from pulse import WATCHLIST, collect

    class Response:
        status_code = 200
        elapsed = timedelta(seconds=1)

        def __init__(self, data, headers):
            self.data = data
            self.headers = headers

        def raise_for_status(self):
            pass

        def json(self):
            return self.data

    def get(self, url, params, timeout):
        assert url.endswith("/twitter")
        assert set(params) == {"query", "sort", "start_date"}
        return Response([], {"X-Desearch-Cost-Usd": "0.0015"})

    def post(self, url, json, timeout):
        assert url.endswith("/search")
        assert json["include_domains"] == ["reddit.com"]
        return Response({"results": [{"url": "https://reddit.com/"}], "cost_usd": 0.003}, {})

    monkeypatch.setenv("DESEARCH_API_KEY", "unused")
    monkeypatch.setattr("pulse.requests.Session.get", get)
    monkeypatch.setattr("pulse.requests.Session.post", post)
    now, since, posts, reddit, costs = collect(tmp_path)
    assert now - since == timedelta(hours=24)
    assert set(posts) == {f"{term}|{sort}" for term in WATCHLIST for sort in ("Top", "Latest")}
    assert reddit == [{"url": "https://reddit.com/"}]
    assert costs[0]["cost_usd"] == 0.0015 and costs[-1]["cost_usd"] == 0.003
