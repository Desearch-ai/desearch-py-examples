"""LangChain RAG chain and agent with Desearch web and X search tools.

Needs Python 3.10 or newer.
Install: pip install desearch-py langchain langchain-openai
Set DESEARCH_API_KEY and OPENAI_API_KEY in your environment. Do not commit real keys.
Run: python3 langchain_desearch_rag.py
"""

import asyncio
import os
from datetime import date

from desearch_py import Desearch
from langchain_core.tools import tool


@tool
async def desearch_web_search(query: str) -> list[dict]:
    """Search the web with Desearch. Returns ranked pages with title, URL, date and the best matching passage."""
    async with Desearch(api_key=os.environ["DESEARCH_API_KEY"]) as desearch:
        response = await desearch.search_api(query=query, count=10)
    return [
        {
            "title": page.title,
            "url": page.url,
            "published_date": page.published_date,
            "highlights": page.highlights or [],
        }
        for page in response.results
    ]


@tool
async def desearch_x_search(query: str) -> list[dict]:
    """Search recent X posts with Desearch. Returns post text, author, date and link."""
    async with Desearch(api_key=os.environ["DESEARCH_API_KEY"]) as desearch:
        posts = await desearch.x_search(query=query, sort="Latest")
    return [
        {
            "text": post.text,
            "author": post.user.username if post.user else None,
            "created_at": post.created_at,
            "url": post.url,
        }
        for post in posts
    ]


from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import RunnablePassthrough
from langchain_openai import ChatOpenAI

llm = ChatOpenAI(model="gpt-4o-mini", temperature=0)

prompt = ChatPromptTemplate.from_messages(
    [
        ("system", f"Today is {date.today():%B %d, %Y}. Answer only from the context and cite each source URL."),
        ("human", "Context:\n{context}\n\nQuestion: {question}"),
    ]
)

rag_chain = (
    {"context": desearch_web_search, "question": RunnablePassthrough()}
    | prompt
    | llm
    | StrOutputParser()
)


from langchain.agents import create_agent

agent = create_agent(
    model=llm,
    tools=[desearch_web_search, desearch_x_search],
    system_prompt=f"Today is {date.today():%B %d, %Y}. Use the Desearch tools to answer with current sources.",
)


async def main():
    pages = await desearch_web_search.ainvoke("EU AI Act news this week")
    print(f"Web search: {len(pages)} pages")
    for page in pages[:3]:
        print("-", page["title"], page["url"])

    posts = await desearch_x_search.ainvoke("EU AI Act")
    print(f"X search: {len(posts)} posts")
    for post in posts[:3]:
        print("-", post["author"], post["created_at"], post["url"])

    answer = await rag_chain.ainvoke("What is the latest news on the EU AI Act?")
    print("\nRAG answer:\n", answer)

    result = await agent.ainvoke(
        {"messages": [{"role": "user", "content": "What are people on X and the web saying about the EU AI Act this week? Give the link of each source."}]}
    )
    print("\nAgent answer:\n", result["messages"][-1].content)


if __name__ == "__main__":
    asyncio.run(main())
