# SERP API Rank Checker

Made by Desearch | https://desearch.ai

A small Python CLI that takes a list of keywords and one domain, calls the Desearch API web search endpoint (`GET /web`) for each keyword, dedupes the results by URL and tells you the best rank your domain got in the search results Desearch returned. A second run can diff ranks against the first. Output is JSON plus CSV.

It does not claim to match the live ranking of any particular search engine. It reports the search results Desearch returned at the time of the run.

## Setup
```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt   # pytest only, the CLI itself uses the standard library
```
Get an API key at console.desearch.ai. Provide it by name, never in code:
- `DESEARCH_API_KEY`, or
- `DESEARCH_API_KEY_FILE` (path to a file holding the key).

## Run
```bash
python rank_check.py --keywords samples/keywords.txt --domain desearch.ai
# a later run, diffed against the first one
python rank_check.py --keywords samples/keywords.txt --domain desearch.ai --diff runs/<first-run>/summary.json
```
Options: `--pages` (most pages per keyword, default 2, up to 20 results each), `--out` (default `runs/`), `--diff` (`summary.json` of an earlier run). `--step` is still accepted so old commands keep running, but it does nothing.

Each run writes `runs/<timestamp>/`: `results.csv` (keyword, rank, title, url, domain, page_start), `results.json`, `summary.json` (best rank and error per keyword, per-page new/duplicate counts, call count, cost total from the `X-Desearch-Cost-Usd` header, optional diff), `calls.jsonl` and `raw/` (every response, key redacted).

## How paging works
`start` is the number of results to skip. A `GET /web` page holds up to 20 results, and it can hold fewer while more follow. So the next `start` is this `start` plus the number of results returned: after a first page of 14 results the second call uses `start=14`. A fixed step of 20 would skip results 15 to 20. The rule is in the [API reference](https://www.desearch.ai/docs/api-reference/get-web?utm_source=github&utm_medium=referral&utm_campaign=serp-api-rank-checker).

The checker stops at an empty page, at `--pages`, or when `start` would pass 100, the highest value the API accepts. In two runs on 2026-12-25, 26 of 40 pages held fewer than 20 results. Neighboring pages can still repeat a URL, so duplicates are removed, and `summary.json` shows how many new URLs each page added.

## Failed searches
A search that fails is an error, not a missing rank. The terminal, `summary.json` and `results.json` show the status and the page, for example `error: HTTP 429 at start 0`, and the checker goes on with the next keyword.

- A missing key returns 401, a wrong key returned 403 on 2026-12-25, a rate limit returns 429, and a search that failed or timed out on the server returns 503. A call that gets no answer shows as `no response`.
- If your domain was found before a later page failed, its rank is kept and the error is shown next to it.
- If it was not found, the rank is unknown, and `--diff` says `not compared, search failed`.
- A `summary.json` written before errors were recorded cannot tell a failed search from a missing rank. Make a new first run before you use `--diff`.

## Cost (measured 2026-12-25)
Each `GET /web` call carried `X-Desearch-Cost-Usd: 0.001`. Ten keywords with two pages is 20 calls, $0.02 per run. Median latency across 40 calls was 3.86 s (min 2.21 s, max 7.68 s). A page with no results and a failed search are not charged.

## No-code equivalent
The Desearch MCP server exposes the same search as the `web-search` tool (`{"query": "..."}`), so you can ask an agent in your editor for the results of one keyword without this script.

## Tests
```bash
python -m pytest -q
```
Tests cover ranking, paging, failed searches and the diff. They never touch the network.

## Known issues
- A blank query returns 422, so the CLI skips blank lines in the keyword file before calling.
- A query with no sensible matches can still return a page of loosely related results, so "not in top N" is the useful signal, not an empty list.

See `sample-output.md` for a real run.
