# Sample output

Made by Desearch | https://desearch.ai/?utm_source=github&utm_medium=referral&utm_campaign=monitor-results

Run on 2026-12-26 at 00:36 (Asia/Tbilisi), from a clean virtual environment, following the README. The monitor watches the web for space news, is paused and has run once. Its ID and name are replaced with placeholders.

List the monitors:

```bash
python monitor_results.py
```

```
GET /desearch/monitors: HTTP 200
<monitor_id>  paused   web                   <monitor name>
1 monitors. Read one with: python monitor_results.py <monitor_id>
```

Read its items:

```bash
python monitor_results.py <monitor_id>
```

```
GET /desearch/monitors/<monitor_id>/items: HTTP 200
  87  web       2026-11-15  Trump moves to build his space legacy with NASA’s help
  87  web       2026-11-15  NASA News -- ScienceDaily
  57  web       2026-11-16  Space News: Latest on Space Exploration, Discoveries and Innovation | NBC News
3 items, output runs/20261226-003606
```

The same read with `--limit 1` follows `next_cursor` over three pages and writes the same 3 items:

```bash
python monitor_results.py <monitor_id> --limit 1
```

```
GET /desearch/monitors/<monitor_id>/items: HTTP 200
GET /desearch/monitors/<monitor_id>/items: HTTP 200
GET /desearch/monitors/<monitor_id>/items: HTTP 200
  87  web       2026-11-15  Trump moves to build his space legacy with NASA’s help
  87  web       2026-11-15  NASA News -- ScienceDaily
  57  web       2026-11-16  Space News: Latest on Space Exploration, Discoveries and Innovation | NBC News
3 items, output runs/20261226-003607
```

`items.csv`:

```csv
source,published_at,found_at,score,title,url
web,2026-11-15T00:00:00+00:00,2026-11-16T08:47:43.179411+00:00,87,Trump moves to build his space legacy with NASA’s help,https://thehill.com/opinion/technology/6219046-trump-space-freedom-proclamation/
web,2026-11-15T00:00:00+00:00,2026-11-16T08:47:43.179411+00:00,87,NASA News -- ScienceDaily,https://www.sciencedaily.com/news/space_time/nasa/
web,2026-11-16T00:00:00+00:00,2026-11-16T08:47:43.179411+00:00,57,"Space News: Latest on Space Exploration, Discoveries and Innovation | NBC News",https://www.nbcnews.com/science/space
```

`items.json` holds the same rows. This monitor's `min_score` is 0, so it also kept the item that scored 57.

A source the monitor has no items from:

```bash
python monitor_results.py <monitor_id> --source x
```

```
GET /desearch/monitors/<monitor_id>/items: HTTP 200
this monitor has kept no items from source x. Nothing was written
```
