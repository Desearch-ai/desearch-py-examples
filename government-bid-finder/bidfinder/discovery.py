"""Prioritize procurement pages and recover individual notice links from listings."""
import re
from dataclasses import dataclass
from html import unescape
from urllib.parse import unquote, urljoin, urlsplit

from .notices import (
    EXCLUDED,
    LOCAL_ISSUER,
    clean_url,
    host_matches,
    notice_state,
    official_url,
    work_matches,
)

BID = re.compile(r"\b(?:bids?|bidding|solicitations?|rfps?|rfqs?|ifbs?|procurement|tenders?|letting)\b", re.IGNORECASE)
NOTICE_PATH = re.compile(
    r"bid(detail|id)|[?&](?:docid|bidid|eventid|rfpid|solicitationid)=|/(?:bid-listings|bid-postings|bids|rfps?|"
    r"solicitations|opportunities|public-notices)/[^/?#]+|/(?:invitation-to-bid|request-for-(?:proposals?|quotes?))[-/]|"
    r"/detail/\d+|\.pdf(?:\?|$)", re.IGNORECASE,
)
LISTING = re.compile(
    r"\b(?:bids and proposals|bids and rfps|bid opportunities|current bids|open bids|bid postings|"
    r"bidding information|procurement opportunities|public notices|contract letting information)\b|"
    r"/(?:bids|bids\.aspx|bidding|bid-listings|bid-postings|rfps?|solicitations|procurement)(?:/)?$", re.IGNORECASE,
)
NEWS = re.compile(
    r"/(?:news|newsroom|press-releases?|news-and-media|newsletters?)/|\b(?:newsletter|press release|news release)\b", re.IGNORECASE,
)
PUBLISHER = re.compile(r"(?:newspaper|newsdaily|herald|gazette|tribune|journal|chronicle|newswire|aggregator)", re.IGNORECASE)
CIVIC_HOST = re.compile(r"(?:^|\.)(?:city|county|town|village|borough)[a-z0-9-]+", re.IGNORECASE)
LINK = re.compile(r"(?<!!)\[([^\]\n]+)\]\(<?([^\s)>]+)>?(?: \"[^\"]*\")?\)")


@dataclass
class Candidate:
    url: str
    title: str
    rank: int
    listing: bool


def candidate(value, title, context, work, state, states, *, linked_from=""):
    url = clean_url(value)
    if not url:
        return None, "unsupported or malformed URL"
    host = urlsplit(url).hostname
    if any(host_matches(host, domain) for domain in EXCLUDED) or PUBLISHER.search(host):
        return None, "publisher, aggregator or excluded federal source"
    path = unquote(url.removeprefix(f"https://{host}"))
    notice_path = bool(NOTICE_PATH.search(path))
    is_bid = bool(BID.search(f"{title} {path}"))
    is_news = bool(NEWS.search(f"{path} {title}"))
    trusted = bool(official_url(url))
    if not trusted and (is_news or not (notice_path or is_bid) or not (
        LOCAL_ISSUER.search(f"{title} {context}") or CIVIC_HOST.search(host)
        or host == urlsplit(linked_from).hostname
    )):
        return None, "outside recognized procurement sources without a local issuer signal"
    listing = not notice_path and bool(LISTING.search(title) or LISTING.search(urlsplit(url).path))
    location = notice_state(f"{title}\n{context}", host, states)
    if linked_from and not location:
        location = notice_state("", urlsplit(linked_from).hostname, states)
    rank = 5 * notice_path + 3 * is_bid + 3 * listing + 2 * trusted
    rank += 6 * work_matches(work, f"{title} {path.replace('-', ' ')}")
    rank += 3 * work_matches(work, context)
    if state and location:
        rank += 6 if state == location else -16
    if is_news:
        rank -= 18
    if re.search(r"[?&](?:mode=download|downloadFileNbr=)|\b(?:agenda|minutes|template|bid tabulation)\b", f"{path} {title}", re.IGNORECASE):
        rank -= 8
    return Candidate(url, title, rank, listing), ""


def listing_links(url, markdown):
    for match in LINK.finditer(markdown):
        title, destination = match.groups()
        try:
            target = urljoin(url, unescape(destination))
            path = unquote(urlsplit(target).path).replace("-", " ")
        except ValueError:
            continue
        if NOTICE_PATH.search(target) or BID.search(f"{title} {path}"):
            yield target, unescape(title)
