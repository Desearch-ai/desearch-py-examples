# Brand Mentions Finder

Find third-party web pages and public X posts about a brand. Review the links and exclusions before sharing a report.

## Run from this folder

Set `DESEARCH_API_KEY` in your environment. The script sends it in the `Authorization` header. Edit `config.json` with the brand, product description, search terms, owned domains and X account. The date window ends today in UTC unless you supply a `today` date.

```sh
python -m pip install -r requirements.txt
python brand_mentions.py config.json --out output
```

Search uses `POST /search` to look for reviews and articles. X Search uses `GET /twitter` with the brand terms, a minimum like count and the same date range. The script checks returned URLs, account names and product terms locally. Tune `other_meaning_words` and `product_words` for ambiguous names.

## Inspect the results

Read `output/mentions.md` for the shortlist and reasons for exclusions. Use `output/mentions.csv` to filter the kept items. X authors appear as "a user". Tone is a keyword hint, so open the original before drawing conclusions.

Keep files under `evidence/` private. To reprocess a saved response, use `python brand_mentions.py --from-raw evidence/raw-YYYY-MM-DD.json` with your actual filename. For a manual review, use the [saved prompt](saved-prompt.md).
