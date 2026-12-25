# Monitor Results

Made by Desearch | https://desearch.ai/?utm_source=github&utm_medium=referral&utm_campaign=monitor-results

A small Python CLI that reads the items a [monitor](https://www.desearch.ai/docs/guide/apis/monitors?utm_source=github&utm_medium=referral&utm_campaign=monitor-results) has kept and writes them as CSV and JSON. It only reads: every request it sends is a `GET`. It never creates, changes, runs or deletes a monitor.

- Without a monitor ID it lists your monitors (`GET /desearch/monitors`).
- With a monitor ID it reads every item the monitor kept, newest first (`GET /desearch/monitors/{monitor_id}/items`), page by page with the cursor, and writes one row per item: `source`, `published_at`, `found_at`, `score`, `title`, `url`.

You need a monitor that has already run. To create one, follow [First call: create a monitor](https://www.desearch.ai/docs/guide/apis/monitors?utm_source=github&utm_medium=referral&utm_campaign=monitor-results#first-call-create-a-monitor) in the docs.

## Setup
```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt   # pytest only, the CLI itself uses the standard library
```
Get an API key in [Console](https://console.desearch.ai/?utm_source=github&utm_medium=referral&utm_campaign=monitor-results) and provide it by name, never in code:
```bash
export DESEARCH_API_KEY=...
```

## Run
List your monitors and copy the ID of the one to read:
```bash
python monitor_results.py
```
Read its items:
```bash
python monitor_results.py <monitor_id>
```
Options: `--source` (read one source only, for example `web` or `x`), `--limit` (items per page, 1 to 200, default 50), `--out` (default `runs/`).

Each read writes `runs/<timestamp>/items.csv` and `items.json`. Both are in `.gitignore`. The terminal shows one line per item and the HTTP status of each call, with the monitor ID hidden.

The paging loop is `read_items` in `monitor_results.py`:
```python
def read_items(api, monitor_id, source=None, limit=50):
    """Every item the monitor kept, newest first: follow next_cursor until it is null."""
    items, cursor = [], None
    while True:
        body = api.get(f"/desearch/monitors/{monitor_id}/items", {"limit": limit, "source": source, "cursor": cursor})
        page, cursor = core.page(body, "items")
        items.extend(page)
        if cursor is None:
            return items
```

## How to read a row
- `score`: the relevance score, 0 to 100. It is the lowest of the screen's `relevant` answer and each of the monitor's criteria, times 100. A monitor keeps only items at or above its `min_score` (default 60).
- `published_at`: when the source published the item.
- `found_at`: when the monitor kept it.
- `source`: where the item came from, for example `web` or `x`.

A field the API does not return stays empty in the CSV and `null` in the JSON. It is never written as 0.

An item is delivered once per monitor: a later run never returns it again, so a new read shows what earlier runs kept plus anything new.

## When there is nothing to write
The CLI stops with a message and a non-zero exit code, and writes no file, when:
- the monitor ID is unknown for your key (`HTTP 404`) or is not a valid ID;
- the key is missing or not valid (`HTTP 401`), or the `Authorization` value is malformed (`HTTP 403`);
- any other HTTP error, or no answer at all;
- the monitor has kept no items yet, or none from the `--source` you asked for.

## Cost
Reading items and listing monitors is free. A monitor's runs are billed: each run pays for its searches and for screening its new items. The rates are in the [Billing section of the docs](https://www.desearch.ai/docs/guide/apis/monitors?utm_source=github&utm_medium=referral&utm_campaign=monitor-results#billing) and on the [pricing page](https://desearch.ai/pricing?utm_source=github&utm_medium=referral&utm_campaign=monitor-results). This script starts no run.

## Tests
```bash
python -m pytest -q
```
Tests cover paging over several pages, the source filter, missing fields, the failure paths, that only `GET` requests are sent and that the key appears only in the `Authorization` header. They never touch the network.

See `sample-output.md` for a real run.
