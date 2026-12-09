"""Today: the redesign's home page (2026-10-27). One next step, this week's
applications (2026-12-04), what is waiting on you, three numbers and the
newest strong matches. It reads only; every action it points to lives on its
own page, and the weekly target's form posts to /settings/weekly-target."""

from __future__ import annotations

import sqlite3
from datetime import date, timedelta
from urllib.parse import urlencode

from fastapi.responses import HTMLResponse, RedirectResponse

from .. import approvals, countries, db
from . import source_credits
from ..inbox import BEFORE_APPLIED

# Matches at or above this are "strong", as on Pipeline's empty-state note.
from .routes_pipeline import STRONG_MATCH
from .routes_companies import known_in_queue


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


# Saved and ready jobs gone quiet, listed on Today with the person's three
# buttons (weekly apply plan, 2026-12-04). Measured that day: 6 stale ready
# and 20 stale saved on open postings, and Today showed none of them.
STALE_STAGES = ("saved", "ready")
STALE_SHOWN = 5
KEEP_DAYS = 7


def stale_queue(con: sqlite3.Connection, today: date | None = None,
                session: list[dict] | None = None) -> dict:
    """{items: the first STALE_SHOWN, more: how many past those, closed: how
    many stale ones are on postings that have closed}.

    Quiet means approvals.QUIET_DAYS (the owner's threshold, the same rule
    `jsa due` uses) since the last activity, else since it was saved. A job
    kept with "keep" is left out until its date. Ready jobs first, then the
    quietest."""
    from .. import applyqueue
    today = today or date.today()
    if session is None:
        session = applyqueue.ready_to_apply(con)["items"]
    in_session = {i["job_id"]: i["apply_url"] for i in session}
    rows = con.execute(
        "SELECT a.job_id, a.status, a.snoozed_until, "
        "       COALESCE(a.last_activity_at, a.saved_at) AS since, "
        "       j.title, j.url, j.external_id, j.closed_at, j.archived_at, "
        "       c.name AS company, s.kind, s.url AS source_url "
        "  FROM applications a JOIN jobs j ON j.id = a.job_id "
        "  LEFT JOIN companies c ON c.id = j.company_id "
        "  LEFT JOIN sources s ON s.id = j.source_id "
        " WHERE a.archived_at IS NULL AND a.status IN (?, ?)", STALE_STAGES).fetchall()
    found, closed = [], 0
    for r in rows:
        seen = db.local_date(r["since"])
        quiet = (today - seen).days if seen else None
        if quiet is None or quiet < approvals.QUIET_DAYS:
            continue
        if r["closed_at"] or r["archived_at"]:
            closed += 1
            continue
        if (r["snoozed_until"] or "") > today.isoformat():
            continue
        session_url = in_session.get(r["job_id"])
        found.append({
            "job_id": r["job_id"], "status": r["status"], "title": r["title"],
            "company": r["company"] or "", "quiet_days": quiet,
            "apply_url": (session_url + "#jsa-apply-session") if session_url else
                         applyqueue.form_link(r["kind"], r["source_url"],
                                              r["external_id"], r["url"]),
        })
    found.sort(key=lambda i: (i["status"] != "ready", -i["quiet_days"], i["job_id"]))
    return {"items": found[:STALE_SHOWN], "more": max(0, len(found) - STALE_SHOWN),
            "closed": closed}


def plural_n(n: int, one: str, many: str | None = None) -> str:
    from . import plural
    return plural(n, one, many)


