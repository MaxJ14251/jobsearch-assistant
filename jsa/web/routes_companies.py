"""The Companies page (plan 32, ADR 0032): what each company's postings ask
for in education, not who gets hired. And the page that credits the sources
of the education figures (plan 33, ADR 0033). Reads only, except "People
you know" (plan warm-paths, 2026-12-04), which adds a contact you type in."""

from __future__ import annotations

from urllib.parse import urlencode

from fastapi import Form
from fastapi.responses import HTMLResponse, RedirectResponse

# The queue, for "People you know" and Today's line: jobs you saved or that
# are ready, where a referral could still help (plan warm-paths).
QUEUE = ("saved", "ready")


def people_you_know(con) -> tuple[list[dict], list[dict]]:
    """Per company with an unarchived contact: its contacts and its saved and
    ready jobs. And the companies the add form offers: those with an open
    application or a contact, by name."""
    by_company: dict[int, dict] = {}
    for c in con.execute(
            "SELECT k.id, k.name, k.title, k.relationship, k.company_id, "
            "co.name AS company FROM contacts k JOIN companies co ON co.id = k.company_id "
            "WHERE k.archived_at IS NULL ORDER BY co.name, k.id"):
        entry = by_company.setdefault(c["company_id"], {
            "id": c["company_id"], "name": c["company"], "contacts": [], "jobs": []})
        entry["contacts"].append(dict(c))
    marks = ",".join("?" * len(QUEUE))
    for j in con.execute(
            f"SELECT j.id, j.title, j.company_id, a.status FROM applications a "
            f"JOIN jobs j ON j.id = a.job_id WHERE a.archived_at IS NULL "
            f"AND a.status IN ({marks}) ORDER BY a.status DESC, j.title", QUEUE):
        if j["company_id"] in by_company:
            by_company[j["company_id"]]["jobs"].append(dict(j))
    from . import source_credits
    listed = [j for entry in by_company.values() for j in entry["jobs"]]
    credits = source_credits(con, [j["id"] for j in listed])
    for j in listed:
        j["credit"] = credits.get(j["id"])
    from ..approvals import CLOSED
    closed = tuple(sorted(CLOSED))
    # Real employers only: an aggregator feed is stored as a company named
    # "(aggregator) ..." (inbox.py reads it the same way), and nobody works
    # at a feed (session check 2026-12-04: the select started on one).
    choices = [dict(r) for r in con.execute(
        "SELECT co.id, co.name FROM companies co WHERE co.name NOT LIKE '(aggregator)%' "
        "AND (co.id IN ("
        "SELECT j.company_id FROM applications a JOIN jobs j ON j.id = a.job_id "
        f"WHERE a.archived_at IS NULL AND a.status NOT IN ({','.join('?' * len(closed))})) "
        "OR co.id IN (SELECT company_id FROM contacts WHERE archived_at IS NULL)) "
        "ORDER BY co.name COLLATE NOCASE", closed)]
    return list(by_company.values()), choices


def known_in_queue(con) -> int:
    """Distinct companies with a saved or ready application and at least one
    unarchived contact: Today's "You know someone at N companies"."""
    marks = ",".join("?" * len(QUEUE))
    return con.execute(
        "SELECT COUNT(DISTINCT j.company_id) FROM applications a "
        "JOIN jobs j ON j.id = a.job_id WHERE a.archived_at IS NULL "
        f"AND a.status IN ({marks}) AND EXISTS (SELECT 1 FROM contacts k "
        "WHERE k.company_id = j.company_id AND k.archived_at IS NULL)",
        QUEUE).fetchone()[0]


def register(app, ctx) -> None:
    """Add this area's routes to `app`; shared helpers come from `ctx`."""
    from .routes_job import RELATIONSHIPS
    connect = ctx.connect
    render = ctx.render

    @app.get("/companies", response_class=HTMLResponse)
    def companies_page(sort: str = "open", msg: str = "", bad: int = 0):
        from .. import companies
        from ..degree import CAVEAT
        sort = sort if sort in ("open", "certs") else "open"
        from .. import research
        con = connect()
        try:
            profiles = companies.all_profiles(con, sort=sort)
            boards = research.all_snapshots(con)
            known, choices = people_you_know(con)
        finally:
            con.close()
        return render("companies", "companies", title="Companies", profiles=profiles,
                      sort=sort, caveat=CAVEAT, minimum=companies.MIN_FOR_SHARES,
                      boards=boards, known=known, company_choices=choices,
                      relationships=RELATIONSHIPS, msg=msg, bad=bad)

    def back_to_contacts(msg: str, bad: bool) -> RedirectResponse:
        return RedirectResponse("/companies?" + urlencode({"msg": msg, "bad": int(bad)})
                                + "#contacts", status_code=303)

    @app.post("/companies/contact")
    def add_company_contact(company_id: str = Form(""), name: str = Form(""),
                            title: str = Form(""), relationship: str = Form("cold")):
        """Someone you know at a company (plan warm-paths): the same checks as
        the job page's form. Typed by you, never looked up anywhere."""
        from .. import outreach
        if not name.strip():
            return back_to_contacts("A contact needs a name.", True)
        if relationship not in RELATIONSHIPS:
            return back_to_contacts(f"Unknown relationship {relationship!r}.", True)
        # isdecimal, not isdigit: "²" is a digit int() refuses (review 2026-12-04).
        if not company_id.strip().isdecimal():
            return back_to_contacts("Choose a company.", True)
        con = connect()
        try:
            company = con.execute("SELECT id, name FROM companies WHERE id = ?",
                                  (int(company_id),)).fetchone()
            if company is None:
                return back_to_contacts("Choose a company.", True)
            outreach.add_contact(con, name=name.strip()[:120], company_id=company["id"],
                                 title=title.strip()[:120] or None,
                                 relationship=relationship)
            con.commit()
        finally:
            con.close()
        return back_to_contacts(f"Added {name.strip()} at {company['name']}.", False)

    @app.get("/about-data", response_class=HTMLResponse)
    def about_data():
        """Sources and attribution for the education figures (plans 32, 33).
        O*NET's CC BY 4.0 license requires the credit shown here."""
        from .. import roles
        from ..degree import CAVEAT
        year = next(iter(roles._education().values())).year if roles.available() else ""
        return render("about_data", "companies", title="About this data",
                      sources=roles.source_urls(), year=year,
                      min_confidence=roles.MIN_CONFIDENCE, degree_caveat=CAVEAT)
