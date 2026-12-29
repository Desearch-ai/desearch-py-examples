"""Group YouTube titles by angle and suggest questions to investigate."""
import argparse
import datetime as dt
import json
import os
import re
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import requests

ANGLES = {
    "Walkthrough": (r"how to|tutorial|step by step|guide", "What does the process look like from start to finish?"),
    "Comparison": (r"vs|versus|comparison|compare", "How do the common options compare in the same test?"),
    "Cost": (r"cost|budget|price|cheap", "What does it cost to get started?"),
    "Troubleshooting": (r"mistakes?|fix|avoid|troubleshoot", "Which mistakes can a beginner avoid?"),
}


def search_videos(question, count, key):
    response = requests.post(
        "https://api.desearch.ai/search",
        headers={"Authorization": key},
        json={"query": question, "include_domains": ["youtube.com"], "count": count},
        timeout=120,
    )
    response.raise_for_status()
    data = response.json()
    return data["results"], data.get("cost_usd")


def videos_from(results):
    videos = {}
    for item in results:
        url = urlsplit(item["url"])
        host = url.hostname or ""
        if host != "youtube.com" and not host.endswith(".youtube.com"):
            continue
        if url.path == "/watch":
            video_id = parse_qs(url.query).get("v", [""])[0]
        elif url.path.startswith(("/shorts/", "/embed/", "/live/")):
            video_id = url.path.split("/")[2]
        else:
            continue
        if re.fullmatch(r"[A-Za-z0-9_-]{11}", video_id):
            title = " ".join((item.get("title") or "").split())
            videos.setdefault(f"https://www.youtube.com/watch?v={video_id}", title)
    return videos


def render(question, videos, links_only):
    lines = [f"# {question}", ""]
    if not videos:
        return "\n".join(lines + ["No video links found. Try a broader query."])
    covered = set()
    for url, title in videos.items():
        tags = [name for name, (pattern, _) in ANGLES.items()
                if re.search(rf"\b(?:{pattern})\b", title, re.I)]
        covered.update(tags)
        label = "" if links_only else f" ({', '.join(tags) or 'Review manually'})"
        lines.append(f"- {title or 'Untitled video'}{label} <{url}>")
    if not links_only and any(videos.values()):
        lines.extend(["", "## Questions to check", "",
                      "These angles had no matching title words in this sample. Check the videos before deciding.", ""])
        for name, (_, prompt) in ANGLES.items():
            if name not in covered:
                lines.append(f"- {name}: {prompt}")
        if len(covered) == len(ANGLES):
            lines.append("Every angle matched. Try a narrower topic.")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("question", nargs="*")
    parser.add_argument("--links-only", action="store_true")
    parser.add_argument("--count", type=int, choices=(10, 15, 20), default=10)
    parser.add_argument("--out-dir", type=Path, default=Path("angles-out"))
    parser.add_argument("--raw-dir", type=Path, help="Save the query and results for offline replay")
    parser.add_argument("--replay", type=Path, help="Read a saved JSON file")
    args = parser.parse_args()
    tag = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    if args.replay:
        saved = json.loads(args.replay.read_text())
        question, results = saved["question"], saved["results"]
    else:
        question = " ".join(args.question).strip()
        if not question or not os.getenv("DESEARCH_API_KEY"):
            parser.error("Set DESEARCH_API_KEY and supply a topic")
        results, cost = search_videos(question, args.count, os.environ["DESEARCH_API_KEY"])
        print(f"Search cost (USD): {cost if cost is not None else 'unavailable'}")
        if args.raw_dir:
            args.raw_dir.mkdir(parents=True, exist_ok=True)
            (args.raw_dir / f"{tag}.json").write_text(json.dumps({"question": question, "results": results}))
    videos = videos_from(results)
    args.out_dir.mkdir(parents=True, exist_ok=True)
    report = args.out_dir / f"{tag}.md"
    report.write_text(render(question, videos, args.links_only) + "\n")
    print(f"{len(results)} results, {len(videos)} unique videos. Wrote {report}")


if __name__ == "__main__":
    main()
