# AI Answer Check

Measure how often Desearch Search summaries mention your brand for a fixed list of buyer questions. The report describes the summaries you collected. It cannot tell you what a different service would answer.

## Run a question

Set `DESEARCH_API_KEY` in the environment. Run these commands from this directory.

```sh
python -m pip install -r requirements.txt
python answercheck.py examples/project-management.json --questions 1 --runs 1
```

Copy the example JSON and edit the brand, aliases, comparison names and questions. Set `case_sensitive` for names that double as common words. Omit `--questions` to use the whole list. Set `--runs` to repeat each question.

## Check the sources

Each run sends the question to `POST /search` with `summary: true`. The script looks for names in the summary text and strips URLs first. It matches numbered references to citation URLs in the returned pages. The report separates cited domains from all returned domains.

The share for each brand is the fraction of usable summaries that name it. The report also shows share after excluding questions that already name that brand. Missing summaries and request failures stay out of both denominators. A position refers to the order in which the tracked brands first appear.

## Inspect a run

Find `answer-check.md`, `runs.csv` and `snapshot.json` under the timestamped output folder. Keep questions and raw responses private. Use `--no-raw` to skip raw files. Use `--out` to choose another output directory.

To apply new aliases to a saved Search run, use `python answercheck.py my-config.json --reanalyse RUN_DIR` with its timestamped directory. This replaces the derived reports using the existing raw responses. The `--max-spend` option stops new questions once reported costs reach the threshold. A pending call can take the total over it.
