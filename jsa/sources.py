"""Job board feed adapters.

Each adapter takes a companies.yaml entry and returns a FetchResult whose jobs
are normalized dicts:

    {external_id, title, department, location, remote, employment_type,
     url, description, description_hash, posted_at}

Only public endpoints the companies' own job boards already call. No auth, no
credentials, no scraping behind a login. Descriptive User-Agent, delay between
requests.
"""

from __future__ import annotations

import contextvars
import hashlib
import html
import re
import time
from dataclasses import dataclass, field
from typing import Any, Callable

import httpx

from . import salary
from .config import POLITE_DELAY_S, REQUEST_TIMEOUT, user_agent

_TAG_RE = re.compile(r"<[^>]+>")
_WS_RE = re.compile(r"[ \t]*\n[ \t]*")

# Some corporate sites (Cloudflare-fronted) reject a non-browser UA outright.
BROWSER_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0 Safari/537.36"
)

# Cap per-job detail requests so one huge board can't stall a run.
MAX_DETAIL_FETCHES = 200
DETAIL_DELAY_S = 0.3


def strip_html(raw: str | None) -> str:
    if not raw:
        return ""
    text = html.unescape(raw)
    text = re.sub(r"<(br|/p|/li|/div|/h[1-6])[^>]*>", "\n", text, flags=re.I)
    text = _TAG_RE.sub("", text)
    text = html.unescape(text)
    text = _WS_RE.sub("\n", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def content_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def norm_employment(value: str | None) -> str:
    """Map a board's employment-type label onto the tracker's enum.

    Boards are inconsistent: Ashby says 'FullTime', Lever 'Full-time', Rivian
    'FULL_TIME', Snap 'Regular'. Anything unrecognized becomes 'unknown'
    rather than blowing up an insert.
    """
    key = re.sub(r"[^a-z]", "", (value or "").lower())
    return {
        "fulltime": "full-time",
        "regular": "full-time",
        "permanent": "full-time",
        "parttime": "part-time",
        "contract": "contract",
        "contractor": "contract",
        "temporary": "contract",
        "temp": "contract",
        "intern": "internship",
        "internship": "internship",
    }.get(key, "unknown")


def classify_remote(location: str, description: str = "") -> str:
    blob = f"{location} {description[:600]}".lower()
    if "hybrid" in blob:
        return "hybrid"
    if "remote" in blob:
        return "remote"
    if location.strip():
        return "onsite"
    return "unknown"


@dataclass
class FetchResult:
    ok: bool
    jobs: list[dict[str, Any]]
    status: str  # 'ok' or a human-readable error
    # Listings seen but not fetched in full because the title alone rejects
    # them (Workday, Plan 3). Counted as fetched and filtered by discovery,
    # and their ids count as seen, so a stored one is not closed as vanished.
    skipped: int = 0
    skipped_ids: list[str] = field(default_factory=list)
    # Listings seen but left for the next run because the board stopped
    # answering partway (Workday's rate limit). Seen, so not closed as
    # vanished; never stored without their description.
    deferred_ids: list[str] = field(default_factory=list)
    # Not asked at all, because an earlier board this run met Workday's rate
    # limit and paused them all. No request went out, so it did not fail
    # either, and it does not add to the feed's failure streak (2026-12-03).
    not_reached: bool = False
    # Stopped partway by a rate limit after some searches answered (the UK's
    # aggregators, ADR 0041): what came back is stored, and the limit counts
    # toward the feed's streak and back-off, as a Workday limit met partway does.
    partial: bool = False


# A caller that must limit where requests go (jsa find's host allowlist)
# sets this to a function called with every outgoing request, redirects
# included; it raises to stop one (review R-15).
REQUEST_GUARD: contextvars.ContextVar[Callable[[httpx.Request], None] | None] = (
    contextvars.ContextVar("jsa_request_guard", default=None))


def _client(browser_ua: bool = False) -> httpx.Client:
    guard = REQUEST_GUARD.get()
    return httpx.Client(
        headers={
            "User-Agent": BROWSER_UA if browser_ua else user_agent(),
            "Accept": "application/json",
        },
        timeout=REQUEST_TIMEOUT,
        follow_redirects=True,
        event_hooks={"request": [guard]} if guard else None,
    )


def _get_json(url: str, browser_ua: bool = False) -> Any:
    with _client(browser_ua) as client:
        resp = client.get(url)
        resp.raise_for_status()
        time.sleep(POLITE_DELAY_S)
        return resp.json()


def _fail(exc: Exception) -> FetchResult:
    return FetchResult(False, [], f"{type(exc).__name__}: {exc}")


# --- Greenhouse -------------------------------------------------------------


def greenhouse_url(entry: dict[str, Any]) -> str:
    return (
        f"https://boards-api.greenhouse.io/v1/boards/{entry['board']}"
        f"/jobs?content=true&pay_transparency=true"
    )


def fetch_greenhouse(entry: dict[str, Any]) -> FetchResult:
    try:
        data = _get_json(greenhouse_url(entry))
    except Exception as exc:  # noqa: BLE001 — the status string is the product
        return _fail(exc)

    jobs = []
    for item in data.get("jobs") or []:
        desc = strip_html(item.get("content"))
        location = (item.get("location") or {}).get("name") or ""
        departments = item.get("departments") or []
        jobs.append(
            {
                "external_id": str(item.get("id")),
                "title": item.get("title") or "",
                "department": departments[0]["name"] if departments else None,
                "location": location,
                "remote": classify_remote(location, desc),
                "employment_type": "unknown",
                "url": item.get("absolute_url") or "",
                "description": desc,
                "description_hash": content_hash(desc),
                # When it went up, not when it was last edited: updated_at
                # moves on every edit (Scale AI, 2026-10-27: Oct 1 vs Oct 22).
                "posted_at": item.get("first_published") or item.get("updated_at"),
                # The board's own pay data, when it publishes one (n22).
                "pay": salary.from_greenhouse(item.get("pay_input_ranges")),
            }
        )
    return FetchResult(True, jobs, "ok")


# --- Lever ------------------------------------------------------------------


def lever_url(entry: dict[str, Any]) -> str:
    return f"https://api.lever.co/v0/postings/{entry['board']}?mode=json"


def lever_text(item: dict[str, Any]) -> str:
    """A Lever posting's text, in the order its hosted page shows it.

    `descriptionPlain` is only the top of the page (it already contains the
    opening). The requirement and responsibility lists sit in `lists`, and pay
    and benefits in `additional`. Storing the description alone dropped a
    median 3,400 characters per posting, which is where the degree, years and
    clearance lines live. Measured 2026-09-28 over 1,450 postings on the five
    verified Lever boards: 99% carry `lists`, 98% `additional`.
    """
    desc = item.get("descriptionPlain") or strip_html(item.get("description"))
    extra = []
    for block in item.get("lists") or []:
        heading = strip_html(block.get("text"))
        items = strip_html(block.get("content"))
        extra.append("\n".join(p for p in (heading, items) if p))
    extra.append(item.get("additionalPlain") or strip_html(item.get("additional")))
    extra = [p.strip() for p in extra if p and p.strip()]
    if not extra:
        return desc  # byte-identical to what was stored before, same hash
    return "\n\n".join(p for p in (desc.strip(), *extra) if p)


def fetch_lever(entry: dict[str, Any]) -> FetchResult:
    try:
        data = _get_json(lever_url(entry))
    except Exception as exc:  # noqa: BLE001
        return _fail(exc)

    jobs = []
    for item in data or []:
        cats = item.get("categories") or {}
        desc = lever_text(item)
        location = cats.get("location") or ""
        jobs.append(
            {
                "external_id": str(item.get("id")),
                "title": item.get("text") or "",
                "department": cats.get("team"),
                "location": location,
                "remote": classify_remote(location, desc),
                "employment_type": norm_employment(cats.get("commitment")),
                "url": item.get("hostedUrl") or "",
                "description": desc,
                "description_hash": content_hash(desc),
                "posted_at": item.get("createdAt"),
                "pay": salary.from_lever(item.get("salaryRange")),
            }
        )
    return FetchResult(True, jobs, "ok")


# --- Ashby ------------------------------------------------------------------


def ashby_url(entry: dict[str, Any]) -> str:
    return (f"https://api.ashbyhq.com/posting-api/job-board/{entry['board']}"
            "?includeCompensation=true")


def fetch_ashby(entry: dict[str, Any]) -> FetchResult:
    try:
        data = _get_json(ashby_url(entry))
    except Exception as exc:  # noqa: BLE001
        return _fail(exc)

    jobs = []
    for item in data.get("jobs") or []:
        desc = item.get("descriptionPlain") or strip_html(item.get("descriptionHtml"))
        location = item.get("location") or ""
        remote = "remote" if item.get("isRemote") else classify_remote(location, desc)
        jobs.append(
            {
                "external_id": str(item.get("id")),
                "title": item.get("title") or "",
                "department": item.get("department") or item.get("team"),
                "location": location,
                "remote": remote,
                "employment_type": norm_employment(item.get("employmentType")),
                "url": item.get("jobUrl") or item.get("applyUrl") or "",
                "description": desc,
                "description_hash": content_hash(desc),
                "posted_at": item.get("publishedAt"),
                "pay": salary.from_ashby(item.get("compensation")),
            }
        )
    return FetchResult(True, jobs, "ok")


# --- Workday ----------------------------------------------------------------
# Workday's own job board calls a public "cxs" endpoint. The listing response
# carries almost nothing useful (locationsText is literally "2 Locations"), so
# the real location and description need one detail request per job.


# Every tenant sits behind the same Cloudflare front, which answers 429 to one
# address across ALL tenants after a burst, with no Retry-After, and lets up
# within minutes (measured 2026-11-16: 9 of 13 tenants refused after a
# `jsa verify`; all three probed answered 200 a few minutes later). So a 429
# waits and retries, and one that persists pauses every Workday board for the
# rest of the run instead of each one hammering it again.
WORKDAY_BACKOFF_S = (20.0, 60.0)
WORKDAY_PAUSE_S = 600.0
_workday_paused_until = 0.0


class WorkdayRateLimited(Exception):
    pass


class WorkdayPaused(WorkdayRateLimited):
    """Refused before any request: an earlier board this run met the limit."""


WORKDAY_NOT_REACHED = "not reached (Workday paused)"


def _retry_after(resp: Any) -> float | None:
    value = getattr(resp, "headers", {}).get("Retry-After")
    if isinstance(value, str) and value.strip().isdigit():
        return min(float(value), 120.0)
    return None


def _workday_send(send: Callable[[], Any]) -> Any:
    """`send()`'s response, waiting out a 429; raises WorkdayRateLimited."""
    global _workday_paused_until
    if time.monotonic() < _workday_paused_until:
        raise WorkdayPaused("Workday is rate limiting this address; "
                                 "paused for the rest of this run, try again later")
    for wait in (*WORKDAY_BACKOFF_S, None):
        resp = send()
        if resp.status_code != 429:
            return resp
        if wait is None:
            break
        time.sleep(_retry_after(resp) or wait)
    _workday_paused_until = time.monotonic() + WORKDAY_PAUSE_S
    raise WorkdayRateLimited("rate limited by Workday (429) after waiting "
                             f"{sum(WORKDAY_BACKOFF_S):.0f} s; Workday boards "
                             "paused for the rest of this run")


def workday_url(entry: dict[str, Any]) -> str:
    t, wd, site = entry["tenant"], entry.get("wd", "wd1"), entry["site"]
    return f"https://{t}.{wd}.myworkdayjobs.com/wday/cxs/{t}/{site}/jobs"


def fetch_workday(entry: dict[str, Any]) -> FetchResult:
    base = workday_url(entry)
    detail_base = base[: -len("/jobs")]
    jobs: list[dict[str, Any]] = []

    try:
        with _client() as client:
            headers = {"Content-Type": "application/json"}
            # Workday reports `total` only on the FIRST page (later pages send
            # 0), and paging past the end silently wraps back to page 1. So
            # latch the total once and stop on it — trusting the running value
            # ends the loop after two pages, and ignoring it loops forever.
            limit = 20
            offset, total, page = 0, None, 0
            postings: list[dict[str, Any]] = []
            while page < 20:  # 20 * 20 = 400 listings, plenty for one company
                resp = _workday_send(lambda: client.post(
                    base,
                    json={
                        "appliedFacets": {},
                        "limit": limit,
                        "offset": offset,
                        # Boards with thousands of reqs (Petco ~2k, Johnson
                        # Controls ~2.6k) can't be sampled meaningfully within
                        # the detail-fetch cap, so those entries set `search`
                        # to narrow server-side instead of taking whatever the
                        # first 200 rows happen to be.
                        "searchText": entry.get("search") or "",
                    },
                    headers=headers,
                ))
                resp.raise_for_status()
                data = resp.json()
                batch = data.get("jobPostings") or []
                if total is None:
                    total = data.get("total") or len(batch)
                postings.extend(batch)
                offset += len(batch)
                page += 1
                if not batch or len(batch) < limit or offset >= total:
                    break
                time.sleep(POLITE_DELAY_S)
            postings = postings[:total or len(postings)]

            # A posting whose TITLE alone scores 0 is a lost cause: skip its
            # detail request. Measured 2026-09-30: 283 of 682 detail requests
            # on the four slowest tenants. Only discovery passes prefs; verify
            # and `jsa add` skip nothing. The cap applies after the skip, so
            # its 200 requests go to postings that can still be kept.
            prefs = entry.get("title_filter")
            skipped, skipped_ids = 0, []
            if prefs is not None:
                from .scoring import title_rejection
                viable = [p for p in postings
                          if title_rejection(p.get("title") or "", prefs) is None]
                kept_paths = {id(p) for p in viable}
                skipped_ids = [workday_job({}, detail_base, p.get("externalPath") or "", p)
                               ["external_id"] for p in postings if id(p) not in kept_paths]
                skipped = len(skipped_ids)
                postings = viable

            deferred_ids: list[str] = []
            capped = postings[:MAX_DETAIL_FETCHES]
            for n, posting in enumerate(capped):
                path = posting.get("externalPath") or ""
                info: dict[str, Any] = {}
                if path:
                    try:
                        info = workday_detail(client, detail_base, path)
                    except WorkdayRateLimited:
                        # Not stored without a description: seen, left for
                        # the next run, and the jobs read so far are kept.
                        deferred_ids = [
                            workday_job({}, detail_base, p.get("externalPath") or "", p)
                            ["external_id"] for p in capped[n:]]
                        break
                    except Exception:  # noqa: BLE001 — degrade, don't abort
                        info = {}
                    time.sleep(DETAIL_DELAY_S)
                jobs.append(workday_job(info, detail_base, path, posting))
    except WorkdayPaused:
        return FetchResult(False, [], WORKDAY_NOT_REACHED, not_reached=True)
    except Exception as exc:  # noqa: BLE001
        return _fail(exc)

    return FetchResult(True, jobs, "ok", skipped=skipped, skipped_ids=skipped_ids,
                       deferred_ids=deferred_ids)


def workday_detail(client: httpx.Client, detail_base: str, path: str) -> dict[str, Any]:
    """One posting's jobPostingInfo, or {} when Workday does not return it."""
    d = _workday_send(lambda: client.get(detail_base + path))
    if d.status_code != 200:
        return {}
    return (d.json() or {}).get("jobPostingInfo") or {}


def workday_job(info: dict[str, Any], detail_base: str, path: str,
                posting: dict[str, Any] | None = None) -> dict[str, Any]:
    """The tracker's shape for one Workday posting. Shared with `jsa add`."""
    posting = posting or {}
    desc = strip_html(info.get("jobDescription"))
    location = info.get("location") or posting.get("locationsText") or ""
    extra = info.get("additionalLocations") or []
    if extra:
        location = "; ".join([location, *extra])
    return {
        "external_id": str(
            info.get("jobReqId")
            or (posting.get("bulletFields") or [path])[0]
        ),
        "title": info.get("title") or posting.get("title") or "",
        "department": None,
        "location": location,
        "remote": classify_remote(location, desc),
        "employment_type": norm_employment(info.get("timeType")),
        "url": info.get("externalUrl") or (detail_base + path),
        "description": desc,
        "description_hash": content_hash(desc),
        "posted_at": info.get("startDate"),
    }


# --- Workable ---------------------------------------------------------------


def workable_url(entry: dict[str, Any]) -> str:
    return (
        f"https://apply.workable.com/api/v1/widget/accounts/{entry['board']}"
        "?details=true"
    )


def fetch_workable(entry: dict[str, Any]) -> FetchResult:
    try:
        data = _get_json(workable_url(entry))
    except Exception as exc:  # noqa: BLE001
        return _fail(exc)

    jobs = []
    for item in data.get("jobs") or []:
        desc = strip_html(item.get("description"))
        parts = [item.get("city"), item.get("state"), item.get("country")]
        location = ", ".join(p for p in parts if p)
        remote = "remote" if item.get("telecommuting") else classify_remote(location, desc)
        jobs.append(
            {
                "external_id": str(item.get("shortcode")),
                "title": item.get("title") or "",
                "department": item.get("department"),
                "location": location,
                "remote": remote,
                "employment_type": norm_employment(item.get("employment_type")),
                "url": item.get("url") or item.get("shortlink") or "",
                "description": desc,
                "description_hash": content_hash(desc),
                "posted_at": item.get("published_on"),
            }
        )
    return FetchResult(True, jobs, "ok")


# --- Recruitee --------------------------------------------------------------
# The careers-site API every Recruitee-hosted board reads its own list from:
# one request, the whole board, descriptions and pay fields included.
#
# Checked 2026-10-07 (plan 28). Recruitee's API docs describe it as the way
# to "display a list of job offers" on a careers site; it answered without a
# key. The same docs (docs.recruitee.com, "Authentication") set a "Deadline
# for introducing the token to calls" of 10 February 2027, after which a
# call without the X-Careers-Sites-Token header gets 401. That token is made
# inside the employer's own account, so from then on these boards can be read
# only with the employer's help; a 401 says so rather than looking broken.
# Measured the same day on 6 boards: 165 postings, every one with a
# description; 9 with a usable pay field (1 board), and one board filled in
# a period and currency on 27 of 37 postings with no figure.
#
# Two other board types were checked the same day and are not read (ADR 0020):
# SmartRecruiters (api.smartrecruiters.com/robots.txt disallows every agent
# but LinkedInBot, and its docs describe the Posting API as key-
# authenticated) and Breezy HR (its terms, updated 2026-08-10, allow access
# only "by ... our publicly supported interfaces" and name scraping; its
# public list has no descriptions, which only its HTML pages carry).


def recruitee_url(entry: dict[str, Any]) -> str:
    return f"https://{entry['board']}.recruitee.com/api/offers/"


def _recruitee_place(place: dict[str, Any]) -> str:
    city = (place.get("city") or "").strip()
    code = (place.get("country_code") or "").upper()
    state = (place.get("state_code") or "").strip()
    if code == "US":
        return ", ".join(p for p in (city, state) if p)
    country = (place.get("country") or "").strip()
    if code == "CA" and state:
        # City, province, country: the province places it for a Canadian
        # profile, and the country still reads as abroad to a US one.
        return ", ".join(p for p in (city, state, country) if p)
    return ", ".join(p for p in (city, country) if p)


def recruitee_job(item: dict[str, Any]) -> dict[str, Any]:
    places = item.get("locations") or [item]
    location = "; ".join(dict.fromkeys(p for p in map(_recruitee_place, places) if p))
    desc = "\n\n".join(p for p in (strip_html(item.get("description")),
                                   strip_html(item.get("requirements"))) if p)
    if item.get("remote"):
        remote = "remote"
    elif item.get("hybrid"):
        remote = "hybrid"
    elif item.get("on_site"):
        remote = "onsite"
    else:
        remote = classify_remote(location, desc)
    return {
        "external_id": str(item.get("id")),
        "title": item.get("title") or "",
        "department": item.get("department"),
        "location": location,
        "remote": remote,
        "employment_type": norm_employment(
            (item.get("employment_type_code") or "").split("_")[0]),
        "url": item.get("careers_url") or "",
        "description": desc,
        "description_hash": content_hash(desc),
        "posted_at": item.get("published_at"),
        "pay": salary.from_recruitee(item.get("salary")),
    }


def fetch_recruitee(entry: dict[str, Any]) -> FetchResult:
    try:
        data = _get_json(recruitee_url(entry))
    except httpx.HTTPStatusError as exc:
        code = exc.response.status_code
        if code == 401:
            return FetchResult(False, [], "401: Recruitee now asks for the employer's "
                               "careers-site token, so this board can't be read without it")
        if code == 404:
            return FetchResult(False, [], f"404: no Recruitee board named "
                               f"{entry['board']!r}")
        return _fail(exc)
    except Exception as exc:  # noqa: BLE001
        return _fail(exc)
    return FetchResult(True, [recruitee_job(i) for i in data.get("offers") or []], "ok")


# --- Company-specific boards ------------------------------------------------
# Two employers run their own job APIs. Each is a handful of lines, and
# both post many roles, so they earn a custom adapter.


def fetch_snap(entry: dict[str, Any]) -> FetchResult:
    """Snap's careers site queries an Elasticsearch-shaped public endpoint.

    NOTE: this feed carries no job description, so keyword scoring contributes
    nothing for Snap and its scores will read lower than a comparable
    Greenhouse role. The description has to be fetched from the job URL at
    tailoring time.
    """
    try:
        data = _get_json("https://careers.snap.com/api/jobs")
    except Exception as exc:  # noqa: BLE001
        return _fail(exc)

    jobs = []
    for hit in data.get("body") or []:
        src = hit.get("_source") or {}
        offices = src.get("offices") or []
        location = "; ".join(
            o.get("location") for o in offices if o.get("location")
        ) or (src.get("primary_location") or "")
        jobs.append(
            {
                "external_id": str(src.get("id") or hit.get("_id")),
                "title": src.get("title") or "",
                "department": src.get("departments") or src.get("role"),
                "location": location,
                "remote": classify_remote(location),
                "employment_type": norm_employment(src.get("employment_type")),
                "url": src.get("absolute_url") or "",
                "description": "",
                "description_hash": "",
                "posted_at": None,
            }
        )
    return FetchResult(True, jobs, "ok")


def fetch_rivian(entry: dict[str, Any]) -> FetchResult:
    """Rivian fronts its iCIMS board with a paginated JSON API.

    Needs a browser User-Agent; the API rejects other clients.
    """
    jobs = []
    try:
        with _client(browser_ua=True) as client:
            page = 1
            while page <= 15:  # 15 * 10 = 150 listings
                resp = client.get(f"https://careers.rivian.com/api/jobs?page={page}")
                resp.raise_for_status()
                data = resp.json()
                batch = data.get("jobs") or []
                if not batch:
                    break
                for wrapper in batch:
                    d = wrapper.get("data") or {}
                    desc = strip_html(d.get("description"))
                    location = d.get("full_location") or d.get("location_name") or ""
                    jobs.append(
                        {
                            "external_id": str(d.get("req_id") or d.get("slug")),
                            "title": d.get("title") or "",
                            "department": (d.get("categories") or [{}])[0].get("name"),
                            "location": location,
                            "remote": classify_remote(location, desc),
                            "employment_type": norm_employment(d.get("employment_type")),
                            "url": d.get("apply_url") or "",
                            "description": desc,
                            "description_hash": content_hash(desc),
                            "posted_at": d.get("posted_date"),
                        }
                    )
                if len(jobs) >= (data.get("totalCount") or 0):
                    break
                page += 1
                time.sleep(POLITE_DELAY_S)
    except Exception as exc:  # noqa: BLE001
        return _fail(exc)

    return FetchResult(True, jobs, "ok")


CUSTOM: dict[str, Callable[[dict[str, Any]], FetchResult]] = {
    "snap": fetch_snap,
    "rivian": fetch_rivian,
}


def fetch_custom(entry: dict[str, Any]) -> FetchResult:
    handler = CUSTOM.get(entry.get("handler") or "")
    if not handler:
        return FetchResult(False, [], f"no handler named {entry.get('handler')!r}")
    return handler(entry)


# --- RSS --------------------------------------------------------------------


def fetch_rss(entry: dict[str, Any]) -> FetchResult:
    import feedparser

    url = entry.get("url") or ""
    try:
        with _client() as client:
            resp = client.get(url, headers={"Accept": "application/rss+xml"})
            resp.raise_for_status()
            time.sleep(POLITE_DELAY_S)
        parsed = feedparser.parse(resp.content)
    except Exception as exc:  # noqa: BLE001
        return _fail(exc)

    if parsed.get("bozo") and not parsed.get("entries"):
        return FetchResult(False, [], f"unparseable feed: {parsed.get('bozo_exception')}")

    jobs = []
    for item in parsed.entries:
        desc = strip_html(item.get("summary") or item.get("description"))
        title = item.get("title") or ""
        location = ""
        for tag in item.get("tags") or []:
            if tag.get("term"):
                location = tag["term"]
                break
        jobs.append(
            {
                "external_id": item.get("id") or item.get("link") or title,
                "title": title,
                "department": None,
                "location": location,
                "remote": classify_remote(location or "remote", desc),
                "employment_type": "unknown",
                "url": item.get("link") or "",
                "description": desc,
                "description_hash": content_hash(desc),
                "posted_at": item.get("published") or item.get("updated"),
            }
        )
    return FetchResult(True, jobs, "ok")


# --- The Muse ---------------------------------------------------------------
# The one source that is not a single employer. Every other feed here is one
# company's own board, which is why the shipped list covers the places those
# companies hire and nowhere else: measured 2026-09-26 over 1,147 stored
# postings, 25 states had NO on-site posting at all.
#
# The Muse aggregates many employers and filters by city, so the query is
# built from the operator's own `locations` rather than from a board token.
# Measured the same day, sampling 80 postings per city: Boise returned 6 in
# Boise and 74 remote from a pool of ~6,700; Columbus 47 in Columbus of 80.
# Boise's count from the shipped feeds was zero.
#
# Terms (https://www.themuse.com/developers/api/v2/terms, read 2026-09-26):
# registration is required for any use beyond testing (2.2), content shown
# must link back to themuse.com (3.4) -- the stored URL is their posting
# page, so that holds -- cloning the content wholesale is forbidden (3.3g),
# which is why this fetches only the operator's own cities and stops at
# MAX_PAGES, and rate limits must be respected (4.2): 500 requests/hour
# without a key, 3,600 with one.

MUSE_BASE = "https://www.themuse.com/api/public/jobs"
# Per city per run. 20 postings a page, so 5 pages is 100 of the freshest for
# that city -- enough to keep a tracker fed daily, nowhere near a clone.
MUSE_MAX_PAGES = 5


def themuse_url(entry: dict[str, Any]) -> str:
    return MUSE_BASE


def _muse_job(item: dict[str, Any]) -> dict[str, Any] | None:
    names = [l.get("name", "") for l in item.get("locations") or []]
    location = "; ".join(n for n in names if n)
    desc = strip_html(item.get("contents"))
    url = ((item.get("refs") or {}).get("landing_page") or "").strip()
    if not url or not item.get("id"):
        return None
    remote = "remote" if any("flexible" in n.lower() or "remote" in n.lower()
                             for n in names) else classify_remote(location, desc)
    # The Muse's own level names, mapped to the schema's vocabulary. The
    # enrichment pass may refine this later from the posting text.
    levels = [str(l.get("name", "")).lower() for l in item.get("levels") or []]
    seniority = "unknown"
    for label, value in (("internship", "intern"), ("entry", "entry"),
                         ("mid", "mid"), ("senior", "senior"),
                         ("management", "senior"), ("executive", "principal")):
        if any(label in lv for lv in levels):
            seniority = value
            break
    return {
        "external_id": str(item.get("id")),
        # The employer, not the job site. Every other feed IS one employer, so
        # the company came from companies.yaml -- which filed a SpaceX job
        # under "The Muse" on the first real run, and made every aggregator
        # posting look like one company's.
        "employer": ((item.get("company") or {}).get("name") or "").strip(),
        "title": item.get("name") or "",
        "department": (item.get("categories") or [{}])[0].get("name"),
        "location": location,
        "remote": remote,
        "employment_type": "unknown",
        "seniority": seniority,
        "url": url,
        "description": desc,
        "description_hash": content_hash(desc),
        "posted_at": item.get("publication_date"),
    }


def fetch_themuse(entry: dict[str, Any]) -> FetchResult:
    """Postings near the operator's own locations, from many employers.

    `locations` is filled in by discovery from the profile; an entry with
    none is a configuration mistake, not an empty result, and says so.
    """
    locations = [str(l).strip() for l in (entry.get("locations") or []) if str(l).strip()]
    if not locations:
        return FetchResult(
            False, [], "no locations: fill in job_search_preferences.locations")
    key = (entry.get("api_key") or "").strip()
    if not key:
        # Not a failure: the operator has not registered yet, and the terms
        # ask them to. Everything else in the run still works.
        return FetchResult(True, [], "skipped (no MUSE_API_KEY; register free "
                                     "at themuse.com/developers/api/v2/apps)")

    jobs: dict[str, dict[str, Any]] = {}
    try:
        with _client() as client:
            for city in locations:
                for page in range(1, MUSE_MAX_PAGES + 1):
                    params = {"page": page, "location": city, "api_key": key}
                    resp = client.get(MUSE_BASE, params=params)
                    if resp.status_code == 403:
                        return FetchResult(False, list(jobs.values()),
                                           "rate limited by The Muse (403)")
                    resp.raise_for_status()
                    data = resp.json() or {}
                    results = data.get("results") or []
                    for item in results:
                        job = _muse_job(item)
                        if job:
                            # The same posting comes back for several of the
                            # operator's cities. One row, not one per city.
                            jobs[job["external_id"]] = job
                    if len(results) < 20 or page >= (data.get("page_count") or 1):
                        break
                    time.sleep(POLITE_DELAY_S)
    except Exception as exc:  # noqa: BLE001
        return _fail(exc)
    return FetchResult(True, list(jobs.values()), "ok")


# --- USAJOBS ----------------------------------------------------------------
# The second nationwide source (ADR 0013): every federal job open to the
# public, asked about the operator's own cities, as The Muse is.
#
# Read 2026-10-07 at developer.usajobs.gov (plan 29):
# - Authentication: every call sends `Host: data.usajobs.gov`, a User-Agent
#   that "should be the email address used when requesting the API Key", and
#   `Authorization-Key`. Keys come from developer.usajobs.gov/APIRequest.
# - Rate limiting: "Maximum of 500 rows per page", "Maximum of 10,000 rows
#   per query"; results "default to public jobs". No request rate is stated.
# - Terms of Service (on the API Request page), section 2: data "is for the
#   explicit use of the requesting company or individual"; "You may store and
#   reformat API data for internal application purposes" provided "displayed
#   data values are not altered", "USAJOBS is clearly credited as the source"
#   and "users are directed to USAJOBS to view and apply"; no redistribution
#   to third parties. So each person uses their own key, the posting links to
#   its USAJOBS page, and the source is named USAJOBS wherever it shows.
# The general system-use notice (/guides/terms-of-use) adds monitoring and a
# ban on unauthorized use; nothing in either forbids this use.
#
# The email is personal: it goes in the header and nowhere else -- not in a
# status line, an exception or the ledger.

USAJOBS_BASE = "https://data.usajobs.gov/api/search"
# Per city per run, 100 a page. Measured 2026-10-09 (ADR 0013): 15 cities read
# 663 distinct postings and 5 passed min_score; every page of the 9 cities
# over 200 would about double the requests for under 1% kept, so 2 stays.
USAJOBS_MAX_PAGES = 2
USAJOBS_PAGE_SIZE = 100
_USAJOBS_PERIODS = {"PA": "year", "PH": "hour"}


def usajobs_url(entry: dict[str, Any]) -> str:
    return USAJOBS_BASE


def _usajobs_job(item: dict[str, Any]) -> dict[str, Any] | None:
    d = item.get("MatchedObjectDescriptor") or {}
    url = (d.get("PositionURI") or "").strip()
    ident = str(item.get("MatchedObjectId") or d.get("PositionID") or "").strip()
    if not url or not ident:
        return None
    details = (d.get("UserArea") or {}).get("Details") or {}
    duties = details.get("MajorDuties") or []
    if isinstance(duties, str):
        duties = [duties]
    desc = "\n\n".join(p for p in (strip_html(details.get("JobSummary")),
                                   *(strip_html(x) for x in duties)) if p)
    places = [str(p.get("CityName") or p.get("LocationName") or "").strip()
              for p in d.get("PositionLocation") or []]
    location = "; ".join(dict.fromkeys(p for p in places if p)) \
        or (d.get("PositionLocationDisplay") or "")
    if details.get("RemoteIndicator") is True:
        remote = "remote"
    elif details.get("TeleworkEligible") is True:
        remote = "hybrid"      # some days at home; the job is still at a place
    else:
        remote = classify_remote(location, desc)
    parts = []
    for pay in d.get("PositionRemuneration") or []:
        period = _USAJOBS_PERIODS.get(str(pay.get("RateIntervalCode") or "").upper())
        try:
            pair = salary._pair(pay.get("MinimumRange") or None,
                                pay.get("MaximumRange") or None)
        except ValueError:
            pair = None
        if period and pair:
            parts.append((*pair, period, "USD"))
    schedule = (d.get("PositionSchedule") or [{}])[0].get("Name")
    return {
        "external_id": ident,
        "employer": (d.get("OrganizationName") or "").strip(),
        "title": d.get("PositionTitle") or "",
        "department": d.get("DepartmentName"),
        "location": location,
        "remote": remote,
        "employment_type": norm_employment(schedule),
        "url": url,
        "description": desc,
        "description_hash": content_hash(desc),
        "posted_at": d.get("PublicationStartDate"),
        "pay": salary._combine(parts, "USAJOBS"),
    }


def fetch_usajobs(entry: dict[str, Any]) -> FetchResult:
    """Public federal postings in the operator's own cities.

    `locations`, `api_key` and `email` are filled in by discovery from the
    profile and .env. Without the key or the email it is skipped, not failed.
    """
    locations = [str(l).strip() for l in (entry.get("locations") or []) if str(l).strip()]
    if not locations:
        return FetchResult(
            False, [], "no locations: fill in job_search_preferences.locations")
    key = (entry.get("api_key") or "").strip()
    email = (entry.get("email") or "").strip()
    if not key or not email:
        return FetchResult(True, [], "skipped (no USAJOBS_API_KEY / USAJOBS_EMAIL; "
                                     "request a free key at developer.usajobs.gov)")

    jobs: dict[str, dict[str, Any]] = {}
    headers = {"Host": "data.usajobs.gov", "User-Agent": email, "Authorization-Key": key}
    try:
        with _client() as client:
            for city in locations:
                for page in range(1, USAJOBS_MAX_PAGES + 1):
                    resp = client.get(USAJOBS_BASE, headers=headers, params={
                        "LocationName": city, "ResultsPerPage": USAJOBS_PAGE_SIZE,
                        "Page": page})
                    if resp.status_code == 401:
                        return FetchResult(False, list(jobs.values()),
                                           "USAJOBS refused the key (401): check "
                                           "USAJOBS_API_KEY, and that USAJOBS_EMAIL is "
                                           "the address you requested it with")
                    if resp.status_code == 429:
                        return FetchResult(False, list(jobs.values()),
                                           "rate limited by USAJOBS (429)")
                    if resp.status_code >= 400:
                        return FetchResult(False, list(jobs.values()),
                                           f"USAJOBS answered {resp.status_code}")
                    result = (resp.json() or {}).get("SearchResult") or {}
                    items = result.get("SearchResultItems") or []
                    for item in items:
                        job = _usajobs_job(item)
                        if job:
                            jobs[job["external_id"]] = job   # one row across cities
                    pages = int(((result.get("UserArea") or {}).get("NumberOfPages")
                                 or 1))
                    if len(items) < USAJOBS_PAGE_SIZE or page >= pages:
                        break
                    time.sleep(POLITE_DELAY_S)
                time.sleep(POLITE_DELAY_S)
    except Exception as exc:  # noqa: BLE001
        # The exception's own text, never the request's headers.
        return FetchResult(False, list(jobs.values()), f"{type(exc).__name__}")
    return FetchResult(True, list(jobs.values()), "ok")


# --- Adzuna and Reed (the UK's job aggregators, ADR 0041) -------------------
# Two job aggregators with a published developer API, read only with the
# owner's own key from .env, and only for a profile working in the UK (the
# UK pack lists both in SOURCE_KINDS). Never their web pages.
#
# Asked about the profile's own towns and target titles, as The Muse is
# asked about its cities: one page per (town, title) pair, at most
# AGGREGATOR_MAX_REQUESTS a run, a polite pause between requests, and a stop
# at the first 429. A remote entry ("Remote (UK)") names no town to ask about.
#
# Adzuna (developer.adzuna.com, terms read 2026-12-08): permitted for
# "Personal job search"; the free tier "is intended for evaluating the API",
# with limits shown only in the account; each displayed advert is labelled
# "Adzuna", linked to adzuna.co.uk (CREDITS, and the card and job page).
# app_id and app_key travel in the query string, so a request URL is never
# put in a status, an exception message or a log line.
# Salaries Adzuna predicts (salary_is_predicted) are its Jobsworth estimates,
# not the employer's figure: never read as pay.
#
# Reed (reed.co.uk/developers/jobseeker, read 2026-12-08): the key is the
# basic-auth username with an empty password; search returns at most 100
# results a request; a salary set hidden is not returned. The developer pages
# publish no terms beyond that and no rate limit. Only postings by direct
# employers are asked for (postedByDirectEmployer): an agency's posting names
# the agency, not the employer, and cannot be matched to an employer's board.

# One Adzuna adapter for every country it searches, a kind per country so
# that countries.country_of_source names one (ADR 0044, decision 25). The UK
# keeps the kind "adzuna", so nothing stored changes.
ADZUNA_COUNTRY = {"adzuna": "GB", "adzuna_de": "DE", "adzuna_nl": "NL", "adzuna_au": "AU"}
ADZUNA_URL = "https://api.adzuna.com/v1/api/jobs/{cc}/search/1"
ADZUNA_BASE = ADZUNA_URL.format(cc="gb")
REED_BASE = "https://www.reed.co.uk/api/1.0/search"
AGGREGATOR_MAX_REQUESTS = 8
ADZUNA_PAGE_SIZE = 50
REED_PAGE_SIZE = 100
KM_PER_MILE = 1.609344
# The country Reed searches, and Adzuna's "adzuna" kind; whose pack reads
# their places and pay.
AGGREGATOR_COUNTRY = "GB"

# Who a posting from each aggregator credits, and where the credit links.
CREDITS = {"adzuna": ("Adzuna", "https://www.adzuna.co.uk"),
           "adzuna_de": ("Adzuna", "https://www.adzuna.de"),
           "adzuna_nl": ("Adzuna", "https://www.adzuna.nl"),
           "adzuna_au": ("Adzuna", "https://www.adzuna.com.au"),
           "reed": ("Reed", "https://www.reed.co.uk")}


def adzuna_url(entry: dict[str, Any]) -> str:
    code = ADZUNA_COUNTRY.get(entry.get("kind") or "adzuna", AGGREGATOR_COUNTRY)
    return ADZUNA_URL.format(cc=code.lower())


def reed_url(entry: dict[str, Any]) -> str:
    return REED_BASE


def _searches(entry: dict[str, Any]) -> list[tuple[str, str]]:
    """(town, title) pairs to ask about, towns first, capped per run."""
    towns = [str(t).strip() for t in entry.get("locations") or []
             if str(t).strip() and not REMOTE_WORDS.search(str(t))]
    titles = [str(t).strip() for t in entry.get("titles") or [] if str(t).strip()]
    return [(town, title) for town in towns for title in titles][:AGGREGATOR_MAX_REQUESTS]


REMOTE_WORDS = re.compile(r"\b(remote|anywhere|work from home)\b", re.I)


def _aggregator_location(names: list[str], code: str = AGGREGATOR_COUNTRY) -> str:
    """The most specific name a posting's place has that its country's pack
    places, with the country after it so its country is never in doubt:
    ["UK", "London", "East London", "Shoreditch"] -> "Shoreditch, UK";
    ["Deutschland", "Bayern", "München"] -> "München, Germany"."""
    from . import countries, places
    suffix = getattr(countries.get(code), "AGGREGATOR_SUFFIX", countries.get(code).NAME)
    names = [n.strip() for n in names if n and n.strip()]
    with countries.using(code):
        for name in reversed(names):
            if places.resolve(name):
                return f"{name}, {suffix}"
    return f"{names[-1]}, {suffix}" if names else suffix


def _period_of(low: float, high: float, code: str = AGGREGATOR_COUNTRY) -> str | None:
    """A figure's period by its size, in the country's money: a year's pay or
    an hour's. A day rate (£450) is neither, and is not read."""
    from . import countries
    pack = countries.get(code)
    for period, (lo, hi) in (("year", pack.ANNUAL_BOUNDS), ("hour", pack.HOURLY_BOUNDS)):
        if lo <= low <= high <= hi:
            return period
    return None


def _gbp(low: Any, high: Any, board: str, annual_only: bool = False,
         code: str = AGGREGATOR_COUNTRY):
    """An aggregator's pay fields, in its country's money (pounds for the
    UK, whence the name)."""
    try:
        pair = salary._pair(low or None, high or None)
    except ValueError:
        return None
    if not pair:
        return None
    period = _period_of(*pair, code=code)
    if period is None or (annual_only and period != "year"):
        return None
    from . import countries
    return salary._combine([(*pair, period, countries.get(code).CURRENCY)], board)


def _adzuna_job(item: dict[str, Any], kind: str = "adzuna") -> dict[str, Any] | None:
    url = (item.get("redirect_url") or "").strip()
    ident = str(item.get("id") or "").strip()
    if not url or not ident:
        return None
    where = item.get("location") or {}
    code = ADZUNA_COUNTRY.get(kind, AGGREGATOR_COUNTRY)
    location = _aggregator_location(list(where.get("area") or [])
                                    or [where.get("display_name") or ""], code)
    desc = strip_html(item.get("description"))
    predicted = str(item.get("salary_is_predicted") or "0") == "1"
    return {
        "external_id": ident,
        "employer": ((item.get("company") or {}).get("display_name") or "").strip(),
        "title": strip_html(item.get("title")),
        "department": (item.get("category") or {}).get("label"),
        "location": location,
        "remote": classify_remote(location, desc),
        "employment_type": norm_employment(item.get("contract_time")),
        "url": url,
        "description": desc,
        "description_hash": content_hash(desc),
        "posted_at": item.get("created"),
        # Adzuna gives a year's figures; a predicted one is never pay.
        "pay": None if predicted else _gbp(item.get("salary_min"), item.get("salary_max"),
                                           "Adzuna", annual_only=True, code=code),
        "dedup_in": code,
    }


def _reed_date(text: Any) -> str | None:
    """Reed's "08/12/2026" (day first) as "2026-12-08"."""
    m = re.fullmatch(r"(\d{2})/(\d{2})/(\d{4})", str(text or "").strip())
    return f"{m.group(3)}-{m.group(2)}-{m.group(1)}" if m else None


def _reed_place(name: str) -> str:
    """Reed's locationName, which is usually the employer's full postcode
    ("SW1A1AA"): kept as its district only ("SW1A"), as a home postcode is."""
    from . import countries
    pack = countries.get(AGGREGATOR_COUNTRY)
    name = (name or "").strip()
    full = re.fullmatch(pack.POSTAL_CODE, name)
    if full and re.search(r"\d[A-Za-z]{2}$", name.replace(" ", "")):
        return pack.postal_key(name)
    return name


def _reed_job(item: dict[str, Any]) -> dict[str, Any] | None:
    url = (item.get("jobUrl") or "").strip()
    ident = str(item.get("jobId") or "").strip()
    if not url or not ident:
        return None
    location = _aggregator_location([_reed_place(item.get("locationName") or "")])
    desc = strip_html(item.get("jobDescription"))
    from . import countries
    home = countries.get(AGGREGATOR_COUNTRY).CURRENCY
    currency = str(item.get("currency") or home).upper()
    return {
        "external_id": ident,
        "employer": (item.get("employerName") or "").strip(),
        "title": strip_html(item.get("jobTitle")),
        "department": None,
        "location": location,
        "remote": classify_remote(location, desc),
        "employment_type": "unknown",
        "url": url,
        "description": desc,
        "description_hash": content_hash(desc),
        "posted_at": _reed_date(item.get("date")),
        "pay": _gbp(item.get("minimumSalary"), item.get("maximumSalary"), "Reed")
        if currency == home else None,
        "dedup_in": AGGREGATOR_COUNTRY,
    }


def _aggregate(name: str, entry: dict[str, Any], ask, parse) -> FetchResult:
    """Every (town, title) search of one aggregator, one row per posting.
    `ask(client, town, title)` returns the response; `parse` its items."""
    searches = _searches(entry)
    if not searches:
        # Not a failure: a profile with only remote locations, or no titles,
        # has nothing to ask. Said once, and the run goes on.
        return FetchResult(True, [], "skipped (no towns or titles to search: "
                                     "job_search_preferences.locations, target_titles)")
    jobs: dict[str, dict[str, Any]] = {}
    try:
        with _client() as client:
            for n, (town, title) in enumerate(searches):
                if n:
                    time.sleep(POLITE_DELAY_S)
                resp = ask(client, town, title)
                if resp.status_code in (401, 403):
                    return FetchResult(False, list(jobs.values()),
                                       f"{name} refused the key ({resp.status_code}): "
                                       "check it in .env")
                if resp.status_code == 429:
                    if jobs:
                        return FetchResult(True, list(jobs.values()),
                                           f"ok, stopped after {n} of {len(searches)} "
                                           f"searches (rate limited by {name}, 429)",
                                           partial=True)
                    return FetchResult(False, [], f"rate limited by {name} (429)")
                if resp.status_code >= 400:
                    return FetchResult(False, list(jobs.values()),
                                       f"{name} answered {resp.status_code}")
                for job in parse(resp.json() or {}):
                    jobs[job["external_id"]] = job    # one row across searches
    except Exception as exc:  # noqa: BLE001
        # The exception's type only: its text can hold the request URL, and
        # Adzuna's key is in it.
        return FetchResult(False, list(jobs.values()), f"{type(exc).__name__}")
    return FetchResult(True, list(jobs.values()), "ok")


def fetch_adzuna(entry: dict[str, Any]) -> FetchResult:
    """Postings near the profile's towns, for its target titles, in the
    country of the entry's kind (ADZUNA_COUNTRY: "adzuna" the UK,
    "adzuna_de" Germany, "adzuna_nl" the Netherlands, "adzuna_au" Australia).

    `locations`, `titles`, `radius_miles`, `app_id` and `app_key` are filled
    in by discovery from the profile and .env. Without the id or the key it
    is skipped, not failed."""
    app_id = (entry.get("app_id") or "").strip()
    app_key = (entry.get("app_key") or "").strip()
    if not app_id or not app_key:
        return FetchResult(True, [], "skipped (no ADZUNA_APP_ID / ADZUNA_APP_KEY; "
                                     "register free at developer.adzuna.com)")
    km = max(1, round(float(entry.get("radius_miles") or 30) * KM_PER_MILE))
    kind = entry.get("kind") or "adzuna"
    base = adzuna_url(entry)

    def ask(client, town, title):
        return client.get(base, params={
            "app_id": app_id, "app_key": app_key, "results_per_page": ADZUNA_PAGE_SIZE,
            "what": title, "where": town, "distance": km, "sort_by": "date",
            "content-type": "application/json"})

    def parse(data):
        for job in filter(None, (_adzuna_job(i, kind) for i in data.get("results") or [])):
            job["url"] = _without_value(job["url"], app_id)
            yield job

    return _aggregate("Adzuna", entry, ask, parse)


def _without_value(url: str, secret: str) -> str:
    """`url` without any query parameter whose value is `secret`: Adzuna's
    links carry the app id (utm_source), and a link is stored and shown."""
    from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
    parts = urlsplit(url)
    if secret not in parts.query:
        return url
    kept = [(k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True) if v != secret]
    return urlunsplit(parts._replace(query=urlencode(kept)))


def fetch_reed(entry: dict[str, Any]) -> FetchResult:
    """UK postings by direct employers near the profile's towns, for its
    target titles. `api_key` comes from .env; without it, skipped."""
    key = (entry.get("api_key") or "").strip()
    if not key:
        return FetchResult(True, [], "skipped (no REED_API_KEY; "
                                     "sign up free at reed.co.uk/developers)")
    miles = max(1, round(float(entry.get("radius_miles") or 30)))

    def ask(client, town, title):
        return client.get(REED_BASE, auth=(key, ""), params={
            "keywords": title, "locationName": town, "distanceFromLocation": miles,
            "postedByDirectEmployer": "true", "resultsToTake": REED_PAGE_SIZE})

    def parse(data):
        return filter(None, map(_reed_job, data.get("results") or []))

    return _aggregate("Reed", entry, ask, parse)


# --- dispatch ---------------------------------------------------------------

# Sources that show a window of postings, not everything open: a feed's latest
# items, or a capped number of search pages per city. A posting gone from one may
# only have scrolled off, where gone from an employer's own board means taken down.
WINDOWED_KINDS = frozenset({"rss", "themuse", "usajobs", "adzuna", "adzuna_de", "adzuna_nl",
                            "adzuna_au", "reed"})

FETCHERS: dict[str, Callable[[dict[str, Any]], FetchResult]] = {
    "greenhouse": fetch_greenhouse,
    "lever": fetch_lever,
    "ashby": fetch_ashby,
    "workday": fetch_workday,
    "workable": fetch_workable,
    "recruitee": fetch_recruitee,
    "custom": fetch_custom,
    "rss": fetch_rss,
    "themuse": fetch_themuse,
    "usajobs": fetch_usajobs,
    "adzuna": fetch_adzuna,
    "adzuna_de": fetch_adzuna,
    "adzuna_nl": fetch_adzuna,
    "adzuna_au": fetch_adzuna,
    "reed": fetch_reed,
}

URL_BUILDERS: dict[str, Callable[[dict[str, Any]], str]] = {
    "greenhouse": greenhouse_url,
    "lever": lever_url,
    "ashby": ashby_url,
    "workday": workday_url,
    "workable": workable_url,
    "recruitee": recruitee_url,
    "themuse": themuse_url,
    "usajobs": usajobs_url,
    "adzuna": adzuna_url,
    "adzuna_de": adzuna_url,
    "adzuna_nl": adzuna_url,
    "adzuna_au": adzuna_url,
    "reed": reed_url,
}

REQUIRED_FIELDS: dict[str, tuple[str, ...]] = {
    "greenhouse": ("board",),
    "lever": ("board",),
    "ashby": ("board",),
    "workable": ("board",),
    "recruitee": ("board",),
    "workday": ("tenant", "site"),
    "custom": ("handler",),
    "rss": ("url",),
    "themuse": (),
    "usajobs": (),
    "adzuna": (),
    "adzuna_de": (),
    "adzuna_nl": (),
    "adzuna_au": (),
    "reed": (),
}


def feed_url(entry: dict[str, Any]) -> str | None:
    """Resolve the endpoint recorded in the sources table."""
    kind = entry.get("kind") or ""
    builder = URL_BUILDERS.get(kind)
    if builder:
        try:
            return builder(entry)
        except KeyError:
            return entry.get("careers_url")
    return entry.get("url") or entry.get("careers_url")


def fetch(entry: dict[str, Any]) -> FetchResult:
    kind = entry.get("kind") or ""
    fetcher = FETCHERS.get(kind)
    if not fetcher:
        return FetchResult(False, [], f"no adapter for kind={kind!r}")
    missing = [f for f in REQUIRED_FIELDS.get(kind, ()) if not entry.get(f)]
    if missing:
        return FetchResult(False, [], f"missing config {'field' if len(missing) == 1 else 'fields'}: {', '.join(missing)}")
    return fetcher(entry)
