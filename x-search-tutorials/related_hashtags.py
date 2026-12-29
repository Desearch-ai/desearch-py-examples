# Count the hashtags that appear together with #opensource on X.
# Needs DESEARCH_API_KEY in the environment and: pip install requests

import os
from collections import Counter

import requests

API_KEY = (
    os.environ["DESEARCH_API_KEY"]
)

def search_hashtag(hashtag, **filters):
    response = requests.get(
        "https://api.desearch.ai/twitter",
        headers={"Authorization": API_KEY},
        params={"query": hashtag, "sort": "Latest", "count": 100, **filters},
    )
    response.raise_for_status()
    return response.json()

posts = search_hashtag("#opensource", lang="en", min_likes=5)

related = Counter()
for post in posts:
    entities = post.get("entities") or {}
    tags = {tag["text"].lower() for tag in entities.get("hashtags") or []}
    related.update(tags - {"opensource"})

print(f"{len(posts)} posts")
for tag, count in related.most_common(10):
    print(f"#{tag}: {count}")
