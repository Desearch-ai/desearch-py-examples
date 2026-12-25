# Sample output

Made by Desearch | https://desearch.ai

Run on 2026-12-25 at 15:58 (Asia/Tbilisi), 10 keywords, domain `desearch.ai`, `--pages 2`, diffed against a run at 15:57. 20 calls, header total $0.02.

```
serp api                                 not in top 38
web search api                           not in top 32
search api for ai agents                 not in top 39
twitter search api                       18
ai search engine api                     not in top 32
bittensor subnet 22                      not in top 34
decentralized search engine              not in top 29
x posts search api                       not in top 37
json search results api                  5
search api for llm                       32
diff json search results api             4 -> 5 (down 1)
diff search api for llm                  None -> 32 (entered)
diff twitter search api                  17 -> 18 (down 1)
20 calls, header total $0.020000
```
(Unchanged "None -> None" diff lines trimmed.)

`samples/results-sample.csv` shows the first 20 rows for two keywords. Pages that are not the checked domain are masked as `[tool]`. `samples/summary.json` is the full summary from this run.

"search api for llm" entered at 32. The earlier run read 26 unique results for that keyword and this one read 35, so the page may have been there before, below the last result read. Compare `depth` in both summaries before you act on "entered" or "dropped out".

A failed search looks like this. Same day at 15:59, one keyword, a wrong key:

```
web search api                           error: HTTP 403 at start 0
1 calls, header total $0.000000
```
