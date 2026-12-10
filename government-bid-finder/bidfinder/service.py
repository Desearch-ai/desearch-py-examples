"""Find candidate URLs, then read each notice through the Desearch API."""
import calendar
import json
import os
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from .notices import EXCLUDED, official_url, open_notices, parse_notice

PUBLIC = Path(__file__).resolve().parents[1] / "public"
STATES = json.loads((PUBLIC / "states.json").read_text(encoding="utf-8"))
MAX_EXTRACTS = 8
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


def candidate_notices(web_results, posts):
    # Reserve up to two slots for X links while keeping the bulk of the budget for web.
    candidates = {}
    for result in web_results:
        url = official_url(result.get("url")) if isinstance(result, dict) else ""
        if url:
            candidates.setdefault(url, result.get("title") or "")
    social = {}
    for link in post_links(posts):
        url = official_url(link)
        if url and url not in candidates:
            social[url] = ""
    social_items = list(social.items())[:2]
    return list(candidates.items())[:MAX_EXTRACTS - len(social_items)] + social_items


def find_bids(work, state="", *, transport=request, now=None, key=None):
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
    next_month = now.date().replace(day=28) + timedelta(days=4)
    date_terms = f"{calendar.month_name[now.month]} {now.year} {calendar.month_name[next_month.month]} {next_month.year}"
    web_query = f'"{term}" {location if state else "city county state"} bid RFP closing date {date_terms} site:gov'
    x_location = f' "{location}"' if state else ""
    x_query = f'"{term}" (RFP OR "invitation to bid" OR "bid opportunity"){x_location} filter:links'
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
        candidates = candidate_notices(
            results if isinstance(results, list) else [], posts if isinstance(posts, list) else [],
        )
        extracts = pool.map(
            lambda item: transport(key, "/web/extract", {"url": item[0], "format": "text"}), candidates,
        )
        found = []
        unreadable = 0
        for (url, title_hint), (status, headers, body) in zip(candidates, extracts):
            costs.append(cost(headers, None))
            if status in (401, 402):
                return 502, {"error": "Desearch rejected the API key or its balance.", "upstream_status": status}
            if status != 200 or not body.strip():
                unreadable += 1
                continue
            notice = parse_notice(url, body, title_hint, work, state, STATES)
            if notice:
                found.append(notice)
    rows = []
    for notice in open_notices(found, now):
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
        "extracts_attempted": len(candidates), "extracts_unreadable": unreadable,
        "partial_search": partial,
        "cost_usd": str(sum(costs)) if all(value is not None for value in costs) else None,
    }
