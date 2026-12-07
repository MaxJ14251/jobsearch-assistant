"""A fictional employer board mixing US and Canadian postings, for the
country switch tests (ADR 0040). Every name, figure and link is made up."""

from __future__ import annotations

import shutil
import tempfile
from pathlib import Path
from unittest import mock

TEXT = ("You will help customers with Python, SQL and APIs. "
        "Entry-level friendly. {pay}")

POSTINGS = [
    ("a1", "Support Engineer", "Austin, TX", "onsite", "Pay: $90,000 - $110,000 per year."),
    ("a2", "Support Engineer", "Toronto, ON", "onsite", "Salary: $95,000 - $115,000 per year."),
    ("a3", "Support Engineer", "Remote (United States | Canada)", "remote", ""),
    ("a4", "Support Engineer", "Calgary", "onsite",
     "Salary: $120,000 - $140,000 USD per year."),
    ("a5", "Support Engineer", "Remote", "remote", ""),
    ("a6", "Support Engineer", "Remote - CA", "remote", ""),
    ("a7", "Support Engineer", "Vancouver, BC", "remote", ""),
    ("a8", "Support Engineer", "Ontario - Remote", "remote", ""),
    ("a9", "Data Analyst", "Montreal, QC", "onsite", ""),
]

PROFILE = {
    "job_search_preferences": {
        "target_titles": ["Support Engineer", "Data Analyst"],
        "locations": ["Austin, TX", "Remote"],
        "compensation_floor": 125000,
    },
    "ats_keywords": {"have": ["Python", "SQL", "APIs"]},
}

ENTRY = {"company": "Example Board Co", "slug": "example-board-co", "kind": "greenhouse",
         "board": "exampleboardco", "verified": True}


def jobs():
    return [{"external_id": ext, "title": title, "location": location, "remote": remote,
             "url": f"https://boards.example.test/{ext}",
             "description": TEXT.format(pay=pay)}
            for ext, title, location, remote, pay in POSTINGS]


def run_discover(db_path: Path, profile: dict, min_score: float = 0.35):
    """One discovery over the fixture board into `db_path`; no network. The
    followed countries' own employer lists are left out here (their tests
    read them on purpose)."""
    from jsa import db, discover, sources

    db.init_db(db_path)
    real = db.connect
    with mock.patch("jsa.discover.load_profile", return_value=profile), \
         mock.patch("jsa.discover.load_sources", return_value=[dict(ENTRY)]), \
         mock.patch("jsa.discover.load_followed_sources", return_value=[]), \
         mock.patch("jsa.db.upgrade", return_value=[]), \
         mock.patch("jsa.db.connect", side_effect=lambda *a, **k: real(db_path)), \
         mock.patch("jsa.sources.fetch",
                    side_effect=lambda entry: sources.FetchResult(True, jobs(), "ok")):
        return discover.discover(min_score=min_score)


def stored(db_path: Path) -> dict[str, tuple]:
    """external id -> (score, reasons, currency) for every stored posting."""
    import json
    import sqlite3

    con = sqlite3.connect(db_path)
    try:
        return {ext: (score, tuple(json.loads(reasons)), currency)
                for ext, score, reasons, currency in con.execute(
                    "SELECT external_id, match_score, match_reasons, salary_currency "
                    "FROM jobs ORDER BY external_id")}
    finally:
        con.close()


def scratch() -> tuple[Path, callable]:
    folder = Path(tempfile.mkdtemp())
    return folder, lambda: shutil.rmtree(folder, True)
