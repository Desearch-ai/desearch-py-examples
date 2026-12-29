#!/usr/bin/env bash
# One page of X posts for a keyword in a date range (GET /twitter).
# Needs DESEARCH_API_KEY in the environment.

curl --request GET 'https://api.desearch.ai/twitter?query=%22decentralized%20search%22&start_date=2025-01-01&end_date=2025-01-31&sort=Latest' \
  --header "Authorization: $DESEARCH_API_KEY"
