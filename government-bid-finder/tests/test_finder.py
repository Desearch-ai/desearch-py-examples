import json
from datetime import datetime, timezone

import pytest
from bidfinder.notices import official_url, open_notices, parse_notice, read_deadline
from bidfinder.service import MAX_EXTRACTS, STATES, find_bids

NOW = datetime(2026, 12, 10, 12, tzinfo=timezone.utc)
NOTICE_URL = "https://town.ny.gov/bids/11"
NOTICE = """Bid Number: B-11 Description: Snow and Ice Removal
Organization: Town of Sample, New York
Status: Open
Bid Opening Date: 12/22/2026 10:30:00 AM
Pre Bid Conference: December 15, 2026 at 11:00 AM
Bulletin Desc: Clear snow from municipal parking lots. Provide equipment.
Contact page: https://town.ny.gov/purchasing
"""


def parse(body=NOTICE, url=NOTICE_URL, state="NY"):
    return parse_notice(url, body, "", "snow removal", state, STATES)


def test_notice_fields_are_from_notice():
    row = parse()
    assert row.agency == "Town of Sample, New York"
    assert row.title == "Snow and Ice Removal"
    assert row.number == "B-11"
    assert row.deadline.text == "12/22/2026 10:30:00 AM"
    assert row.meeting == "December 15, 2026 at 11:00 AM"
    assert row.scope == "Clear snow from municipal parking lots."
    assert row.contact == "https://town.ny.gov/purchasing"


def test_multiple_revisions_and_expiry_are_evaluated_before_filtering():
    original = parse()
    reopened = parse(NOTICE.replace("12/22", "12/01") + """
Addendum #3
Revised proposal due date: December 15, 2026 at 9:00 AM EST
Addendum #2
The bid opening date was extended to December 30, 2026.
""", "https://town.ny.gov/bids/11#update")
    assert reopened.changed
    assert reopened.revision == 3
    assert open_notices([original, reopened], NOW) == [reopened]
    expired_revision = parse(NOTICE + """
Amendment No. 4
The deadline has been moved to December 9, 2026 at 10 a.m.
""")
    assert open_notices([original, reopened, expired_revision], NOW) == []


@pytest.mark.parametrize(('content', 'expected', 'revised', 'is_open'), [
    (
        ('Bid Opening Date: December 18, 2026 at 10:00 AM EST\n'
         'Proposal Due Date: December 9, 2026 at 5:00 PM EST'),
        'December 9, 2026 at 5:00 PM EST', False, False,
    ),
    (
        ('Proposal Due Date: December 9, 2026 at 5:00 PM EST\n'
         'Addendum #1\n'
         'The deadline was extended from December 9, 2026 at 5:00 PM EST '
         'to December 18, 2026 at 10:00 AM EST.'),
        'December 18, 2026 at 10:00 AM EST', True, True,
    ),
])
def test_qa_deadline_fixtures(content, expected, revised, is_open):
    prefix = '''Agency: City of Sample, New York
Title: Janitorial Services
Solicitation Number: B-11
Status: Open
'''
    row = parse_notice('https://sample.ny.gov/bids/11', prefix + content, '', 'janitorial', 'NY', STATES)
    assert row.deadline.text == expected
    assert row.changed is revised
    assert bool(open_notices([row], NOW)) is is_open


@pytest.mark.parametrize(('content', 'expected', 'is_open'), [
    (
        ('Proposal Due Date: December 18, 2026 at 5:00 PM EST\n'
         'Addendum #1\n'
         'The deadline for submitting questions was extended from December 4, 2026 to December 8, 2026.\n'
         'The proposal submission deadline is unchanged.'),
        'December 18, 2026 at 5:00 PM EST', True,
    ),
    (
        ('Bid Opening Date: 12/22/2026 10:30:00 AM\n'
         'Bid Type: CLOSED\n'
         'This is an invitation-only bid.'),
        '12/22/2026 10:30:00 AM', False,
    ),
    (
        ('Bid Opening Date: 12/22/2026 10:30:00 AM\n'
         'Status: Open\n'
         'Bid Type: CLOSED'),
        '12/22/2026 10:30:00 AM', False,
    ),
])
def test_qa_questions_deadline_and_bid_eligibility(content, expected, is_open):
    prefix = '''Organization: City of Philadelphia
State: PA
Bid Number: TEST-01
Description: Sewer Repairs
'''
    row = parse_notice('https://phila.gov/bids/test-01', prefix + content, '', 'sewer', 'PA', STATES)
    assert row.deadline.text == expected
    assert not row.changed
    assert bool(open_notices([row], NOW)) is is_open


