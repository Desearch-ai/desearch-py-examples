"""Print X post links, text and engagement for a keyword query."""
import asyncio
import os

from desearch_py import Desearch


async def main():
    async with Desearch(api_key=os.environ["DESEARCH_API_KEY"]) as client:
        posts = await client.x_search(
            query="Bittensor", sort="Latest", count=10
        )
        if not isinstance(posts, list):
            raise ValueError("Expected a list of X posts")
        if not posts:
            print("No matching posts.")
        for post in posts:
            print(post.url or "URL unavailable", post.text)
            print(f"{post.like_count} likes, {post.reply_count} replies")


if __name__ == "__main__":
    asyncio.run(main())
