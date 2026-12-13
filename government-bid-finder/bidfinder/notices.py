"""Extract conservative, traceable fields from official notice text."""
import calendar
import re
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from urllib.parse import urlsplit, urlunsplit
from zoneinfo import ZoneInfo

EXCLUDED = (
    "sam.gov", "usa.gov", "gsa.gov", "govhub.online", "bidprime.com", "busybids.org",
    "governmentcontracts.us", "publicbidindex.com", "pushbuild.com", "civiciq.com",
    "publicbidsearch.com", "govbidspro.com", "lightrfp.com", "federalregister.gov", "epa.gov",
    "cleat.ai", "constructconnect.com", "govcb.com", "starbridge.ai", "lancasteronline.com",
    "onvia.com", "bidnetdirect.com", "findrfp.com", "highergov.com", "aggregategov.com",
)
# Hosted platforms are accepted only for individual notices naming a state/local issuer.
PORTALS = ("bidsandtenders.ca", "bonfirehub.com", "ionwave.net", "opengov.com", "planetbids.com")
LOCAL_ISSUER = re.compile(
    r"\b(?:city|county|town|township|village|borough|state|commonwealth) of\b|\bdistrict of columbia\b|"
    r"\b(?:county|school district|housing authority|public schools|"
    r"department of (?:transportation|administration)|procurement department)\b", re.IGNORECASE,
)
FEDERAL_ISSUER = re.compile(
    r"\b(?:federal government|u\.?s\.? (?:army|navy|air force|coast guard|department|general services)|"
    r"united states (?:department|army|navy)|department of (?:defense|the army|veterans affairs)|"
    r"national park service|federal aviation administration|bureau of land management)\b",
    re.IGNORECASE,
)
LABELS = {
    "agency": r"(?:issuing agency|issuing organization|agency(?: name)?|organization|owner|public body|buyer|issued by|posted by|awarding authority)",
    "title": r"(?:bid title|solicitation title|project title|bid name|rfp title|title|description)",
    "number": r"(?:(?:bid|solicitation|rfp|ifb|rfq|event|procurement|project)(?: id| number| no\.?| #))",
    "due": r"(?:(?:bid|proposal|response|submission|quotation|quote)s? (?:due(?: date)?|deadline|closing(?: date)?)|"
           r"(?:bid )?closing date(?:/time)?|close date|due date(?:/time)?|response deadline|submission deadline|"
           r"bids? (?:will be )?(?:received|accepted) (?:until|by)|"
           r"(?:bids?|proposals?|quotes?|responses?) (?:must be )?(?:received|submitted) (?:until|by|before|no later than)|due (?:on|by))",
    "opening": r"(?:bid opening date(?:/time)?|(?:bid )?open(?:ing)? date and time)",
    "meeting": r"(?:pre[- ]?bid|pre[- ]?proposal)(?: (?:conference|meeting|walkthrough|walk-through|site visit))",
    "scope": r"(?:scope(?: of (?:work|services))?|project (?:description|summary)|bulletin desc(?:ription)?|work description)",
    "contact": r"(?:contact(?: (?:url|link|page|information|info))?|bid contact|procurement contact|info contact)",
    "status": r"(?:bid status|solicitation status|status)",
    "bid_type": r"bid type",
}
EXTRA_LABELS = (
    r"(?:purchaser|department|location|fiscal year|type code|allow electronic quote|alternate id|"
    r"required date|available date|informal bid flag|purchase method|ship to|bill to|"
    r"attachments?|category|publication date|posted date|special requirements|related documents|"
    r"addendum|amendment|bid opening|bid tabulation|questions deadline)"
)
ALL_LABELS = "|".join([*LABELS.values(), EXTRA_LABELS])
MONTHS = {name.lower(): i for i, name in enumerate(calendar.month_name) if name}
MONTHS.update({name.lower(): i for i, name in enumerate(calendar.month_abbr) if name})
MONTHS["sept"] = 9
MONTH = "|".join(sorted(MONTHS, key=len, reverse=True))
DATE_PATTERN = (
    rf"(?:\d{{4}}-\d{{2}}-\d{{2}}|\d{{1,2}}[/-]\d{{1,2}}[/-](?:\d{{4}}|\d{{2}})|"
    rf"(?:{MONTH})\.?[ ]+\d{{1,2}}(?:st|nd|rd|th)?(?: *,)?[ ]+\d{{4}}|"
    rf"\d{{1,2}}[ ]+(?:{MONTH})\.?[ ]+\d{{4}})(?!\d)"
)
CLOCK = r"(?:\d{1,2}:\d{2}(?::\d{2})?(?: ?[ap]\.?m\.?)?|\d{1,2} ?[ap]\.?m\.?|noon|midnight)"
FIXED_ZONES = {
    "EST": -5, "EDT": -4, "CST": -6, "CDT": -5, "MST": -7, "MDT": -6,
    "PST": -8, "PDT": -7, "AKST": -9, "AKDT": -8, "HST": -10, "UTC": 0,
}
REGIONAL_ZONES = {
    "ET": "America/New_York", "EASTERN": "America/New_York",
    "BOSTON TIME": "America/New_York",
    "CT": "America/Chicago", "CENTRAL": "America/Chicago",
    "MT": "America/Denver", "MOUNTAIN": "America/Denver",
    "PT": "America/Los_Angeles", "PACIFIC": "America/Los_Angeles",
}
ZONE = "|".join([*FIXED_ZONES, *REGIONAL_ZONES])
AFTER_DATE = re.compile(
    rf"^(?:T|(?:[ ,]+(?:(?:at|[-–]) )?))(?P<clock>{CLOCK})(?:[ (]+(?P<zone>{ZONE})\b\)?)?", re.IGNORECASE,
)
BEFORE_DATE = re.compile(
    rf"(?P<clock>{CLOCK})(?:[, (]+(?P<zone>{ZONE})\b\)?)?"
    r"\s*,?\s*(?:on\s+)?(?:(?:Mon|Tues|Wednes|Thurs|Fri|Satur|Sun)day,?\s*)?$", re.IGNORECASE,
)
SIMPLE_DUE = re.compile(r"^[ \t]*(?:due[ \t]*:|closes(?:[ \t]*:|[ \t]+))[ \t]*([^\r\n]+)", re.IGNORECASE | re.MULTILINE)
REVISION = re.compile(
    r"\b(?:addendum|amendment)\s*(?:no\.?\s*|#\s*)?(\d+)\b", re.IGNORECASE,
)
SUBMISSION_ITEM = r"(?:bid|proposal|response|quote|quotation)"
DUE_SUBJECT = (
    r"(?:bids? |proposals? |submission |responses? |quotes? |quotations? )?"
    r"(?:due date|deadline|closing date|bid opening(?: date)?)\b"
    rf"(?: for (?:{SUBMISSION_ITEM} submissions?|"
    rf"(?:(?:submitting|receiving|receipt of) )?{SUBMISSION_ITEM}s)\b)?"
)
OTHER_DEADLINE = re.compile(
    r"\b(?:questions?|inquir(?:y|ies)|clarifications?|rfis?|pre[- ]?bid|pre[- ]?proposal|site visit)"
    r"(?: (?:and answers|submission|submittal|response|meeting|conference|is|are|was|were))*[ \t]*$", re.IGNORECASE,
)
CHANGED_DUE = re.compile(
    rf"\b(?:(?:revised|new|updated) {DUE_SUBJECT}|"
    rf"{DUE_SUBJECT}[ \t]+(?:(?:is|was|has been|had been|will be) )?"
    r"(?:extended|changed|moved|rescheduled)\s+(?P<direction>to|until|from))"
    r"(?![ \t]+for\b)[ \t]*[:–-]?[ \t]*", re.IGNORECASE,
)
CLOSED = re.compile(r"^(?:closed|cancel(?:l)?ed|awarded|withdrawn|expired|pending award)\b", re.IGNORECASE)
INVITATION_ONLY = re.compile(r"^invitation[- ]only\b", re.IGNORECASE)
URL = re.compile(r"https?://[^\s<>\"']+", re.IGNORECASE)


