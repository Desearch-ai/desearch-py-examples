import asyncio
import os

from desearch_py import Desearch

# Set DESEARCH_API_KEY in your environment to a key from the Desearch console. Do not commit a real key.
API_KEY = os.environ["DESEARCH_API_KEY"]


async def main():
    # POST /search returns ranked web results.
    async with Desearch(api_key=API_KEY) as desearch:
        result = await desearch.search_api("Bittensor", count=10)
        for page in result.results:
            print(page.title, page.url)


if __name__ == "__main__":
    asyncio.run(main())
