"""Blind tasting: choose by the work, then by the label (jsa/blind.py). Every
route is a GET and the choices live in the address, so nothing is stored."""

from __future__ import annotations

import secrets

from fastapi.responses import HTMLResponse, RedirectResponse

from .. import blind

HOME = "/blind-tasting"
FEWEST = 3               # pairs; fewer isn't worth sitting down to


def register(app, ctx) -> None:
    connect, render = ctx.connect, ctx.render

    def rounds_in(address: str):
        con = connect()
        try:
            return blind.read(con, address)
        finally:
            con.close()

    @app.get(HOME, response_class=HTMLResponse)
    def home():
        con = connect()
        try:
            dealt = blind.deal(blind.pool(con), secrets.randbelow(10**9))
        finally:
            con.close()
        return render("tasting", page="blind", title="Blind tasting", ready=len(dealt) >= FEWEST,
                      sample=dealt[0][0] if dealt else None, pairs=len(dealt))

    @app.get(HOME + "/play", response_class=HTMLResponse)
    def play(seed: str = ""):
        if not (seed.isdecimal() and len(seed) < 10):     # in the address, so a refresh deals the same
            return RedirectResponse(f"{HOME}/play?seed={secrets.randbelow(10**9)}", 303)
        con = connect()
        try:
            dealt = blind.deal(blind.pool(con), int(seed))
        finally:
            con.close()
        if len(dealt) < FEWEST:
            return RedirectResponse(HOME, 303)
        # Only the lines and a number: no title, company or pay is in this
        # page, not even in its source.
        side = lambda c: {"id": c.id, "lines": c.lines, "marks": [blind.mark(x) for x in c.lines]}  # noqa: E731
        return render("taste", page="blind", title="Blind tasting", half="work",
                      data={"half": "work", "rounds": [{"a": side(a), "b": side(b)} for a, b in dealt]})

    @app.get(HOME + "/labels", response_class=HTMLResponse)
    def labels(r: str = "", again: str = ""):
        rounds = rounds_in(r)
        if not rounds:
            return RedirectResponse(HOME, 303)
        side = lambda c: {"id": c.id, "title": c.title, "company": c.company, "where": c.where,  # noqa: E731
                          "pay": c.pay_label}
        picks = [f"{x.a.id}-{x.b.id}.{'a' if x.blind is x.a else 'b'}{blind.mark(x.line)}" for x in rounds]
        return render("taste", page="blind", title="Blind tasting", half="label",
                      data={"half": "label", "again": again if blind.read_again(again, rounds)[0] else "",
                            "rounds": [{"a": side(x.a), "b": side(x.b), "pick": p} for x, p in zip(rounds, picks)]})

    @app.get(HOME + "/result", response_class=HTMLResponse)
    def result(r: str = "", again: str = ""):
        rounds = rounds_in(r)
        if not rounds:
            return RedirectResponse(HOME, 303)
        return render("tasted", page="blind", title="Blind tasting",
                      result=blind.Result(tuple(rounds), *blind.read_again(again, rounds),
                                          lost=blind.count(r) - len(rounds)))
