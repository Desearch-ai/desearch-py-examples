"""Find candidate URLs, then read each notice through the Desearch API."""
import json
import os
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from .discovery import candidate, listing_links
from .notices import EXCLUDED, open_notices, parse_notice

PUBLIC = Path(__file__).resolve().parents[1] / "public"
STATES = json.loads((PUBLIC / "states.json").read_text(encoding="utf-8"))
MAX_EXTRACTS = 12
LOOKBACK_DAYS = 60
BASE_URL = "https://api.desearch.ai"


def request(key, route, params, method="GET"):
    headers = {"Authorization": key, "User-Agent": "desearch-py-examples/government-bid-finder"}
    url = BASE_URL + route
    data = None
    if method == "POST":
        data = json.dumps(params).encode()
        headers["Content-Type"] = "application/json"
    else:
        url += "?" + urlencode(params)
    try:
        with urlopen(Request(url, data, headers, method=method), timeout=18) as response:
            return response.status, dict(response.headers.items()), response.read().decode("utf-8", "replace")
    except HTTPError as exc:
        with exc:
            return exc.code, dict(exc.headers.items()), exc.read().decode("utf-8", "replace")
    except (URLError, OSError):
        return 503, {}, ""


def json_body(text):
    try:
        return json.loads(text, parse_float=Decimal)
    except ValueError:
        return None


def cost(headers, body):
    headers = {name.lower(): value for name, value in headers.items()}
    value = headers.get("x-desearch-cost-usd")
    if value is None and isinstance(body, dict):
        value = body.get("cost_usd")
    try:
        amount = Decimal(str(value))
        if amount.is_finite() and amount >= 0:
            return amount
    except InvalidOperation:
        pass
    return None


def post_links(posts):
    for post in posts:
        entities = (post.get("entities") or {}) if isinstance(post, dict) else {}
        for link in entities.get("urls") or []:
            if isinstance(link, dict):
                yield link.get("expanded_url") or link.get("url")


def candidate_notices(web_results, posts, work, state, record):
    candidates = {}
    for result in web_results:
        if not isinstance(result, dict):
            continue
        url, title = result.get("url"), result.get("title") or ""
        context = " ".join(item for item in (result.get("highlights") or []) if isinstance(item, str))
        item, reason = candidate(url, title, context, work, state, STATES)
        if item and item.url not in candidates:
            candidates[item.url] = item
        else:
            record(url, reason or "duplicate search result")
    social = []
    for url in post_links(posts):
        item, reason = candidate(url, "", "", work, state, STATES)
        if item and item.url not in candidates and not any(entry.url == item.url for entry in social):
            if len(social) < 2:
                social.append(item)
            else:
                record(url, "X candidate limit")
        else:
            record(url, reason or "duplicate search result")
    return sorted(candidates.values(), key=lambda item: item.rank, reverse=True), social


def extract_batch(pool, transport, key, batch):
    def extract(item):
        return transport(key, "/web/extract", {"url": item.url, "format": "markdown" if item.listing else "text"})

    return zip(batch, pool.map(extract, batch))


