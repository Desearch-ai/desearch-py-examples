# Track GitHub repository mentions

A project name can refer to a different library or an ordinary word. Search for the repository URL and the name separately so you can see why each post matched.

## Run it yourself

In a Python virtual environment, open the `repo-buzz-tracker` folder of the downloaded repository. Set `DESEARCH_API_KEY` in your environment using a key from [Desearch Console](https://console.desearch.ai/?utm_source=github&utm_medium=referral&utm_campaign=github-repo-mentions-tracker). Keep the key and raw responses private.

```bash
python -m pip install -r requirements.txt
python repobuzz.py python/cpython --days 14 --strict
```

Replace `python/cpython` with an owner and repository or a GitHub URL. Omit `--strict` to include name-only matches. Use `python repobuzz.py --render` followed by a saved run directory to rebuild the report offline.

## How it works

X Search (`GET /twitter`) fetches the first Latest and Top pages for both queries. The script merges duplicate post IDs and applies the start date. Strict mode drops name-only matches. It reads replies to leading posts with `GET /twitter/replies/post` and uses Search (`POST /search`) for web pages.

Open `buzz.md` and `mentions.csv` in the new folder under `runs/`. Check the match labels before citing a post. Review the web results separately because a page can mention the project without linking to the repository. The date filter applies to X posts only.

## Example output

On 2026-12-29 the sample run took about 34 seconds and the API reported $0.01485 in total. Results, cost and duration can vary.

The strict run for `python/cpython` kept 31 of 44 distinct X posts. The script retrieved 6 replies and 10 web results.

## Test offline

Install `pytest` in the same environment and run `python -m pytest -q` from this folder. The tests use local data.
