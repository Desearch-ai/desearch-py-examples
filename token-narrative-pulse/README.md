# Read token sentiment in context

A jump in mentions can come from a repeated promotion. Start with the posts behind the chart. A post that quotes a bullish claim to argue against it can still contain the word “bullish”.

## Run it yourself

In a Python virtual environment, open the `token-narrative-pulse` folder of the downloaded repository. Set `DESEARCH_API_KEY` in your environment using a key from [Desearch Console](https://console.desearch.ai/?utm_source=github&utm_medium=referral&utm_campaign=crypto-sentiment-tracker). Keep the key and raw responses private.

```bash
python -m pip install -r requirements.txt
python pulse.py
```

Edit `WATCHLIST` in `pulse.py` to change a query and its matching pattern together. Save each run in its own `--out` folder. To rebuild the chart and report offline, pass the saved JSON file to `--from-raw`.

## How it works

X Search (`GET /twitter`) fetches the first Top and Latest pages for each watchlist term. Python removes duplicate post IDs and keeps timestamps in the preceding 24 hours. Search (`POST /search`) finds Reddit pages separately. Those pages can be older and never contribute to the X totals.

Open the dated report and posts CSV in `output/`. Review the posts behind the bull, bear and both labels, then check flagged repeats. Unmarked means no matching word appeared. These keyword counts cannot establish an author’s opinion or the mood of the whole market.

## Example output

On 2026-12-29 the sample run took about 15 seconds and the API reported $0.0174 in total. Results, cost and duration can vary.

The default watchlist yielded 64 distinct X posts in the time window. The script marked 5 as bull, 1 as both and 58 as unmarked. Search returned 10 Reddit results separately.

## Test offline

Install `pytest` in the same environment and run `python -m pytest -q` from this folder. The tests use local data.
