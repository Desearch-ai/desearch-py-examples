"""Browser Use agent with a Desearch X search tool.

Needs Python 3.11 or newer and a local Chrome, Chromium or Edge. Without one, run `browser-use install`
(Playwright's Chromium, needs uvx from uv).
Install: pip install browser-use desearch-py python-dotenv
Set DESEARCH_API_KEY and OPENAI_API_KEY in your environment or a .env file. Do not commit real keys.
Run: python3 browser_use_x_search.py
"""

import asyncio
import os

from browser_use import Agent, Browser, Tools
from browser_use.llm import ChatOpenAI
from desearch_py import Desearch
from dotenv import load_dotenv
from pydantic import BaseModel, Field

load_dotenv()

tools = Tools()


class XSearchInput(BaseModel):
    query: str = Field(description="The X search query.")


@tools.action("Search recent X posts with Desearch.", param_model=XSearchInput)
async def desearch_x_search(params: XSearchInput) -> str:
    api_key = os.getenv("DESEARCH_API_KEY")
    if not api_key:
        raise ValueError("DESEARCH_API_KEY environment variable not set.")

    # The async with block closes the client, also when the search raises an error.
    async with Desearch(api_key=api_key) as desearch:
        posts = await desearch.x_search(query=params.query)
    return str(posts)


task = (
    "Use the Desearch X search tool to find posts about 'Bittensor', "
    "then write a short article (under 150 words) from them as your final answer."
)

agent = Agent(
    task=task,
    llm=ChatOpenAI(model="gpt-4o"),
    tools=tools,
    # A local Chrome, Chromium or Edge. Without this, browser-use 1.0 starts a Browser Use
    # Cloud browser, which needs its own Browser Use API key.
    browser=Browser("chromium"),
)


async def run():
    history = await agent.run(max_steps=8)
    print(history.final_result())


if __name__ == "__main__":
    asyncio.run(run())
