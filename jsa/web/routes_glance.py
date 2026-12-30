"""Seven Seconds: someone looks at a resume for a few seconds, and the page
comes back with only what they remembered lit (jsa/glance.py). Writes only
`glances`: never a document, an approval or the profile."""

from __future__ import annotations

import re

from fastapi import Form
from fastapi.responses import HTMLResponse, RedirectResponse

from .. import glance

HOME = "/seven-seconds"


def register(app, ctx) -> None:
    connect, profile = ctx.connect, ctx.profile
    render, not_found, out_dir = ctx.render, ctx.not_found, ctx.out_dir

    def subject(con, which: str, ident: str):
        """(page, document id or None, stranger id) for a URL, or None."""
        if which == "resume" and ident.isdecimal() and len(ident) < 12:
            page = glance.document_page(con, int(ident), out_dir(), profile())
            return (page, int(ident), "") if page else None
        if which == "stranger":
            page = glance.stranger_page(ident)
            return (page, None, ident) if page else None
        return None

    def line_number(value: str, page) -> int | None:
        n = int(value) if value.isdecimal() and len(value) < 6 else -1
        return n if glance.can_move(page, n) else None

    @app.get(HOME, response_class=HTMLResponse)
    def home():
        con = connect()
        try:
            docs = glance.documents(con)
            tried = {r[0] for r in con.execute(
                "SELECT DISTINCT stranger FROM glances WHERE archived_at IS NULL AND stranger IS NOT NULL")}
        finally:
            con.close()
        return render("glances", page="glance", title="Seven seconds", docs=docs, tried=tried,
                      strangers=glance.strangers())

    @app.get(HOME + "/{which}/{ident}", response_class=HTMLResponse)
    def look(which: str, ident: str, up: str = "", seconds: str = ""):
        con = connect()
        try:
            found = subject(con, which, ident)
        finally:
            con.close()
        if found is None:
            return not_found("resume to look at")
        page = found[0]
        moved = line_number(up, page)
        if moved is not None:
            glance.move_up(page, moved)
        length = int(seconds) if seconds in map(str, glance.SECONDS) else glance.SECONDS[0]
        return render("glance", page="glance", title="Seven seconds", p=page, which=which, ident=ident,
                      moved=moved, seconds=length, choices=glance.SECONDS, max_said=glance.MAX_SAID)

    @app.post(HOME + "/{which}/{ident}")
    def looked(which: str, ident: str, said: str = Form(""), role: str = Form(""), keep: str = Form(""),
               seconds: str = Form(""), up: str = Form(""), unseen: str = Form("")):
        con = connect()
        try:
            found = subject(con, which, ident)
            if found is None:
                return not_found("resume to look at")
            page, document_id, stranger = found
            lines = {x.n for x in page.content}
            missing = sorted({int(n) for n in unseen.split(",") if n.isdecimal() and len(n) < 6} & lines)
            glance.save(con, document_id=document_id, stranger=stranger, said=said, role=role, keep=keep,
                        seconds=int(seconds) if seconds in map(str, glance.SECONDS) else glance.SECONDS[0],
                        moved=line_number(up, page), unseen=missing)
            con.commit()
        finally:
            con.close()
        return RedirectResponse(f"{HOME}/{which}/{ident}/seen?new=1", status_code=303)

    @app.get(HOME + "/{which}/{ident}/seen", response_class=HTMLResponse)
    def seen(which: str, ident: str, new: str = "", look: str = "", everyone: str = ""):
        con = connect()
        try:
            found = subject(con, which, ident)
            if found is None:
                return not_found("resume to look at")
            page, document_id, stranger = found
            rows = glance.looks(con, page, document_id, stranger)
        finally:
            con.close()
        if not rows:
            return RedirectResponse(f"{HOME}/{which}/{ident}", status_code=303)
        # A stranger's resume is tried by one person again and again: only the
        # look at hand means anything, never a tally.
        everyone = bool(everyone) and len(rows) > 1 and which == "resume"
        at = next((i for i, r in enumerate(rows) if str(r["id"]) == look), len(rows) - 1)
        one = rows[at]
        if one["moved"] is not None and not everyone:
            glance.move_up(page, one["moved"])
        s = glance.summary(page, rows if everyone else [one])
        if which == "resume":            # trials need every reader, whichever is shown
            trials = {w["text"]: w["trials"] for part in ("missed", "landed", "below")
                      for w in glance.summary(page, rows)[part]}
            for w in s["missed"] + s["landed"]:
                w["trials"] = trials.get(w["text"])
        data = {"everyone": everyone, "readers": len(rows), "caught": s["caught"], "total": s["lines"],
                "memories": [] if everyone else [
                    {"lines": {n: glance.in_browser(page.lines[n].text, spans)
                               for n, spans in m["lines"].items()}} for m in one["memories"]]}
        return render("glanced", page="glance", title="What got through", p=page, which=which, ident=ident,
                      looks=rows, one=one, at=at, everyone=everyone, s=s, fresh=bool(new) and not everyone, data=data)

    def change(which: str, ident: str, look: str, act):
        """Run act(con, page, look number) if that look was at this resume."""
        con = connect()
        try:
            found = subject(con, which, ident)
            if found is None:
                return False
            n = int(look) if look.isdecimal() and len(look) < 19 else 0
            if glance.owns(con, n, found[1], found[2]):
                act(con, found[0], n)
                con.commit()
            return True
        finally:
            con.close()

    @app.post(HOME + "/{which}/{ident}/place")
    def place(which: str, ident: str, look: str = Form(""), memory: str = Form(""), line: str = Form("")):
        def act(con, page, n):
            to = int(line) if re.fullmatch(r"-?\d{1,5}", line) else None
            if memory.isdecimal() and len(memory) < 4 and (to in (None, -1) or to in {x.n for x in page.content}):
                glance.place(con, n, int(memory), to)
        if not change(which, ident, look, act):
            return not_found("resume to look at")
        spot = f"#m-{memory}" if memory.isdecimal() and len(memory) < 4 else ""
        keep = f"?look={look}" if look.isdecimal() else ""
        return RedirectResponse(f"{HOME}/{which}/{ident}/seen{keep}{spot}", status_code=303)

    @app.post(HOME + "/{which}/{ident}/forget")
    def forget(which: str, ident: str, look: str = Form("")):
        if not change(which, ident, look, lambda con, page, n: glance.forget(con, n)):
            return not_found("resume to look at")
        return RedirectResponse(f"{HOME}/{which}/{ident}/seen", status_code=303)
