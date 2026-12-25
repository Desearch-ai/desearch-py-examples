# People by Role

Made by Desearch | https://desearch.ai/?utm_source=github&utm_medium=referral&utm_campaign=people-by-role

A small Python CLI that finds people by the role you describe in plain words. It starts a LinkedIn Profile Search with [People Search](https://www.desearch.ai/docs/guide/apis/people-search?utm_source=github&utm_medium=referral&utm_campaign=people-by-role) (`POST /desearch/people/search/linkedin`), waits for the task to end (`GET /desearch/people/tasks/{task_id}`), reads every person with the results cursor and writes the list sorted by fit score as CSV and JSON.

For each person it writes what helps you judge the match: the fit score and its summary, `fully_verified`, the checks that are not `met`, and whether the profile could be read (`attributes.enrichment`). Contact details stay in the API response: the script never asks for them (`require_contact`) and never writes `contacts`.

## Setup
```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt   # pytest only, the CLI itself uses the standard library
```
Get an API key in [Console](https://console.desearch.ai/?utm_source=github&utm_medium=referral&utm_campaign=people-by-role) and provide it by name, never in code:
```bash
export DESEARCH_API_KEY=...
```

## Run
```bash
python people.py --query "Heads of data engineering at fintech companies" --country DE --min-score 60 --count 5
```
Options: `--query` (the role, in plain words), `--count` (people to find, 5 to 200, default 5), `--min-score` (0 to 100, optional), `--country` (ISO code or name, optional, repeat for more), `--out` (default `runs/`), `--timeout` (seconds to wait, default 1800).

The request the CLI sends is built in one place, `build_request` in `core.py`:
```python
def build_request(query, count, min_score=None, countries=None):
    """The body for POST /desearch/people/search/linkedin."""
    body = {"query": query, "count": count}
    if min_score is not None:
        body["min_score"] = min_score
    if countries:
        body["filters"] = {"countries": countries}
    return body
```

Each order writes `runs/<timestamp>/`: `order.json` (the order key and the exact body), `calls.jsonl` (each call with its status and `X-Desearch-*` headers, no key), `summary.json` (task ID, HTTP status of the order, final status, `completion_reason`, `coverage_limited`, `warnings`, result count, hold and final charge), `people.csv` and `people.json`. The CLI also prints `completion_reason`, `coverage_limited` and `warnings` when the task ends.

## How to read the score and the checks
| Column | What it tells you |
| --- | --- |
| `score` | Fit score from 0 to 100 against your query. The list is sorted by it, best first. |
| `score_summary` | One line on why the person matched. |
| `fully_verified` | `True` when the person's own profile and posts confirm every criterion and no disqualifier applies. `False` means something is unconfirmed: the person still qualified, so check it before you rely on it. |
| `unconfirmed` | Each criterion that is not `met`, with its verdict (`unknown` when nothing found shows it, `not_met` when the evidence contradicts it) and the reason. A disqualifier is listed when it applies or is unknown. `none` means every check is `met`. |
| `enrichment` | `ok` when the profile was read after the search, `failed` when it could not be. Then location, company or headline may come from the search hit only. |
| `name`, `headline`, `company`, `location`, `url` | Who the person is, as the profile shows it. |

A value the API did not return, or returned as null, is written as `unknown`, never as `False` or `0`.

On the task:
- `completion_reason`: why the search ended, for example `count_reached` (it found `count` people), `rounds_exhausted` (it ran every planned search and found fewer) or `default_cost_guard` (it stopped at its internal cost limit).
- `coverage_limited`: `True` when a limit stopped the search before `count`, so more people may match.
- `warnings`: for example `partial_enrichment: 2 of 8 profiles could not be read`. Check the people whose `enrichment` is `failed`.

## Retries do not start a second task
Before it sends the order, the CLI saves a new `Idempotency-Key` with the exact body in `order.json`. If the run stops before you see the task, for example when the answer to the order is lost, send the same order again:
```bash
python people.py --resume runs/<timestamp>
```
It sends the saved body with the saved key. If the first order arrived, the API answers `200` with the same task and no new charge, and the CLI prints `existing task, replayed with the saved key, no new charge`. A new order (without `--resume`) always gets a new key.

## When there is no list
The CLI stops with a message and a non-zero exit code, and writes no `people.csv`, when:
- the order or a later call gets an HTTP error, for example `HTTP 402 (not enough credits for the reservation)` or `HTTP 422 (invalid request body)`;
- the task ends as `failed`, `cancelled` or `expired` (the message shows the task errors);
- the task ends with 0 people, for example `completion_reason no_candidates` or `zero_qualified`.

A task that ends as `partial` still writes the people it delivered and says that the list may be short.

## Cost (measured 2026-12-26)
One run with `--count 5` held $0.075 when the order was created (`X-Desearch-Cost-Usd: 0.075`). The task found 3 people (`rounds_exhausted`) and settled at $0.045, which is $0.015 per person delivered. Sending the same order again with `--resume` returned `200` with `X-Desearch-Cost-Usd: 0`. The published rate is on the [pricing page](https://desearch.ai/pricing?utm_source=github&utm_medium=referral&utm_campaign=people-by-role). Polling and reading results are free. The script never sets `max_cost_usd`, so only people delivered are billed.

## Tests
```bash
python -m pytest -q
```
Tests use invented people and cover the request body, paging with the cursor, sorting, unknown values, the retry key and the failure paths. They never touch the network.

See `sample-output.md` for a real run.
