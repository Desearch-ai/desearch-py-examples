# Saved prompt: Reddit Search in MCP

Made by Desearch, https://desearch.ai

Works in any MCP client connected to the hosted Desearch MCP server (`https://mcp.desearch.ai/mcp/social`, with your Desearch API key in the `Authorization` header). Setup: https://www.desearch.ai/docs/guide/sdk/mcp

Replace `<topic>` and paste:

```
Use the Desearch reddit tool with action "search" for: "<topic>".
Then give me:
1. A table of up to 10 threads: title, what the thread is about in one line, the main opinion, and the link.
2. The 3 most common questions people ask.
3. The 3 most common complaints.
Say plainly if fewer than 10 relevant threads came back, and mark any thread that is off-topic.
Do not name individual posters; say "a user".
```

Tested 2026-12-26 05:40 Asia/Tbilisi with the topic "What do people recommend for keeping houseplants alive in winter?" (the same reddit tool call the CLI makes): 28 Reddit posts on plant care, each with subreddit, date and comment count.
