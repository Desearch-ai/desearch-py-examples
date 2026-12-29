# Find a question for your next YouTube video

Before you record another walkthrough, look for the questions viewers might still have. A title about installing a home battery might explain the steps without mentioning the cost. That gives you a question to investigate before you film.

## Run it yourself

In a Python virtual environment, open the `youtube-angle-finder` folder of the downloaded repository. Set `DESEARCH_API_KEY` in your environment using a key from [Desearch Console](https://console.desearch.ai/?utm_source=github&utm_medium=referral&utm_campaign=youtube-video-ideas). Keep the key and raw responses private.

```bash
python -m pip install -r requirements.txt
python angles.py "home solar battery installation" --raw-dir raw
```

Use `--links-only` to skip the angle labels. Keep the JSON saved by `--raw-dir` private. Pass its path to `--replay` to try different title rules offline.

## How it works

Search restricts `POST /search` to `youtube.com`. The script turns watch, Shorts, live and embed links into a single watch URL per video ID. It drops channel and playlist links.

Open the Markdown brief in `angles-out/`. Check the titles tagged as walkthroughs, comparisons, cost or troubleshooting. The script suggests a question for each category with no matching words. Watch the linked videos before calling it a gap. A title can leave out something the video covers.

## Example output

On 2026-12-29 the sample run took about 2 seconds and the API reported $0.003 in total. Results, cost and duration can vary.

Search returned 10 results for home solar battery installation. The brief linked 10 distinct videos.

## Test offline

Install `pytest` in the same environment and run `python -m pytest -q` from this folder. The tests use local data.
