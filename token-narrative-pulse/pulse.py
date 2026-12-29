#!/usr/bin/env python3
"""Token Narrative Pulse: a daily X + Reddit chatter report for a token watchlist, built on the Desearch API.

Made by Desearch (https://desearch.ai)

Usage:
    export DESEARCH_API_KEY=...        # your key from console.desearch.ai
    python pulse.py                    # default watchlist
    python pulse.py --out output
"""
import argparse, datetime as dt, json, os, re, sys, time
from email.utils import parsedate_to_datetime
from urllib.parse import urlsplit

import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import requests

# token label -> (X search query, regex used to tag a post as mentioning that token)
WATCHLIST = {
    "TAO": ("$TAO", r"\$tao\b"),
    "Bittensor": ("Bittensor", r"bittensor"),
    "Desearch (SN22)": ("Desearch", r"desearch|\bsn22\b|subnet 22"),
}
URL_RE = re.compile(r"https?://[^\s\)\]]+")


def parse_ts(s):
    """Accept both ISO and RFC dates."""
    if not s:
        return None
    try:
        return dt.datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        pass
    try:
        return dt.datetime.strptime(s, "%a %b %d %H:%M:%S %z %Y")
    except ValueError:
        try:
            return parsedate_to_datetime(s)
        except Exception:
            return None


def tone(text):
    words = set(re.findall(r"[a-z]+", URL_RE.sub("", text).lower()))
    bull = bool(words & {"bullish", "bull", "bulls"})
    bear = bool(words & {"bearish", "bear", "bears"})
    return "both" if bull and bear else "bull" if bull else "bear" if bear else "unmarked"


def collect(outdir):
    now = dt.datetime.now(dt.timezone.utc)
    since = now - dt.timedelta(hours=24)
    costs, x_raw = [], {}

    def record(response, label):
        response.raise_for_status()
        data = response.json()
        cost = data.get("cost_usd") if isinstance(data, dict) else response.headers.get("X-Desearch-Cost-Usd")
        units = data.get("usage_count") if isinstance(data, dict) else response.headers.get("X-Desearch-Usage-Count")
        costs.append({"call": label, "latency_s": response.elapsed.total_seconds(),
                      "status": response.status_code,
                      "cost_usd": float(cost) if cost is not None else None,
                      "usage_count": units})
        print(label, response.status_code, flush=True)
        return data

    with requests.Session() as session:
        session.headers["Authorization"] = os.environ["DESEARCH_API_KEY"]
        for label, (query, _) in WATCHLIST.items():
            for sort in ("Top", "Latest"):
                response = session.get(
                    "https://api.desearch.ai/twitter",
                    params={"query": query, "sort": sort, "start_date": since.date().isoformat()},
                    timeout=120,
                )
                x_raw[f"{label}|{sort}"] = record(response, f"X Search {label} {sort}")
        terms = " OR ".join(q for q, _ in WATCHLIST.values())
        response = session.post(
            "https://api.desearch.ai/search",
            json={"query": terms, "include_domains": ["reddit.com"]},
            timeout=120,
        )
        reddit = record(response, "Search reddit.com")["results"]
    with open(os.path.join(outdir, f"raw-{now:%Y-%m-%d}.json"), "w") as out:
        json.dump({"generated_utc": now.isoformat(), "x": x_raw, "reddit": reddit, "costs": costs}, out)
    return now, since, x_raw, reddit, costs


