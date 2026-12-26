import datetime
import json
import os
import sys
from types import SimpleNamespace

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import content_ideas as ci  # noqa: E402

REDDIT = {
    "results": [
        {"id": "188ttau", "title": "How to start a newsletter", "text": "I write books and want a newsletter.",
         "subreddit": "selfpublish", "url": "https://www.reddit.com/r/selfpublish/comments/188ttau/how_to_start_a_newsletter/",
         "commentCount": 9, "createdAt": "2026-03-02T10:00:00.000Z"},
        {"id": "16lrvn6", "title": "Newsletter questions", "text": "Which platform should I pick for a newsletter?",
         "subreddit": "selfpublish", "url": "https://www.reddit.com/r/selfpublish/comments/16lrvn6/newsletter_questions/",
         "commentCount": 4, "createdAt": "2026-05-11T08:00:00.000Z"},
        {"id": "zzz", "title": "Not a post link", "url": "https://example.com/a"},
    ],
    "next_cursor": None,
}
HN = {
    "results": [
        {"url": "https://news.ycombinator.com/item?id=41631227", "title": "Ask HN: Cheap way to run a small newsletter? | Hacker News",
         "published_date": "2024-09-23", "highlights": ["What cheaper alternatives are out there for less than 2,000 subscribers?"]},
        {"url": "https://example.com/hn-mirror", "title": "Mirror", "highlights": []},
    ],
    "cost_usd": 0.003,
}
X = [
    {"id": "1", "text": "Starting a newsletter. How do I go from 0 subs to any number? Help, " + "@" + "someone", "created_at": "Mon Feb 10 19:27:01 +0000 2025"},
    {"id": "2", "text": "Why do cats sleep so much? Unrelated question here.", "created_at": "Tue Jan 20 20:50:46 +0000 2026"},
]


def test_build_reddit_args():
    a = ci.build_reddit_args("  starting   a newsletter ")
    assert a == {"action": "search", "query": "starting a newsletter", "sort": "relevance", "timeframe": "year"}


def test_build_hn_args_hacker_news_only():
    a = ci.build_hn_args("starting a newsletter")
    assert a == {"query": "questions beginners ask about starting a newsletter",
                 "include_domains": ["news.ycombinator.com"], "count": 10}


def test_build_args_reject_empty_niche():
    with pytest.raises(ValueError):
        ci.build_reddit_args("   ")
    with pytest.raises(ValueError):
        ci.build_hn_args("")


def test_build_x_args_keeps_or_terms_in_parentheses():
    a = ci.build_x_args("starting a newsletter OR substack")
    assert a["query"].startswith("(starting a newsletter OR substack) (")
    assert '("how do i" OR "how do you" OR "any tips")' in a["query"]
    assert a["count"] == 20 and a["compact"] is False and "start_date" not in a


def test_build_x_args_count_bounds():
    assert ci.build_x_args("newsletter", count=500)["count"] == 100
    assert ci.build_x_args("newsletter", count=0)["count"] == 1


def test_parse_content_json_and_text():
    assert ci.parse_content([{"type": "text", "text": json.dumps(HN)}, {"type": "text", "text": "Cost of this call"}])["cost_usd"] == 0.003
    assert ci.parse_content([{"type": "text", "text": "oops"}]) == {"text": "oops"}


def test_clean_title_uses_link_slug_for_login_page():
    assert ci.clean_title("Welcome to Reddit", REDDIT["results"][0]["url"]) == "How to start a newsletter"
    assert ci.clean_title("Ask HN: Cheap way? | Hacker News") == "Cheap way?"


def test_reddit_hn_and_x_items():
    items = ci.reddit_items(REDDIT)
    assert len(items) == 2 and items[0]["title"] == "How to start a newsletter" and items[0]["date"] == "2026-03-02"
    hn = ci.hn_items(HN)
    assert len(hn) == 1 and hn[0]["title"] == "Cheap way to run a small newsletter?" and hn[0]["date"] == "2024-09-23"
    assert "2,000 subscribers" in hn[0]["text"]
    xs = ci.x_items(X)
    assert xs[0]["link"] == "https://x.com/i/status/1"


def test_find_questions_on_topic_one_per_item_and_mixes_sources():
    items = ci.reddit_items(REDDIT) + ci.hn_items(HN) + ci.x_items(X)
    qs = ci.find_questions(items, 10, "starting a newsletter")
    texts = [q["question"] for q in qs]
    assert "How to start a newsletter?" in texts
    assert any(q["source"] == "x" for q in qs)
    assert not any("cats" in t for t in texts)
    assert all("@" not in t for t in texts)


def test_suggest_format():
    assert ci.suggest_format("What are the best tools for a newsletter?") == "carousel"
    assert ci.suggest_format("How do I write an intro?") == "short video"
    assert ci.suggest_format("Do newsletters work?") == "thread"


def test_plan_table_has_header_and_rows():
    t = ci.plan_table([{"question": "How do I start?", "link": "https://x.com/i/status/1", "date": ""}])
    assert t.splitlines()[0].startswith("| # | Question")
    assert "not shown" in t


def test_main_needs_key_file(tmp_path):
    with pytest.raises(SystemExit):
        ci.main(["newsletter", "--key-file", str(tmp_path / "missing")])


def test_main_ignores_env_key(monkeypatch, tmp_path):
    monkeypatch.setenv("DESEARCH_API_KEY", "env-key-should-not-be-used")
    with pytest.raises(SystemExit):
        ci.main(["newsletter", "--key-file", str(tmp_path / "missing")])


def test_main_from_raw_runs_offline(tmp_path, capsys):
    raw = tmp_path / "raw.json"
    raw.write_text(json.dumps([
        {"tool": "reddit", "args": ci.build_reddit_args("starting a newsletter"), "response": REDDIT},
        {"tool": "search-api", "args": ci.build_hn_args("starting a newsletter"), "response": HN},
        {"tool": "x-search", "args": ci.build_x_args("starting a newsletter"), "response": X},
    ]))
    ci.main(["starting a newsletter", "--from-raw", str(raw)])
    out = capsys.readouterr().out
    assert "How to start a newsletter?" in out and "news.ycombinator.com/item?id=41631227" in out


def test_short_date():
    assert ci.short_date("Mon Feb 10 19:27:01 +0000 2025") == "2025-02-10"
    assert ci.short_date("") == ""


class _FakeSession:
    def __init__(self, replies):
        self.replies, self.calls = list(replies), 0

    async def call_tool(self, tool, args, read_timeout_seconds=None):
        self.calls += 1
        err, text = self.replies.pop(0)
        return SimpleNamespace(is_error=err, content=[SimpleNamespace(text=text)])


def test_call_checked_retries_once_when_server_asks(monkeypatch):
    async def no_sleep(_):
        return None
    monkeypatch.setattr(ci.asyncio, "sleep", no_sleep)
    s = _FakeSession([(True, "X Search error: HTTP 429: at capacity. Retry after 1 second."), (False, "[]")])
    res = ci.asyncio.run(ci.call_checked(s, "x-search", {}))
    assert res.is_error is False and s.calls == 2


def test_call_checked_exits_on_tool_error():
    s = _FakeSession([(True, "MCP error -32602: Tool x not found")])
    with pytest.raises(SystemExit):
        ci.asyncio.run(ci.call_checked(s, "x-search", {}))
