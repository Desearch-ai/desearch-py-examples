#!/usr/bin/env bash
# Search X posts with a hashtag; # is sent as %23 in the URL (GET /twitter).
# Needs DESEARCH_API_KEY in the environment.

curl --request GET 'https://api.desearch.ai/twitter?query=%23opensource&sort=Latest&lang=en&count=50' \
  --header "Authorization: $DESEARCH_API_KEY"
