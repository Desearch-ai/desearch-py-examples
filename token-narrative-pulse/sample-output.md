# Read token sentiment in context

On 2026-12-29 the sample run took about 15 seconds and the API reported $0.0174 in total. Results, cost and duration can vary.

The default watchlist yielded 64 distinct X posts in the time window. The script marked 5 as bull, 1 as both and 58 as unmarked. Search returned 10 Reddit results separately.

Open the dated report and posts CSV in `output/`. Review the posts behind the bull, bear and both labels, then check flagged repeats. Unmarked means no matching word appeared. These keyword counts cannot establish an author’s opinion or the mood of the whole market.

See the [run instructions](README.md) to produce your own report.
