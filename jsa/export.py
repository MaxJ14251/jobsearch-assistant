"""Your applications as a CSV file a spreadsheet opens (`jsa export`, and the
Pipeline page's "Download as a spreadsheet"; plan 2026-12-14).

A read-only report: it opens the tracker read only and changes nothing. The
columns are fixed here and a test pins them. Never in the file: the
profile (identity, pay floor), `applications.notes`, `next_action` (free
text you may have typed), contacts and outreach, drafts, inbox text.

An empty value stays an empty cell, never a guess: on 2026-12-14, 10 of 86
applications belonged to a job with no country recorded.
"""

from __future__ import annotations

import csv
import io
import os
import sqlite3
from datetime import date
from pathlib import Path

from . import db, outcomes
from .approvals import VIA_LABELS

COLUMNS = ("application id", "job id", "company", "title", "country", "location",
           "stage", "saved", "applied", "last activity", "next action due",
           "applied via", "reached", "closed", "quiet", "archived", "posting URL")

# A cell starting with one of these runs as a formula in Excel, and titles
# and company names come from job boards: such a cell is kept as text.
_FORMULA = ("=", "+", "-", "@", "\t", "\r")


def connect_read_only(path: Path) -> sqlite3.Connection:
    """The tracker, opened so that nothing through this connection can write.
    Raises sqlite3.OperationalError when there is no file (mode=ro never
    creates one)."""
    from urllib.parse import quote
    # Quoted: a folder name with a space, "?" or "#" would break the URI.
    con = sqlite3.connect(f"file:{quote(Path(path).as_posix(), safe='/:')}?mode=ro",
                          uri=True)
    con.row_factory = sqlite3.Row
    return con


def _day(stamp: str | None) -> str:
    """A stored UTC stamp as your local day, YYYY-MM-DD; empty if none."""
    when = db.local_date(stamp)
    return when.isoformat() if when else ""


def _due(value: str | None) -> str:
    """next_action_due is already a day; anything else is left empty."""
    try:
        return date.fromisoformat(str(value)[:10]).isoformat() if value else ""
    except ValueError:
        return ""


def _text(value) -> str:
    text = "" if value is None else str(value)
    return "'" + text if text.startswith(_FORMULA) else text


def rows(con: sqlite3.Connection) -> list[dict]:
    """One dict per application, archived ones included, keyed by COLUMNS."""
    happened = {o.application_id: o for o in outcomes.all_outcomes(con)}
    found = []
    for r in con.execute(
            "SELECT a.id, a.job_id, a.status, a.saved_at, a.applied_at, a.applied_via, "
            "       a.last_activity_at, a.next_action_due, a.archived_at, "
            "       j.title, j.country, j.location, j.url, c.name AS company "
            "  FROM applications a JOIN jobs j ON j.id = a.job_id "
            "  LEFT JOIN companies c ON c.id = j.company_id ORDER BY a.id"):
        o = happened.get(r["id"])
        found.append(dict(zip(COLUMNS, (
            r["id"], r["job_id"], _text(r["company"]), _text(r["title"]),
            _text(r["country"]), _text(r["location"]),
            (r["status"] or "").replace("_", " "),
            _day(r["saved_at"]), _day(r["applied_at"]), _day(r["last_activity_at"]),
            _due(r["next_action_due"]),
            VIA_LABELS.get(r["applied_via"] or "", ""),
            o.point.replace("_", " ") if o else "",
            ("yes" if o.closed else "no") if o else "",
            ("yes" if o.quiet else "no") if o else "",
            "yes" if r["archived_at"] else "no",
            _text(r["url"])))))
    return found


def _write_to(handle, con: sqlite3.Connection) -> int:
    found = rows(con)
    out = csv.DictWriter(handle, fieldnames=COLUMNS, lineterminator="\r\n")
    out.writeheader()
    out.writerows(found)
    return len(found)


def csv_text(con: sqlite3.Connection) -> str:
    """The file's text, for the Pipeline download (nothing goes on disk)."""
    buf = io.StringIO()
    _write_to(buf, con)
    return buf.getvalue()


def write(con: sqlite3.Connection, path: Path) -> int:
    """Write the CSV (UTF-8 with a BOM, so Excel reads accented names).
    Returns the number of rows. The text is built first and the file opened
    only after reading has succeeded (review, 2026-12-14)."""
    found = rows(con)
    buf = io.StringIO()
    out = csv.DictWriter(buf, fieldnames=COLUMNS, lineterminator="\r\n")
    out.writeheader()
    out.writerows(found)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        handle.write(buf.getvalue())
    return len(found)


# A target that is a database is never written: `--to jobsearch.db` would
# empty the tracker (review, 2026-12-14).
DATABASE_SUFFIXES = (".db", ".sqlite", ".sqlite3")
_TRACKER_SIDES = ("", "-wal", "-shm", "-journal")


def refused_target(target: Path, db_path: Path) -> str | None:
    """Why `target` must not be written, or None when it is fine."""
    def same(p: Path) -> str:
        return os.path.normcase(str(Path(p).expanduser().resolve()))
    where = same(target)
    if any(where == same(Path(str(db_path) + side)) for side in _TRACKER_SIDES):
        return f"{target} is the tracker (or one of its files)"
    if Path(target).name.lower().endswith(DATABASE_SUFFIXES):
        return f"{target} ends in {', '.join(DATABASE_SUFFIXES)}: a database, not a CSV"
    return None


def filename(today: date | None = None) -> str:
    return f"applications-{(today or date.today()).isoformat()}.csv"