@dataclass
class Deadline:
    text: str
    instant: datetime
    day: date
    timed: bool


@dataclass
class Notice:
    url: str
    title: str
    agency: str
    number: str
    deadline: Deadline
    revision: int
    changed: bool
    closed: bool
    meeting: str
    scope: str
    contact: str


def host_matches(host, domain):
    return host == domain or host.endswith("." + domain)


def clean_url(value):
    if not isinstance(value, str) or re.search(r"[\s\\\x00-\x1f]", value):
        return ""
    try:
        parts = urlsplit(value)
        host = parts.hostname or ""
        if (parts.scheme not in {"http", "https"} or parts.netloc.lower() != host
                or not re.fullmatch(r"(?:[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.)+[a-z][a-z0-9-]*", host)
                or host.endswith((".local", ".internal", ".localhost"))):
            return ""
        return urlunsplit(("https", host, parts.path or "/", parts.query, ""))
    except ValueError:
        return ""


def official_url(value):
    url = clean_url(value)
    host = urlsplit(url).hostname or ""
    if not url or any(host_matches(host, domain) for domain in EXCLUDED):
        return ""
    if host.endswith((".gov", ".us")) or any(host_matches(host, domain) for domain in PORTALS):
        return url
    return ""


def field(text, name):
    pattern = rf"(?<![\w-]){LABELS[name]}(?:[ \t]*:(?:[ \t]*\n){{0,2}}[ \t]*|(?:[ \t]*\n){{1,2}}[ \t]*)([^\r\n]+)"
    match = re.search(pattern, text, flags=re.IGNORECASE)
    if not match:
        return ""
    return trim_fields(match[1])


