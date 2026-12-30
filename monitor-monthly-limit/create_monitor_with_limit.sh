#!/usr/bin/env bash
# Desearch Monitors (POST /desearch/monitors) with a monthly spend limit.
# Runnable version of the monthly_limit_usd example in the Monitors guide on desearch.ai.
# Needs DESEARCH_API_KEY in the environment.
set -euo pipefail

curl --request POST 'https://api.desearch.ai/desearch/monitors' \
  --header "Authorization: $DESEARCH_API_KEY" \
  --header 'Content-Type: application/json' \
  --data '{
    "name": "Bittensor subnet news",
    "query": "Bittensor subnet launches and updates",
    "sources": ["web"],
    "interval": "1d",
    "run_now": false,
    "monthly_limit_usd": 5
  }'
