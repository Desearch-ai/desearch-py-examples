# Find old X posts for a keyword: split a date range into windows and read every page.
# Needs DESEARCH_API_KEY in the environment and: pip install requests

import os
import time
from datetime import date, datetime, timedelta

import requests

API_KEY = os.environ["DESEARCH_API_KEY"]

def get_page(params, tries=8):
    for attempt in range(tries):
        response = requests.get(
            "https://api.desearch.ai/twitter",
            headers={"Authorization": API_KEY},
            params=params,
            timeout=60,
        )
        if response.status_code not in (429, 503) or attempt == tries - 1:
            break
        time.sleep(int(response.headers.get("Retry-After", 5)))
    response.raise_for_status()
    return response

def search_window(query, start, end):
    params = {
        "query": query,
        "start_date": start.isoformat(),
        "end_date": end.isoformat(),
        "sort": "Latest",
    }
    posts = []
    while True:
        response = get_page(params)
        posts.extend(response.json())
        cursor = response.headers.get("x-desearch-next-cursor")
        if not cursor:
            return posts
        params["cursor"] = cursor

def find_old_tweets(query, start, end, days_per_window=7):
    posts = {}
    window_start = start
    while window_start <= end:
        window_end = min(window_start + timedelta(days=days_per_window - 1), end)
        for post in search_window(query, window_start, window_end):
            posts[post["id"]] = post  # de-duplicate by post id
        window_start = window_end + timedelta(days=1)
    return list(posts.values())

def posted_at(post):
    # created_at looks like "Mon May 26 12:53:11 +0000 2025"
    return datetime.strptime(post["created_at"], "%a %b %d %H:%M:%S %z %Y")

tweets = find_old_tweets('"decentralized search"', date(2025, 1, 1), date(2025, 3, 31))
for post in sorted(tweets, key=posted_at):
    print(posted_at(post).date(), post["user"]["username"], post["text"][:80])