def trim_fields(value):
    return re.split(rf"\s+(?:{ALL_LABELS})\s*:", value, maxsplit=1, flags=re.IGNORECASE)[0].strip(" \t|")


def notice_state(text, host, states):
    # Longer names win at overlapping positions (West Virginia, New Mexico).
    names = sorted(states, key=lambda code: -len(states[code]["name"]))
    name_to_code = {states[code]["name"].lower(): code for code in names}
    pattern = "|".join(re.escape(states[code]["name"]) for code in names)
    found = set()
    for code in states:
        if (host_matches(host, f"{code.lower()}.gov") or host_matches(host, f"{code.lower()}.us")
                or re.search(rf",[ \t]*{code}(?:[ \t]+\d{{5}}\b|[ \t]*$)|\bState\s*:\s*{code}\b",
                             text, re.MULTILINE)):
            found.add(code)
    if found:
        return next(iter(found)) if len(found) == 1 else ""
    found = {
        name_to_code[match[0].lower()]
        for match in re.finditer(rf"(?<!\w)(?:{pattern})(?!\w)", text, re.IGNORECASE)
    }
    return next(iter(found)) if len(found) == 1 else ""


def work_matches(work, value):
    words = re.findall(r"[^\W_]+", work.casefold())
    return all(re.search(rf"\b{re.escape(word.rstrip('s'))}s?\b", value.casefold()) for word in words)


def calendar_date(value):
    date_parts = re.findall(r"[A-Za-z]+|\d+", re.sub(r"(?<=\d)(?:st|nd|rd|th)\b", "", value, flags=re.IGNORECASE))
    first, second, third = date_parts
    if len(first) == 4 and first.isdigit():
        return date(int(first), int(second), int(third))
    if first.isalpha():
        return date(int(third), MONTHS[first.lower()], int(second))
    if second.isalpha():
        return date(int(third), MONTHS[second.lower()], int(first))
    return date(2000 + int(third) if len(third) == 2 else int(third), int(first), int(second))