def test_qa_deadline_for_bid_submissions_is_revised():
    body = """Organization: City of Philadelphia
State: PA
Bid Number: TEST-01
Description: Sewer Repairs
Proposal Due Date: December 9, 2026 at 5:00 PM EST
Addendum #1
The deadline for bid submissions was extended to December 18, 2026 at 10:00 AM EST.
"""
    row = parse_notice("https://phila.gov/bids/test", body, "", "sewer", "PA", STATES)
    assert row.deadline.text == "December 18, 2026 at 10:00 AM EST"
    assert row.changed
    assert row.revision == 1
    assert open_notices([row], NOW) == [row]


@pytest.mark.parametrize(("deadline_lines", "expected"), [
    (
        ("Bids must be submitted before 2:00 P.M., Boston time, Tuesday, January 19, 2027, and opened forthwith.\n"
         "Due: January 19, 2027\nCloses 01/19/2027 - 02:00PM"),
        "2027-01-19T14:00:00-05:00",
    ),
    ("Due: January 19, 2027\nCloses 01/19/2027 - 02:00PM", "2027-01-19T14:00:00-05:00"),
    ("Due: January 19, 2027", "2027-01-19T23:59:59.999999-05:00"),
])
def test_boston_landscaping_notice(deadline_lines, expected):
    body = """The City of Boston, acting by the Trustees of the Public Library,
700 Boylston Street, Boston, MA 02116, hereby invites sealed bids.
BPL Branch Landscaping
Project Number

EV00018171
""" + deadline_lines
    row = parse_notice("https://www.boston.gov/bid-listings/ev00018171", body,
                       "BPL Branch Landscaping", "landscaping", "MA", STATES)
    assert row.agency == "City of Boston"
    assert row.number == "EV00018171"
    assert row.deadline.instant.isoformat() == expected
    assert row.deadline.instant.tzinfo.key == "America/New_York"
    assert open_notices([row], NOW) == [row]


def test_only_the_submission_deadline_is_revised():
    row = parse(
        "Questions Submission Deadline: December 4, 2026\n"
        + NOTICE
        + "\nAddendum #1\nThe deadline for receiving bids was extended to December 18, 2026.\n"
        "Addendum #2\nRevised due date for questions: December 8, 2026.\n"
        "Questions deadline was moved to December 9, 2026."
    )
    assert row.deadline.text == "December 18, 2026"
    assert row.changed
    assert row.revision == 1


def test_scope_contact_and_meeting_can_be_absent():
    row = parse(NOTICE.split("Pre Bid Conference:")[0] + "Contact: Clerk, 555-0100\n")
    assert row.scope == row.contact == row.meeting == ""
    assert not row.changed


@pytest.mark.parametrize("value,expected", [
    ("December 20, 2026 - 10:00am", "2026-12-20T15:00:00+00:00"),
    ("10:00 AM PT on Friday, December 18, 2026", "2026-12-18T18:00:00+00:00"),
    ("2026-12-22T10:00", "2026-12-22T15:00:00+00:00"),
    ("December 18, 2026", "2026-12-19T04:59:59.999999+00:00"),
])
def test_deadline_time_ordering(value, expected):
    due = read_deadline(value, "America/New_York")
    assert due.instant.astimezone(timezone.utc).isoformat() == expected


def test_wrong_state_closed_federal_and_bad_candidates():
    assert parse(state="VA") is None
    assert parse(NOTICE.replace("Town of Sample, New York", "National Park Service")) is None
    assert parse(NOTICE.replace("12/22/2026", "02/30/2026")) is None
    assert open_notices([parse(NOTICE.replace("Status: Open", "Status: Withdrawn"))], NOW) == []
    assert not official_url("https://sam.gov/notice")
    assert not official_url("https://town.ny.gov@unknown.org")
    assert not official_url("https://town.ny.gov.unknown.org")


