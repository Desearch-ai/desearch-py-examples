# Find listicles that leave your brand out

A page can rank for a buyer query without comparing products. Start with the pages buyers might see, then check the article text for competing brands before spending time on a pitch.

## Run it yourself

In a Python virtual environment, open the `listicle-gap-finder` folder of the downloaded repository. Set `DESEARCH_API_KEY` in your environment using a key from [Desearch Console](https://console.desearch.ai/?utm_source=github&utm_medium=referral&utm_campaign=listicle-outreach-finder). Keep the key and raw responses private. Replace `YourBrand`, `Rival A` and `Rival B` with the names you want to check.

```bash
python -m pip install -r requirements.txt
python listicle_gap.py --brand YourBrand --competitors "Rival A,Rival B" -q "best mountain bikes for beginners" --max-pages 3
```

Replace the placeholder brand and both rivals with real names in your category. Repeat `-q` for additional queries. Use `--from-raw` with the saved JSON file to rebuild the report offline. Check the extraction log for unreadable pages.

## How it works

Web Search (`GET /web`) supplies positions. Search (`POST /search`) adds candidates. The script combines duplicate URLs and uses Web Extract (`GET /web/extract`) to read selected pages. Only Web Search supplies a rank.

Open the gaps report in `output/` and check the corresponding rows in the pages CSV. A candidate needs readable text that names at least two rivals and omits your brand. The script also skips domains that appear to belong to a named brand. Verify the article, spelling and ownership by hand before contacting anyone.

## Example output

On 2026-12-29 the sample run took about 10 seconds and the API reported $0.0055 in total. Results, cost and duration can vary.

With a placeholder brand and two bike brands, the script found 28 distinct URLs. It checked 3 pages and flagged 2 for review.

## Test offline

Install `pytest` in the same environment and run `python -m pytest -q` from this folder. The tests use local data.