def clock_time(value):
    value = re.sub(r"[.\s]", "", value.lower())
    if value == "noon":
        return time(12)
    if value == "midnight":
        return time()
    suffix = value[-2:]
    parts = [int(part) for part in (value[:-2] if suffix in ("am", "pm") else value).split(":")]
    if suffix in ("am", "pm"):
        if not 1 <= parts[0] <= 12:
            raise ValueError("invalid hour")
        parts[0] = parts[0] % 12 + (12 if suffix == "pm" else 0)
    return time(*parts)


def read_deadline(value, zone_name):
    match = re.search(DATE_PATTERN, value[:140], re.IGNORECASE)
    if not match:
        return None
    before = BEFORE_DATE.search(value[:match.start()])
    after = AFTER_DATE.match(value[match.end():])
    clock = after or before
    zone = ZoneInfo(zone_name)
    if clock and clock["zone"]:
        name = clock["zone"].upper()
        if name in FIXED_ZONES:
            zone = timezone(timedelta(hours=FIXED_ZONES[name]))
        else:
            zone = ZoneInfo(REGIONAL_ZONES[name])
    try:
        day = calendar_date(match[0])
        instant = datetime.combine(day, clock_time(clock["clock"]) if clock else time.max, zone)
    except ValueError:
        return None
    start = before.start() if before and not after else match.start()
    end = match.end() + (after.end() if after else 0)
    return Deadline(value[start:end].strip(), instant, day, clock is not None)


def stated_deadline(text, label, zone):
    pattern = rf"(?<![\w-]){LABELS[label]}\b(?:[ \t]*:[ \t]*\n?|[ \t]*\n)?"
    for match in re.finditer(pattern, text, re.IGNORECASE):
        if other_deadline(text, match.start()):
            continue
        value = trim_fields(text[match.end():].split("\n", 1)[0])
        if re.match(r"for\b", value, re.IGNORECASE):
            continue
        if due := read_deadline(value, zone):
            return due
    return None


def other_deadline(text, start):
    # A generic deadline label can be the tail of a label such as "Questions Submission Deadline".
    prefix = text[text.rfind("\n", 0, start) + 1:start]
    return bool(OTHER_DEADLINE.search(prefix))


def deadlines(text, zone):
    submission_due = stated_deadline(text, "due", zone)
    for match in SIMPLE_DUE.finditer(text):
        simple = read_deadline(trim_fields(match[1]), zone)
        if simple and (not submission_due or (not submission_due.timed and simple.timed and simple.day == submission_due.day)):
            submission_due = simple
        if submission_due and submission_due.timed:
            break
    due = submission_due or stated_deadline(text, "opening", zone)
    revised = []
    # Numbered addenda supersede an earlier revision even if they shorten the deadline.
    for match in CHANGED_DUE.finditer(text):
        if other_deadline(text, match.start()):
            continue
        if submission_due and re.search(r"\bbid opening\b", match[0], re.IGNORECASE):
            continue
        segment = text[match.end():].split("\n", 1)[0].strip()
        if (match["direction"] or "").lower() == "from":
            dates = re.split(r"\bto\b", segment, maxsplit=1, flags=re.IGNORECASE)
            if len(dates) != 2:
                continue
            segment = dates[1]
        newer = read_deadline(trim_fields(segment), zone)
        if newer:
            previous = list(REVISION.finditer(text[:match.start()]))
            revision = int(previous[-1][1]) if previous else 0
            revised.append((revision, match.start(), newer))
    if revised:
        revision, _, latest = max(revised, key=lambda item: item[:2])
        return latest, revision, True
    return due, 0, False


