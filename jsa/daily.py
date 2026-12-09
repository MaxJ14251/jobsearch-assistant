"""`jsa daily`: backup, discovery and the inbox in one run, and what's new.

ADR 0028. The owner schedules this command (Task Scheduler, cron); the tool
never creates a schedule. Each step runs even when the one before it failed,
the run is recorded in `daily_runs`, and a UTF-8 log is written beside the
tracker whatever the console's encoding.
"""

from __future__ import annotations

import json
import re
import sqlite3
import sys
from dataclasses import asdict, dataclass, field
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from . import db
from .sources import CREDITS
from .words import plural

STEPS = ("backup", "discover", "inbox")
LOG_KEEP_DAYS = 30
_LOG_NAME = re.compile(r"^daily-(\d{4}-\d{2}-\d{2})\.log$")
# jsa doctor mentions a daily run older than this, once one has ever run.
STALE_DAYS = 3


@dataclass
class Step:
    name: str
    state: str          # ok | failed | skipped
    detail: str = ""
    # discover only: each failing or skipped feed (feed_list); kept in the
    # run's summary, not in steps_json.
    feeds: list[dict[str, Any]] = field(default_factory=list, compare=False, repr=False)


@dataclass
class Run:
    id: int | None
    started_at: str
    steps: list[Step] = field(default_factory=list)
    summary: dict[str, Any] = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        return all(s.state != "failed" for s in self.steps)


def _db_path(db_path: Path | None) -> Path:
    from .config import DB_PATH
    return Path(db_path or DB_PATH)


def logs_dir(db_path: Path | None = None) -> Path:
    return _db_path(db_path).parent / "logs"


# --- the steps ------------------------------------------------------------------


def _backup(db_path: Path) -> Step:
    from . import backup
    path = backup.make(backup.default_root(db_path), label="daily", db_path=db_path)
    check = backup.verify(path)
    if check.ok:                       # never prune good copies for a bad one
        backup.prune(backup.default_root(db_path))
    if not check.ok:
        return Step("backup", "failed", "copy does not verify: " + "; ".join(check.problems))
    return Step("backup", "ok", f"{check.tables} tables, {check.rows} rows, "
                                f"{check.files} files, verified")


def _feed_state(status: str) -> str:
    if status.startswith("FAIL"):
        return "failed"
    return "not reached" if status.startswith("not reached") else "skipped"


def feed_list(reports: list[Any]) -> list[dict[str, Any]]:
    """Each feed that failed, was backed off or was not reached this run,
    with the days since its last poll that worked (None: never recorded).
    Feed health, plan 2026-12-03."""
    from datetime import date
    today = date.today()
    out = []
    for r in reports:
        status = str(r.status)
        limited = bool(getattr(r, "limited", False))
        if not limited and not status.startswith(
                ("FAIL", "skipped: rate limited", "not reached")):
            continue
        last = db.local_date(getattr(r, "last_ok_at", None))
        out.append({"name": r.company, "kind": r.kind,
                    "state": "limited" if limited else _feed_state(status),
                    "detail": status, "known": bool(getattr(r, "known", False)),
                    "days": (today - last).days if last else None})
    return out


def _discover(db_path: Path | None = None) -> Step:
    from . import discover
    reports = discover.discover(db_path=db_path)
    feeds = feed_list(reports)
    # Owner's decision, 2026-12-03: a feed already in back-off (a limit seen
    # again, a skip, a Workday board not reached) is listed, not failed, so
    # "failed" means something new went wrong. Measured that day: the last
    # 10 daily runs were all failed by the same 13 rate-limited feeds.
    # A feed limited partway counts too: a first limit is news wherever it
    # was met (review, 2026-12-03).
    failed = [f["name"] for f in feeds
              if f["state"] in ("failed", "limited") and not f["known"]]
    new = sum(getattr(r, "new", 0) for r in reports)
    polled = sum(1 for r in reports if str(r.status).startswith(("ok", "FAIL")))
    detail = f"{plural(polled, 'feed')}, {plural(new, 'new posting')}"
    if failed:
        detail += f"; {plural(len(failed), 'feed')} failed: {', '.join(failed)}"
    known = sum(1 for f in feeds if f["known"])
    if known:
        detail += f"; {plural(known, 'stale feed')} already reported"
    # Not reached behind a new limit: listed, not failed, and not "known".
    others = len(feeds) - len(failed) - known
    if others:
        detail += f"; {plural(others, 'feed')} not reached"
    return Step("discover", "failed" if failed else "ok", detail, feeds=feeds)


