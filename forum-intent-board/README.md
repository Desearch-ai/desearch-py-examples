# Forum Intent Board

Made by [Desearch](https://desearch.ai).

Which public forum threads in your niche are people asking for a tool, a recommendation or an alternative? This script sends 5 to 8 niche keywords to the hosted Desearch MCP server, once to `search-api` limited to news.ycombinator.com and once to the `reddit` tool per keyword, and writes every link to `forum_hits.csv`. Plain rules in the code ("looking for", "alternative to", "recommend", "how do I", "any tool", "switching from" and a few more) score each row for intent, and the top rows go to a short board a human can open today.

It lists public HN and Reddit threads Desearch returned for your keywords on the run date. It is not every mention and not an alert feed.

## Setup

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
export DESEARCH_API_KEY=...   # create a key at console.desearch.ai
```

## Run

```bash
python forum_intent_board.py keywords.json                                    # live: 2 MCP calls per keyword, then a link check
python forum_intent_board.py --from-raw output/raw-<date>.json               # offline rebuild, no API calls, no cost
```

`keywords.json` holds a `niche` label and up to 8 `keywords`. Options: `--window` (`day`, `week`, `month` default, `year` or `all`: the Reddit `timeframe`, and for HN a `start_date` that many days back, none for `all`), `--board-size` (default 20), `--no-link-check`, `--redact-file` (words replaced with `[redacted]` in saved titles and snippets), `--full-raw <path>` (keep every response unchanged in a private file), `--out` (default `output`).

## Desearch service used

Hosted MCP over Streamable HTTP, `https://mcp.desearch.ai/mcp/full`, header `Authorization: Bearer <key>` (docs: https://www.desearch.ai/docs/guide/sdk/mcp). The default `/mcp` address has `search-api` but not `reddit`; `/mcp/full` has both. Two tools:

```json
{"name": "search-api", "arguments": {"query": "crypto tax software", "include_domains": ["news.ycombinator.com"], "count": 10, "start_date": "2026-11-25"}}
{"name": "reddit", "arguments": {"action": "search", "query": "crypto tax software", "sort": "relevance", "timeframe": "month"}}
```

The first text block of each result is JSON with a `results` list: `title`, `url`, `highlights` and `published_date` from `search-api`; `title`, `url`, `text` and `createdAt` from `reddit`. A second text block states the cost of the call; the script reads `cost_usd` and `usage_count` from the result, else from its `_meta`. HN and Reddit stay in separate calls.

Python client: the official `mcp` package (tested with 2.3.0), `streamable_http_client` with an http client that carries the header (see `run_mcp` in the script).

## How it works

1. **Search.** Per keyword, one `search-api` call on news.ycombinator.com and one `reddit` call.
2. **Clean titles.** Some Reddit items come back with a generic page title and a sign-in snippet. The script then uses the thread's URL slug as the title (`title_source=url_slug`) and drops the snippet.
3. **Link check.** HN links: the public HN item data for that id (exists, not dead, posting time, story or comment). Reddit links: the public thread data when Reddit answers; when it refuses (as on our runs), the link is only checked to be a `/comments/<id>/` thread URL and `link_live` stays empty. Links that are not threads (a subreddit or list page) never reach the board.
4. **Intent score.** Weighted phrase rules on title + snippet (`INTENT_RULES` at the top of the script). Board threshold: score 2 or more.
5. **On-topic rule.** At least half of the keyword's words (4+ letters, first 5 letters) appear in title + snippet.
6. **Board.** Unique links with intent, on topic, not a dead HN item; sorted by score, then newest thread. Thread dates come from the link check, else from the date the tool returned.

## Output (in `output/`)

- `forum_hits.csv`: keyword, source (hn / reddit), rank, title, title_source, url, snippet (240 chars, handles removed), published_date as returned, thread creation date and age, link check, intent score and terms, on-topic rule, fetched_at, duplicate_of.
- `<date>-board.md`: the ranked board.
- `<date>-calls.csv`: every call with link count, `cost_usd`, `usage_count`, seconds.
- `raw-<date>.json`: the run for `--from-raw` (titles, links, short snippets; no highlights, no author fields).

## Sample (measured on 2026-12-26, Asia/Tbilisi)

Niche: crypto and on-chain data tools. 8 keywords: on-chain analytics dashboard, crypto portfolio tracker, crypto tax software, wallet tracking tool, DeFi yield tracker, token unlock calendar, crypto screener, blockchain explorer. Window: `month`.

- 16 calls (05:40 to 05:41): each `search-api` call returned 10 HN links, each `reddit` call 27 or 28. 80 HN rows, 223 Reddit rows, 275 unique links.
- Cost: $0.0406 for the run, the sum of the `cost_usd` each result carried ($0.003 per HN call, $0.00207 per Reddit call).
- HN: 52 item links were live (32 stories, 20 comments); 28 HN links were not thread pages.
- Reddit: Reddit refused the thread data on this run, so Reddit links were checked by URL shape only. Every Reddit title came back as the thread's own title.
- Board: 20 rows of 26 candidates, all Reddit. No HN row passed both the intent and on-topic rules this time.

## Tips

- Check thread dates. The script reads each HN thread's posting time and shows it on the board.
- Pick keywords with a product noun ("crypto tax software", "blockchain explorer"). Broad ones ("token unlock calendar") draw more general threads.
- Run each source in its own call so you can see which source a link came from.
- Reddit titles are often a thread's own question, so Reddit rows made up most of our board.
