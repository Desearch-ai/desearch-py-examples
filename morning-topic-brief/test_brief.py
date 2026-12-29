import datetime as dt

import brief


def test_utc_windows():
    payload = brief.build_payload("topic", 10, dt.datetime(2026, 1, 1, 3, tzinfo=dt.timezone.utc))
    assert payload["web"] == {"query": "topic", "summary": True, "count": 10,
                              "start_date": "2025-12-31", "end_date": "2026-01-01"}
    assert payload["posts"] == {"query": "topic", "sort": "Latest",
                                "start_date": "2025-12-31T03:00:00+00:00",
                                "end_date": "2026-01-01T03:00:00+00:00"}


def test_only_cite_returned_web_sources():
    url = "https://example.org/story"
    post = "https://x.com/i/status/5"
    web = {"results": [{"url": url}, {"url": url + "?utm_source=test"}],
           "summary": {"text": "Report [2, 7]", "citations": [
               {"index": 7, "url": url}, {"index": 2, "url": post}]}}
    text, counts = brief.topic_section("topic", {"web": web, "posts": [{"url": post}]}, 8)
    assert counts == {"Web pages": 1, "X posts": 1}
    assert "Source 2: unavailable" in text and "Source 7: " + url in text
    assert post not in text.split("### X posts")[0]


def test_no_summary():
    text, counts = brief.topic_section("topic", {"web": {"results": [], "summary": None}, "posts": []}, 8)
    assert "No summary returned" in text
    assert not any(counts.values())


def test_http_keeps_search_and_posts_separate(monkeypatch):
    from unittest.mock import Mock

    payload = brief.build_payload("news", 10, dt.datetime.now(dt.timezone.utc))
    web = {"results": [], "summary": None}
    post = Mock(return_value=Mock(status_code=200, headers={}, **{"json.return_value": web}))
    get = Mock(return_value=Mock(status_code=200, headers={}, **{"json.return_value": []}))
    monkeypatch.setattr(brief.requests, "post", post)
    monkeypatch.setattr(brief.requests, "get", get)
    result = brief.call_http(payload, "example", 15)
    post.assert_called_once_with(brief.BASE + "/search", json=payload["web"],
                                headers={"Authorization": "example"}, timeout=15)
    get.assert_called_once_with(brief.BASE + "/twitter", params=payload["posts"],
                               headers={"Authorization": "example"}, timeout=15)
    assert result["web"] == web and result["posts"] == []


def test_sdk_uses_the_same_query_windows(monkeypatch):
    from unittest.mock import AsyncMock, MagicMock
    import sys

    payload = brief.build_payload("news", 10, dt.datetime.now(dt.timezone.utc))
    sdk = MagicMock()
    monkeypatch.setitem(sys.modules, "desearch_py", sdk)
    client = sdk.Desearch.return_value.__aenter__.return_value
    client.search_api = AsyncMock()
    client.x_search = AsyncMock()
    client.search_api.return_value.model_dump = MagicMock(return_value={"data": {"results": []}})
    client.x_search.return_value.model_dump = MagicMock(return_value={"data": []})
    result = brief.call_sdk(payload, "example", 15)
    client.search_api.assert_awaited_once_with(**payload["web"], include_metadata=True)
    client.x_search.assert_awaited_once_with(**payload["posts"], include_metadata=True)
    assert result["web"] == {"results": []} and result["posts"] == []
