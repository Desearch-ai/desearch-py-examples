import asyncio
import os

from desearch_py import Desearch

# Set DESEARCH_API_KEY in your environment to a key from the Desearch console. Do not commit a real key.
API_KEY = os.environ["DESEARCH_API_KEY"]


async def main():
    # desearch-py 1.14.0: extract() calls GET /web/extract and returns the page content as a string.
    async with Desearch(api_key=API_KEY) as client:
        content = await client.extract(
            url="https://en.wikipedia.org/wiki/Artificial_intelligence",
            format="markdown",
        )
        print(content[:500])


if __name__ == "__main__":
    asyncio.run(main())
