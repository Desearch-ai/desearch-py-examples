#!/usr/bin/env bash
# Desearch Web Search (GET /web) for eBay listings.
# Runnable version of the API call in the eBay price intelligence guide on desearch.ai.
# Needs DESEARCH_API_KEY in the environment.
set -euo pipefail

curl --request GET 'https://api.desearch.ai/web?query=site%3Aebay.com%20Apple%20iPhone%2015%20Pro%20Max' \
  --header "Authorization: $DESEARCH_API_KEY"
