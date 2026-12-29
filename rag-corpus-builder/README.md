# Build a cited RAG dataset from the web

If a passage says how to size a home battery, you need to know which page it came from and what assumptions surrounded it. Start with a small corpus you can inspect before you build an index.

## Run it yourself

In a Python virtual environment, open the `rag-corpus-builder` folder of the downloaded repository. Set `DESEARCH_API_KEY` in your environment using a key from [Desearch Console](https://console.desearch.ai/?utm_source=github&utm_medium=referral&utm_campaign=rag-dataset-from-web). Keep the key and raw responses private.

```bash
python -m pip install -r requirements.txt
python ragcorpus.py --topic "home solar batteries" --q "how to size a home battery" --max-pages 3 --no-retry
```

Repeat `--q` for more questions or pass `examples/home-solar-batteries.json` as the configuration file. Use `--max-per-domain` to limit how many pages come from a single site. The example disables extraction retries.

## How it works

Search (`POST /search`) returns URLs for each question. The script combines repeated links, filters by topic and limits pages per domain. Web Extract (`GET /web/extract`) reads the selected pages. The script skips empty pages and duplicate content, then groups passages by heading where possible.

Open `corpus.jsonl` in the new run directory under `runs/`. Pick a passage, follow its URL and compare it with the original section. Check `sources.csv` and `run-report.md` for exclusions before indexing the chunks.

## Example output

On 2026-12-29 the sample run took about 8 seconds and the API reported $0.0045 in total. Results, cost and duration can vary.

The home battery query produced 30 chunks from 3 pages. Of those chunks, 29 had a heading.

## Test offline

Install `pytest` in the same environment and run `python -m pytest -q` from this folder. The tests use local data.
