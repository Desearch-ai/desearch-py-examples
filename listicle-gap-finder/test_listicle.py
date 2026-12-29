from listicle_gap import Client, candidates


def test_search_and_serp_share_one_candidate(monkeypatch):
    client = Client("unused")
    url = "https://example.org/roundup"

    class Response:
        ok = True
        status_code = 200
        headers = {}

        def json(self):
            return {"cost_usd": 0.003, "usage_count": 1, "results": [{"url": url, "title": "Best bikes", "highlights": ["Road", "Trail"]}]}

        def raise_for_status(self):
            pass

    def post(endpoint, json, timeout):
        assert endpoint.endswith("/search")
        assert json == {"query": "bikes", "count": 10}
        return Response()

    monkeypatch.setattr(client.s, "post", post)
    search = client.links("bikes", 10)
    assert search["results"][0]["snippet"] == "Road Trail"
    assert client.costs[0]["cost_usd"] == 0.003
    assert client.costs[0]["usage_count"] == 1
    serp = {"0": {"results": [{"link": url + "/"}]}}
    pages = candidates({"serp": {"bikes": serp}, "links": {"bikes": search}})
    assert len(pages) == 1
    assert pages[url]["links_hits"] == pages[url]["serp_hits"] == 1
