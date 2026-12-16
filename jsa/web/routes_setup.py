"""Setup (plan 20): the draft profile's preferences, first-run adopt, first search.

Moved from jsa/web.py without change (plan 24); see register()."""

from __future__ import annotations

from typing import Any
from urllib.parse import urlencode

from fastapi import Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse


def _radius_shown(prefs: dict) -> Any:
    """The radius as the setup form shows it: in the country's unit. A draft
    still holding `radius_miles` (miles) is converted; neither: the default."""
    from .. import countries
    from ..config import OLD_RADIUS_KEY, RADIUS_KEY
    if prefs.get(RADIUS_KEY) is not None:
        return prefs[RADIUS_KEY]
    if prefs.get(OLD_RADIUS_KEY) is not None:
        try:
            return round(countries.shown(float(prefs[OLD_RADIUS_KEY])))
        except (TypeError, ValueError):
            return prefs[OLD_RADIUS_KEY]
    return countries.active().DEFAULT_RADIUS


def _home_code(draft: dict | None) -> str:
    """The draft's home country; the working one when it names none or one
    that doesn't parse (the doctor reports that, not this form)."""
    from .. import countries
    from ..config import ConfigError, parse_country
    value = ((draft or {}).get("job_search_preferences") or {}).get("country")
    if value is None or str(value).strip() == "":
        return countries.active().CODE
    try:
        return parse_country(value)
    except ConfigError:
        return countries.active().CODE


def _follow_choices(draft: dict | None) -> list[tuple[str, str]]:
    """(code, name) for every pack but the home one: setup's "Countries to
    follow" boxes (plan setup-countries-to-follow, 2026-12-14). By name:
    in code order "United Kingdom" (GB) sat between Germany and Ireland."""
    from .. import countries
    home = _home_code(draft)
    return sorted(((c, countries.get(c).NAME) for c in countries.codes() if c != home),
                  key=lambda pair: pair[1])


def _also_shown(prefs: dict) -> list[str]:
    """The draft's `also_countries` as canonical codes, for ticking boxes."""
    from .. import countries
    value = prefs.get("also_countries") or []
    items = value if isinstance(value, (list, tuple)) else [value]
    return [countries.canonical(str(x)) for x in items if str(x or "").strip()]


def register(app, ctx) -> None:
    """Add this area's routes to `app`; shared helpers come from `ctx`."""
    connect = ctx.connect
    render = ctx.render

    # --- Setup (plan 20): draft only; adopt on first run only -------------

    NL = "\n"   # one value per line in the setup form's text areas

    def setup_form_values(draft: dict | None) -> dict[str, Any]:
        p = (draft or {}).get("job_search_preferences") or {}
        locs = [str(x) for x in p.get("locations") or []]
        home = str(p.get("home_location") or "")
        from .. import countries
        from ..config import ConfigError, floor_setting
        try:
            floor = floor_setting(p)[0]
        except ConfigError:
            floor = None
        tri = {True: "yes", False: "no"}
        remote = countries.active().REMOTE_LABEL
        return {
            "target_titles": NL.join(map(str, p.get("target_titles") or [])),
            "fallback_titles": NL.join(map(str, p.get("fallback_titles") or [])),
            "home": home, "radius": _radius_shown(p),
            # Only the country's remote entry ("Remote (US)") is the checkbox;
            # any other "Remote (...)" stays a line of its own, not silently
            # replaced (review R-29).
            "remote": remote in locs,
            "locations": NL.join(x for x in locs if x != remote and x != home),
            "work_authorization": p.get("work_authorization") or "",
            "needs_visa_sponsorship": tri.get(p.get("needs_visa_sponsorship"), ""),
            "willing_to_relocate": tri.get(p.get("willing_to_relocate"), ""),
            "floor": "no floor" if floor == "no_floor" else ("" if floor is None else floor),
            "max_years": p.get("max_years_experience") or "",
            "years_filter": p.get("years_filter") or "reject",
            "exclude_keywords": NL.join(map(str, p.get("exclude_keywords") or [])),
            "also_countries": _also_shown(p),
        }

    def setup_page(msg: str = "", bad: int = 0, form: dict | None = None,
                   errors: dict | None = None) -> HTMLResponse:
        from .. import config, doctor, setup
        from ..llm import LLMError, api_key
        from ..resume_import import DRAFT_NAME
        draft = setup.load_draft()
        try:
            api_key()
            has_key = True
        except LLMError:
            has_key = False
        con = connect()
        try:
            blocking = doctor.run(draft, con).blocking if draft is not None else []
            progress = app.state.discovery.progress(con)
        finally:
            con.close()
        live = config.PROFILE_PATH
        return render("setup", "setup", title="Set up", msg=msg, bad=bad,
                      draft=draft is not None, draft_name=DRAFT_NAME,
                      f=form or setup_form_values(draft), errors=errors or {},
                      blocking=blocking, can_adopt=setup.can_adopt(),
                      live_exists=live.exists(),
                      draft_is_live=(draft is not None and live.exists() and
                                     live.read_bytes() == setup.draft_path().read_bytes()),
                      live_personal=live.exists() and not setup.can_adopt(),
                      draft_full=str(setup.draft_path()), live_full=str(live),
                      api_key=has_key, progress=progress,
                      follow=_follow_choices(draft))

    def back_to_setup(msg: str, bad: bool = False) -> RedirectResponse:
        return RedirectResponse("/setup?" + urlencode({"msg": msg, "bad": int(bad)}),
                                status_code=303)

    @app.get("/setup", response_class=HTMLResponse)
    def setup_get(msg: str = "", bad: int = 0):
        return setup_page(msg, bad)

    @app.post("/setup/start")
    def setup_start():
        from .. import setup
        setup.start_from_example()
        return back_to_setup("Started from the example. Replace its preferences "
                             "below, and its work history in the draft file.")

    @app.post("/setup/preferences", response_class=HTMLResponse)
    async def setup_preferences(request: Request):
        from .. import setup
        data = await request.form()
        form: dict = {k: str(v) for k, v in data.items() if k != "csrf"}
        # Tick boxes repeat their name: all of them, not only the last.
        form["also_countries"] = [str(v) for v in data.getlist("also_countries")]
        draft = setup.load_draft()
        if draft is None:
            return back_to_setup("Start with step 1 first.", True)
        prefs, errors = setup.validate(form, _home_code(draft))
        if errors:
            values = {**form, "remote": bool(form.get("remote"))}
            return setup_page("Nothing was saved: fix the marked fields.", 1,
                              values, errors)
        setup.set_preferences(setup.draft_path(), prefs)
        return back_to_setup("Saved to the draft.")

    @app.post("/setup/adopt")
    def setup_adopt():
        from .. import setup
        try:
            copy = setup.adopt()
        except (PermissionError, FileNotFoundError) as exc:
            return back_to_setup(str(exc)[:1].upper() + str(exc)[1:] + ".", True)
        return back_to_setup("This is now your profile."
                             + (f" The example it replaced is backed up in {copy}."
                                if copy else "") + " Next: find jobs.")

    @app.post("/setup/discover")
    def setup_discover():
        if not app.state.discovery.start():
            return back_to_setup("A search is already running.", True)
        return back_to_setup("Searching in the background. This page shows progress.")

    @app.get("/setup/discover/status")
    def setup_discover_status():
        con = connect()
        try:
            return JSONResponse(app.state.discovery.progress(con))
        finally:
            con.close()
