"""Offline tests: no network, no key."""
import datetime as dt
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import forum_intent_board as fib  # noqa: E402

TODAY = dt.date(2026, 12, 26)


def test_call_for_hn_uses_search_api_on_hn_only():
    tool, a = fib.call_for("crypto tax software", "hackernews", "month", TODAY)
    assert tool == "search-api"
    assert a == {"query": "crypto tax software", "include_domains": ["news.ycombinator.com"], "count": 10,
                 "start_date": "2026-11-25"}
    assert "start_date" not in fib.call_for("x", "hackernews", "all", TODAY)[1]


def test_call_for_reddit_uses_reddit_tool():
    tool, a = fib.call_for("crypto tax software", "reddit", "week", TODAY)
    assert tool == "reddit"
    assert a == {"action": "search", "query": "crypto tax software", "sort": "relevance", "timeframe": "week"}


def test_items_from_both_shapes():
    hn = fib.items_from("hackernews", {"results": [{"url": "https://news.ycombinator.com/item?id=1", "title": "Ask HN: Any tool?",
                                                    "published_date": "2026-12-01", "highlights": ["Looking for a tool"]}]})
    assert hn == [{"title": "Ask HN: Any tool?", "link": "https://news.ycombinator.com/item?id=1",
                   "snippet": "Looking for a tool", "published_date": "2026-12-01"}]
    rd = fib.items_from("reddit", {"results": [{"url": "https://www.reddit.com/r/a/comments/abc/t/", "title": "Any good app?",
                                                "text": "Need a tracker", "createdAt": "2026-12-20T10:00:00.000Z"}]})
    assert rd[0]["published_date"] == "2026-12-20" and rd[0]["snippet"] == "Need a tracker"


def test_build_scores_and_dates_without_link_check(tmp_path):
    raw = {"run_date": "2026-12-26", "run_started": "2026-12-26T10:00:00+04:00", "niche": "n", "keywords": ["crypto tax software"],
           "window": "month", "window_days": 31,
           "calls": [{"keyword": "crypto tax software", "source": "reddit", "at": "2026-12-26T10:00:00+04:00", "cost_usd": 0.002,
                      "usage_count": 1, "seconds": 1.0, "is_error": False,
                      "results": [{"title": "Looking for crypto tax software recommendations?", "snippet": "",
                                   "link": "https://www.reddit.com/r/a/comments/abc/t/", "published_date": "2026-12-20"}]}]}
    rows, board = fib.build(raw, str(tmp_path), [], 5)
    assert rows[0]["thread_created_utc"] == "2026-12-20" and rows[0]["in_date_filter"] is True
    assert len(board) == 1