def _inbox(db_path: Path) -> Step:
    from . import inbox
    if inbox.settings() is None:
        return Step("inbox", "skipped", "not set up")
    con = db.connect(db_path)
    try:
        report = inbox.fetch(con)
        con.commit()
    finally:
        con.close()
    return Step("inbox", "ok", f"{plural(report.stored, 'new reply', 'new replies')}")


def _run_step(name: str, db_path: Path) -> Step:
    try:
        if name == "backup":
            return _backup(db_path)
        if name == "discover":
            return _discover(db_path)
        return _inbox(db_path)
    except Exception as exc:  # noqa: BLE001 - one failed step never stops the next
        first = (str(exc).strip().splitlines() or [type(exc).__name__])[0]
        return Step(name, "failed", first[:300])


# --- the summary ------------------------------------------------------------------


def _profile() -> dict | None:
    """The live profile, for which country's matches the summary counts; a
    missing or broken one counts them all, as before."""
    from .config import load_profile
    try:
        return load_profile()
    except Exception:  # noqa: BLE001 - a summary never fails on the profile
        return None


def summarize(con: sqlite3.Connection, since: str,
              week_of: date | None = None, profile: dict | None = None) -> dict[str, Any]:
    """What's new since `since` (a stored UTC stamp). With `week_of` (a
    Monday), also the week before it: see last_week(). New matches count the
    profile's home view (ADR 0040): with no other country followed, all."""
    from . import approvals
    from .where import home_clause

    home_view, home_params = home_clause(profile)
    new = con.execute(
        "SELECT m.job_id, m.title, m.company, m.match_score, "
        "(SELECT s.kind FROM jobs j JOIN sources s ON s.id = j.source_id "
        "WHERE j.id = m.job_id) AS source_kind FROM v_new_matches m "
        f"WHERE m.discovered_at > :since AND {home_view} ORDER BY m.match_score DESC",
        {**home_params, "since": since}).fetchall()
    # "Due" is due today or overdue, and "drafts" are documents, as on Today
    # and Pipeline's anchor (arena M1, 2026-10-27).
    due = approvals.due_items(con, days=0)
    return {
        "since": since,
        "new_matches": len(new),
        "top": [{"job_id": r["job_id"], "title": r["title"], "company": r["company"],
                 "score": round(r["match_score"] or 0, 2),
                 # An aggregator's listing names its source (ADR 0041).
                 **({"credit": CREDITS[r["source_kind"]]}
                    if r["source_kind"] in CREDITS else {})} for r in new[:5]],
        "replies": con.execute("SELECT COUNT(*) FROM inbox_replies "
                               "WHERE state = 'pending'").fetchone()[0],
        "due": sum(1 for d in due if d.days_out is not None and d.days_out <= 0),
        "review": con.execute("SELECT COUNT(*) FROM approvals WHERE decision = 'pending' "
                              "AND subject_type = 'document'").fetchone()[0],
        "model_calls": _yesterday(con),
        **({"week": last_week(con, week_of)} if week_of else {}),
    }


