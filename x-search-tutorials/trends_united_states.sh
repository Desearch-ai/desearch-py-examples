#!/usr/bin/env bash
# Topics trending on X in the United States, WOEID 23424977 (GET /twitter/trends).
# Needs DESEARCH_API_KEY in the environment.

curl --request GET 'https://api.desearch.ai/twitter/trends?woeid=23424977' \
  --header "Authorization: $DESEARCH_API_KEY"