def parse_notice(url, text, title_hint, work, state, states, *, rejected=None):
    def drop(reason):
        if rejected:
            rejected(reason)

    text = re.sub(r"[\u00ad\u200b]", "", text.replace("\u00a0", " "))
    host = urlsplit(url).hostname or ""
    agency = field(text, "agency")
    if not agency:
        civic = re.search(
            r"\b(?:the )?((?:city|town|county|township|borough|state|village|commonwealth) of "
            r"[A-Z][\w .'’-]{1,45}?)(?=,|\s+(?:is|will|seeks|invites|hereby|requests)\b)",
            text, re.IGNORECASE,
        )
        agency = civic[1].strip() if civic else ""
    if not agency:
        for line in text.splitlines()[:30]:
            line = line.strip()
            if len(line) <= 100 and LOCAL_ISSUER.search(line) and not re.search(r"https?://|[:.!?]", line):
                agency = line
                break
    if not agency or FEDERAL_ISSUER.search(agency):
        return drop("missing or federal issuing agency")
    code = notice_state(text, host, states)
    if not code or (state and code != state):
        return drop("state unconfirmed" if not code else f"notice is in {code}")
    state_host = any(host_matches(host, f"{code.lower()}.{suffix}") for suffix in ("gov", "us"))
    named_state_agency = states[code]["name"].casefold() in agency.casefold() and host.endswith(".gov")
    if not (LOCAL_ISSUER.search(agency) or state_host or named_state_agency):
        return drop("issuer is not identified as state or local")
    # An individual notice needs an identifying number or procurement wording on the page.
    number = re.match(r"[\w][\w./-]{1,49}", field(text, "number"))
    title = ""
    if isinstance(title_hint, str):
        # A search title can locate the actual title, but only text on the notice is displayed.
        title = next((match[0] for part in title_hint.split(" | ") if part.strip()
                      and (match := re.search(re.escape(part.strip()), text, re.IGNORECASE))), "")
    title = title or field(text, "title")
    scope = field(text, "scope")
    if not scope:
        stated_scope = re.search(r"\b(?:this (?:project|contract) (?:includes|covers)|the scope includes)\b[^\n]+", text, re.IGNORECASE)
        scope = stated_scope[0] if stated_scope else ""
    if scope:
        scope = re.split(r"(?<=[.!?])\s+(?=[A-Z])", scope, maxsplit=1)[0]
    if not title or (not number and not re.search(r"\b(?:bids?|rfp|solicitation|proposals?)\b", text, re.IGNORECASE)):
        return drop("individual notice or title unconfirmed")
    if not work_matches(work, f"{title} {scope}"):
        return drop("notice title and scope do not match the work")
    due, revision, changed = deadlines(text, states[code]["zone"])
    if not due:
        return drop("submission deadline unconfirmed")
    contact = URL.search(field(text, "contact"))
    meeting = field(text, "meeting")
    if not meeting:
        stated_meeting = re.search(
            r"\b(?:a )?(?:(?:mandatory|optional) )?pre[- ]?bid (?:meeting|conference) "
            r"(?:will be held|is scheduled)[^\n]+", text, re.IGNORECASE,
        )
        meeting = stated_meeting[0] if stated_meeting else ""
    bid_type = field(text, "bid_type")
    closed = bool(CLOSED.match(field(text, "status")) or CLOSED.match(bid_type) or INVITATION_ONLY.match(bid_type))
    return Notice(
        url, title, agency, number[0] if number else "", due, revision, changed,
        closed, meeting,
        scope, clean_url(contact[0].rstrip(".,);")) if contact else "",
    )


def open_notices(notices, now):
    unique = {}
    for notice in notices:
        agency = re.sub(r"\W+", "", notice.agency.casefold())
        number = re.sub(r"\W+", "", notice.number.casefold())
        key = (agency, number) if number else notice.url
        current = unique.get(key)
        rank = (notice.closed, notice.changed, notice.revision)
        if not current or rank > (current.closed, current.changed, current.revision):
            unique[key] = notice
    return sorted(
        (notice for notice in unique.values() if not notice.closed and notice.deadline.instant >= now),
        key=lambda notice: notice.deadline.instant,
    )
