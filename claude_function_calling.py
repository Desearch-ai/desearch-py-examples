import json
import os
from datetime import date

import anthropic
import requests
from dotenv import load_dotenv
from rich.console import Console
from rich.markdown import Markdown
from rich.prompt import Prompt

load_dotenv()

claude = anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))
DESEARCH_API_KEY = os.getenv("DESEARCH_API_KEY")
MODEL = "claude-sonnet-5-6"

console = Console()

TOOLS = [
    {
        "name": "desearch_search",
        "description": "Perform a web search and return relevant results.",
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "The search term to use.",
                }
            },
            "required": ["query"],
        },
    }
]

SYSTEM_MESSAGE = f"Today is {date.today():%B %d, %Y}. You are a smart assistant with access to a powerful search engine. Use the provided tool to help the user find answers."


def desearch_search(query: str) -> dict:
    response = requests.post(
        "https://api.desearch.ai/search",
        headers={"Authorization": DESEARCH_API_KEY},
        json={"query": query, "count": 10, "summary": True},
        timeout=60,
    )
    response.raise_for_status()
    return response.json()


def process_tool_calls(tool_calls):
    tool_results = []
    for call in tool_calls:
        if call.name == "desearch_search":
            console.print(f"[bold cyan]Searching Desearch for:[/bold cyan] {call.input['query']}")
            results = desearch_search(**call.input)
            tool_results.append(
                {"type": "tool_result", "tool_use_id": call.id, "content": json.dumps(results)}
            )
    return tool_results


def ask_claude(messages):
    return claude.messages.create(
        model=MODEL,
        max_tokens=1024,
        system=SYSTEM_MESSAGE,
        tools=TOOLS,
        messages=messages,
    )


def main():
    messages = []
    while True:
        try:
            user_input = Prompt.ask("What do you want to search for? (press Enter to quit)")
        except EOFError:
            break
        if not user_input.strip():
            break
        messages.append({"role": "user", "content": user_input})

        response = ask_claude(messages)

        while response.stop_reason == "tool_use":
            tool_calls = [block for block in response.content if block.type == "tool_use"]
            messages.append({"role": "assistant", "content": response.content})
            messages.append({"role": "user", "content": process_tool_calls(tool_calls)})
            response = ask_claude(messages)

        messages.append({"role": "assistant", "content": response.content})
        answer = "".join(block.text for block in response.content if block.type == "text")
        console.print(Markdown(answer))


if __name__ == "__main__":
    main()