def last_week(con: sqlite3.Connection, monday: date) -> dict[str, Any]:
    """The local week before `monday` (weekly apply plan, 2026-12-04):
    applications sent, replies heard (as `jsa outcomes` counts hearing back:
    not an automatic receipt, not a reply you dismissed) and the median
    posting age at application, so the owner's own data can show whether
    applying early pays. Counts only."""
    import statistics

    from .outcomes import posting_age
    start, end = monday - timedelta(days=7), monday - timedelta(days=1)
    within = lambda stamp: (lambda d: d is not None and start <= d <= end)(  # noqa: E731
        db.local_date(stamp))
    sent = [r for r in con.execute(
        "SELECT a.applied_at, j.posted_at, j.discovered_at FROM applications a "
        "JOIN jobs j ON j.id = a.job_id WHERE a.applied_at IS NOT NULL")
        if within(r["applied_at"])]
    ages = [a for a in (posting_age(r["posted_at"], r["discovered_at"], r["applied_at"])
                        for r in sent) if a is not None]
    replies = sum(1 for (at,) in con.execute(
        "SELECT received_at FROM inbox_replies WHERE kind != 'received' "
        "AND state != 'dismissed'") if within(at))
    return {"from": start.isoformat(), "to": end.isoformat(), "sent": len(sent),
            "replies": replies,
            "median_age_days": round(statistics.median(ages)) if ages else None}


def week_line(week: dict[str, Any]) -> str:
    line = (f"Last week: {plural(week.get('sent', 0), 'application')} sent, "
            f"{plural(week.get('replies', 0), 'reply', 'replies')} heard")
    if week.get("median_age_days") is not None:
        line += f", median posting age {plural(week['median_age_days'], 'day')}"
    return line


def _yesterday(con: sqlite3.Connection) -> dict[str, int]:
    """Yesterday's model calls (plan 26): what the day before this run cost."""
    from . import ledger
    spent = ledger.on_day(date.today() - timedelta(days=1), con)
    return {"calls": spent.calls, "tokens_in": spent.tokens_in,
            "tokens_out": spent.tokens_out}


def feed_age(days: int | None) -> str:
    """'last worked 10 days ago', for a stale feed."""
    if days is None:
        return "last worked: never recorded"
    if days == 0:
        return "last worked today"
    return f"last worked {plural(days, 'day')} ago"


def summary_line(summary: dict[str, Any]) -> str:
    return (f"{plural(summary.get('new_matches', 0), 'new match', 'new matches')} · "
            f"{plural(summary.get('replies', 0), 'reply', 'replies')} to confirm · "
            f"{plural(summary.get('due', 0), 'follow-up')} due · "
            f"{plural(summary.get('review', 0), 'draft')} waiting in Review")


# --- the run --------------------------------------------------------------------------


def latest(con: sqlite3.Connection, *, unseen: bool = False) -> sqlite3.Row | None:
    sql = "SELECT * FROM daily_runs"
    if unseen:
        sql += " WHERE seen_at IS NULL AND finished_at IS NOT NULL"
    return con.execute(sql + " ORDER BY id DESC LIMIT 1").fetchone()


def run(skip: tuple[str, ...] = (), db_path: Path | None = None,
        now: datetime | None = None) -> Run:
    """Every step in order, each one's result kept; then the summary."""
    db_path = _db_path(db_path)
    now = now or datetime.now(timezone.utc)
    started = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    db.upgrade(db_path)       # an older tracker has no daily_runs table yet
    con = db.connect(db_path)
    try:
        before = latest(con)
        # From the end of the run before: what it found, it already reported.
        since = (before["finished_at"] or before["started_at"]) if before else (
            now - timedelta(hours=24)).strftime("%Y-%m-%dT%H:%M:%SZ")
        # The weekly line: on the first run of a local week (Monday start,
        # the owner's choice 2026-12-04), once.
        today = now.astimezone().date()
        monday = today - timedelta(days=today.weekday())
        # Only a finished run counts: a first run that crashed (2026-12-06)
        # never printed the line, so the next one must.
        done = con.execute("SELECT started_at FROM daily_runs WHERE "
                           "finished_at IS NOT NULL ORDER BY id DESC LIMIT 1"
                           ).fetchone()
        last_run = db.local_date(done["started_at"]) if done else None
        week_of = monday if last_run is None or last_run < monday else None
        cur = con.execute("INSERT INTO daily_runs (started_at) VALUES (?)", (started,))
        con.commit()
        result = Run(cur.lastrowid, started)
    finally:
        con.close()

    for name in STEPS:
        if name in skip:
            result.steps.append(Step(name, "skipped", "--skip"))
        else:
            result.steps.append(_run_step(name, db_path))

    con = db.connect(db_path)
    try:
        result.summary = summarize(con, since, week_of, _profile())
        result.summary["failed"] = [s.name for s in result.steps if s.state == "failed"]
        # Was the failed step's text; now each failing or skipped feed with
        # the days since it last worked (feed health, 2026-12-03).
        result.summary["feeds"] = next((s.feeds for s in result.steps
                                        if s.name == "discover"), [])
        steps = [{k: v for k, v in asdict(s).items() if k != "feeds"}
                 for s in result.steps]
        con.execute(
            "UPDATE daily_runs SET finished_at = ?, ok = ?, steps_json = ?, "
            "summary_json = ? WHERE id = ?",
            (db.utcnow(), int(result.ok), json.dumps(steps),
             json.dumps(result.summary), result.id))
        con.commit()
    finally:
        con.close()
    write_log(result, db_path)
    return result


