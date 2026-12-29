# AI News Today Board

Made by [Desearch](https://desearch.ai).

A small Python script for analysts and founders who want one list a day of what's new in AI, with links, instead of scrolling feeds. It runs a fixed plan of five AI sub-queries against the Desearch API, keeps the latest X posts above a like threshold and pages from a short list of tech news sites, dedupes them, tags each item with its sub-query and remembers what you have already seen.

The board shows the AI posts and pages Desearch returned for that run. It is not every AI story of the day.

## What you get

- `ai-news-YYYY-MM-DD.csv`: one row per item (source, sub-query tag, text or title as returned, link, site, time, likes, reposts, replies, engagement, new or seen, a rough keyword on-topic flag)
- `ai-news-YYYY-MM-DD.md`: the top 15 X posts by engagement (likes + reposts + replies) and recent coverage from the news sites, newest first
- `seen-urls.txt`: links already shown; a live run adds the new ones, so tomorrow's board marks only fresh items as new
- the raw responses as JSON, so you can rebuild the board offline

Authors are shown as "a user". Posts that mention an account are left out, so every quote stays exactly as returned.

## Setup

```bash
pip install -r requirements.txt
```

Set `DESEARCH_API_KEY` in your environment. The key is read only at runtime. The legacy `--key-file` flag is accepted but ignored.

## Run

```bash
python ai_news_board.py --out output
```

Offline, from the saved sample (no key, no cost):

```bash
python ai_news_board.py --from-raw samples/sample-raw.json --out output/sample
```

Use `--min-likes` and `--max-age-hours` to filter X posts. The API can return a full page regardless of the requested X count. Use `--web-count` and `--page-days` for web coverage. Edit `QUERY_PLAN` to change the topics.

## Sources

For each topic the board calls X Search (`GET /twitter`, sorted by Latest) and Search (`POST /search`, restricted to the domains in `NEWS_SITES`). Override the domain list with `--sites`. The board checks publication dates when available and keeps undated web results for review. Keep raw responses private.

## Local web app

Run `python app.py` and open `http://127.0.0.1:8000`. Set `DEMO_LIVE=0` to view the saved sample without a key. See [DEPLOY.md](DEPLOY.md) for server settings.

## Tests

Run `python -m pip install -r requirements-dev.txt` followed by `python -m pytest -q`.
