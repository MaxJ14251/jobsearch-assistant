"""Seven Seconds: someone looks at a resume for a few seconds, and the page
comes back with only what they remembered lit (jsa/glance.py). Writes only
`glances`: never a document, an approval or the profile."""

from __future__ import annotations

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
               seconds: str = Form(""), up: str = Form("")):
        con = connect()
        try:
            found = subject(con, which, ident)
            if found is None:
                return not_found("resume to look at")
            page, document_id, stranger = found
            glance.save(con, document_id=document_id, stranger=stranger, said=said, role=role, keep=keep,
                        seconds=int(seconds) if seconds in map(str, glance.SECONDS) else glance.SECONDS[0],
                        moved=line_number(up, page))
            con.commit()
        finally:
            con.close()
        return RedirectResponse(f"{HOME}/{which}/{ident}/seen?new=1", status_code=303)

    @app.get(HOME + "/{which}/{ident}/seen", response_class=HTMLResponse)
    def seen(which: str, ident: str, new: str = ""):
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
        last = rows[-1]
        if last["moved"] is not None:
            glance.move_up(page, last["moved"])
        return render("glanced", page="glance", title="What got through", p=page, which=which, ident=ident,
                      looks=rows, last=last, s=glance.summary(page, rows), fresh=bool(new),
                      data={"lines": {n: {"count": c} for n, c in glance.summary(page, rows)["caught"].items()},
                            "memories": [{"lines": {n: [list(x) for x in spans] for n, spans in m["lines"].items()}}
                                         for m in last["memories"]], "readers": len(rows)})

    @app.post(HOME + "/{which}/{ident}/place")
    def place(which: str, ident: str, look: int = Form(...), memory: int = Form(...), line: str = Form("")):
        con = connect()
        try:
            found = subject(con, which, ident)
            if found is None:
                return not_found("resume to look at")
            lines = {x.n for x in found[0].content}
            n = int(line) if line.lstrip("-").isdecimal() and len(line) < 6 else None
            if n is None or n == -1 or n in lines:
                glance.place(con, look, memory, n)
                con.commit()
        finally:
            con.close()
        return RedirectResponse(f"{HOME}/{which}/{ident}/seen", status_code=303)

    @app.post(HOME + "/{which}/{ident}/forget")
    def forget(which: str, ident: str, look: int = Form(...)):
        con = connect()
        try:
            glance.forget(con, look)
            con.commit()
        finally:
            con.close()
        return RedirectResponse(f"{HOME}/{which}/{ident}/seen", status_code=303)
