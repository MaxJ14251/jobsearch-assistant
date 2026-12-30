"""Twenty Questions: "Have you ever ...?" over a city of your open postings
(jsa/experience.py). Writes only the person's own answers and sentences to
`experience_answers`: never the profile, a document, a score or a stage."""

from __future__ import annotations

import hashlib
import json
import sqlite3
import threading
from urllib.parse import urlencode

from fastapi import Form, Request
from fastapi.responses import JSONResponse, RedirectResponse

from .. import experience as xp


def register(app, ctx) -> None:
    connect = ctx.connect
    profile = ctx.profile
    render = ctx.render
    not_found = ctx.not_found
    held: dict = {"key": None, "city": None}
    lock = threading.Lock()

    def city_for(con, prof) -> tuple[xp.City, str]:
        """The city and its key, rebuilt only when the postings or the
        profile change."""
        jobs = xp.open_jobs(con)
        digest = hashlib.sha256(json.dumps(prof, sort_keys=True, default=str).encode())
        for j in jobs:
            digest.update(f"{j['id']}|{j['score']}|{j['description']}".encode("utf-8", "replace"))
        key = digest.hexdigest()
        with lock:
            if held["key"] != key:
                held["city"], held["key"] = xp.build(jobs, prof), key
            return held["city"], key

    def state(con, prof) -> dict:
        city, key = city_for(con, prof)
        rows = xp.stored(con)
        answers = xp.as_map(rows)
        before, now = xp.lights(city, {}), xp.lights(city, answers)
        asked = [r["experience_id"] for r in rows]
        return {"city": city, "key": key, "rows": rows, "answers": answers, "before": before, "now": now,
                "tally": xp.tally(city, now, before), "count": len(asked),
                "remembered": sum(1 for r in rows if r["answer"] in ("yes", "little")),
                "next": xp.next_question(city, answers, asked, now)}

    def digits(values) -> str:
        return "".join(map(str, values))

    @app.get("/questions")
    def questions():
        con = connect()
        try:
            s = state(con, profile())
        finally:
            con.close()
        city = s["city"]
        data = {"jobs": [[j["id"], j["company"] or "", j["title"] or "", j["location"] or ""]
                         for j in city.jobs],
                "of": [w.job for w in city.windows], "text": [w.text for w in city.windows],
                "key": s["key"], "movers": xp.movers(city, s["now"], s["before"], 1),
                "written": sum(1 for r in s["rows"] if r["story"]),
                "before": digits(s["before"]), "now": digits(s["now"]),
                "question": s["next"], "count": s["count"], "round": xp.ROUND,
                "tally": s["tally"], "remembered": s["remembered"]}
        return render("questions", page="questions", title="Have you ever…?", wide=True,
                      q=s["next"], tally=s["tally"], count=s["count"], round=xp.ROUND,
                      last_written=bool(s["rows"] and s["rows"][-1]["story"]),
                      remembered=s["remembered"], unread=city.unread, data=xp.dumps(data),
                      movers=xp.movers(city, s["now"], s["before"]))

    @app.post("/questions/answer")
    def answer(request: Request, experience: str = Form(""), answer: str = Form(""),
               key: str = Form("")):
        wants_json = "application/json" in request.headers.get("accept", "")
        con = connect()
        try:
            prof = profile()
            was = state(con, prof)
            try:
                if experience not in was["city"].asked_in:
                    raise ValueError("no such question")
                xp.record(con, experience, answer)
            except ValueError as e:
                if wants_json:
                    return JSONResponse({"error": str(e)}, status_code=400)
                return RedirectResponse("/questions", status_code=303)
            except sqlite3.IntegrityError:
                # Another tab answered this one a moment before: show that.
                con.rollback()
                if wants_json:
                    return JSONResponse({"reload": True})
                return RedirectResponse("/questions", status_code=303)
            con.commit()
            s = state(con, prof)
        finally:
            con.close()
        if not wants_json:
            return RedirectResponse("/questions", status_code=303)
        city = s["city"]
        if key != s["key"] or was["key"] != s["key"]:
            # The postings or the profile changed under the page: its windows
            # aren't these any more. The answer is kept; the page starts again.
            return JSONResponse({"reload": True})
        asked = xp.question(city, experience)
        window = city.windows[asked["from"]]
        job = city.jobs[window.job]
        changed = [i for i, (a, b) in enumerate(zip(was["now"], s["now"])) if a != b]
        return JSONResponse({
            "now": digits(s["now"]), "question": s["next"], "count": s["count"],
            "tally": s["tally"], "remembered": s["remembered"],
            "reveal": {"window": asked["from"], "job": job["id"], "title": job["title"],
                       "company": job["company"], "changed": len(changed),
                       "lit": sum(1 for i in changed if s["now"][i] == xp.LIT),
                       "jobs": len({city.windows[i].job for i in changed})},
            "movers": xp.movers(city, s["now"], s["before"])},
            headers={"Cache-Control": "no-store"})

    @app.post("/questions/undo")
    def undo():
        con = connect()
        try:
            xp.undo(con)
            con.commit()
        finally:
            con.close()
        return RedirectResponse("/questions", status_code=303)

    @app.post("/questions/reset")
    def reset():
        con = connect()
        try:
            xp.reset(con)
            con.commit()
        finally:
            con.close()
        return RedirectResponse("/questions", status_code=303)

    @app.get("/questions/job/{job_id}")
    def job_windows(job_id: int):
        con = connect()
        try:
            found = xp.job_lines(city_for(con, profile())[0], job_id, xp.as_map(xp.stored(con)))
        finally:
            con.close()
        if found is None:
            return JSONResponse({"error": "no such job here"}, status_code=404)
        return JSONResponse(found, headers={"Cache-Control": "no-store"})

    @app.get("/questions/remembered")
    def remembered(at: str = "", kept: str = ""):
        return page(at, "kept" if kept else "")

    def page(at: str, said: str, typed: str = ""):
        """One memory at a time, the most asked for first; the rest in a list."""
        con = connect()
        try:
            prof = profile()
            s = state(con, prof)
        finally:
            con.close()
        entries, city = xp.bank(), s["city"]
        items = []
        for r in s["rows"]:
            if r["answer"] in ("yes", "little"):
                x = r["experience_id"]
                where = city.asked_in.get(x, [])
                items.append({"id": x, "short": entries[x].short, "answer": r["answer"],
                              "story": r["story"] or "", "place": r["place"] or "",
                              "lines": len(where), "in_profile": x in city.held,
                              "jobs": len({city.windows[i].job for i in where})})
        items.sort(key=lambda i: (-i["jobs"], i["id"]))
        ids = [i["id"] for i in items]
        todo = [i["id"] for i in items if not i["story"]]
        now = items[ids.index(at)] if at in ids else (
            items[ids.index(todo[0])] if todo else items[0] if items else None)
        spots = xp.places(prof)
        if now:
            claims, tips = xp.check_story(now["story"], prof)
            later = [x for x in ids[ids.index(now["id"]) + 1:] + ids if x in todo and x != now["id"]]
            now = {**now, "prompts": entries[now["id"]].prompts, "claims": claims, "tips": tips,
                   "n": ids.index(now["id"]) + 1, "answers": xp.answered_lines(city, now["id"]),
                   "place_label": dict(spots).get(now["place"]), "next": later[0] if later else "",
                   "yaml": xp.as_yaml(now["id"], now["story"]) if now["story"] else ""}
        return render("remembered", page="questions", title="What you remembered",
                      items=items, now=now, spots=spots, said=said, typed=typed, tally=s["tally"],
                      written=sum(1 for i in items if i["story"]),
                      noes=xp.most_asked_noes(city, s["answers"]), max_chars=xp.MAX_STORY_CHARS)

    @app.post("/questions/story")
    def story(experience: str = Form(""), text: str = Form(""), place: str = Form("")):
        if experience not in xp.bank():
            return not_found("question")
        con = connect()
        try:
            if place not in dict(xp.places(profile())):
                place = ""
            saved = xp.keep_story(con, experience, text, place)
            con.commit()
        finally:
            con.close()
        if not saved:
            # Undone or changed in another tab: hand the words back.
            return page("", "lost", typed=text[:xp.MAX_STORY_CHARS])
        return RedirectResponse("/questions/remembered?" + urlencode({"at": experience, "kept": 1}),
                                status_code=303)
