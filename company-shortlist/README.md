# Company Shortlist

Made by Desearch | https://desearch.ai/?utm_source=github&utm_medium=referral&utm_campaign=company-shortlist

A small Python CLI that turns a plain-language description into a shortlist of companies. It starts a [Company Search](https://www.desearch.ai/docs/guide/apis/company-search?utm_source=github&utm_medium=referral&utm_campaign=company-shortlist) task (`POST /desearch/companies/search`), waits for the task to end, reads every delivered company with the results cursor and writes the list sorted by fit score as CSV and JSON.

The shortlist keeps only company fields: domain, name, country, score and score summary. Emails, phones and leaders stay in the API response and are not written by this script.

## Setup
```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt   # pytest only, the CLI itself uses the standard library
```
Get an API key in [Console](https://console.desearch.ai/?utm_source=github&utm_medium=referral&utm_campaign=company-shortlist) and provide it by name, never in code:
```bash
export DESEARCH_API_KEY=...
```

## Run
```bash
python shortlist.py --query "Payment infrastructure startups in Berlin" --country DE --require email --count 5 --min-score 60
```
Options: `--count` (companies to deliver, 5 to 200, default 5), `--min-score` (0 to 100, default 60), `--country` and `--require` (repeat for more than one), `--out` (default `runs/`), `--timeout` (seconds to wait, default 1800).

The request the CLI sends is built in one place, `build_request` in `core.py`:
```python
def build_request(query, count, countries, require, min_score):
    """The body for POST /desearch/companies/search."""
    return {
        "query": query,
        "count": count,
        "filters": {"countries": countries, "require": require},
        "min_score": min_score,
    }
```

Each order writes `runs/<timestamp>/`: `order.json` (the order key and the exact body), `calls.jsonl` (each call with its status and `X-Desearch-*` headers, no key), `summary.json` (task ID, HTTP status of the order, final status, completion reason, result count, hold and final charge), `shortlist.csv` and `shortlist.json`.

## How each filter selects companies
- `--query`: what the companies do, where and how far along, in plain language. Desearch scores every company it finds against it.
- `--country` (`filters.countries`): ISO codes such as `DE`, or country names. Scoring treats them as a location criterion.
- `--require` (`filters.require`): a company must meet every value. `email`, `phone` and `linkedin` ask for company contact data, `leader`, `requested_role` and `leader_email` ask for people, and `reachable` accepts an email, a contact's LinkedIn profile or the company's X account.
- `--min-score` (`min_score`): only companies with at least this fit score are delivered.
- `--count`: how many companies to deliver. The task can end with fewer, and `summary.json` says why in `completion_reason`.

## Retries do not start a second task
Before it sends the order, the CLI saves a new `Idempotency-Key` with the exact body in `order.json`. If the run stops before you see the task, for example when the answer to the order is lost, send the same order again:
```bash
python shortlist.py --resume runs/<timestamp>
```
It sends the saved body with the saved key. If the first order arrived, the API answers `200` with the same task and no new charge, and the CLI prints `existing task, replayed with the saved key, no new charge`. A new order (without `--resume`) always gets a new key.

## When there is no shortlist
The CLI stops with a message and a non-zero exit code, and writes no `shortlist.csv`, when:
- the order or a later call gets an HTTP error, for example `HTTP 402 (not enough credits for the reservation)` or `HTTP 422 (invalid request body)`;
- the task ends as `failed`, `cancelled` or `expired` (the message shows the task errors);
- the task ends with 0 companies, for example `completion_reason no_candidates` or `zero_qualified`.

A task that ends as `partial` still writes the companies it delivered and says that the list may be short.

## Cost (measured 2026-12-25)
One run with `--count 5` held $0.225 when the order was created (`X-Desearch-Cost-Usd: 0.225`). The task delivered 3 companies and settled at $0.135, which is $0.045 per delivered company. Sending the same order again with `--resume` returned `200` with `X-Desearch-Cost-Usd: 0`. The published rate is on the [pricing page](https://desearch.ai/pricing?utm_source=github&utm_medium=referral&utm_campaign=company-shortlist). Polling and reading results are free. The script never sets `max_cost_usd`, so only delivered companies are billed.

## Tests
```bash
python -m pytest -q
```
Tests cover the request body, paging with the cursor, sorting, the retry key and the failure paths. They never touch the network.

See `sample-output.md` for a real run.
