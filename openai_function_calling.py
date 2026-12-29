import json
import os
from datetime import date

import requests
from dotenv import load_dotenv
from openai import OpenAI
from rich.console import Console
from rich.markdown import Markdown
from rich.prompt import Prompt

load_dotenv()

openai = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
DESEARCH_API_KEY = os.getenv("DESEARCH_API_KEY")

console = Console()

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "desearch_search",
            "description": "Perform a web search and return relevant results.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "The search term to use.",
                    }
                },
                "required": ["query"],
            },
        },
    }
]

SYSTEM_MESSAGE = {
    "role": "system",
    "content": f"Today is {date.today():%B %d, %Y}. You are a smart assistant with access to a powerful search engine. Use the provided tool to help the user find answers.",
}


def desearch_search(query: str) -> dict:
    response = requests.post(
        "https://api.desearch.ai/search",
        headers={"Authorization": DESEARCH_API_KEY},
        json={"query": query, "count": 10, "summary": True},
        timeout=60,
    )
    response.raise_for_status()
    return response.json()


def process_tool_calls(tool_calls, messages):
    for call in tool_calls:
        args = json.loads(call.function.arguments)
        if call.function.name == "desearch_search":
            console.print(f"[bold cyan]Searching Desearch for:[/bold cyan] {args['query']}")
            results = desearch_search(**args)
            messages.append(
                {"role": "tool", "content": json.dumps(results), "tool_call_id": call.id}
            )
    return messages


def main():
    messages = [SYSTEM_MESSAGE]
    while True:
        user_input = Prompt.ask("What do you want to search for? (press Enter to quit)")
        if not user_input.strip():
            break
        messages.append({"role": "user", "content": user_input})

        response = openai.chat.completions.create(
            model="gpt-4o-mini", messages=messages, tools=TOOLS
        )
        message = response.choices[0].message

        if message.tool_calls:
            messages.append(message)
            messages = process_tool_calls(message.tool_calls, messages)
            response = openai.chat.completions.create(
                model="gpt-4o-mini", messages=messages
            )
            message = response.choices[0].message

        messages.append({"role": "assistant", "content": message.content})
        console.print(Markdown(message.content))


if __name__ == "__main__":
    main()
