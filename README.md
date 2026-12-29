# Python Desearch SDK Examples

This document provides examples of how to use the Desearch SDK to perform various types of searches. The Desearch SDK allows you to interact with multiple platforms and retrieve data using a unified interface.

## Setup

**Create and activate a virtual environment**:

```bash
python3 -m venv venv
source venv/bin/activate
```

**Install dependencies**:

```bash
pip3 install desearch-py==1.14.0
```

## Examples

Set `DESEARCH_API_KEY` in your environment before running these examples.

### 1. Search the web for links

[Web Links Search](web-links-search-demo/README.md) sends a query to `POST /search` and shows a matching passage beside each link.

### 2. Compare web sources and X posts

Run [`python3 ai_search.py`](ai_search.py) for a web summary with citations, when available, followed by the ranked pages and a separate list of recent X posts.
For just the posts, run [`python3 twitter_links_search.py`](twitter_links_search.py) to see links, text, likes and replies.

Both scripts print every post on the returned page. X Search rounds the deprecated `count` parameter up to whole pages, so you may see more posts than requested.

### 2a. Give a Browser Use agent X search

Run [`python3 browser_use_x_search.py`](browser_use_x_search.py) after `pip install browser-use desearch-py python-dotenv`. It adds Desearch X search as a Browser Use tool and prints a short article from the posts. It needs Python 3.11 or newer, `DESEARCH_API_KEY`, `OPENAI_API_KEY` and a local Chrome, Chromium or Edge. Without one of those browsers, run `browser-use install` (Playwright's Chromium, needs `uvx` from uv).

### 2b. Give a LlamaIndex agent web and X search

Run [`python3 llama_index_desearch_agent.py`](llama_index_desearch_agent.py) after `pip install llama-index llama-index-core llama-index-llms-openai llama-index-desearch`. It gives a LlamaIndex `FunctionAgent` the Desearch web search and X search tools and prints the agent's answer. It needs Python 3.11 or newer, `DESEARCH_API_KEY` and `OPENAI_API_KEY`.

### 2c. Build a LangChain RAG chain and agent with web and X search

Run [`python3 langchain_desearch_rag.py`](langchain_desearch_rag.py) after `pip install desearch-py langchain langchain-openai`. It defines two LangChain tools, Desearch web search (`POST /search`) and X search (`GET /twitter`), calls each once, then answers a question with a RAG chain and with a LangChain agent. It needs Python 3.10 or newer, `DESEARCH_API_KEY` and `OPENAI_API_KEY`.

### 2d. Give an OpenAI model web search with function calling

Run [`python3 openai_function_calling.py`](openai_function_calling.py) after `pip install openai requests python-dotenv rich`. It gives an OpenAI chat model the Desearch web search (`POST /search`) as a tool, runs the search when the model asks for it and prints the answer. Press Enter on an empty line to quit. It needs `DESEARCH_API_KEY` and `OPENAI_API_KEY`.

### 2e. Give a Claude model web search with tool use

Run [`python3 claude_function_calling.py`](claude_function_calling.py) after `pip install anthropic requests python-dotenv rich`. It gives a Claude model the Desearch web search (`POST /search`) as a tool, runs the search when the model asks for it, sends the results back as a `tool_result` and prints the answer. Press Enter on an empty line to quit. It needs `DESEARCH_API_KEY` and `ANTHROPIC_API_KEY`.

### 3. Basic Twitter Search

The Basic Twitter Search allows you to search for tweets based on specific criteria:

```python
import asyncio
from desearch_py import Desearch

async def main():
    async with Desearch(api_key="your-api-key") as desearch:
        # desearch-py 1.2.1: x_search calls GET /twitter.
        # Pass boolean filters as "true" / "false" strings. See basic_twitter_search.py.
        result = await desearch.x_search(
            query="Bittensor",
            sort="Top",
            start_date="2026-01-01",
            end_date="2026-10-01",
            lang="en",
            blue_verified="true",
            is_video="true",
            min_retweets=1,
            min_replies=1,
            min_likes=1,
            count=10,
        )
        print(result)

asyncio.run(main())
```

### 4. Twitter Retweets and Replies

You can also retrieve retweets and replies for a specific tweet using its ID:

```python
import asyncio
from desearch_py import Desearch

async def main():
    async with Desearch(api_key="your-api-key") as desearch:
        # Users who reposted a post. desearch-py 1.2.1: x_post_retweeters(id, cursor).
        result = await desearch.x_post_retweeters(id="123456789")
        print(result)

        # Replies to a post. See twitter_replies_post.py.
        result = await desearch.x_post_replies(post_id="1276418907968925696", count=10)
        print(result)

asyncio.run(main())
```

`x_post_replies` returns up to `count` replies; older posts may return fewer.

These examples demonstrate how to use the Desearch SDK to perform various types of searches. You can customize the queries and parameters to suit your specific needs. Make sure to replace `"your-api-key"` with your actual API key to authenticate your requests.

## Example apps

- [Company Shortlist](company-shortlist/README.md): Python CLI that turns a plain-language description into a shortlist of companies sorted by fit score, with country and contact filters, as CSV and JSON, using the Desearch Company Search API.
- [People by Role](people-by-role/README.md): Python CLI that finds LinkedIn members by a role described in plain words and writes them sorted by fit score, with what their profile confirms, as CSV and JSON, using the Desearch People Search API.
- [Monitor Results](monitor-results/README.md): Python CLI that reads the items a monitor has kept, page by page, and writes source, dates, score, title and URL as CSV and JSON, using the Desearch Monitors API. Read only.
- [Monitor Webhook Verify](monitor-webhook-verify/README.md): Python receiver that checks the `Desearch-Signature` header of each monitor webhook delivery against the raw body and rejects old timestamps. Standard library only.
- [Morning Topic Brief](morning-topic-brief/README.md): Python CLI that builds a morning brief on chosen topics with the Desearch API.
- [Token Narrative Pulse](token-narrative-pulse/README.md): Python CLI that tracks X narrative and mention volume for crypto tokens with the Desearch API.
- [Comment Voice-of-Customer Report](comment-voc-report/README.md): Python CLI that pulls public comments from a brand's recent Instagram and TikTok posts and sorts them into questions, complaints, requests, praise and other.
- [Ad Library Angle Log](ad-library-angle-log/README.md): Python CLI that logs public Ad Library angles for a store and diffs them over time with the Desearch API.
- [City Trends Pulse](city-trends-pulse/README.md): Python CLI that compares X trends across cities and countries, pulls the top posts per trend and checks their relevance, freshness and language with the Desearch API.
- [TikTok Trend Board](tiktok-trend-board/README.md): Python CLI that builds a daily board of TikTok trending posts and hashtags per region, with hashtag drill-downs and top-post comments, with the Desearch API.
- [Instagram Creator Shortlist](instagram-creator-shortlist/README.md): Python CLI that turns a niche keyword into a ranked shortlist of Instagram creators by follower tier, engagement rate and posting cadence with the Desearch API.
- [YouTube Angle Finder](youtube-angle-finder/README.md): Python CLI that finds YouTube videos on a niche and writes an angles and gaps brief with the Desearch API.
- [YouTube Creator Finder](youtube-creator-finder/README.md): Python CLI that turns a plain-language description into a CSV of matching YouTube creators, with fit scores and public contacts when listed, using the Desearch API People Search.
- [Topic to RSS](topic-to-rss/README.md): Python CLI that turns a topic into an RSS 2.0 feed of dated search results with the Desearch API, dropping undated pages, removing duplicates and sorting newest first, with no packages to install.
- [AI Answer Check](ai-answer-check/README.md): Python CLI that checks whether an AI answer names your brand on buyer questions with the Desearch API.
- [Agent Search Toolbelt](agent-search-toolbelt/README.md): Python research agent that answers a question with four Desearch MCP tools and writes a run log of each call.
- [Desearch Web Search for Ollama](ollama-web-search/README.md): Python CLI that gives a local Ollama model web search and prints the answer with source URLs.
- [Arxiv Chatter Digest](arxiv-chatter-digest/README.md): Python CLI that digests recent arXiv papers on a topic and the public X posts that named them with the Desearch API.
- [Complaint Radar](complaint-radar/README.md): Python CLI that sorts recent public X complaint posts about a brand into themes with the Desearch API.
- [Forum Intent Board](forum-intent-board/README.md): Python CLI that lists public Hacker News and Reddit threads asking for a tool with the Desearch API.
- [Hashtag Shortlist](hashtag-shortlist/README.md): Python CLI that ranks candidate TikTok and Instagram hashtags for a niche by median likes, freshness and creator spread with the Desearch API.
- [Hiring Signal Radar](hiring-signal-radar/README.md): Python CLI that finds companies hiring for a role from public posts and job pages with the Desearch API.
- [Holiday Promo Watch](holiday-promo-watch/README.md): Python CLI that snapshots Black Friday promo wording on brand sites and social posts with the Desearch API.
- [Reply Ledger](reply-ledger/README.md): Python CLI that turns a public X account's recent posts and replies into a reply ledger with the Desearch API.
- [Investor Topic Tracker](investor-topic-tracker/README.md): Python CLI that builds a reading list of public investor posts on a topic with the Desearch API.
- [Listicle Gap Finder](listicle-gap-finder/README.md): Python CLI that finds roundup pages naming competitors but not your brand with the Desearch API.
- [Posting Time Check](posting-time-check/README.md): Python CLI that scores posting time by weekday and hour for TikTok, Instagram and Facebook accounts with the Desearch API.
- [Repo Buzz Tracker](repo-buzz-tracker/README.md): Python CLI that tracks public X posts and web pages mentioning a GitHub repo with the Desearch API.
- [RAG Corpus Builder](rag-corpus-builder/README.md): Python CLI that builds a starter corpus from ranked web pages on a topic with the Desearch API.
- [Tweet Scraper to CSV](tweet-scraper-csv/README.md): Python CLI that writes public X posts for a query to a clean CSV with the Desearch API.
- [Page to Markdown](page-to-markdown-api/README.md): Python CLI that turns a list of URLs into clean Markdown files with the Desearch API.
- [SERP API Rank Checker](serp-api-rank-checker/README.md): Python CLI that reports the best rank a domain got for each keyword in the web results Desearch returned with the Desearch API.
- [Launch Quote Ledger](launch-quote-ledger/README.md): Python CLI that collects quote posts of a product launch on X and notes disclosure wording with the Desearch API.
- [Social Listening Report](social-listening-report/README.md): Python CLI that pulls recent public X posts and web pages for a brand into a listening sheet with the Desearch API.
- [Market Research Brief](market-research-brief/README.md): Python CLI that drafts a short market brief from web pages and recent posts with the Desearch API.
- [X Trends Dashboard](x-trends-dashboard/README.md): Python CLI that compares X trends across places and writes a static HTML dashboard with the Desearch API.
- [Trending Hashtags Finder](trending-hashtags-finder/README.md): Python CLI that pulls X trend lists by location, keeps hashtags only, merges them across countries, checks activity on the latest posts and writes a use, cooling or skip verdict with the Desearch API.
- [TikTok Scraper to CSV](tiktok-scraper-csv/README.md): export public TikToks for a keyword and hashtag to one clean CSV.
- [Brand Mentions Finder](brand-mentions-finder/README.md): Saved prompt and Python CLI that lists third-party web pages and public X posts about a brand with the Desearch API.
- [X Keyword Monitor](x-keyword-monitor/README.md): Saved prompt and Python CLI that lists new public X posts for a few keywords since the last check with the Desearch API.
- [Podcast Guest Shortlist](podcast-guest-shortlist/README.md): Saved prompt and Python CLI that builds a podcast guest shortlist from public X posts and web pages with the Desearch API.
- [TikTok Comments Export](tiktok-comments-export/README.md): export public comments from TikTok videos to one clean CSV.
- [Tweet Search Web App](tweet-search-web-app/): one-page web app to search X posts with filters and export CSV.
- [X Search Tutorial Snippets](x-search-tutorials/README.md): the curl and Python blocks from the Desearch tutorials on old tweets, a tweet search web app and hashtag search, one runnable file per block.
- [Reddit Search (MCP)](reddit-search-mcp/README.md): Saved prompt and Python CLI that searches Reddit threads on a topic through the Desearch MCP ai-search tool and prints links, a short summary and the cost.
- [arXiv Paper Search to CSV](arxiv-paper-search-csv/README.md): search arXiv papers by topic and export one clean, deduplicated CSV.
- [X User Lookup App](x-user-lookup-app/): look up an X account's recent posts in a small web app or CLI and export CSV.
- [Web Search API Quickstart](web-search-api-quickstart/): a tiny search endpoint and page on top of the Desearch web search API, with curl, Python and JS snippets.
- [Find X Influencers (MCP)](find-x-influencers-mcp/README.md): Saved prompt and Python CLI that finds active X voices on a topic through the Desearch MCP x-search tool, ranked by posts and likes with follower counts.
- [News Monitoring to CSV](news-monitoring-csv/README.md): track topics across the web and X and append only new items to one CSV.
- [Launch Video Swipe File](launch-video-swipe-file/): collect product launch video posts from X into a CSV and Markdown swipe file.
- [Directory Finder](directory-finder/README.md): type a category and get the directories that accept submissions, with a CSV and a shortlist.
- [Hacker News Search App](hacker-news-search-app/): search Hacker News discussions with Desearch AI search (hackernews tool), export JSON or CSV.
- [Instagram Engagement Rate Calculator](instagram-engagement-rate-calculator/README.md): Python CLI that computes the engagement rate of a public Instagram account from its latest posts, with the formula shown and a split by format (image, carousel, video/reel), using the Desearch API.
- [Content Ideas Finder (MCP)](content-ideas-finder-mcp/README.md): Saved prompt and Python CLI that turns questions from Reddit, Hacker News and X into a content plan with a source link per idea, through the Desearch MCP ai-search and x-search tools.
- [AI Fact Checker](ai-fact-checker/): paste one claim and get web sources that back it or push back on it, a summary that keeps only cited sentences, and related X posts, in a small web app or CLI (deploys to Vercel).
- [AI News Today Board](ai-news-today-board/README.md): Python script that builds a once-a-day board of AI posts and tech news pages from a fixed query plan, deduped, tagged by sub-query and marked new against a seen-links file, using the Desearch API.
- [Article Summarizer (MCP)](article-summarizer-mcp/README.md): Saved prompt and Python CLI that reads one public article with the Desearch MCP extract tool and lists its key points and the numbers it mentions, quoted from the page, with optional links to other coverage through ai-search.
- [Web search engine](ai-search-engine-web-app/README.md) shows dated pages, matching passages and an optional cited answer from Search.
- [Web Links Search Demo](web-links-search-demo/README.md) uses Search to return ranked links, snippets and publication dates when available.
- [Article Summarizer Demo](article-summarizer-demo/README.md): Hosted live demo and JSON endpoint that quote key article sentences and numbers with the Desearch extract endpoint, with per network limits and a cache. Deploys to Vercel.
- [Reddit Search Demo](reddit-search-demo/README.md): Hosted live demo and JSON endpoint that list public Reddit threads with one Desearch web search, with per network limits and a cache. Deploys to Vercel.
- [Who's Asking For It (MCP)](whos-asking-for-it/README.md): Social listening on X with a saved prompt and a Python CLI: recent public X posts about a topic, kept inside your date window, through the Desearch MCP x-search tool, with a rough first-pass label.
- [TikTok Profile Analytics to CSV](tiktok-profile-analytics-csv/README.md): per-post metrics and a per-profile summary (posts per week, median views, engagement rate, best weekday) for a few public TikTok accounts.
- [Wikipedia Primer (MCP)](wikipedia-primer/README.md): Wikipedia search API for agents through the Desearch MCP ai-search tool: a saved prompt and Python CLI that keep only real articles with matching titles and build a short primer with a link after each fact and an optional web cross-check.
- [Deep Research Report](deep-research-report/README.md): Python script that turns one research question into a cited, dated markdown report and source CSV, quoting sentences from pages returned by the Desearch Search API with their links and published dates.
- [X Account Analytics](x-account-analytics/README.md): Python script that turns the latest posts of one public X account into a per-post engagement CSV and a markdown summary (engagement rate per view and per follower, posts per day, best weekday and hour, top posts, split by post type and media), using the Desearch API through the desearch-py SDK.
- [Instagram API Quickstart](instagram-api-quickstart/README.md): Python CLI and curl/Python snippets that read public Instagram profiles, posts, comments and hashtag media with one Desearch API key, follow the cursor header for paging and print the cost of every call.
- [Plagiarism Checker](plagiarism-checker/README.md): Python CLI that checks whether sentences from a text already appear on public web pages, with Desearch Web Search for exact phrases and Extract to confirm each match on the page, a cost estimate before any paid call, and a CSV of matching sources with overlap scores.
- [Pricing Page Snapshot (MCP)](pricing-page-snapshot/README.md): Saved prompts and Python CLI that read pricing pages through the Desearch MCP extract tool, build a plan and price table from the page text, and compare it with an earlier snapshot.
- [Stock Twitter Ticker Pulse](stock-twitter-ticker-pulse/README.md): Python CLI that builds a daily board of public X cashtag posts for a stock watchlist, filtering pump-group spam and off-topic posts, with the Desearch API and no packages to install.
- [Social Media Username Checker](username-checker/README.md): Python CLI that checks one or more handles on Instagram, TikTok, X and Facebook and reports "public profile found", "no public profile found" or "could not check" for each, with cost per call, using the Desearch API and no packages to install.
- [Scholarship Finder](scholarship-finder/README.md): Python CLI that finds scholarship pages for a field of study, level and year, pulls the deadline dates stated on those pages, drops past deadlines and lists the rest by nearest deadline with a link to each source, using the Desearch API and no packages to install.
