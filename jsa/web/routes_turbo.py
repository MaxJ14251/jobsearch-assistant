"""Turbo (plan 16): one match at a time; pass, interested, the drafting strip.

Moved from jsa/web.py without change (plan 24); see register()."""

from __future__ import annotations

from urllib.parse import urlencode

from fastapi import Form, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse

from .. import approvals
from ..scoring import stated_years
from . import attach_posting_state, plural
from . import _copies


def register(app, ctx) -> None:
    """Add this area's routes to `app`; shared helpers come from `ctx`."""
    connect = ctx.connect
    back_to_matches = ctx.back_to_matches
    learn_state = ctx.learn_state
    learned = ctx.learned
    match_connect = ctx.match_connect
    match_deck = ctx.match_deck
    match_filters = ctx.match_filters
    match_place = ctx.match_place
    new_rows = ctx.new_rows
    profile = ctx.profile
    render = ctx.render

    # --- Turbo (plan 16, ADR 0026): decide interest; never submit ----------

    TURBO_DECK = 100     # cards dealt per page; reloading deals the next ones

    def turbo_strip(con) -> str:
        from .. import turbo
        s = turbo.status(con)
        parts = []
        if s["queued"] + s["running"]:
            parts.append(f"Drafting: {s['running']} running, {s['queued']} waiting")
        if s["done_today"]:
            parts.append(f"{s['done_today']} drafted today")
        if s["pending_review"]:
            parts.append(f"{s['pending_review']} waiting in Review")
        if s["failed"]:
            parts.append(f"{len(s['failed'])} failed")
        if s["model_calls_today"]:
            parts.append(f"{plural(s['model_calls_today'], 'model call')} today")
        return " · ".join(parts)

    @app.get("/turbo", response_class=HTMLResponse)
    def turbo_page(request: Request, near: str = "", track: str = "",
                   degree: str = "", remote: str = "", home: str = "",
                   radius: str = "", anywhere: str = "", q: str = "",
                   msg: str = "", bad: int = 0, country: str = ""):
        from .. import countries, posting, roles, turbo
        from .. import where as country_of
        q = q.strip()
        where, params = match_filters(near, track, q, degree, remote, "", country)
        kept = [(k, v) for k, v in request.query_params.multi_items()
                if k not in ("msg", "bad")]
        origin, _, _, wanted, _ = match_place(not kept, home, radius, anywhere)
        prof = profile()
        # The country switch (ADR 0040): another followed country's deck has
        # no home in it, so no radius; the role line is that country's.
        view_code = country_of.view_of(country, country_of.followed(prof)[1])
        if view_code:
            origin, wanted = None, None
        con = match_connect(q)
        try:
            rows = learned(con, new_rows(con, where, params))
            rows, _, _ = match_deck(rows, _copies(con, rows), origin, wanted)
            more = len(rows) > TURBO_DECK
            rows = rows[:TURBO_DECK]
            fetched = {r["id"]: (r["description"], r["posted_at"]) for r in con.execute(
                "SELECT id, description, posted_at FROM jobs WHERE id IN (%s)"
                % ",".join("?" * len(rows)), [r["job_id"] for r in rows])} if rows else {}
            limit = turbo.daily_limit(prof)
            left = max(0, limit - turbo.queued_today(con))
            strip = turbo_strip(con)
            attach_posting_state(con, rows)
            learn = learn_state(con, prof)
        finally:
            con.close()
        for r in rows:
            text, r["posted_at"] = fetched.get(r["job_id"], (None, None))
            text = text or ""
            r["excerpt"] = posting.visible(text).text[:1200] if text else ""
            r["text_years"] = (None if r.get("years_required") is not None
                               else stated_years(text, r.get("country")))
            # Who holds this kind of job, nationwide (plan 33), or nothing.
            if view_code:
                with countries.using(view_code):
                    r["role"] = roles.for_title(r["title"])
            else:
                r["role"] = roles.for_title(r["title"])
        back = urlencode(kept)
        return render("turbo", "turbo", title="Turbo", rows=rows, more=more,
                      back_query=f"?{back}" if back else "", msg=msg, bad=bad,
                      blocker=turbo.drafting_blocker(prof), limit=limit,
                      left_today=left, strip=strip, learn=learn,
                      view_name=countries.get(view_code).NAME if view_code else "")

    def turbo_reply(js: str, back: str, message: str, bad: bool, page: str = "",
                    next_id: str = "", passed: int | None = None, **extra):
        """JSON for the page's script; a redirect when JavaScript is off.
        From the Matches cards (`page=matches`) it returns to Matches."""
        if js:
            return JSONResponse({"ok": not bad, "message": message, **extra})
        if page == "matches":
            return back_to_matches(back, message, bad, next_id=next_id, passed=passed)
        query = back.lstrip("?")
        joiner = "&" if query else ""
        return RedirectResponse(
            f"/turbo?{query}{joiner}{urlencode({'msg': message, 'bad': int(bad)})}",
            status_code=303)

    @app.post("/turbo/pass")
    def turbo_pass(job_id: int = Form(...), back: str = Form(""), js: str = Form(""),
                   page: str = Form(""), next: str = Form("")):
        from .. import turbo
        con = connect()
        try:
            turbo.pass_job(con, job_id)
            con.commit()
        except ValueError as exc:
            return turbo_reply(js, back, str(exc), True, page)
        finally:
            con.close()
        if page == "matches":
            return turbo_reply(js, back, "Not for you: hidden from your matches.", False,
                               page, next_id=next, passed=job_id)
        return turbo_reply(js, back, f"Passed. Undo with `jsa unpass {job_id}`.", False)

    @app.post("/turbo/unpass")
    def turbo_unpass(job_id: int = Form(...), back: str = Form(""), js: str = Form(""),
                     page: str = Form("")):
        from .. import turbo
        con = connect()
        try:
            turbo.unpass(con, job_id)
            con.commit()
        except ValueError as exc:
            return turbo_reply(js, back, str(exc), True, page)
        finally:
            con.close()
        return turbo_reply(js, back, "Back in your matches.", False, page,
                           next_id=str(job_id))

    @app.post("/turbo/interested")
    def turbo_interested(job_id: int = Form(...), back: str = Form(""),
                         js: str = Form("")):
        """Saves the job (your act) and, within the day's limit, queues its
        drafts. Submits nothing: there is no code path that could."""
        from .. import turbo
        con = connect()
        try:
            result = turbo.interested(con, job_id, profile())
            con.commit()
        except (ValueError, approvals.ApprovalError) as exc:
            return turbo_reply(js, back, str(exc), True)
        finally:
            con.close()
        if result.queued:
            app.state.worker.wake()
        return turbo_reply(js, back, result.message, False, queued=result.queued)

    @app.post("/turbo/cancel")
    def turbo_cancel(back: str = Form(""), js: str = Form("")):
        from .. import turbo
        con = connect()
        try:
            n = turbo.cancel_waiting(con)
            con.commit()
        finally:
            con.close()
        return turbo_reply(js, back, f"Cancelled {plural(n, 'waiting draft')}.", False)

    @app.get("/turbo/status")
    def turbo_status():
        from .. import turbo
        con = connect()
        try:
            return JSONResponse(turbo.status(con))
        finally:
            con.close()
