#!/usr/bin/env python3
"""Write a morning digest from Desearch Search and X Search."""
import argparse
import asyncio
import datetime as dt
import json
import os
import re
import sys
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

import requests
import yaml

BASE = "https://api.desearch.ai"


def now_local() -> str:
    return dt.datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S %z")


def slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def norm_url(u: str) -> str:
    """Normalise a URL for duplicate detection (drop query/fragment, trailing slash, x/twitter host)."""
    try:
        p = urlsplit(u.strip())
    except ValueError:
        return u
    host = p.netloc.lower().removeprefix("www.")
    if host in ("twitter.com", "mobile.twitter.com"):
        host = "x.com"
    # keep the query (Hacker News ids live in ?id=), drop tracking params and fragment
    q = "&".join(x for x in p.query.split("&") if x and not x.startswith(("utm_", "s=", "t=")))
    return urlunsplit(("https", host, p.path.rstrip("/"), q, ""))


def build_payload(topic, count, now):
    start = now - dt.timedelta(days=1)
    web = {"query": topic, "count": count, "summary": True,
           "start_date": start.date().isoformat(), "end_date": now.date().isoformat()}
    posts = {"query": topic, "sort": "Latest",
             "start_date": start.isoformat(timespec="seconds"),
             "end_date": now.isoformat(timespec="seconds")}
    return {"web": web, "posts": posts}


def call_http(payload, api_key, timeout):
    headers = {"Authorization": api_key}
    web = requests.post(BASE + "/search", json=payload["web"], headers=headers, timeout=timeout)
    web.raise_for_status()
    posts = requests.get(BASE + "/twitter", params=payload["posts"], headers=headers, timeout=timeout)
    posts.raise_for_status()
    return {"web": web.json(), "posts": posts.json(),
            "status": [web.status_code, posts.status_code],
            "costs": [r.headers.get("X-Desearch-Cost-Usd") for r in (web, posts)]}


def call_sdk(payload, api_key, timeout):
    from desearch_py import Desearch

    async def fetch():
        async with Desearch(api_key=api_key) as client:
            web = await client.search_api(**payload["web"], include_metadata=True)
            posts = await client.x_search(**payload["posts"], include_metadata=True)
            return {"web": web.model_dump(mode="json")["data"],
                    "posts": posts.model_dump(mode="json")["data"],
                    "costs": [web.metadata.cost_usd, posts.metadata.cost_usd]}

    async def run():
        return await asyncio.wait_for(fetch(), timeout=timeout)

    return asyncio.run(run())


def topic_section(topic, resp, max_links):
    web, posts = resp["web"], resp["posts"]
    if isinstance(posts, dict):
        posts = posts.get("data") or posts.get("tweets") or []
    results = web["results"]
    urls = {r["url"] for r in results}
    summary = web.get("summary") or {}
    citations = {str(c["index"]): c["url"] for c in summary.get("citations") or [] if c.get("url") in urls}
    lines = [f"## {topic}", "", "### Web coverage", ""]
    text = summary.get("text") or ""
    lines.append(text or "No summary returned.")
    refs = re.findall(r"\[([\d, ]+)\]", text)
    for n in dict.fromkeys(i.strip() for group in refs for i in group.split(",")):
        lines.append(f"- Source {n}: {citations.get(n, 'unavailable')}")
    stats = {}
    for title, items in (("Web pages", results), ("X posts", posts)):
        lines.extend(["", f"### {title}", ""])
        seen = set()
        for item in items:
            url = item.get("url") or ""
            if not url.startswith(("https://", "http://")) or norm_url(url) in seen:
                continue
            if len(seen) >= max_links:
                break
            seen.add(norm_url(url))
            label = " ".join((item.get("title") or item.get("text") or url).split())
            label = label.replace("[", r"\[").replace("]", r"\]")
            date = item.get("published_date") or item.get("created_at") or "date unknown"
            lines.append(f"- [{label}](<{url}>) ({date})")
        if not seen:
            lines.append("No links returned.")
        stats[title] = len(seen)
    return "\n".join(lines) + "\n", stats


