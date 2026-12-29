"""CrewAI crew that writes a daily X digest with the Desearch X Search API.

Runnable version of the CrewAI guide on desearch.ai.
Needs DESEARCH_API_KEY and OPENAI_API_KEY in the environment.
pip install crewai requests
"""
import os

# Keep CrewAI telemetry and tracing off for this example.
os.environ["CREWAI_DISABLE_TELEMETRY"] = "true"
os.environ["OTEL_SDK_DISABLED"] = "true"
os.environ["CREWAI_TRACING_ENABLED"] = "false"

from datetime import datetime, timedelta, timezone
from crewai.tools import tool
import os
import requests

desearch_api_key = os.getenv("DESEARCH_API_KEY")

@tool("Twitter Trend Search")
def desearch_x_search_tool(question: str) -> str:
    """Get the latest X posts on a topic from the Desearch X Search API."""

    since = (datetime.now(timezone.utc) - timedelta(days=1)).strftime("%Y-%m-%d")
    response = requests.get(
        "https://api.desearch.ai/twitter",
        headers={"Authorization": desearch_api_key},
        params={"query": question, "sort": "Latest", "start_date": since},
        timeout=60,
    )
    response.raise_for_status()

    return str(response.json())

from crewai import Task, Crew, Agent

twitter_analyst = Agent(
  role='Twitter Analyst',
  goal='Find the most interesting tweets and discussions about {topic} from the past 24 hours',
  verbose=True,
  memory=True,
  backstory="You're a social media researcher who specializes in Twitter trends.",
  tools=[desearch_x_search_tool],
  allow_delegation=False
)

digest_writer = Agent(
  role='Digest Writer',
  goal='Write a fun and engaging digest about what people are saying on Twitter about {topic}',
  verbose=True,
  memory=True,
  backstory="You craft lively daily digests from raw social buzz and trends.",
  tools=[desearch_x_search_tool],
  allow_delegation=False
)

research_task = Task(
  description=(
    "Summarize the top Twitter conversations about {topic}."
    "Highlight key tweets and trends."
  ),
  expected_output='A list of 5 to 7 summarized tweets with short context on the {topic}.',
  tools=[desearch_x_search_tool],
  agent=twitter_analyst,
)

write_digest = Task(
  description=(
    "Write a Twitter news digest on {topic}."
    "Start with 'Hi folks!' and end with a playful sign-off like 'Catch you on the timeline!'"
  ),
  expected_output='A short, punchy 3-paragraph Twitter roundup article on the {topic}.',
  agent=digest_writer,
)

crew = Crew(
  agents=[twitter_analyst, digest_writer],
  tasks=[research_task, write_digest],
  memory=True,
  cache=True,
  max_rpm=100,
  share_crew=False
)

response = crew.kickoff(inputs={'topic': 'AI and robotics'})

print(response)
