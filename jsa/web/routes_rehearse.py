"""Best Take: practice an answer out loud (jsa/rehearse.py). Every route here
is a GET: nothing recorded is ever sent, and nothing is stored on this side."""

from __future__ import annotations

from pathlib import Path

from fastapi.responses import FileResponse, HTMLResponse

from .. import rehearse

STATIC = Path(__file__).with_name("static")
FILES = {"besttake.js": "text/javascript"} | {f"sample/{b}{t}.mp3": "audio/mpeg" for b in "123" for t in "ab"}


def register(app, ctx) -> None:
    connect, profile, render, not_found = ctx.connect, ctx.profile, ctx.render, ctx.not_found

    def load(job: str):
        """(job or None, the questions). A job number that isn't one is no job."""
        con = connect()
        try:
            found = rehearse.job_for(con, int(job)) if job.isdecimal() and len(job) < 12 else None
            return found, rehearse.questions(con, profile(), found)
        finally:
            con.close()

    @app.get("/best-take", response_class=HTMLResponse)
    def home(job: str = ""):
        found, items = load(job)
        groups: dict[str, list] = {}
        for i in items:
            groups.setdefault(i.group, []).append(i)
        return render("takes", page="takes", title="Best take", job=found, groups=groups)

    @app.get("/best-take/file/{name:path}")
    def file(name: str):
        if name not in FILES:
            return not_found("file")
        return FileResponse(STATIC / name, media_type=FILES[name], headers={"Cache-Control": "no-cache"})

    @app.get("/best-take/{item_id}", response_class=HTMLResponse)
    def studio(item_id: str, job: str = ""):
        found, items = load(job)
        item = rehearse.example() if item_id == "example" else next((i for i in items if i.id == item_id), None)
        if item is None:
            return not_found("question: your profile may have changed. Go back to Best take")
        data = {"id": item.id, "beats": [{"ask": b.ask, "cue": b.cue} for b in item.beats],
                "example": item.id == "example"}
        return render("take", page="takes", title="Best take", item=item, job=found, data=data)
