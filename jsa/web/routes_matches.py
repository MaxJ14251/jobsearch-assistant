"""Matches: the list, the map and the filters (`/`).

Moved from jsa/web.py without change (plan 24); see register()."""

from __future__ import annotations

from contextlib import nullcontext
from urllib.parse import urlencode

from fastapi import Request
from fastapi.responses import HTMLResponse

from .. import countries
from . import (
    MAX_PICKED,
    NOT_TAKEN,
    RADIUS_MAX,
    RADIUS_MIN,
    _by_distance,
    _card_data,
    _copies,
    _map_note,
    _pipeline_rows,
    attach_posted_at,
    attach_posting_state,
    attach_text_years,
)


def switch_links(con, request: Request, home_code: str, also: list[str],
                 view_code: str | None) -> list[dict]:
    """The US / Canada switch: each followed country's name, its count of
    cards, and a link that keeps the page's own filters. Leaving the home
    view drops its radius (the other country has no home in it); coming
    back with nothing else asked for is a bare visit, the profile's radius."""
    from .. import where as country_of
    keep = [(k, v) for k, v in request.query_params.multi_items()
            if k not in ("country", "msg", "bad", "passed", "at", "only")]
    away = [(k, v) for k, v in keep if k not in ("home", "radius", "anywhere")]
    out = []
    for code in [home_code, *also]:
        is_home = code == home_code
        clause, params = country_of.view_clause(None if is_home else code, also,
                                                home=home_code)
        count = con.execute(f"SELECT COUNT(*) FROM v_new_matches m WHERE {clause}",
                            params).fetchone()[0]
        if is_home:
            query = keep if view_code is None else away
        else:
            query = away + [("country", code)]
        out.append({"code": code, "name": countries.get(code).NAME, "count": count,
                    "url": ("?" + urlencode(query)) if query else "/",
                    "current": code == (view_code or home_code)})
    return out