def test_search_extract_cap_dedup_cost_and_x_only_as_discovery():
    calls = []

    def fake_request(_key, route, params, method="GET"):
        calls.append((route, params, method))
        if route == "/search":
            results = [{"url": f"https://town.ny.gov/bids/{i}", "title": "Snow and Ice Removal",
                        "highlights": ["Due December 31, 2027"]} for i in range(20)]
            return 200, {}, json.dumps({"results": results, "cost_usd": 0.006})
        if route == "/twitter":
            post = {"text": "Due December 31, 2027", "entities": {"urls": [
                {"expanded_url": "https://unreadable.ny.gov/bid"}, {"expanded_url": "https://sam.gov/id"},
            ]}}
            return 200, {"X-Desearch-Cost-Usd": "0.0019"}, json.dumps([post])
        if "unreadable" in params["url"]:
            return 200, {"X-Desearch-Cost-Usd": "0.0005"}, "There is no notice here."
        return 200, {"X-Desearch-Cost-Usd": "0.0005"}, NOTICE

    status, body = find_bids("snow removal", "NY", transport=fake_request, now=NOW, key="test")
    assert status == 200
    assert len(calls) == 2 + MAX_EXTRACTS
    assert body["extracts_attempted"] == MAX_EXTRACTS
    assert body["cost_usd"] == "0.0139"
    assert len(body["rows"]) == 1
    assert body["rows"][0]["due_date"] == "2026-12-22"
    assert body["rows"][0]["addenda"] == "Check addenda"
    assert any(route == "/search" and method == "POST" and params["start_date"] == "2026-10-11"
               for route, params, method in calls)
    assert any(route == "/twitter" and params["sort"] == "Latest" for route, params, _ in calls)
    assert all(params["format"] == "text" for route, params, _ in calls if route == "/web/extract")


def test_discovery_prefers_local_notices_and_follows_listing_links():
    listing = "https://town.ny.gov/bids"
    local = "https://cityofsample.org/bids.aspx?bidID=12"
    offsite = "https://samplegazette.org/bids/13"
    no_issuer = "https://cityofsample.org/bids.aspx?bidID=14"
    calls = []
    audit = []
    results = [{"url": f"https://{i}.in.gov/news/snow-removal-{i}", "title": "Indiana snow removal news"}
               for i in range(15)]
    results += [{"url": "http://town.ny.gov/bids", "title": "Current bids"},
                {"url": local, "title": "Snow and Ice Removal Bid, City of Sample, New York"},
                {"url": no_issuer, "title": "Snow Removal Bid, City of Sample, New York"},
                {"url": offsite, "title": "Snow Removal Bid, City of Sample, New York"}]

    def fake_request(_key, route, params, method="GET"):
        if route == "/search":
            assert "site:gov" not in params["query"] and "2026" not in params["query"]
            return 200, {}, json.dumps({"results": results, "cost_usd": 0.003})
        if route == "/twitter":
            return 200, {"X-Desearch-Cost-Usd": "0.0015"}, "[]"
        url = params["url"]
        calls.append((url, params["format"]))
        headers = {"X-Desearch-Cost-Usd": "0.0005"}
        if url == listing:
            return 200, headers, "[Snow and Ice Removal Bid](/bids/11)"
        if url == NOTICE_URL or url == local:
            return 200, headers, NOTICE
        if url == no_issuer:
            return 200, headers, NOTICE.replace("Organization: Town of Sample, New York\n", "")
        return 200, headers, "News from Indiana"

    status, body = find_bids("snow removal", "NY", transport=fake_request, now=NOW, key="test",
                             audit=lambda url, reason: audit.append((url, reason)))
    assert status == 200
    assert (listing, "markdown") in calls and (NOTICE_URL, "text") in calls
    assert (local, "text") in calls and all(url != offsite for url, _ in calls)
    assert len(calls) == MAX_EXTRACTS
    assert (no_issuer, "missing or federal issuing agency") in audit
    assert any("ranked below" in reason for _, reason in audit)
    assert [row["number"] for row in body["rows"]] == ["B-11"]


def test_invalid_input_missing_key_and_partial_cost(monkeypatch):
    monkeypatch.delenv("DESEARCH_API_KEY", raising=False)
    assert find_bids("")[0] == 400
    assert find_bids("snow", "XX")[0] == 400
    assert find_bids("snow")[0] == 503

    def fake_request(_key, route, _params, _method="GET"):
        if route == "/search":
            return 200, {}, '{"results":[],"cost_usd":0.006}'
        return 503, {}, ""

    status, result = find_bids("snow", transport=fake_request, now=NOW, key="test")
    assert status == 200
    assert result["partial_search"]
    assert result["cost_usd"] is None