def analyse(now, since, x_raw, reddit_results, costs, outdir):
    day = dt.datetime.now().strftime("%Y-%m-%d")
    rows, seen = [], {}
    for key, items in x_raw.items():
        label, sort = key.split("|")
        for t in items:
            tid = str(t.get("id"))
            if tid in seen:
                seen[tid]["found_by"] += f";{key}"
                continue
            u = t.get("user") or {}
            ts = parse_ts(t.get("created_at"))
            r = {
                "id": tid, "url": t.get("url"), "created_utc": ts.isoformat() if ts else None,
                "author": u.get("username"), "followers": u.get("followers_count"),
                "author_created": u.get("created_at"), "lang": t.get("lang"),
                "likes": t.get("like_count"), "retweets": t.get("retweet_count"),
                "replies": t.get("reply_count"), "quotes": t.get("quote_count"),
                "views": t.get("view_count"), "bookmarks": t.get("bookmark_count"),
                "is_retweet": t.get("is_retweet"), "text": (t.get("text") or "").replace("\r", " "),
                "found_by": key, "_ts": ts,
            }
            seen[tid] = r
            rows.append(r)
    if not rows:
        print("No X posts returned. Check the saved results or try a broader watchlist.")
        return
    df = pd.DataFrame(rows)
    total_returned = sum(len(v) for v in x_raw.values())
    eng_cols = ["likes", "retweets", "replies", "quotes"]
    for c in eng_cols + ["views", "bookmarks", "followers"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    missing_eng = int(df[eng_cols].isna().any(axis=1).sum())
    df[eng_cols] = df[eng_cols].fillna(0)
    df["engagement"] = df["likes"].fillna(0) + 2 * df["retweets"].fillna(0) + df["replies"].fillna(0) + df["quotes"].fillna(0)
    df["in_window"] = df["_ts"].apply(lambda x: pd.notna(x) and since <= x <= now)
    out_of_window = df[~df["in_window"]]
    d = df[df["in_window"]].copy()
    for label, (_, rx) in WATCHLIST.items():
        d[label] = d["text"].str.contains(rx, case=False, regex=True)
    mentions = {label: int(d[label].sum()) for label in WATCHLIST}
    authors = {label: int(d.loc[d[label], "author"].nunique()) for label in WATCHLIST}
    d["tone"] = d["text"].map(tone)
    # spam / dedup heuristics
    d["norm"] = d["text"].str.lower().str.replace(URL_RE, "", regex=True).str.replace(r"[^a-z0-9$ ]", "", regex=True).str.split().str.join(" ")
    dup_groups = d[d.duplicated("norm", keep=False) & (d["norm"].str.len() > 20)].groupby("norm")
    per_author = d["author"].value_counts()
    heavy = per_author[per_author >= 3]
    d["cashtags"] = d["text"].str.count(r"\$[A-Za-z]{2,10}\b")
    cashtag_spam = d[d["cashtags"] >= 5]
    low_follower = d[(d["followers"] < 50) & (d["engagement"] == 0)]
    # template bots: different authors, same closing 30 characters (e.g. an identical cashtag list)
    d["tail"] = d["text"].str.replace(URL_RE, "", regex=True).str.strip().str[-30:]
    tails = d[d["tail"].str.len() >= 20].groupby("tail")["author"].nunique()
    template_tails = tails[tails >= 2].index
    templ = d[d["tail"].isin(template_tails)]
    d["spam_flag"] = (d["norm"].isin(dup_groups.groups.keys()) | d["author"].isin(heavy.index)
                      | (d["cashtags"] >= 5) | d["tail"].isin(template_tails))
    top5 = d.sort_values("engagement", ascending=False).head(5)
    lang_mix = d["lang"].fillna("unknown").value_counts()
    d["hour"] = d["_ts"].apply(lambda x: x.replace(minute=0, second=0, microsecond=0))

    # CSV
    csv_path = os.path.join(outdir, f"posts-{day}.csv")
    d.drop(columns=["_ts", "norm", "hour", "tail"]).to_csv(csv_path, index=False)

    # chart
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(13, 4.5))
    a1.bar(list(mentions), list(mentions.values()), color="#2b4fd8")
    a1.set_title("Mentions per token (X, last 24h, deduped)")
    a1.tick_params(axis="x", rotation=15)
    hours = pd.date_range(since.replace(minute=0, second=0, microsecond=0), now, freq="h")
    for label in WATCHLIST:
        s = d[d[label]].groupby("hour").size().reindex(hours, fill_value=0)
        a2.plot(s.index, s.values, marker=".", label=label)
    a2.set_title("Mentions per hour (UTC), sample-based")
    a2.legend(fontsize=8)
    fig.autofmt_xdate()
    fig.tight_layout()
    png_path = os.path.join(outdir, f"mentions-{day}.png")
    fig.savefig(png_path, dpi=110)

    reddit = []
    for it in reddit_results:
        try:
            host = urlsplit(it.get("url") or "").hostname or ""
        except ValueError:
            continue
        if host == "reddit.com" or host.endswith(".reddit.com"):
            reddit.append(it)

    spend = sum(c["cost_usd"] or 0 for c in costs)
    L = []
    L.append(f"# Token Narrative Pulse, {day}\n")
    L.append("Made by Desearch ([desearch.ai](https://desearch.ai))\n")
    L.append(f"Window: {since:%Y-%m-%d %H:%M} to {now:%Y-%m-%d %H:%M} UTC. Sources: Desearch API (X Search and Search limited to reddit.com).\n")
    L.append("## Mentions (X, deduplicated, inside the 24h window)\n")
    L.append("| Token | Mentions | Unique authors |\n|---|---|---|")
    for label in WATCHLIST:
        L.append(f"| {label} | {mentions[label]} | {authors[label]} |")
    L.append(f"\nPosts returned: {total_returned}; unique: {len(df)}; inside window: {len(d)}; outside window (dropped): {len(out_of_window)}; posts missing an engagement field: {missing_eng}.\n")
    L.append(f"![mentions](mentions-{day}.png)\n")
    L.append("These are counts inside a sample (first page of Top and Latest per query), not total X volume. "
             "Latest returns the newest posts, so the last hours look busier in the hourly chart.\n")
    L.append("## Top 5 posts by engagement\n")
    L.append("Engagement = likes + 2 x reposts + replies + quotes.\n")
    L.append("| # | Author | Likes | Reposts | Replies | Views | Posted (UTC) | Post |\n|---|---|---|---|---|---|---|---|")
    for i, r in enumerate(top5.itertuples(), 1):
        txt = re.sub(r"\s+", " ", r.text)[:110].replace("|", "/")
        L.append(f"| {i} | @{r.author} | {int(r.likes or 0)} | {int(r.retweets or 0)} | {int(r.replies or 0)} | {int(r.views) if pd.notna(r.views) else '-'} | {r._asdict()['created_utc'][:16]} | [{txt}]({r.url}) |")
    L.append("\n## Spam and duplicate check\n")
    L.append(f"- Identical-text groups (after stripping links/punctuation): {dup_groups.ngroups}")
    for norm, g in list(dup_groups)[:5]:
        L.append(f"  - {len(g)} posts by {', '.join('@' + a for a in g['author'].unique()[:5])}: \"{norm[:80]}\"")
    L.append(f"- Authors with 3+ posts in the sample: {', '.join(f'@{a} ({n})' for a, n in heavy.items()) or 'none'}")
    L.append(f"- Template groups (2+ authors, same closing text): {len(template_tails)} groups, {len(templ)} posts")
    for tail in list(template_tails)[:5]:
        g = templ[templ["tail"] == tail]
        L.append(f"  - {len(g)} posts by {', '.join('@' + a for a in g['author'].unique()[:6])}: \"...{tail.strip()}\"")
    L.append(f"- Cashtag-stuffed posts (5+ cashtags): {len(cashtag_spam)}")
    L.append(f"- Zero-engagement posts from accounts under 50 followers: {len(low_follower)}")
    L.append(f"- Posts flagged by any rule: {int(d['spam_flag'].sum())} of {len(d)}\n")
    L.append("## Language mix\n")
    L.append(", ".join(f"{k}: {v}" for k, v in lang_mix.items()) + "\n")
    L.append("## Tone words in sampled X posts\n")
    L.append("Keyword matches can miss context, sarcasm and negation. Check the linked posts.\n")
    for label in ("bull", "bear", "both", "unmarked"):
        L.append(f"- {label}: {(d['tone'] == label).sum()}")
    L.append("\n## Reddit links from Search\n")
    L.append(f"Results returned: {len(reddit_results)}; kept from reddit.com or its subdomains: {len(reddit)}.\n")
    L.append("> Note: Check dates separately. The X time window does not apply to these links.\n")
    for it in reddit[:10]:
        L.append(f"- [{(it.get('title') or '').strip()[:90]}]({it.get('url')})")
    L.append("")
    L.append("## Cost and latency per call\n")
    L.append("| Call | Latency (s) | Reported cost (USD) | Usage units | Error |\n|---|---|---|---|---|")
    for c in costs:
        L.append(f"| {c['call']} | {c['latency_s']} | {c['cost_usd']} | {c['usage_count']} | {c.get('error') or ''} |")
    L.append(f"\n**Reported cost this run: ${spend:.4f}**\n")
    rep_path = os.path.join(outdir, f"report-{day}.md")
    open(rep_path, "w").write("\n".join(L))
    pd.DataFrame(costs).to_csv(os.path.join(outdir, f"costs-{day}.csv"), index=False)
    print(f"\nWrote {rep_path}\n      {csv_path}\n      {png_path}\nReported cost: ${spend:.4f}")
    return spend


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default="output", help="output folder (default ./output)")
    ap.add_argument("--from-raw", help="re-analyse a saved raw-YYYY-MM-DD.json without calling the API")
    a = ap.parse_args()
    if a.from_raw:
        r = json.load(open(a.from_raw))
        now = dt.datetime.fromisoformat(r["generated_utc"])
        os.makedirs(a.out, exist_ok=True)
        analyse(now, now - dt.timedelta(hours=24), r["x"], r.get("reddit", []), r.get("costs", []), a.out)
        return
    if not os.environ.get("DESEARCH_API_KEY"):
        sys.exit("Set DESEARCH_API_KEY (get one at https://console.desearch.ai)")
    os.makedirs(a.out, exist_ok=True)
    now, since, x_raw, reddit_results, costs = collect(a.out)
    analyse(now, since, x_raw, reddit_results, costs, a.out)


if __name__ == "__main__":
    main()
