import asyncio
import os

from desearch_py import Desearch

# Set DESEARCH_API_KEY in your environment to a key from the Desearch console. Do not commit a real key.
API_KEY = os.environ["DESEARCH_API_KEY"]


async def main():
    # Search returns cited web results. X Search returns posts separately.
    async with Desearch(api_key=API_KEY) as desearch:
        web = await desearch.search_api("What is Bittensor?", count=10, summary=True)
        if web.summary:
            print(web.summary.text)
        for page in web.results:
            print(page.title, page.url)
        posts = await desearch.x_search(query="Bittensor", sort="Latest", count=10)
        print(posts)


if __name__ == "__main__":
    asyncio.run(main())
