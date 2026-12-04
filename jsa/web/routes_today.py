"""Today: the redesign's home page (2026-10-27). One next step, this week's
applications (2026-12-04), what is waiting on you, three numbers and the
newest strong matches. It reads only; every action it points to lives on its
own page, and the weekly target's form posts to /settings/weekly-target."""

from __future__ import annotations

import sqlite3
from datetime import date, timedelta

from fastapi.responses import HTMLResponse

from .. import approvals, db

# Matches at or above this are "strong", as on Pipeline's empty-state note.
from .routes_pipeline import STRONG_MATCH


def next_step(counts: dict[str, int]) -> dict[str, str]:
    """The one thing most worth doing now, in the order a job search moves:
    a reply can change a stage, a draft blocks applying, a ready job is the
    point of it all, a due follow-up is a promise, saved jobs need drafts,
    and new strong matches need a decision."""
    n = counts
    if n["replies"]:
        return {"text": f"Confirm {plural_n(n['replies'], 'email reply', 'email replies')}",
                "href": "/replies", "action": "Open Replies"}
    if n["drafts"]:
        return {"text": f"Approve {plural_n(n['drafts'], 'draft')} so you can apply",
                "href": "/review", "action": "Open Review"}
    if n["ready"]:
        return {"text": f"Apply to {plural_n(n['ready'], 'ready job')}",
                "href": "/pipeline", "action": "Open Pipeline"}
    if n["due"]:
        return {"text": f"{plural_n(n['due'], 'follow-up')} due",
                "href": "/pipeline#first-due", "action": "Open Pipeline"}
    if n["outreach"]:
        return {"text": f"Approve {plural_n(n['outreach'], 'outreach message')}",
                "href": "/review", "action": "Open Review"}
    if n["undrafted"]:
        return {"text": f"Draft {plural_n(n['undrafted'], 'saved job')}",
                "href": "/pipeline", "action": "Open Pipeline"}
    if n["strong"]:
        # Nationwide, as the count is: a bare "/" applies the home radius
        # and showed far fewer (arena M3).
        return {"text": f"Look through {plural_n(n['strong'], 'strong new match', 'strong new matches')}",
                "href": "/?anywhere=1", "action": "Open Matches"}
    return {"text": "You're caught up", "href": "/", "action": "Browse matches"}


# The owner's weekly target, set on Today; absent or 0 shows none (weekly
# apply plan, 2026-12-04: shown, no default).
WEEKLY_TARGET_KEY = "weekly_target"
WEEKLY_TARGET_MAX = 30


def weekly_target(con: sqlite3.Connection) -> int | None:
    row = con.execute("SELECT value FROM settings WHERE key = ?",
                      (WEEKLY_TARGET_KEY,)).fetchone()
    try:
        n = int(row[0]) if row else 0
    except (TypeError, ValueError):
        return None
    return n if 0 < n <= WEEKLY_TARGET_MAX else None


def this_week(con: sqlite3.Connection, today: date | None = None) -> dict:
    """Applications sent this local week (Monday start, the owner's choice
    2026-12-04), whole days since the last one, and the target if set.

    Every applied_at counts, whatever stage the application has moved to
    since: a rejection later does not unsend it."""
    today = today or date.today()
    monday = today - timedelta(days=today.weekday())
    days = [d for d in (db.local_date(r[0]) for r in con.execute(
        "SELECT applied_at FROM applications WHERE applied_at IS NOT NULL")) if d]
    last = max(days, default=None)
    return {"sent": sum(1 for d in days if monday <= d <= today),
            "days_since": (today - last).days if last else None,
            "target": weekly_target(con)}


def plural_n(n: int, one: str, many: str | None = None) -> str:
    from . import plural
    return plural(n, one, many)


def register(app, ctx) -> None:
    connect = ctx.connect
    render = ctx.render

    @app.get("/today", response_class=HTMLResponse)
    def today_page(msg: str = "", bad: int = 0):
        from .. import applyqueue, turbo
        con = connect()
        try:
            one = lambda sql, *a: con.execute(sql, a).fetchone()[0]  # noqa: E731
            try:
                replies = one("SELECT COUNT(*) FROM inbox_replies WHERE state = 'pending'")
            except sqlite3.OperationalError:          # an older tracker: no inbox yet
                replies = 0
            session = applyqueue.ready_to_apply(con)["items"]
            week = this_week(con)
            counts = {
                "replies": replies,
                # Documents only: an outreach note waiting is not a draft
                # that stands between you and applying.
                "drafts": one("SELECT COUNT(*) FROM approvals WHERE decision = 'pending' "
                              "AND subject_type = 'document'"),
                "ready": len(session),
                "due": sum(1 for d in approvals.due_items(con, days=0)
                           if d.days_out is not None and d.days_out <= 0),
                "undrafted": len(turbo.batch_candidates(con)[0]),
                "strong": one("SELECT COUNT(*) FROM v_new_matches WHERE match_score >= ?",
                              STRONG_MATCH),
                "outreach": one("SELECT COUNT(*) FROM approvals WHERE decision = 'pending' "
                                "AND subject_type = 'outreach'"),
                "applied": one("SELECT COUNT(*) FROM applications WHERE status = 'applied' "
                               "AND archived_at IS NULL"),
            }
            newest = [dict(r) for r in con.execute(
                "SELECT job_id, title, company, location, match_score FROM v_new_matches "
                "WHERE match_score >= ? ORDER BY discovered_at DESC, match_score DESC LIMIT 5",
                (STRONG_MATCH,))]
        finally:
            con.close()
        return render("today", "today", title="Today", counts=counts,
                      step=next_step(counts), newest=newest, week=week,
                      next_ready=session[0] if session else None, msg=msg, bad=bad,
                      target_max=WEEKLY_TARGET_MAX, strong_at=STRONG_MATCH,
                      day=date.today().strftime("%A, %B %d").replace(" 0", " "))
