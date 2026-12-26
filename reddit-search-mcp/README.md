# Reddit Search (Desearch MCP)

Made by Desearch, https://desearch.ai

Saved prompt and tiny Python CLI that searches Reddit posts on a topic through the hosted Desearch MCP `reddit` tool (action `search`) at `https://mcp.desearch.ai/mcp/social`, and prints each post with its subreddit, date, comment count and link.

## Setup
```
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
export DESEARCH_API_KEY=...   # from console.desearch.ai
```

## Run
```
python reddit_search.py "What do people recommend for keeping houseplants alive in winter?"
python reddit_search.py "houseplants winter care tips" --sort new --links-only --raw out.json
```

Options: `--sort` relevance (default), new, top or comment_count; `--links-only` prints only title and link; `--raw` saves the full JSON response.

## Sample output (2026-12-26)
```
1. What are the unspoken rules of caring for houseplants in the winter?
   r/houseplants | 2023-11-03 | 105 comments
   https://www.reddit.com/r/houseplants/comments/17n2iii/what_are_the_unspoken_rules_of_caring_for/
2. How does anyone keep their plants alive in the winter?!?
   r/houseplants | 2022-01-24 | 18 comments
   https://www.reddit.com/r/houseplants/comments/sbrqzx/how_does_anyone_keep_their_plants_alive_in_the/
3. it's my first winter with plants and I feel like they're all dying. what the hell is going on 😭
   r/houseplants | 2022-12-20 | 5 comments
   https://www.reddit.com/r/houseplants/comments/zqb0r0/its_my_first_winter_with_plants_and_i_feel_like/
4. How to care for plants over winter in a very cold house?
   r/houseplants | 2022-09-04 | 9 comments
   https://www.reddit.com/r/houseplants/comments/x5lmuj/how_to_care_for_plants_over_winter_in_a_very_cold/
...
```

Notes from the test run: the run returned 28 posts on plant care; a few were about outdoor plants. The default relevance sort is not limited by date, so most posts were from earlier years (2019 to 2026). Use `--sort new` for recent posts.

## No-code version
Paste the prompt in `saved-prompt.md` into your MCP client with the Desearch MCP server connected at `https://mcp.desearch.ai/mcp/social`.

## Tests (offline, no key needed)
```
pytest -q tests
```
