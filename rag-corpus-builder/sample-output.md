# Build a cited RAG dataset from the web

On 2026-12-29 the sample run took about 8 seconds and the API reported $0.0045 in total. Results, cost and duration can vary.

The home battery query produced 30 chunks from 3 pages. Of those chunks, 29 had a heading.

Open `corpus.jsonl` in the new run directory under `runs/`. Pick a passage, follow its URL and compare it with the original section. Check `sources.csv` and `run-report.md` for exclusions before indexing the chunks.

See the [run instructions](README.md) to produce your own report.
