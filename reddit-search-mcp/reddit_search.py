"""Search Reddit through the hosted Desearch MCP `search-api` tool.

Made by Desearch, https://desearch.ai
Use a domain filter to find pages from Reddit through the Desearch web index.
"""
import argparse
import asyncio
import json
import os
import sys
from urllib.parse import urlsplit

MCP_URL = "https://mcp.desearch.ai/mcp"


def build_args(topic, summary=True):
    """Arguments for web search restricted to Reddit."""
    if not topic or not topic.strip():
        raise ValueError("topic is empty")
    return {"query": topic.strip(), "include_domains": ["reddit.com"], "summary": summary, "count": 10}


def parse_result(content):
    """Turn MCP text content into a dict (links, summary, cost)."""
    for item in content:
        text = item.get("text") if isinstance(item, dict) else getattr(item, "text", None)
        if text:
            try:
                return json.loads(text)
            except ValueError:
                return {"text": text}
    return {}


def reddit_links(data):
    """Collect reddit.com links from the response, wherever the API put them."""
    found = []
    for row in data.get("results") or []:
        if not isinstance(row, dict):
            continue
        link = row.get("url")
        if not isinstance(link, str):
            continue
        try:
            parsed = urlsplit(link)
        except ValueError:
            continue
        host = parsed.hostname or ""
        if parsed.scheme not in ("http", "https") or (host != "reddit.com" and not host.endswith(".reddit.com")):
            continue
        title = row.get("title") or ""
        if title.strip() == "Welcome to Reddit":
            title = "(title hidden by Reddit login page)"
        found.append({"title": title, "link": link})
    return found


async def search(topic, key, summary=True):
    from mcp import ClientSession
    from mcp.client.streamable_http import streamable_http_client
    from mcp.shared._httpx_utils import create_mcp_http_client

    async with create_mcp_http_client(headers={"Authorization": key}) as hc, \
            streamable_http_client(MCP_URL, http_client=hc) as streams:
        async with ClientSession(streams[0], streams[1]) as s:
            await s.initialize()
            res = await s.call_tool("search-api", build_args(topic, summary),
                                    read_timeout_seconds=180)
            content = [c.model_dump() for c in res.content]
            return parse_result(content)


def main(argv=None):
    p = argparse.ArgumentParser(description="Search Reddit via Desearch MCP")
    p.add_argument("topic")
    p.add_argument("--links-only", action="store_true")
    p.add_argument("--raw", help="save the full JSON response to this file")
    a = p.parse_args(argv)
    key = os.environ.get("DESEARCH_API_KEY")
    if not key:
        sys.exit("Set DESEARCH_API_KEY (get one at console.desearch.ai)")
    data = asyncio.run(search(a.topic, key, summary=not a.links_only))
    if a.raw:
        with open(a.raw, "w") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
    for i, r in enumerate(reddit_links(data), 1):
        print(f"{i}. {r['title']}\n   {r['link']}")
    summary = data.get("summary")
    if isinstance(summary, dict) and summary.get("text"):
        print("\nSummary:\n" + summary["text"])
        for citation in summary.get("citations", []):
            print(f"[{citation['index']}] {citation['url']}")
    meta = data.get("meta")
    notices = meta.get("notices") if isinstance(meta, dict) else None
    if isinstance(notices, list):
        for notice in notices:
            if isinstance(notice, str) and notice.strip():
                print(f"Notice: {notice}")
    if "cost_usd" in data:
        print(f"\nCost: ${data['cost_usd']}")


if __name__ == "__main__":
    main()
