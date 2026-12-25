# Sample output

Made by Desearch | https://desearch.ai/?utm_source=github&utm_medium=referral&utm_campaign=people-by-role

Run on 2026-12-26 at 00:51 (Asia/Tbilisi), from a clean virtual environment, following the README:

```bash
python people.py --query "Heads of data engineering at fintech companies" --country DE --min-score 60 --count 5
```

The people found are real, so every name, headline, company, location, profile link and score summary below is replaced with a neutral placeholder such as `<name 1>`. Scores, verdicts, reasons and all task fields are as the run returned them. The task ID is replaced too.

Terminal (polling lines trimmed, person lines replaced):

```
order saved in runs/20261226-005111; if the run stops, retry with --resume runs/20261226-005111
HTTP 202: new task <task id>
status=queued stage=None found=0
status=running stage=processing found=3
status=completed stage=None found=3
completion_reason=rounds_exhausted coverage_limited=False warnings=partial_enrichment: 7 of 16 profiles could not be read
     84  verified=True    <name 1>: <headline 1>
     80  verified=False   <name 2>: <headline 2>
     65  verified=False   <name 3>: <headline 3>
3 people, rounds_exhausted, charge $0.045, output runs/20261226-005111
```

`people.csv`:

```csv
score,fully_verified,enrichment,name,headline,company,location,url,score_summary,unconfirmed
84,True,ok,<name 1>,<headline 1>,<company 1>,<location 1>,<url 1>,<score summary 1>,none
80,False,ok,<name 2>,<headline 2>,<company 2>,<location 2>,<url 2>,<score summary 2>,"Profile fit: Head of Data Engineering at fintech companies: unknown (Analytics leadership and engineering hiring, exact head role unclear.)"
65,False,failed,<name 3>,<headline 3>,unknown,unknown,<url 3>,<score summary 3>,Profile fit: based in Germany: unknown (Berlin experience does not prove current Germany location.)
```

The third person's profile could not be read after the search (`enrichment` is `failed`), so the API returned no company or location for them and both are written as `unknown`.

`summary.json` (task ID replaced), as written by the first run:

```json
{
 "task_id": "<task id>",
 "create_http_status": 202,
 "status": "completed",
 "completion_reason": "rounds_exhausted",
 "coverage_limited": false,
 "result_count": 3,
 "reserved_cost_usd": 0.075,
 "final_cost_usd": 0.045,
 "settlement_state": "settled",
 "warnings": [
  "partial_enrichment: 7 of 16 profiles could not be read"
 ]
}
```

The same order sent again with `--resume runs/20261226-005111` got `HTTP 200: existing task, replayed with the saved key, no new charge`, with `X-Desearch-Cost-Usd: 0`, and wrote the same three people.