def register(app, ctx) -> None:
    connect = ctx.connect
    profile = ctx.profile
    render = ctx.render

    @app.get("/today", response_class=HTMLResponse)
    def today_page(msg: str = "", bad: int = 0):
        from .. import applyqueue, turbo
        from .. import where as country_of
        # Strong matches count the home view only (ADR 0040): with no other
        # country followed, "1=1" and the numbers are as they always were.
        home_view, home_params = country_of.home_clause(profile())
        con = connect()
        try:
            one = lambda sql, *a: con.execute(sql, a).fetchone()[0]  # noqa: E731
            try:
                replies = one("SELECT COUNT(*) FROM inbox_replies WHERE state = 'pending'")
            except sqlite3.OperationalError:          # an older tracker: no inbox yet
                replies = 0
            session = applyqueue.ready_to_apply(con)["items"]
            week = this_week(con)
            stale = stale_queue(con, session=session)
            # An aggregator's listing names its source here too (ADR 0041).
            shown = stale["items"] + session[:1]
            credits = source_credits(con, [i["job_id"] for i in shown])
            for item in shown:
                item["credit"] = credits.get(item["job_id"])
            # Due and gone quiet, shown as two numbers so a date you set
            # stays distinct (2026-12-04). Quiet counts sent applications
            # only: a saved or ready job is not waiting on a reply (review
            # 2026-12-04: counting them read 61 where 14 were applied).
            attention = approvals.due_items(con, days=0)
            counts = {
                "replies": replies,
                # Documents only: an outreach note waiting is not a draft
                # that stands between you and applying.
                "drafts": one("SELECT COUNT(*) FROM approvals WHERE decision = 'pending' "
                              "AND subject_type = 'document'"),
                "ready": len(session),
                "due": sum(1 for d in attention
                           if d.days_out is not None and d.days_out <= 0),
                "quiet": sum(1 for d in attention
                             if d.days_out is None and d.status not in BEFORE_APPLIED),
                "undrafted": len(turbo.batch_candidates(con)[0]),
                "strong": con.execute(
                    "SELECT COUNT(*) FROM v_new_matches m WHERE m.match_score >= :strong "
                    f"AND {home_view}", {**home_params, "strong": STRONG_MATCH}).fetchone()[0],
                "outreach": one("SELECT COUNT(*) FROM approvals WHERE decision = 'pending' "
                                "AND subject_type = 'outreach'"),
                "applied": one("SELECT COUNT(*) FROM applications WHERE status = 'applied' "
                               "AND archived_at IS NULL"),
                # Companies in your queue where you know someone (plan
                # warm-paths, 2026-12-04); no line when 0.
                "known": known_in_queue(con),
            }
            # Each other followed country's strong matches, as one line
            # linking to its view (ADR 0040); none without the opt-in.
            _, also = country_of.followed(profile())
            elsewhere = []
            for code in also:
                clause, extra = country_of.view_clause(code, also)
                elsewhere.append({"code": code, "name": countries.get(code).NAME,
                                  "strong": con.execute(
                                      "SELECT COUNT(*) FROM v_new_matches m WHERE "
                                      f"m.match_score >= :strong AND {clause}",
                                      {**extra, "strong": STRONG_MATCH}).fetchone()[0]})
            newest = [dict(r) for r in con.execute(
                "SELECT m.job_id, m.title, m.company, m.location, m.match_score "
                "FROM v_new_matches m WHERE m.match_score >= :strong "
                f"AND {home_view} ORDER BY m.discovered_at DESC, m.match_score DESC LIMIT 5",
                {**home_params, "strong": STRONG_MATCH})]
            credits = source_credits(con, [m["job_id"] for m in newest])
            for m in newest:
                m["credit"] = credits.get(m["job_id"])
        finally:
            con.close()
        return render("today", "today", title="Today", counts=counts,
                      step=next_step(counts), newest=newest, week=week,
                      next_ready=session[0] if session else None, msg=msg, bad=bad,
                      stale=stale, quiet_days=approvals.QUIET_DAYS, elsewhere=elsewhere,
                      target_max=WEEKLY_TARGET_MAX, strong_at=STRONG_MATCH,
                      day=date.today().strftime("%A, %B %d").replace(" 0", " "))

    @app.post("/job/{job_id}/keep")
    def keep_job(job_id: int):
        """"Keep" on Today's stale list: out of sight for KEEP_DAYS. Writes only
        snoozed_until: no event, no stage, no last_activity_at, so keeping a
        job is never mistaken for progress on it."""
        until = (date.today() + timedelta(days=KEEP_DAYS)).isoformat()
        con = connect()
        try:
            changed = con.execute(
                "UPDATE applications SET snoozed_until = ? WHERE job_id = ? "
                "AND archived_at IS NULL AND status IN (?, ?)",
                (until, job_id, *STALE_STAGES)).rowcount
            con.commit()
        finally:
            con.close()
        if not changed:
            return RedirectResponse("/today?" + urlencode(
                {"msg": "Only a saved or ready job can be kept.", "bad": 1}),
                status_code=303)
        return RedirectResponse("/today?" + urlencode(
            {"msg": f"Kept. It is out of sight until {until}.", "bad": 0}),
            status_code=303)
