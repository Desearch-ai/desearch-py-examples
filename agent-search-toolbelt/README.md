# Agent Search Toolbelt (Desearch MCP example)

Made by Desearch. Built with [Desearch](https://desearch.ai) (https://desearch.ai) hosted MCP.

A small Python research agent that connects to the Desearch hosted MCP server from code, gives itself exactly four tools, answers a question with the links it used, and writes a run log with every tool call's arguments, latency and cost.

| Tool on Desearch MCP | What the agent uses it for |
|---|---|
| `search-api` | find 10 links for the question |
| `extract` | read the top pages as plain text (`js: false`) |
| `x-search` | recent public X posts on the topic |
| `web-search` | ranked titles, links and snippets (available to the optional LLM mode) |

**The default loop is scripted. No LLM is used or needed.** It runs a fixed plan: `search-api`, then `extract` on the top 3 links (one retry if a page comes back empty), then `x-search`, then a Markdown answer that quotes the most relevant sentences from each page and lists every link. An LLM mode is optional (see below); without an LLM key the example still runs end to end.

## Setup

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
export DESEARCH_API_KEY=...   # your key from console.desearch.ai
```

| Variable | Meaning |
|---|---|
| `DESEARCH_API_KEY` | your Desearch API key |
| `DESEARCH_API_KEY_FILE` | optional: path to a file holding the key, used when `DESEARCH_API_KEY` is not set |
| `DESEARCH_MCP_URL` | optional: defaults to `https://mcp.desearch.ai/mcp/full`, the hosted address that lists all four tools |
| `LLM_API_KEY`, `LLM_BASE_URL`, `LLM_MODEL` | only for the optional `--llm` mode |

## Run

```bash
python toolbelt.py "James Webb telescope exoplanet atmosphere findings" --x-days 14 --out answer.md
```

It prints the answer, writes it to `--out`, and appends one JSON line per tool call to `run-log.jsonl`. See `sample-output.md` (my run on 2026-10-09 09:39 Asia/Tbilisi) and `run-log.sample.jsonl` (the log of that run).

| Flag | Default | Meaning |
|---|---|---|
| `question` | | what to research |
| `--top N` | 3 | links to read with `extract` |
| `--links N` | 10 | `search-api` count (10, 15 or 20) |
| `--x-count N` | 10 | `x-search` count |
| `--x-days N` | off | only X posts from the last N UTC days (`start_date` / `end_date`) |
| `--log PATH` | `run-log.jsonl` | JSONL run log |
| `--raw DIR` | off | save every raw tool result (for debugging; no key is ever written) |
| `--out PATH` | off | also write the answer Markdown here |
| `--llm` | off | optional LLM mode |

Offline tests (no network, no key): `pytest -q test_toolbelt.py`.

## How it works

`toolbelt.py` is the agent (about 60 lines of logic); `helpers.py` holds parsing, cost and Markdown helpers.

1. Connect with the official MCP Python SDK over Streamable HTTP, sending `Authorization: Bearer <key>`:

   ```python
   headers = {"Authorization": f"Bearer {api_key()}"}
   async with httpx2.AsyncClient(headers=headers, timeout=httpx2.Timeout(30, read=180)) as http:
       async with streamable_http_client("https://mcp.desearch.ai/mcp/full", http_client=http) as (read, write):
           async with ClientSession(read, write) as session:
               await session.initialize()
   ```

   `x-api-key: <key>` worked as well. `initialize` and `tools/list` need no key; `tools/call` does.
2. `tools/list` on `/mcp/full` returns the full Desearch tool set. The agent keeps only the four tools above, and `Toolbelt.call` refuses any other name, so the agent can never call a tool you did not give it.
3. The first text item of each tool result holds the output (JSON, or a JSON string from `extract`); the server can add a second text item with the cost of the call. The agent parses the first item, and the run log gets `ts`, `tool`, `args`, `latency_s`, `is_error`, `items` and the cost fields below.
4. The answer lists the pages it read (with the quoted sentences), the other links found, and the X posts, each with its link.

### Run log line

```json
{"ts": "2026-12-26T05:34:11+04:00", "tool": "search-api", "args": {"query": "James Webb telescope exoplanet atmosphere findings", "count": 10, "highlights": false}, "latency_s": 3.736, "is_error": false, "items": 10, "cost_usd": 0.003, "usage_count": 10, "cost_source": "result"}
```

### Cost fields

Every tool reports its cost. `search-api` and `web-search` return `cost_usd` and `usage_count` inside the tool result (`"cost_source": "result"`); `extract` and `x-search` return them in the result `_meta` (`"cost_source": "_meta"`). If a call reports no cost, the agent logs `"cost_source": "not returned"` plus an `est_cost_usd` from the published Extract and X Search rates on [desearch.ai/pricing](https://desearch.ai/pricing) (checked 2026-10-09). Console shows the billed amounts.

| Tool | Per call in the 2026-12-26 sample run | Where the agent gets it |
|---|---|---|
| `search-api`, count 10 | $0.003 | `cost_usd` in the result |
| `extract` | $0.0005 per page | `cost_usd` in `_meta` |
| `x-search`, count 10 | $0.0027 (18 posts came back) | `cost_usd` in `_meta` |

## Cost of one run

Measured on 2026-12-26 (Asia/Tbilisi), sample run: 1 `search-api` ($0.003) + 3 `extract` ($0.0015) + 1 `x-search` ($0.0027) = **$0.0072**, all reported by the tools. 5 tool calls, 12.0 s of tool time.

## Optional: LLM mode

`python toolbelt.py "<question>" --llm` hands the same four tools to an LLM, which decides what to call. It needs `LLM_API_KEY`, `LLM_BASE_URL` (any endpoint that speaks the common chat-completions JSON with tool calling) and `LLM_MODEL`. `extract` is always sent with `js: false`. I had no LLM key for this build, so this mode is covered only by the offline test with a stub model (`test_llm_mode_with_stub_model`); every live run in this folder used the scripted loop.

## Known issues

Seen on 2026-10-09 and 2026-12-26.

- The server can add a second text item (`Cost of this call: ...`) after the tool output. Joining all text items before `json.loads` fails; the helper parses the first item that is JSON.
- `x-search` on MCP has no `sort` option and returns Top posts, which for an undated query spanned 2018 to 2026. Use `--x-days N` when you want recent posts: with it, every post in my runs fell inside the window.
- A search can return a different meaning of an ambiguous word ("Rust 2024 edition" can bring the video game). Use specific wording ("Rust programming language 2024 edition").
- `x-search` can return more posts than `count` (18 for `count: 10` on 2026-12-26) and reports the cost for every post returned.
- A page behind a bot check returned `HTTP 404 No content found` from `extract` on both tries; the agent skips it and reads the next link.
- With no key, `tools/call` raises an `MCPError` in the Python SDK. With a wrong key, the call returns a normal result with `is_error: true` and the text `HTTP 401: {"error":"Invalid API key"}`. Handle both.
- `extract` returns the page text as a JSON-encoded string (`"..."`), so parse it with `json.loads` (the helper does).
- Latency in my 2026-10-09 runs (successful calls): `extract` 0.9 to 8.1 s (median 2.6 s, 26 calls), `x-search` 2.4 to 6.5 s (median 2.9 s, 9 calls).
