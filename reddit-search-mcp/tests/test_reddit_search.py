import json
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import reddit_search as rs  # noqa: E402

SAMPLE = {
    "results": [
        {"id": "r0daw7", "title": "Winter tips!", "subreddit": "houseplants", "commentCount": 12,
         "createdAt": "2026-11-23T08:34:30.000Z",
         "url": "https://www.reddit.com/r/houseplants/comments/r0daw7/winter_tips/"},
        {"id": "x", "title": "Not reddit", "url": "https://example.com/post"},
    ],
    "next_cursor": None,
}


def test_build_args_uses_reddit_search():
    a = rs.build_args("  houseplants in winter ")
    assert a == {"action": "search", "query": "houseplants in winter", "sort": "relevance"}


def test_build_args_sends_only_expected_fields():
    a = rs.build_args("x", "new")
    assert a == {"action": "search", "query": "x", "sort": "new"}


def test_build_args_rejects_empty():
    with pytest.raises(ValueError):
        rs.build_args("   ")


def test_parse_result_reads_json_text():
    assert len(rs.parse_result([{"type": "text", "text": json.dumps(SAMPLE)}])["results"]) == 2


def test_parse_result_keeps_plain_text():
    assert rs.parse_result([{"type": "text", "text": "oops"}]) == {"text": "oops"}


def test_reddit_posts_keeps_reddit_links_with_date():
    posts = rs.reddit_posts(SAMPLE)
    assert len(posts) == 1
    assert posts[0]["subreddit"] == "houseplants"
    assert posts[0]["date"] == "2026-11-23"
    assert posts[0]["comments"] == 12


def test_main_needs_key(monkeypatch):
    monkeypatch.delenv("DESEARCH_API_KEY", raising=False)
    with pytest.raises(SystemExit):
        rs.main(["houseplants"])
