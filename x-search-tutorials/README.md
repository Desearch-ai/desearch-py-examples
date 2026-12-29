# X Search Tutorial Snippets

Made by Desearch | https://desearch.ai/?utm_source=github&utm_medium=referral&utm_campaign=x-search-tutorials

The code blocks from three Desearch blog tutorials, one file per block, so you can run each one as shown in the post. Each file starts with a short comment; the rest is the block itself.

| File | Tutorial | What it does |
| --- | --- | --- |
| `old_tweets_one_request.sh` | [How to find old tweets by keyword](https://www.desearch.ai/blog/find-old-tweets-by-keyword?utm_source=github&utm_medium=referral&utm_campaign=x-search-tutorials) | One `GET /twitter` request for a keyword in January 2025 |
| `find_old_tweets.py` | same | Splits January to March 2025 into 7-day windows, reads every page of each window and prints the posts by date |
| `tweet_search_one_call.sh` | [How to build a tweet search web app](https://www.desearch.ai/blog/how-to-build-a-tweet-search-web-app?utm_source=github&utm_medium=referral&utm_campaign=x-search-tutorials) | One `GET /twitter` call with sort, count and language |
| `hashtag_search.sh` | [How to search hashtags on X](https://www.desearch.ai/blog/search-hashtags-on-x?utm_source=github&utm_medium=referral&utm_campaign=x-search-tutorials) | Latest English posts with `#opensource` |
| `related_hashtags.py` | same | Counts the hashtags that appear together with `#opensource` |
| `trends_united_states.sh` | same | Topics trending on X in the United States (`GET /twitter/trends`) |

The full web app from the second tutorial is in [`tweet-search-web-app`](../tweet-search-web-app/).

## Run

```bash
export DESEARCH_API_KEY=your_key
bash old_tweets_one_request.sh
python3 -m pip install requests
python3 find_old_tweets.py
```

The shell files print the JSON response. `find_old_tweets.py` prints one line per post, oldest first: the date, the username and the first 80 characters of the text. `related_hashtags.py` prints how many posts it read, then the 10 hashtags seen most often with `#opensource` and their counts.

## Cost

Running these examples can incur charges. `find_old_tweets.py` reads three months of posts, so it makes many requests; shorten the date range for a common keyword. The deprecated `count` parameter rounds up to whole pages of up to 20 posts, so `count=50` can return 60 posts. Each charged response reports its cost in the `X-Desearch-Cost-Usd` header. Rates and rules are on the [pricing and billing page](https://www.desearch.ai/docs/guide/introduction/pricing-and-billing?utm_source=github&utm_medium=referral&utm_campaign=x-search-tutorials) and in the [X API guide](https://www.desearch.ai/docs/guide/apis/x-api?utm_source=github&utm_medium=referral&utm_campaign=x-search-tutorials).
