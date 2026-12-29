# Morning Topic Brief

Build a Markdown digest for the topics in `topics.yaml`. Search supplies web pages and an optional cited summary. X Search supplies a separate list of public posts.

## Run locally

Set `DESEARCH_API_KEY` in your environment. From this directory run

```sh
python -m pip install -r requirements.txt
python brief.py --no-telegram --out brief.md
```

Use `--sdk` to run the same queries through the Python SDK. Keep `--no-telegram` for local use. To deliver the digest to your own chat, set `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID` and omit that flag.

## Read the digest

For each topic the script posts the query to `/search` with `summary: true` for yesterday and today in UTC. It matches each citation index to a URL in the returned results. A missing summary leaves the web links available to inspect. Check dates on the pages themselves before treating an item as new.

The script also requests `GET /twitter` with `sort=Latest` from the same time yesterday through the run time. Posts appear under their own heading. The `count` setting controls web results and `max_links` limits the displayed list for each source. Cited sources remain visible.

## Replay privately

Add `--evidence-dir runs` to save requests and responses locally. Treat them as private. To regenerate the digest with the same topics, pass `--replay runs/PREFIX --no-telegram`, replacing PREFIX with the filename up to and including `http` or `sdk`. Replay reads the current file format and makes no search calls.
