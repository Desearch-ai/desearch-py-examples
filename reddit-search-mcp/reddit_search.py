"""Search Reddit through the hosted Desearch MCP `reddit` tool.

Made by Desearch, https://desearch.ai
The `reddit` tool is on the hosted MCP addresses /mcp/social and /mcp/full; this script uses /mcp/social.
"""
import argparse
import asyncio
import json
import os
import sys

MCP_URL = "https://mcp.desearch.ai/mcp/social"


def build_args(topic, sort="relevance"):
    """Arguments for the reddit tool: search posts across all subreddits."""
    if not topic or not topic.strip():
        raise ValueError("topic is empty")
    return {"action": "search", "query": topic.strip(), "sort": sort}


def parse_result(content):
    """Turn MCP text content into a dict (results, next_cursor)."""
    for item in content:
        text = item.get("text") if isinstance(item, dict) else getattr(item, "text", None)
        if text:
            try:
                return json.loads(text)
            except ValueError:
                return {"text": text}
    return {}


def reddit_posts(data):
    """Posts from a reddit search response that carry a reddit.com link."""
    found = []
    for r in data.get("results") or []:
        if isinstance(r, dict) and "reddit.com" in (r.get("url") or ""):
            found.append({"title": r.get("title", ""), "link": r["url"],
                          "subreddit": r.get("subreddit", ""), "comments": r.get("commentCount"),
                          "date": (r.get("createdAt") or "")[:10]})
    return found


async def search(topic, key, sort="relevance"):
    from mcp import ClientSession
    from mcp.client.streamable_http import streamable_http_client
    from mcp.shared._httpx_utils import create_mcp_http_client

    async with create_mcp_http_client(headers={"Authorization": key}) as hc, \
            streamable_http_client(MCP_URL, http_client=hc) as streams:
        async with ClientSession(streams[0], streams[1]) as s:
            await s.initialize()
            res = await s.call_tool("reddit", build_args(topic, sort),
                                    read_timeout_seconds=180)
            content = [c.model_dump() for c in res.content]
            data = parse_result(content)
            if getattr(res, "is_error", False):
                sys.exit(f"reddit tool error: {data.get('text') or data}")
            return data


def main(argv=None):
    p = argparse.ArgumentParser(description="Search Reddit via Desearch MCP")
    p.add_argument("topic")
    p.add_argument("--sort", default="relevance", choices=["relevance", "new", "top", "comment_count"])
    p.add_argument("--links-only", action="store_true", help="print only the title and link of each post")
    p.add_argument("--raw", help="save the full JSON response to this file")
    a = p.parse_args(argv)
    key = os.environ.get("DESEARCH_API_KEY")
    if not key:
        sys.exit("Set DESEARCH_API_KEY (get one at console.desearch.ai)")
    data = asyncio.run(search(a.topic, key, a.sort))
    if a.raw:
        with open(a.raw, "w") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
    posts = reddit_posts(data)
    for i, r in enumerate(posts, 1):
        if a.links_only:
            print(f"{i}. {r['title']}\n   {r['link']}")
        else:
            print(f"{i}. {r['title']}\n   r/{r['subreddit']} | {r['date']} | {r['comments']} comments\n   {r['link']}")
    if not posts:
        print("No Reddit posts came back for this topic.")


if __name__ == "__main__":
    main()
