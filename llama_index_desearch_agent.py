"""LlamaIndex agent with Desearch web and X search tools.

Needs Python 3.11 or newer.
Install: pip install llama-index llama-index-core llama-index-llms-openai llama-index-desearch
Set DESEARCH_API_KEY and OPENAI_API_KEY in your environment. Do not commit real keys.
Run: python3 llama_index_desearch_agent.py
"""

import asyncio
import os

from llama_index_desearch.tools import DesearchToolSpec

desearch_tool = DesearchToolSpec(
    api_key=os.environ["DESEARCH_API_KEY"],
)

search_and_retrieves_tool = desearch_tool.to_tool_list(
    spec_functions=["web_search_tool", "twitter_search_tool"]
)

from datetime import date

from llama_index.core.agent.workflow import FunctionAgent
from llama_index.llms.openai import OpenAI

agent = FunctionAgent(
    tools=search_and_retrieves_tool,
    llm=OpenAI(model="gpt-4o-mini"),
    system_prompt=f"Today is {date.today():%B %d, %Y}. Use the Desearch tools to answer with current sources.",
)


async def main():
    response = await agent.run(
        "Summarize this week's US stock market news. Give the date and link of each source."
    )
    print(response)


if __name__ == "__main__":
    asyncio.run(main())
