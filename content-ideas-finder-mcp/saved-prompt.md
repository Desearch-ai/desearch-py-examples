# Saved prompt: Content Ideas Finder (Desearch MCP)

Made by Desearch, https://desearch.ai

Works in an MCP client such as Claude or Cursor, connected to the hosted Desearch MCP server (`https://mcp.desearch.ai/mcp/full`, with your Desearch API key in the `Authorization` header). Setup: https://www.desearch.ai/docs/guide/sdk/mcp

Replace `<niche>` (every place) and paste:

```
My niche is: <niche>

1. Use the Desearch reddit tool with action "search", sort "relevance", timeframe "year" and the query: "<niche>".
2. If my niche is about tech, software, startups or online business, use the Desearch search-api tool with include_domains ["news.ycombinator.com"] and count 10 for: "questions beginners ask about <niche>". Otherwise skip this step.
3. Use the Desearch x-search tool with count 20, compact false and this query (keep the parentheses):
   (<niche>) ("how do i" OR "how do you" OR "any tips") lang:en -is:retweet

Then, using only what those searches returned:
- List up to 10 questions that come up most. Give each one source link, and the date if the result shows one.
- For each question, write one post idea: a title, a one-line hook, and a format (thread, carousel or short video).
- Show it as a table: question, post idea, hook, format, source link, date.
- Say plainly if fewer than 10 real questions came back. If the results are not about my niche, tell me nothing useful was found instead of making a plan.
- Do not invent questions, sources or links. Do not name individual posters; say "a user".
```

Tested 2026-12-26 05:53 Asia/Tbilisi with the niche "starting a newsletter": the three searches returned 28 Reddit threads, 10 Hacker News pages and 20 X posts, enough for a 10-row plan (see `sample_plan.md`).