def register(app, ctx) -> None:
    """Add this area's routes to `app`; shared helpers come from `ctx`."""
    learned = ctx.learned
    learn_state = ctx.learn_state
    match_connect = ctx.match_connect
    match_deck = ctx.match_deck
    match_filters = ctx.match_filters
    match_place = ctx.match_place
    new_rows = ctx.new_rows
    profile = ctx.profile
    render = ctx.render

    @app.get("/", response_class=HTMLResponse)
    def matches(request: Request, near: str = "", track: str = "",
                degree: str = "", remote: str = "", limit: int = 60,
                home: str = "", radius: str = "", anywhere: str = "",
                only: str = "", q: str = "", msg: str = "", bad: int = 0,
                passed: int = 0, at: int = 0, since: str = "", country: str = ""):
        from .. import mapview
        from .. import where as country_of
        q = q.strip()
        # The country switch (ADR 0040): only with also_countries in the
        # profile. The home view is the page as it always was; another
        # followed country's view has no home in it, so no radius or distance.
        home_code, also = country_of.followed(profile())
        view_code = country_of.view_of(country, also)
        # The page's own query, for the cards' Save and Not for me to come
        # back to: the filters, without this visit's message.
        here = urlencode([(k, v) for k, v in request.query_params.multi_items()
                          if k not in ("msg", "bad", "passed", "at")])
        where, params = match_filters(near, track, q, degree, remote, since, country)
        origin, home_text, home_problem, wanted, prefs_radius = match_place(
            not request.query_params, home, radius, anywhere)
        if view_code:
            origin, home_text, home_problem, wanted = None, "", None, None
        in_view, view_params = match_filters("", "", "", "", "", "", country)
        con = match_connect(q)
        try:
            rows = learned(con, new_rows(con, where, params))
            total = con.execute("SELECT COUNT(*) FROM v_new_matches m WHERE "
                                + " AND ".join(in_view), view_params).fetchone()[0]
            # Counted now, not the banner's number frozen at the run's end.
            since_n = (con.execute("SELECT COUNT(*) FROM v_new_matches m WHERE "
                                   "m.discovered_at > :since_at AND " + " AND ".join(in_view),
                                   {**view_params, "since_at": params["since"]}).fetchone()[0]
                       if "since" in params else 0)
            switch = (switch_links(con, request, home_code, also, view_code)
                      if also else None)
            # The map draws every posting that survived the other filters,
            # uncapped and unlimited: it is a picture of where the work is,
            # and the top sixty is not that. Every COPY, not one per card
            # (n20): a card is kept when any of its copies is inside the
            # radius, so a dot inside the circle must exist for each one.
            # `key` is the card a copy belongs to -- the same grouping
            # v_new_matches folds by -- so a dot and its card can find
            # each other on the page.
            drawn = [dict(r) for r in con.execute(
                "SELECT m.id AS job_id, m.title, m.location, m.remote, "
                "COALESCE(m.dedup_key, 'job:' || m.id) AS key "
                "FROM jobs m WHERE m.archived_at IS NULL "
                f"AND m.closed_at IS NULL AND {NOT_TAKEN} "
                f"AND {' AND '.join(where)}", params)]
            copies = _copies(con, rows)
            # The operator's own live applications (n21): on the map in
            # their status colour, and in the list when inside the radius.
            mine = _pipeline_rows(con, where, params)
            learn = learn_state(con, profile())
        finally:
            con.close()

        if view_code:
            # That country's national map and outline (ADR 0037), with its
            # postings as dots; no home, so no local map. using() is per
            # thread, so no other request sees this country.
            with countries.using(view_code):
                view = mapview.build(drawn, None, None)
                map_note = _map_note(view)
        else:
            view = mapview.build(drawn, origin, wanted)
            map_note = _map_note(view)
        picked = {key for key in only.split(",") if key.strip()}
        capped = 0
        if picked and len(picked) <= MAX_PICKED:
            # A bubble on the map, opened: exactly the cards in it, whatever
            # the radius, the three-per-company cap or the card limit would
            # have listed. Asked for by name, like "Show them anyway".
            rows, hidden, unplaced = _by_distance(
                [r for r in rows if r["key"] in picked], origin, None, copies)
            mine, _, _ = _by_distance(
                [r for r in mine if r.get("key") in picked], origin, None)
        else:
            before = len(rows)
            rows, hidden, unplaced = match_deck(rows, copies, origin, wanted)
            # Said on the page: a first run over few boards otherwise reads
            # "14 unreviewed, showing 3" with no reason (G10 newcomer walk).
            capped = before - hidden - len(rows)
            rows = rows[:limit]
            mine, _, _ = _by_distance(mine, origin, wanted)
        rows = sorted(mine + rows,
                      key=lambda r: -(r.get("adjusted", r.get("match_score")) or 0))
        # The text's years on the cards shown, where enrichment has none.
        shown_con = match_connect("")
        try:
            attach_text_years(shown_con, rows)
            attach_posted_at(shown_con, rows)
            attach_posting_state(shown_con, rows)
        finally:
            shown_con.close()
        # Remote postings pass any radius, so without this the page can say
        # "within 25 miles" over a list that is mostly remote work.
        near_count = sum(1 for r in rows
                         if not r.get("any_remote")
                         and r.get("miles") is not None)

        # What the page's script draws. Only for the local map: with no home
        # there is no distance to measure, and "anywhere" is the national
        # picture the server already drew.
        live = None
        if origin is not None and wanted:
            pts, remote_n, unplaced_n = mapview.points(
                drawn + [{**r, "status": r["status"]} for r in mine], origin)
            from .. import basemap
            live = {"radius": round(countries.shown(wanted), 6), "min": RADIUS_MIN, "max": RADIUS_MAX,
                    "home": str(origin), "points": pts,
                    # Radians the usual map of the US is turned at home;
                    # the page turns by this much when zoomed out.
                    "turn": round(mapview.albers_turn(origin), 6),
                    # Where the page fetches its ground from, and how far
                    # each tier may be zoomed. None: no data, a flat map.
                    "basemap": ({"home": home, "ppm": basemap.PPM,
                                 "reach": basemap.REACH, "v": basemap.version()}
                                if basemap.available() else None),
                    "remote": remote_n, "unplaced": unplaced_n,
                    "cards": _card_data(rows)}
        # Another followed country's view reads its own labels and units.
        with countries.using(view_code) if view_code else nullcontext():
            return render("matches", "matches", rows=rows, total=total, capped=capped,
                          here=here, msg=msg, bad=bad, passed=passed, learn=learn,
                          since="since" in params and since, since_n=since_n,
                          clear_since_url="?" + urlencode(
                              [(k, v) for k, v in request.query_params.multi_items()
                               if k not in ("since", "msg", "bad", "passed", "at")]),
                          at=at if any(r["job_id"] == at for r in rows) else 0,
                          no_profile=profile() is None,
                          mine=sum(1 for r in rows if r["status"] != "new"),
                          live=live, wide=True,
                          near=near, track=track, q=q,
                          q_terms=[t.strip() for t in q.split(",") if t.strip()],
                          clear_q_url="?" + urlencode(
                              [(k, v) for k, v in request.query_params.multi_items()
                               if k not in ("q", "only")]),
                          degree=degree, remote=remote,
                          home=str(origin) if (origin and wanted) else "",
                          home_text=home_text, home_problem=home_problem,
                          radius="%g" % countries.shown(wanted) if wanted else "",
                          profile_radius="%g" % countries.shown(prefs_radius),
                          radius_min=RADIUS_MIN, radius_max=RADIUS_MAX,
                          map=view, map_note=map_note,
                          switch=switch, view_pack=countries.get(view_code) if view_code else None,
                          hidden=hidden, near_count=near_count, unplaced=unplaced,
                          nationwide_url="?" + urlencode(
                              {k: v for k, v in
                               {"anywhere": "1", "near": near, "q": q,
                                "degree": degree, "remote": remote,
                                "home": home_text}.items() if v}))