def send_telegram(text: str) -> None:
    token, chat = os.environ.get("TELEGRAM_BOT_TOKEN"), os.environ.get("TELEGRAM_CHAT_ID")
    if not token or not chat:
        print("[telegram] TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID not set, skipping.", file=sys.stderr)
        return
    # Telegram limit is 4096 chars per message; send in chunks, plain text to avoid Markdown parse errors.
    for i in range(0, len(text), 4000):
        r = requests.post(f"https://api.telegram.org/bot{token}/sendMessage",
                          data={"chat_id": chat, "text": text[i:i + 4000],
                                "disable_web_page_preview": "true"}, timeout=30)
        print(f"[telegram] chunk {i // 4000 + 1}: HTTP {r.status_code}", file=sys.stderr)


def redact(obj, secret: str):
    s = json.dumps(obj, ensure_ascii=False, indent=2, default=str)
    return s.replace(secret, "<REDACTED>") if secret else s


def main() -> int:
    ap = argparse.ArgumentParser(description="Morning Topic Brief (Search and X Search)")
    ap.add_argument("--config", default="topics.yaml")
    ap.add_argument("--out", default=None, help="digest output path (default: digests/brief-YYYY-MM-DD.md)")
    ap.add_argument("--sdk", action="store_true", help="use the official desearch-py SDK instead of raw HTTP")
    ap.add_argument("--evidence-dir", default=None, help="save raw request/response JSON here (key redacted)")
    ap.add_argument("--timeout", type=int, default=120)
    ap.add_argument("--no-telegram", action="store_true")
    ap.add_argument("--replay", default=None, metavar="PREFIX",
                    help="re-render from saved evidence files PREFIX-<topic>.json instead of calling the API (no cost)")
    args = ap.parse_args()

    api_key = os.environ.get("DESEARCH_API_KEY", "").strip()
    if not api_key and not args.replay:
        print("DESEARCH_API_KEY is not set.", file=sys.stderr)
        return 2
    cfg = yaml.safe_load(Path(args.config).read_text())
    topics = cfg["topics"]
    caller = call_sdk if args.sdk else call_http
    run_stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    ev = Path(args.evidence_dir) if args.evidence_dir else None
    if ev:
        ev.mkdir(parents=True, exist_ok=True)

    today = dt.date.today().isoformat()
    now = dt.datetime.now(dt.timezone.utc)
    parts = [f"# Morning Topic Brief, {today}", "",
             f"Generated {now_local()}. Web dates are UTC calendar days. X uses an exact time window.", ""]
    all_stats, costs = [], []
    prefix = f"{run_stamp}-{'sdk' if args.sdk else 'http'}"
    failed = False
    for topic in topics:
        payload = build_payload(topic, cfg.get("count", 10), now)
        if args.replay:
            record = json.loads(Path(f"{args.replay}-{slug(topic)}.json").read_text())
            resp, payload = record["response"], record["request"]
        else:
            try:
                resp = caller(payload, api_key, args.timeout)
            except Exception as exc:
                print(f"Request failed ({type(exc).__name__})", file=sys.stderr)
                parts.append(f"## {topic}\n\nRequest failed.\n")
                failed = True
                continue
            if ev:
                record = {"timestamp": now_local(), "request": payload, "response": resp}
                (ev / f"{prefix}-{slug(topic)}.json").write_text(redact(record, api_key))
        window = payload["posts"]
        parts.append(f"X window: {window['start_date']} to {window['end_date']}\n")
        section, stats = topic_section(topic, resp, int(cfg.get("max_links", 8)))
        parts.append(section)
        all_stats.append({"topic": topic, **stats})
        costs.extend(resp["costs"])

    complete = costs and not failed and all(x is not None for x in costs)
    cost_line = "$%.6f" % sum(map(float, costs)) if complete else "not fully reported"
    parts.append(f"Reported cost: {cost_line}\n")
    digest = "\n".join(parts)
    out = Path(args.out or f"digests/brief-{today}.md")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(digest)
    print(digest)
    if ev and not args.replay:
        (ev / f"{prefix}-stats.json").write_text(redact(all_stats, api_key))
    if not args.no_telegram and not failed:
        send_telegram(digest)
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