def find_bids(work, state="", *, transport=request, now=None, key=None, audit=None):
    if not isinstance(work, str) or not isinstance(state, str):
        return 400, {"error": "Enter a kind of work and choose a US state or Any US state."}
    work = " ".join(work.split())
    if not work or len(work) > 100 or not any(char.isalnum() for char in work):
        return 400, {"error": "Enter a kind of work using 1 to 100 characters."}
    if state and state not in STATES:
        return 400, {"error": "Choose a US state or Any US state."}
    key = key if key is not None else os.environ.get("DESEARCH_API_KEY")
    if not key:
        return 503, {"error": "Set DESEARCH_API_KEY on the server to run a search."}
    now = now or datetime.now(timezone.utc)
    start = (now.date() - timedelta(days=LOOKBACK_DAYS)).isoformat()
    location = STATES[state]["name"] if state else "US state and local government"
    term = work.replace('"', "")
    web_location = f'"{location}"' if state else 'city county public agency'
    web_query = f'"{term}" {web_location} ("invitation to bid" OR "request for proposals" OR solicitation OR bids)'
    x_location = f' "{location}"' if state else ""
    x_query = f'"{term}" (RFP OR "invitation to bid" OR "bid opportunity"){x_location} filter:links'

    def record(url, reason):
        if audit and isinstance(url, str):
            audit(url, reason)

    with ThreadPoolExecutor(max_workers=MAX_EXTRACTS) as pool:
        web_call = pool.submit(transport, key, "/search", {
            "query": web_query, "start_date": start, "count": 20, "highlights": True,
            "exclude_domains": EXCLUDED,
        }, "POST")
        x_call = pool.submit(transport, key, "/twitter", {
            "query": x_query, "sort": "Latest", "start_date": start, "count": 20,
        })
        web_status, web_headers, web_text = web_call.result()
        x_status, x_headers, x_text = x_call.result()
        for status in (web_status, x_status):
            if status in (401, 402):
                return 502, {"error": "Desearch rejected the API key or its balance.", "upstream_status": status}
        web = json_body(web_text) if web_status == 200 else None
        posts = json_body(x_text) if x_status == 200 else None
        results = web.get("results") if isinstance(web, dict) else None
        if not isinstance(results, list) and not isinstance(posts, list):
            return 502, {"error": "Desearch search is unavailable. Try again shortly."}
        partial = not isinstance(results, list) or not isinstance(posts, list)
        costs = [cost(web_headers, web), cost(x_headers, posts)]
        remaining, social = candidate_notices(
            results if isinstance(results, list) else [], posts if isinstance(posts, list) else [], work, state, record,
        )
        slots = MAX_EXTRACTS - len(social)
        first = remaining[:slots]
        if any(item.listing for item in first):
            first = first[:min(slots, 8)]
            # Keep room for follow-up URLs and give one well-ranked listing a chance to supply them.
            if not any(item.listing for item in first):
                listing = next(item for item in remaining[len(first):slots] if item.listing)
                first[-1] = listing
        seen = {item.url for item in first + social}
        remaining = {item.url: item for item in remaining if item.url not in seen}
        found = []
        unreadable = 0
        attempted = 0
        batch = first + social
        while batch:
            for item, (status, headers, body) in extract_batch(pool, transport, key, batch):
                attempted += 1
                costs.append(cost(headers, None))
                if status in (401, 402):
                    return 502, {"error": "Desearch rejected the API key or its balance.", "upstream_status": status}
                if status != 200 or not body.strip():
                    unreadable += 1
                    record(item.url, f"extract HTTP {status}" if status != 200 else "empty extract")
                elif item.listing:
                    links = 0
                    for url, title in listing_links(item.url, body):
                        linked, reason = candidate(url, title, "", work, state, STATES, linked_from=item.url)
                        if linked and linked.url not in seen:
                            linked.rank += 4
                            if linked.url not in remaining or linked.rank > remaining[linked.url].rank:
                                remaining[linked.url] = linked
                            links += 1
                        else:
                            record(url, reason or "notice link already attempted")
                    record(item.url, f"listing supplied {links} candidate notice links")
                elif notice := parse_notice(item.url, body, item.title, work, state, STATES,
                                            rejected=lambda reason, url=item.url: record(url, reason)):
                    found.append(notice)
            batch = sorted(remaining.values(), key=lambda item: item.rank, reverse=True)[:MAX_EXTRACTS - attempted]
            for item in batch:
                seen.add(item.url)
                del remaining[item.url]
        for url in remaining:
            record(url, "ranked below the extract budget")
    rows = []
    selected = open_notices(found, now)
    for notice in found:
        reason = "open result"
        if notice not in selected:
            reason = ("notice is closed" if notice.closed else "submission deadline passed"
                      if notice.deadline.instant < now else "duplicate or superseded notice")
        record(notice.url, reason)
    for notice in selected:
        rows.append({
            "url": notice.url, "title": notice.title, "agency": notice.agency,
            "number": notice.number or "not stated", "due": notice.deadline.text,
            "due_date": notice.deadline.day.isoformat(),
            "addenda": "Revised deadline stated in notice" if notice.changed else "Check addenda",
            "meeting": notice.meeting or "not stated", "scope": notice.scope or "not stated",
            "contact": notice.contact or "not stated",
        })
    return 200, {
        "rows": rows, "location": location, "start_date": start, "end_date": now.date().isoformat(),
        "extracts_attempted": attempted, "extracts_unreadable": unreadable,
        "partial_search": partial,
        "cost_usd": str(sum(costs)) if all(value is not None for value in costs) else None,
    }
