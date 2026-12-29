from angles import render, videos_from


def test_video_links_and_gaps():
    results = [
        {"url": "https://youtube.com/shorts/abc123_-xyz", "title": "How to fix a leak"},
        {"url": "https://www.youtube.com/watch?v=abc123_-xyz&list=foo"},
        {"url": "https://youtube.com/channel/videos"},
        {"url": "https://other.example/watch?v=abc123_-xyz"},
    ]
    videos = videos_from(results)
    assert list(videos) == ["https://www.youtube.com/watch?v=abc123_-xyz"]
    brief = render("plumbing", videos, False)
    assert "Walkthrough, Troubleshooting" in brief
    assert "- Cost:" in brief and "- Walkthrough:" not in brief
    assert "Questions" not in render("plumbing", videos, True)
    assert "Questions" not in render("plumbing", {}, False)


def test_query_is_limited_to_youtube(monkeypatch):
    from angles import search_videos

    class Response:
        def raise_for_status(self):
            pass

        def json(self):
            return {"results": [], "cost_usd": 0.003}

    def post(url, headers, json, timeout):
        assert url.endswith("/search")
        assert json == {"query": "plumbing", "count": 10, "include_domains": ["youtube.com"]}
        return Response()

    monkeypatch.setattr("angles.requests.post", post)
    assert search_videos("plumbing", 10, "unused") == ([], 0.003)
