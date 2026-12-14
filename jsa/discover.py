"""Discovery orchestrator: feeds -> scoring -> tracker."""

from __future__ import annotations

import re
from contextlib import nullcontext
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

import json

from . import db, salary, sources
from . import countries
from .config import Preferences, load_followed_sources, load_profile, load_sources
from .scoring import dedup_key, job_track
from .where import codes_of, codes_text, followed_elsewhere, group_key, posting_countries


@dataclass
class SourceReport:
    company: str
    kind: str
    status: str
    fetched: int = 0
    kept: int = 0
    new: int = 0
    rejected: int = 0
    duplicate: int = 0        # already stored from an employer's own board
    # Feed health (plan 2026-12-03-feed-health): failed polls in a row after
    # this run, the last poll that worked, and whether a failure or skip is
    # one already reported (a rate limit seen again, a back-off, a Workday
    # board not reached) rather than something new.
    streak: int = 0
    last_ok_at: str | None = None
    known: bool = False
    limited: bool = False     # answered, but met a rate limit partway (Workday)


# A feed refused for a rate limit run after run is asked less often: after
# BACKOFF_AFTER failures in a row, wait 1, 2, 4, then 7 days between tries,
# so every feed is due at least weekly (under the run-wide Workday pause a
# Workday board may be not reached, and so asked less often). Owner's
# decision, 2026-12-03.
# Measured that day: the same 13 feeds were refused on each of the last 10
# daily runs, and each refusal marked the whole run failed.
BACKOFF_AFTER = 2
BACKOFF_DAYS = (1, 2, 4, 7)


# What a Workday board's status says when the limit hit partway and some
# postings were seen but not stored.
LEFT_FOR_NEXT_RUN = "left for the next run"


def rate_limited(status: str | None) -> bool:
    """'FAIL WorkdayRateLimited: ...', 'rate limited by The Muse (403)'."""
    text = (status or "").lower()
    return "rate limit" in text or "ratelimit" in text


def next_try(row: Any) -> date | None:
    """The local day a backed-off feed may be asked again, or None when it
    is not backed off. Only rate limits back off: a broken feed is asked
    every run, so its failure stays in front of the owner."""
    from datetime import timedelta

    streak = row["fail_streak"] or 0
    if streak < BACKOFF_AFTER or not rate_limited(row["last_status"]):
        return None
    last = db.local_date(row["last_polled_at"])
    if last is None:
        return None
    wait = BACKOFF_DAYS[min(streak - BACKOFF_AFTER, len(BACKOFF_DAYS) - 1)]
    return last + timedelta(days=wait)


