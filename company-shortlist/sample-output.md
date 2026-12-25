# Sample output

Made by Desearch | https://desearch.ai/?utm_source=github&utm_medium=referral&utm_campaign=company-shortlist

Run on 2026-12-25 at 17:12 (Asia/Tbilisi), from a clean virtual environment, following the README:

```bash
python shortlist.py --query "Payment infrastructure startups in Berlin" --country DE --require email --count 5 --min-score 60
```

Terminal (polling lines trimmed):

```
order saved in runs/20261225-171159; if the run stops, retry with --resume runs/20261225-171159
HTTP 202: new task <task id>
status=queued stage=None delivered=0
status=running stage=processing delivered=3
status=completed stage=None delivered=3
  96  DE  payrails.com                     Payrails
  95  DE  flizpay.de                       Fliz Pay GmbH
  92  DE  kadmos.io                        Kadmos Technologies GmbH
3 companies, default_cost_guard, charge $0.135, output runs/20261225-171159
```

`shortlist.csv`:

```csv
domain,name,country,score,score_summary
payrails.com,Payrails,DE,96,"Payrails provides a modular, AI-native payment and financial infrastructure platform for accepting payments, optimizing performance, and managing financial operations."
flizpay.de,Fliz Pay GmbH,DE,95,Fliz Pay is a Berlin-based payments and financial technology startup offering a bank-account payment method through the SEPA network.
kadmos.io,Kadmos Technologies GmbH,DE,92,"Kadmos is a Berlin-based payments fintech providing automated cross-border salary and payroll payments, e-wallet access, and payment management for shipping companies and migrant workers."
```

`summary.json` (task ID replaced), as rewritten by the `--resume` run below, so `create_http_status` is `200`; the first order got `202`:

```json
{
 "task_id": "<task id>",
 "create_http_status": 200,
 "status": "completed",
 "completion_reason": "default_cost_guard",
 "coverage_limited": true,
 "result_count": 3,
 "reserved_cost_usd": 0.225,
 "final_cost_usd": 0.135,
 "settlement_state": "settled",
 "warnings": [
  "role_coverage_incomplete"
 ]
}
```

The task delivered 3 of the 5 companies asked for. `completion_reason` is `default_cost_guard` and `coverage_limited` is `true`: the search reached its internal cost limit before it found 5 matches, so more companies may match. Only the 3 delivered companies were billed. All 3 are in `DE` and scored at least 60, as the filters asked. Each was delivered only after a company email was found, because the order required `email`; the shortlist does not write the email.

Sending the same order again, same day at 17:16:

```bash
python shortlist.py --resume runs/20261225-171159
```

```
HTTP 200: existing task, replayed with the saved key, no new charge <task id>
status=completed stage=None delivered=3
3 companies, default_cost_guard, charge $0.135, output runs/20261225-171159
```

The replay returned the same task with `X-Desearch-Cost-Usd: 0`, so no second task started.
