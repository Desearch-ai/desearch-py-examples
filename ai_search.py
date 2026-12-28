"""Compare cited web sources with recent X posts on the same topic."""
import asyncio
import os

from desearch_py import Desearch


async def main():
    topic = "Bittensor"
    async with Desearch(api_key=os.environ["DESEARCH_API_KEY"]) as client:
        web = await client.search_api(
            query=f"What is {topic}?", count=10, summary=True
        )
        if web.summary:
            print(web.summary.text)
            for source in web.summary.citations:
                print(f"[{source.index}] {source.url}")

        print("Web results")
        for page in web.results:
            print(page.title, page.url)

        print("Recent X posts")
        posts = await client.x_search(query=topic, sort="Latest", count=10)
        if not isinstance(posts, list):
            raise ValueError("Expected a list of X posts")
        for post in posts:
            print(post.url or "URL unavailable", post.text)


if __name__ == "__main__":
    asyncio.run(main())