def report(result: Run) -> str:
    lines = [f"jsa daily -- {db.local_time(result.started_at)}"]
    for s in result.steps:
        lines.append(f"  {s.name:<9} {s.state:<8} {s.detail}")
    feeds = result.summary.get("feeds")
    if isinstance(feeds, list) and feeds:
        lines.append("")
        lines.append("stale feeds:")
        for f in feeds:
            lines.append(f"  {f['name']}: {f['detail']}; {feed_age(f.get('days'))}")
    lines.append("")
    lines.append(f"since {db.local_time(result.summary.get('since'))}: "
                 + summary_line(result.summary))
    for t in result.summary.get("top") or []:
        credit = f" (listing from {t['credit'][0]}, {t['credit'][1]})" if t.get("credit") else ""
        lines.append(f"  {t['score']:.2f}  #{t['job_id']} {t['company']} — {t['title']}{credit}")
    if result.summary.get("week"):
        lines.append(week_line(result.summary["week"]))
    calls = result.summary.get("model_calls") or {}
    if calls.get("calls"):
        tokens = (f", {calls['tokens_in']:,} tokens in / {calls['tokens_out']:,} out"
                  if calls.get("tokens_in") or calls.get("tokens_out") else "")
        lines.append(f"yesterday: {plural(calls['calls'], 'model call')}{tokens} (jsa usage)")
    lines.append("")
    lines.append("ok" if result.ok else
                 "FAILED: " + ", ".join(result.summary.get("failed") or []))
    return "\n".join(lines)


def write_log(result: Run, db_path: Path | None = None) -> Path:
    """Append to logs/daily-YYYY-MM-DD.log in UTF-8, and drop logs older than
    LOG_KEEP_DAYS. Under Task Scheduler stdout can't hold "—"; the log can."""
    folder = logs_dir(db_path)
    folder.mkdir(parents=True, exist_ok=True)
    today = datetime.now().date()
    path = folder / f"daily-{today.isoformat()}.log"
    with path.open("a", encoding="utf-8") as fh:
        fh.write(report(result) + "\n\n")
    for old in folder.iterdir():
        m = _LOG_NAME.match(old.name)
        if m and (today - datetime.strptime(m[1], "%Y-%m-%d").date()).days > LOG_KEEP_DAYS:
            old.unlink()
    return path


def schedule_help(at: str = "07:00") -> str:
    """The command the OWNER runs to schedule this. Printed, never run."""
    from .config import HOME as ROOT       # where `jsa daily` runs from
    python = Path(sys.executable)
    windows = (f'schtasks /Create /SC DAILY /ST {at} /TN "jsa daily" /TR '
               f'"cmd /c cd /d \\"{ROOT}\\" && \\"{python}\\" -X utf8 -m jsa daily"')
    hour, minute = (at.split(":") + ["0"])[:2]
    cron = (f"{int(minute)} {int(hour)} * * * cd \"{ROOT}\" && "
            f"\"{python}\" -X utf8 -m jsa daily")
    head = ("To run `jsa daily` every day, run this yourself. This command "
            "changed nothing and scheduled nothing.\n\n")
    if sys.platform == "win32":
        return (head + f"In Command Prompt:\n  {windows}\n\n"
                'To remove it: schtasks /Delete /TN "jsa daily"')
    return head + f"Add this line with `crontab -e`:\n  {cron}"
