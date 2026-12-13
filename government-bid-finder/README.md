# Government Bid Finder

Made by Desearch · [desearch.ai](https://desearch.ai)

Enter a kind of work, such as snow removal, and choose a US state or search all states. The app lists future-due state and local bids and RFPs from readable notices, sorted by deadline. Federal bids are out of scope. [SAM.gov Contract Opportunities](https://sam.gov/contracting) is the official federal listing.

## Run locally

Requires Python 3.9 or later. The app uses the Python standard library.

```sh
cd government-bid-finder
read -rs DESEARCH_API_KEY
export DESEARCH_API_KEY
python3 app.py
```

Enter your own Desearch API key when the shell waits for input. Get a key from the [Desearch Console](https://console.desearch.ai/?utm_source=demo&utm_medium=government-bid-finder&utm_campaign=demos). Open `http://127.0.0.1:8000` to search. The key stays on the server.

## What a search uses

Each run makes one `POST /search` and one `GET /twitter` request for the last 60 days, plus up to 12 `GET /web/extract` requests. Individual notices use text extracts. Procurement listings use Markdown extracts for links, and following a link counts toward the same 12-extract limit. The app totals the USD costs in the API responses when every charge is reported. [Desearch API pricing](https://desearch.ai/pricing)

- A revised deadline stated in the notice takes precedence. When the notice has no explicit revision, the original deadline is shown with “Check addenda.” Read the full solicitation and its attachments before bidding.
- An unstated scope, pre-bid meeting, or contact link is displayed as “not stated.” A contact name, email address, or phone number alone does not supply a contact page link.
- A deadline that omits the time is eligible through that local date. A time without a time zone uses the identified state's default zone. Check the issuing agency's clock in states with multiple zones.
- Results cover readable individual notices that the app can identify as state or local and match to the work entered. Some portals, dynamically rendered pages, PDFs, and separately linked addenda may not be readable in text. A search can return no rows even when relevant opportunities exist. Early live tests found few open notices, mostly from Philadelphia. Coverage varies by state and type of work.

## Offline checks

```sh
python3 -m pip install -r requirements.txt
python3 -m pytest
```

The tests use synthetic notices and simulated API responses. The local server and the Vercel entry point both use the same search service.