def _workday_turns(con: Any, entries: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Workday boards take turns (plan workday-take-turns, 2026-12-14).

    Workday's limit meets the first board asked, and the run then pauses the
    rest, so file order asked the same two boards run after run (measured
    2026-12-09: 2 distinct boards over 5 daily runs, 12 followed). Reorder
    only the positions the Workday entries already hold: a board with
    postings left from its last run first, then boards never asked, then
    the one asked longest ago; ties keep file order. Every other entry stays
    where it was. One read of `sources`; no request, no write."""
    slots = [i for i, e in enumerate(entries) if e.get("kind") == "workday"]
    if len(slots) < 2:
        return list(entries)
    rows = {r["name"]: r for r in con.execute(
        "SELECT name, last_status, last_polled_at FROM sources "
        "WHERE kind = 'workday'")}

    def turn(at: int) -> tuple[int, str, int]:
        row = rows.get(f"{entries[at]['slug']}-workday")
        if row is not None and LEFT_FOR_NEXT_RUN in (row["last_status"] or ""):
            return (0, row["last_polled_at"] or "", at)
        if row is None or not row["last_polled_at"]:
            return (1, "", at)
        return (2, row["last_polled_at"], at)

    ordered = sorted(slots, key=turn)
    out = list(entries)
    for slot, src in zip(slots, ordered):
        out[slot] = entries[src]
    return out


def verify_sources(entries: list[dict[str, Any]] | None = None) -> list[SourceReport]:
    """Probe every configured feed. Reports what actually works.

    Board tokens in companies.yaml are guesses until this passes.
    """
    entries = entries if entries is not None else load_sources()
    reports = []
    for entry in entries:
        if entry.get("enabled") is False:
            reports.append(
                SourceReport(entry["company"], entry.get("kind", "?"), "disabled")
            )
            continue
        if countries.source_is_elsewhere(entry.get("kind", "")):
            # Another country's aggregator would be asked about this
            # profile's towns, which are not in its country: no request.
            reports.append(SourceReport(entry["company"], entry.get("kind", "?"),
                                        "skipped (another country)"))
            continue
        result = sources.fetch(_verify_context(entry))
        reports.append(
            SourceReport(
                company=entry["company"],
                kind=entry.get("kind", "?"),
                status=result.status if result.ok else f"FAIL {result.status}",
                fetched=len(result.jobs),
            )
        )
    return reports


def record_verified(path: Path, reports: list[SourceReport]) -> tuple[list[str], list[str]]:
    """Write `jsa verify`'s results into companies.yaml, changing only the
    `verified:` values, so every comment and line around them stays as it
    was. Returns (now verified, failed but left verified).

    A feed that returns listings becomes verified. One that fails stays as
    it was: a single bad run (a timeout, a rate limit) is not a reason to
    stop polling a board that worked, and a person reads the report. A
    disabled entry is not touched.
    """
    import re
    import yaml

    text = path.read_bytes().decode("utf-8")      # keeps \r\n, which read_text would not
    entries = (yaml.safe_load(text) or {}).get("sources") or []
    lines = text.splitlines(keepends=True)
    starts = [i for i, line in enumerate(lines) if re.match(r"\s*- company:", line)]
    if len(starts) != len(entries):
        raise ValueError(f"{path.name}: found {len(starts)} `- company:` lines for "
                         f"{len(entries)} entries; edit the flags by hand")
    by_company = {r.company: r for r in reports}
    turned_on: list[str] = []
    kept: list[str] = []
    inserts: list[tuple[int, str]] = []
    for n, (start, entry) in enumerate(zip(starts, entries)):
        r = by_company.get(entry["company"])
        if r is None or r.status == "disabled" or entry.get("enabled") is False:
            continue
        works = r.status == "ok" and r.fetched > 0
        if not works:
            if entry.get("verified"):
                kept.append(entry["company"])
            continue
        if entry.get("verified") is True:
            continue
        end = starts[n + 1] if n + 1 < len(starts) else len(lines)
        for i in range(start, end):
            m = re.match(r"(\s*)verified:\s*\S+(.*)", lines[i].rstrip("\r\n"))
            if m:
                eol = lines[i][len(lines[i].rstrip("\r\n")):]
                lines[i] = f"{m.group(1)}verified: true{m.group(2)}{eol}"
                break
        else:
            first = lines[start]
            indent = " " * (len(first) - len(first.lstrip()) + 2)
            eol = first[len(first.rstrip("\r\n")):] or "\n"
            inserts.append((start + 1, f"{indent}verified: true{eol}"))
        turned_on.append(entry["company"])
    for at, line in reversed(inserts):
        lines.insert(at, line)
    new = "".join(lines)
    if new != text:
        path.write_bytes(new.encode("utf-8"))
    return turned_on, kept


# Words an aggregator adds AT THE END of an employer's name that its own
# board does not: Reed's "Monzo Bank Ltd" is the "monzo" of companies_gb.yaml
# (ADR 0041). Only trailing ones, so "UK Power Networks" keeps its "UK".
_LEGAL_WORDS = re.compile(
    r"(?:[\s,.]+(?:ltd|limited|plc|llp|llc|inc|uk|group|holdings|bank|payments)\.?)+\s*$",
    re.I)


def _employer_slug(con, employer: str, kind: str) -> str:
    """The slug an aggregator's employer is filed under. The UK's
    aggregators (BY_TITLE) also find a company already known by its name
    without legal words, so a posting lands on the employer's own row and its
    copy from the employer's board is found; every other kind, as before."""
    slug = _slug(employer)
    if kind not in BY_TITLE:
        return slug
    short = _slug(_LEGAL_WORDS.sub("", employer))
    for candidate in (slug, short):
        if con.execute("SELECT 1 FROM companies WHERE slug = ?", (candidate,)).fetchone():
            return candidate
    return slug


def _slug(name: str) -> str:
    """A company slug from a name, so an aggregator's "SpaceX" lands on the
    same row as the SpaceX board already in companies.yaml."""
    import re

    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "company"


# Sources asked about the operator's own cities, and the .env settings each
# needs: entry field -> environment variable. Keys stay out of companies.yaml.
NATIONWIDE = {
    "themuse": {"api_key": "MUSE_API_KEY"},
    "usajobs": {"api_key": "USAJOBS_API_KEY", "email": "USAJOBS_EMAIL"},
    # The UK's aggregators (ADR 0041), asked about towns and target titles.
    "adzuna": {"app_id": "ADZUNA_APP_ID", "app_key": "ADZUNA_APP_KEY"},
    "reed": {"api_key": "REED_API_KEY"},
    # Germany's (ADR 0044), the Netherlands' (ADR 0045) and Australia's (ADR
    # 0046): Adzuna's German, Dutch and Australian APIs, with the same keys.
    "adzuna_de": {"app_id": "ADZUNA_APP_ID", "app_key": "ADZUNA_APP_KEY"},
    "adzuna_nl": {"app_id": "ADZUNA_APP_ID", "app_key": "ADZUNA_APP_KEY"},
    "adzuna_au": {"app_id": "ADZUNA_APP_ID", "app_key": "ADZUNA_APP_KEY"},
}
# The nationwide sources that also search by the profile's target titles,
# within its radius.
BY_TITLE = frozenset({"adzuna", "adzuna_de", "adzuna_nl", "adzuna_au", "reed"})


def _verify_context(entry: dict[str, Any]) -> dict[str, Any]:
    """Same context, for `jsa verify`, which runs before a tracker exists."""
    if entry.get("kind") not in NATIONWIDE:
        return entry
    try:
        prefs = Preferences.from_profile(load_profile())
    except Exception:  # noqa: BLE001 - verify reports, it does not refuse
        return entry
    return _with_context(entry, prefs)


def _with_context(entry: dict[str, Any], prefs: Preferences) -> dict[str, Any]:
    """What a source needs that is not in companies.yaml.

    Every other feed is one employer's board and needs nothing. An aggregator
    is asked about the operator's own cities, and its key belongs in .env
    rather than in a file that gets committed.
    """
    if entry.get("kind") == "workday":
        # Lets the fetcher skip detail requests for title-rejected postings
        # (Plan 3). Only discovery passes it: verify probes the whole board.
        return {**entry, "title_filter": prefs}
    if entry.get("kind") not in NATIONWIDE:
        return entry
    import os
    settings = {field: os.environ.get(var, "")
                for field, var in NATIONWIDE[entry["kind"]].items()}
    if entry["kind"] in BY_TITLE:
        settings.update(titles=list(prefs.target_titles), radius_miles=prefs.radius_miles)
    return {**entry, "locations": prefs.locations, **settings}


def discover(
    min_score: float = 0.35,
    only_verified: bool = True,
    db_path: Path | None = None,
) -> list[SourceReport]:
    """Poll feeds, score listings, write keepers to the tracker (`db_path`,
    or the configured one)."""
    profile = load_profile()
    prefs = Preferences.from_profile(profile)
    entries = load_sources()
    # The employer lists of countries the profile also follows (ADR 0040),
    # without a board the home list already has. None: exactly today's list.
    if prefs.also_countries:
        entries = entries + load_followed_sources(prefs.also_countries, entries)
    # An older tracker may predate a source kind or a column this run needs.
    upgraded = db.upgrade(db_path) if db_path else db.upgrade()

    con = db.connect(db_path) if db_path else db.connect()
    reports: list[SourceReport] = []
    # Whether the Workday limit met this run (which pauses every later
    # Workday board) was already reported; None until one is met.
    workday_limit_known: bool | None = None
    if upgraded:
        reports.append(SourceReport("(tracker)", "schema",
                                    "upgraded: " + ", ".join(upgraded)))
    try:
        entries = _workday_turns(con, entries)
        for entry in entries:
            company = entry["company"]
            kind = entry.get("kind", "?")

            if entry.get("enabled") is False:
                reports.append(SourceReport(company, kind, "disabled"))
                continue
            if only_verified and not entry.get("verified"):
                reports.append(SourceReport(company, kind, "skipped (unverified)"))
                continue
            if countries.source_is_elsewhere(kind):
                reports.append(SourceReport(company, kind, "skipped (another country)"))
                continue

            company_id = db.upsert_company(
                con,
                name=company,
                slug=entry["slug"],
                careers_url=entry.get("careers_url"),
                priority=int(entry.get("priority", 3)),
            )
            url = sources.feed_url(entry) or ""
            source_id = db.upsert_source(
                con,
                name=f"{entry['slug']}-{kind}",
                kind=kind,
                url=url,
                company_id=company_id,
            )
            # Commit before the network: a feed can take minutes, and an open
            # write transaction meanwhile locks out the dashboard's saves and
            # passes and Turbo's drafter ("database is locked"; plan 18).
            con.commit()

            health = con.execute(
                "SELECT fail_streak, last_status, last_polled_at, last_ok_at "
                "FROM sources WHERE id = ?", (source_id,)).fetchone()
            retry = next_try(health)
            if retry is not None and date.today() < retry:
                reports.append(SourceReport(
                    company, kind,
                    f"skipped: rate limited {health['fail_streak']} runs in a row, "
                    f"next try {retry.isoformat()}",
                    streak=health["fail_streak"], last_ok_at=health["last_ok_at"],
                    known=True))
                continue

            result = sources.fetch(_with_context(entry, prefs))
            # Workday skips detail requests for title-rejected postings (Plan
            # 3); they were seen, and they are filtered, so say so.
            report = SourceReport(company, kind, result.status,
                                  fetched=len(result.jobs) + result.skipped,
                                  rejected=result.skipped,
                                  last_ok_at=health["last_ok_at"])

            # The same limit as last time is already reported; anything else
            # (a first limit, a 404 after a limit) is news.
            repeat_limit = ((health["fail_streak"] or 0) >= 1
                            and rate_limited(health["last_status"]))

            if result.not_reached:
                # No request went out: not a poll, so the record stays as it
                # was and the streak does not grow. The board that met the
                # limit carries the failure, and the not-reached boards are
                # only as known as it is (review, 2026-12-03: a first limit
                # made them all "known" and the run ok), unless the board is
                # already in back-off itself.
                report.status = sources.WORKDAY_NOT_REACHED
                report.streak = health["fail_streak"] or 0
                report.known = bool(workday_limit_known) or (
                    report.streak >= BACKOFF_AFTER and rate_limited(health["last_status"]))
                reports.append(report)
                continue

            if not result.ok:
                report.status = f"FAIL {result.status}"
                report.known = rate_limited(result.status) and repeat_limit
                report.streak = (health["fail_streak"] or 0) + 1
                if kind == "workday" and rate_limited(result.status):
                    workday_limit_known = report.known
                db.mark_source_polled(con, source_id, report.status)
                reports.append(report)
                con.commit()
                continue

            seen: list[str] = list(result.skipped_ids) + list(result.deferred_ids)
            if result.partial:
                report.status = result.status
                report.limited = True
                report.known = repeat_limit
                report.streak = (health["fail_streak"] or 0) + 1
            if result.deferred_ids:
                report.status = (f"ok, {len(result.deferred_ids)} postings "
                                 f"{LEFT_FOR_NEXT_RUN} (Workday rate limit)")
                # A limit met partway is a limit: it counts toward the streak
                # and back-off, and a first one is news (review, 2026-12-03:
                # it used to reset the streak and could recur unseen).
                report.limited = True
                report.known = repeat_limit
                report.streak = (health["fail_streak"] or 0) + 1
                workday_limit_known = report.known
            for job in result.jobs:
                # An aggregator names a different employer on every posting.
                job_company_id = company_id
                employer = str(job.pop("employer", "") or "").strip()
                if employer:
                    job_company_id = db.upsert_company(
                        con, name=employer, slug=_employer_slug(con, employer, kind))
                seen.append(job["external_id"])
                # Pay is read before scoring, because scoring ranks on it.
                # The board's own pay field when it has one (n22), which is
                # the employer's declared range; the description otherwise.
                # A posting in another country the profile follows is read
                # in that country's pack: a bare "$" there is its currency
                # (ADR 0040). A board's pay field with no currency, on a
                # posting in one country, is in that country's currency,
                # opt-in or not. Otherwise, exactly as before.
                country = codes_text(posting_countries(job.get("location"), kind))
                elsewhere = followed_elsewhere(country, prefs)
                with _reading_in(elsewhere):
                    pay = (salary.in_country(job.pop("pay", None), _alone(country))
                           or salary.extract(job.get("description")))
                    job.update(salary.columns(pay))
                score, reasons, parts = _score(job, prefs, elsewhere)
                if score < min_score:
                    report.rejected += 1
                    continue
                with _reading_in(elsewhere):
                    track = job_track(job["title"], prefs)
                payload = {
                    **job,
                    "company_id": job_company_id,
                    "source_id": source_id,
                    "country": country,
                    "dedup_key": group_key(
                        dedup_key(job_company_id, job["title"], job.get("location")),
                        elsewhere),
                    "track": track,
                    "match_score": score,
                    "match_reasons": reasons,
                    "match_parts": parts,
                }
                if db.find_duplicate(con, payload) is not None:
                    report.duplicate += 1
                job_id, is_new = db.upsert_job(con, payload)
                report.kept += 1
                report.new += int(is_new)

            # An aggregator's answer is the newest few postings for a search,
            # so a posting missing from it has aged off the page, not closed
            # (ADR 0041); and a skipped one (no key) answered nothing at all.
            if kind not in BY_TITLE:
                db.close_missing_jobs(con, source_id, seen)
            db.mark_source_polled(con, source_id,
                                  report.status if report.limited else "ok",
                                  limited=report.limited)
            reports.append(report)
            con.commit()
    finally:
        con.close()
    return reports


@dataclass
class RescoreReport:
    jobs: int = 0
    with_pay: int = 0
    rejected_by_floor: int = 0
    changed: int = 0


def rescore(con, prefs: Preferences) -> RescoreReport:
    """Re-read pay and re-score every stored listing. No network.

    Discovery scores listings as it fetches them; a scoring change would
    otherwise wait for the next poll, and the before/after could not be
    compared on the same postings. Nothing is deleted: a job that now scores
    below the discovery minimum stays, with its new score and reasons.
    """
    report = RescoreReport()
    # Which country each posting is in, decided again with today's rules
    # (ADR 0040), before scoring reads it. No network.
    db.backfill_country(con)
    rows = con.execute(
        "SELECT id, title, description, location, remote, match_score, "
        "salary_min, salary_max, salary_period, salary_text, salary_currency, "
        "salary_source, country, dedup_key FROM jobs WHERE archived_at IS NULL").fetchall()
    for row in rows:
        job = dict(row)
        elsewhere = followed_elsewhere(job.pop("country"), prefs)
        # Its own group while read in another followed country (ADR 0040).
        key = group_key(job.pop("dedup_key"), elsewhere)
        if key != row["dedup_key"]:
            con.execute("UPDATE jobs SET dedup_key = ? WHERE id = ?", (key, row["id"]))
        # A figure from the board's own pay data is not re-read from the
        # text: the text never had it (n22), and a re-read would erase it.
        if job.get("salary_source") != "field":
            with _reading_in(elsewhere):
                job.update(salary.columns(salary.extract(job.get("description"))))
        score, reasons, parts = _score(job, prefs, elsewhere)
        report.jobs += 1
        report.with_pay += int(job["salary_min"] is not None)
        report.rejected_by_floor += int(score == 0 and "floor" in reasons[0])
        report.changed += int(score != row["match_score"])
        con.execute(
            "UPDATE jobs SET salary_min = :salary_min, salary_max = :salary_max, "
            "salary_period = :salary_period, salary_text = :salary_text, "
            "salary_currency = :salary_currency, salary_source = :salary_source, "
            "match_score = :score, match_reasons = :reasons, match_parts = :parts "
            "WHERE id = :id",
            {**{k: job.get(k) for k in ("salary_min", "salary_max", "salary_period",
                                        "salary_text", "salary_currency",
                                        "salary_source")},
             "score": score, "reasons": json.dumps(reasons), "parts": json.dumps(parts),
             "id": row["id"]})
    # What each posting asks for in education, read again with today's rules
    # (plan 32). No network either.
    db.backfill_degree(con, only_missing=False)
    return report


def _score(job: dict[str, Any], prefs: Preferences,
           elsewhere: str | None = None):
    """(score, reasons, parts): scoring.score_parts, read in the posting's
    other followed country when it has one."""
    from .scoring import score_parts

    if elsewhere is None:
        return score_parts(job, prefs)
    return score_parts(job, prefs, country=elsewhere)


def _alone(country: str | None) -> str | None:
    """The one country a posting is in, or None (both, or unknown)."""
    codes = codes_of(country)
    return next(iter(codes)) if len(codes) == 1 else None


def _reading_in(elsewhere: str | None):
    """Another followed country's pack for a block; nothing for home."""
    return countries.using(elsewhere) if elsewhere else nullcontext()
