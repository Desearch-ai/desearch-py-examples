# AI Fact Checker

Start with a claim and inspect the pages behind it. The CLI and web app use Search and can add X Search for context. Read the linked evidence before reaching a conclusion.

## Sources

- `POST /search` sends the claim as `query` with `summary: true`. The checker matches citation numbers to returned URLs. It hides uncited sentences and filters verdict language. If no summary is available, inspect the source list.
- `--wiki` adds a separate Search request limited to `en.wikipedia.org`.
- `--x` looks for related public posts with `GET /twitter`. The posts appear separately from web sources.

## Run it locally

```bash
export DESEARCH_API_KEY_FILE=/path/to/key         # or DESEARCH_API_KEY, or --key-file
python3 app.py                                    # web app at http://127.0.0.1:8000
curl -s "http://127.0.0.1:8000/api/check?claim=Honey+never+spoils+if+stored+sealed"
python3 app.py --cli "Humans only use 10 percent of their brain" --wiki --json out.json --html out.html
python3 app.py --cli "Honey never spoils if stored sealed" --x
python3 -m pytest -q                              # offline, if pytest is already installed
python3 -m unittest                              # standard library fallback, no installation needed
```

- `claim`: 8 to 200 characters with at least two words that carry meaning. Anything else gets HTTP 400 and makes no API call.
- `wiki=1`: also search Wikipedia (one more call). Wikipedia file, talk and portal pages and non-English pages are dropped.
- X is off by default. The server accepts only `1` or `true` (case-insensitive) for `DEMO_X_ENABLED`. The CLI uses `--x` independently of that server setting. An API query parameter cannot enable X.
- Add `--log-dir runs/today` to save each API call with the key redacted.

## Local and hosted checks

The CLI uses the standard library. The local web app and hosted handler share the same request logic. Use `DEMO_LIVE=0` for the saved sample. Keep raw logs private. See [DEPLOY.md](DEPLOY.md) for server configuration.
