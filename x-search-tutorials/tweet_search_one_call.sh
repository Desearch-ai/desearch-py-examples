#!/usr/bin/env bash
# One X search call with sort, count and language filters (GET /twitter).
# Needs DESEARCH_API_KEY in the environment.

curl -H "Authorization: $DESEARCH_API_KEY" \
  "https://api.desearch.ai/twitter?query=bitcoin&sort=Latest&count=20&lang=es"
