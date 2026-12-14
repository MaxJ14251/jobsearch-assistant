"""A job: its page, save, tailor, fill, answers, prep, stage and 'I applied'.

Moved from jsa/web.py without change (plan 24); see register()."""

from __future__ import annotations

import sqlite3
from typing import Any
from urllib.parse import urlencode

from fastapi import Form
from fastapi.responses import HTMLResponse, RedirectResponse

from .. import applyqueue, approvals
from ..enrich import stack_tags
from ..inbox import BEFORE_APPLIED
from ..prep import INTERVIEW_ROUNDS
from . import APPLY_BY_HAND_STAGES, _json_list, plural


# What the job page offers for outreach. Connection notes first: measured
# 2026-10-26 (ADR 0010), 2 of 9 drafts passed the check, both connection
# notes; longer messages mostly came back refused.
OUTREACH_CHANNELS = ("linkedin_connect", "linkedin_dm", "email")
OUTREACH_PURPOSES = ("referral_ask", "informational")
RELATIONSHIPS = ("cold", "warm", "alum", "referral", "recruiter", "friend")
# Where the job page offers "Referred by" (plan warm-paths, 2026-12-04): the
# queue and applied. Later stages show who referred you, without the choice.
REFERRAL_STAGES = ("saved", "drafting", "ready", "applied")

# The follow-up the job page offers after "I applied": the words `jsa applied`
# suggests, so the CLI and the dashboard read the same.
FOLLOW_UP_ACTION = "follow up if no reply"


def register(app, ctx) -> None:
    """Add this area's routes to `app`; shared helpers come from `ctx`."""
    back_to_job = ctx.back_to_job
    back_to_pipeline = ctx.back_to_pipeline
    back_to_matches = ctx.back_to_matches
    connect = ctx.connect
    document_status = ctx.document_status
    inspect_document = ctx.inspect_document
    not_found = ctx.not_found
    profile = ctx.profile
    render = ctx.render

    @app.get("/job/{job_id}", response_class=HTMLResponse)
    def job_detail(job_id: int, msg: str = "", bad: int = 0, ask_back: str = ""):
        prof = profile()
        sources: dict[str, Any] = {}
        if prof is not None:
            from ..tailor import collect_bullets
            sources = collect_bullets(prof)
        con = connect()
        try:
            row = con.execute(
                "SELECT j.*, c.name AS company, "
                "(SELECT kind FROM sources WHERE id = j.source_id) AS source_kind, "
                "(SELECT url FROM sources WHERE id = j.source_id) AS source_url, "
                "(SELECT last_polled_at FROM sources WHERE id = j.source_id) AS source_polled "
                "FROM jobs j JOIN companies c ON c.id = j.company_id WHERE j.id = ?",
                (job_id,)).fetchone()
            if row is None:
                return not_found("job")
            application = con.execute(
                "SELECT * FROM applications WHERE job_id = ?", (job_id,)).fetchone()
            documents = []
            # documents.job_id is authoritative (ADR 0003 decision 2).
            for d in con.execute(
                    "SELECT * FROM documents WHERE job_id = ? "
                    "ORDER BY version DESC, id DESC", (job_id,)).fetchall():
                status, feedback = document_status(con, d["id"])
                info = inspect_document(d, prof)
                documents.append({
                    **dict(d), "status": status, "feedback": feedback,
                    "gaps": _json_list(d["keywords_missing"]),
                    "bullets": [{"id": i, "text": sources[i].text if i in sources else None}
                                for i in _json_list(d["bullet_ids"])],
                    "servable": info["servable"],
                    "flagged": (info["compare"] or {}).get("flagged", 0),
                })
            record = None
            if application is not None:
                # What went out and how the application got here (ADR 0012):
                # read from the record, never inferred from the newest draft.
                sent = approvals.submitted(con, application["id"])
                sent_version = {s.kind: s.version for s in sent}
                # Worth naming: a draft newer than the one sent, or the newest
                # of a kind when none was sent. Older drafts are just history.
                not_sent, seen = [], set()
                for d in documents:                 # newest version first
                    if d["kind"] in sent_version:
                        if d["version"] > sent_version[d["kind"]]:
                            not_sent.append(d)
                    elif d["kind"] not in seen:
                        not_sent.append(d)
                    seen.add(d["kind"])
                record = {
                    "via": approvals.VIA_LABELS.get(application["applied_via"] or ""),
                    # Offered only to fill a missing channel, preset to where
                    # the job's link points.
                    "guess_via": approvals.channel(row["url"], row["company"]),
                    "sent": sent,
                    "not_sent": not_sent if application["applied_at"] else [],
                }
                # The tool's "drafted" entries move nothing (ready -> ready) and
                # each draft is listed under Documents: counted, not listed.
                events = [dict(e) for e in con.execute(
                    "SELECT from_status, to_status, occurred_at, actor, note "
                    "FROM application_events WHERE application_id = ? "
                    "ORDER BY id DESC", (application["id"],))]
                record["history"] = [e for e in events if not (
                    e["actor"] == "agent" and e["from_status"] == e["to_status"])]
                record["drafts_hidden"] = len(events) - len(record["history"])
            # Outreach (ADR 0010): the people you added at this company, and
            # what was drafted for this job. Drafting is on request only.
            # `*` for refused_drafts (plan warm-paths), absent on a tracker
            # not yet upgraded.
            contacts = [dict(c) for c in con.execute(
                "SELECT * FROM contacts "
                "WHERE company_id = ? AND archived_at IS NULL ORDER BY id",
                (row["company_id"],))]
            # Who referred you (plan warm-paths), named even if that contact
            # was archived since.
            referrer = None
            if application is not None and application["referral_contact_id"]:
                found = con.execute("SELECT id, name FROM contacts WHERE id = ?",
                                    (application["referral_contact_id"],)).fetchone()
                referrer = dict(found) if found else None
            messages = [dict(m) for m in con.execute(
                "SELECT o.id, o.channel, o.purpose, o.status, o.drafted_at, c.name "
                "FROM outreach o JOIN contacts c ON c.id = o.contact_id "
                "WHERE o.job_id = ? AND o.archived_at IS NULL ORDER BY o.id DESC",
                (job_id,))]
            preps = []
            if application is not None:
                for p in con.execute(
                        "SELECT * FROM interview_prep WHERE application_id = ? "
                        "AND archived_at IS NULL ORDER BY id DESC",
                        (application["id"],)).fetchall():
                    preps.append({**dict(p), "count": len(_json_list(p["questions"]))})
            from .. import answers
            try:
                written = answers.stored(con, job_id) if application is not None else []
            except sqlite3.OperationalError:      # an older tracker: no table yet
                written = []
            checklist = (apply_checklist(con, dict(row), documents)
                         if application is not None
                         and application["status"] in APPLY_BY_HAND_STAGES else None)
        finally:
            con.close()
        facts = (answers.fact_answers(prof, dict(row))
                 if application is not None and prof else [])
        # Applied with nothing next: a follow-up already filled in, a week
        # after applying, set only if you press it (2026-12-03: 14 of 22
        # applied had none, and nothing reminded the owner for 3 weeks).
        follow_up = None
        if (application is not None and application["status"] == "applied"
                and not (application["next_action"] or "").strip()):
            from datetime import date, timedelta

            from .. import db
            applied_on = db.local_date(application["applied_at"]) or date.today()
            follow_up = {"action": FOLLOW_UP_ACTION,
                         "due": (applied_on
                                 + timedelta(days=approvals.FOLLOW_UP_DAYS)).isoformat()}
        education = _education(row)
        requirements = _requirements(row["description"], prof)
        from .. import intake, posting
        from ..scoring import stated_years
        # The sidebar marks where the job lives: Pipeline once it is yours.
        return render("job", "pipeline" if application else "matches",
                      title=row["title"], job=dict(row),
                      text_years=(None if row["years_required"] is not None
                                  else stated_years(row["description"], row["country"])),
                      apply_link=applyqueue.form_link(row["source_kind"], row["source_url"],
                                                      row["external_id"], row["url"]),
                      thin=posting.thin(row["description"], job_id),
                      min_chars=intake.MIN_PASTED_CHARS,
                      max_chars=intake.MAX_PASTED_CHARS,
                      stack=stack_tags(_json_list(row["tech_stack"])),
                      application=dict(application) if application else None,
                      record=record, stages=approvals.STAGES,
                      via_labels=approvals.VIA_LABELS,
                      contacts=contacts, messages=messages, referrer=referrer,
                      referral_stages=REFERRAL_STAGES,
                      channels=OUTREACH_CHANNELS, purposes=OUTREACH_PURPOSES,
                      ask_back=ask_back if ask_back in BEFORE_APPLIED else "",
                      documents=documents, preps=preps, msg=msg, bad=bad,
                      interview_rounds=INTERVIEW_ROUNDS,
                      answer_facts=facts, answer_written=written,
                      checklist=checklist, education=education, role=_role(row),
                      follow_up=follow_up, requirements=requirements)

    def _requirements(description, prof) -> dict | None:
        """The posting's qualifications sentences that name a term the profile
        claims, and the rest (plan requirement-coverage, 2026-12-09). None when
        there is nothing to show: no section, or no profile terms."""
        from ..listing import coverage
        from ..tailor import profile_terms
        claimed, blocking = profile_terms(prof)
        found = coverage(description, claimed, blocking)
        if not found:
            return None
        return {"named": [r for r in found if r.named],
                "rest": [r for r in found if not r.named]}

    def _education(row) -> dict | None:
        """What this posting asks for, and its company's postings (plan 32)."""
        from .. import companies, degree
        # An older tracker has no reading until it is upgraded.
        if "degree_level" not in row.keys() or row["degree_level"] is None:
            return None
        con = connect()
        try:
            profile = companies.company_profile(con, row["company_id"])
        finally:
            con.close()
        return {"label": degree.LABELS[row["degree_level"]],
                "evidence": row["degree_evidence"],
                "certs": _json_list(row["certs_named"]),
                "company": profile.line() if profile and profile.n else "",
                "board": _board_line(row),
                "caveat": degree.CAVEAT}

    def _board_line(row) -> str:
        """The company's whole board, when the extension's research read it
        (plan 34): the tracker holds only the postings that matched."""
        from .. import research
        from ..applyqueue import board_of
        con = connect()
        try:
            source = con.execute("SELECT kind, url FROM sources WHERE id = ?",
                                 (row["source_id"],)).fetchone()
            board = board_of(source["kind"], source["url"]) if source else None
            snap = research.snapshot(con, source["kind"], board) if board else None
        finally:
            con.close()
        return research._profile_from_snapshot(snap).line() if snap else ""

    def _role(row) -> dict | None:
        """Who holds this kind of job, nationwide (plan 33), or None."""
        from .. import roles
        return roles.for_title(row["title"])

    def apply_checklist(con, job: dict[str, Any], documents: list[dict]) -> dict:
        """Plan 22: what applying by hand needs, in order. Reads only."""
        company = con.execute("SELECT careers_url FROM companies WHERE id = ?",
                              (job["company_id"],)).fetchone()
        via = approvals.channel(job["url"], job["company"],
                                company["careers_url"] if company else None)
        employer = None
        if via in ("linkedin", "indeed"):
            # The employer's own posting of this job, if the tracker has it
            # (plan 21's rule, tracker only: no request on page load).
            from .. import find
            try:
                report = find.find(con, job["company"], job["title"],
                                   job["location"] or "", live=False, entries=[])
            except find.FindError:
                report = None
            for hit in (report.same if report else []):
                if hit.job_id != job["id"] and approvals.channel(
                        hit.url, job["company"]) == "employer":
                    employer = hit
                    break

        def kind(name: str) -> dict:
            docs = [d for d in documents if d["kind"] == name]
            approved = [d for d in docs if d["status"] == "approved"]
            newest = approved[0]["version"] if approved else 0
            waiting = [d for d in docs if d["status"] == "pending"
                       and d["version"] > newest]
            return {"approved": approved, "waiting": waiting,
                    "others": [d for d in docs if d["status"] != "approved"]}

        return {"via": via, "via_label": approvals.VIA_LABELS[via],
                "choices": [(v, approvals.VIA_LABELS[v]) for v in approvals.VIA],
                "employer": employer, "resume": kind("resume"),
                "cover": kind("cover_letter")}

    @app.post("/job/{job_id}/save")
    def do_save(job_id: int, page: str = Form(""), back: str = Form(""),
                next: str = Form("")):
        """Save as an application (your act). From a Matches card
        (`page=matches`) it returns to Matches; it never drafts."""
        go = ((lambda msg, bad: back_to_matches(back, msg, bad, next_id=next))
              if page == "matches" else (lambda msg, bad: back_to_job(job_id, msg, bad)))
        con = connect()
        try:
            _, created = approvals.save_application(con, job_id)
            con.commit()
        except approvals.ApprovalError as exc:
            return go(str(exc), True)
        finally:
            con.close()
        return go("Saved as an application." if created else "Already saved.", False)

    @app.post("/job/{job_id}/via")
    def fill_via(job_id: int, via: str = Form(...)):
        """Where you applied, for a record made before the channel was."""
        con = connect()
        try:
            approvals.fill_applied_via(con, job_id, via)
            con.commit()
        except approvals.ApprovalError as exc:
            return back_to_job(job_id, str(exc), True)
        finally:
            con.close()
        return back_to_job(job_id, f"Recorded: you applied via {approvals.VIA_LABELS[via]}.",
                           False)

    @app.post("/job/{job_id}/contact")
    def add_contact(job_id: int, name: str = Form(""), title: str = Form(""),
                    relationship: str = Form("cold")):
        """Someone you know or found at this job's company (yours to add)."""
        from .. import outreach
        if not name.strip():
            return back_to_job(job_id, "A contact needs a name.", True)
        if relationship not in RELATIONSHIPS:
            return back_to_job(job_id, f"Unknown relationship {relationship!r}.", True)
        con = connect()
        try:
            job = con.execute("SELECT company_id FROM jobs WHERE id = ?", (job_id,)).fetchone()
            if job is None:
                return not_found("job")
            outreach.add_contact(con, name=name.strip()[:120], company_id=job["company_id"],
                                 title=title.strip()[:120] or None,
                                 relationship=relationship)
            con.commit()
        finally:
            con.close()
        return back_to_job(job_id, f"Added {name.strip()}.", False)

    @app.post("/job/{job_id}/referral")
    def set_referral(job_id: int, contact_id: str = Form("")):
        """Who referred you (plan warm-paths, 2026-12-04): one of your
        contacts at this company, or no one. It writes
        applications.referral_contact_id and nothing else: no stage, no
        approval, no event."""
        choice = contact_id.strip()
        # isdecimal, not isdigit: "²" is a digit int() refuses (review 2026-12-04).
        if choice and not choice.isdecimal():
            return back_to_job(job_id, "Choose one of your contacts at this company.", True)
        con = connect()
        try:
            job = con.execute("SELECT company_id FROM jobs WHERE id = ?", (job_id,)).fetchone()
            if job is None:
                return not_found("job")
            app_row = con.execute("SELECT id FROM applications WHERE job_id = ?",
                                  (job_id,)).fetchone()
            if app_row is None:
                return back_to_job(job_id, "Save this job first; then you can record "
                                   "who referred you.", True)
            name = None
            if choice:
                contact = con.execute(
                    "SELECT name FROM contacts WHERE id = ? AND company_id = ? "
                    "AND archived_at IS NULL", (int(choice), job["company_id"])).fetchone()
                if contact is None:
                    return back_to_job(job_id, "Choose one of your contacts at this "
                                       "company.", True)
                name = contact["name"]
            con.execute("UPDATE applications SET referral_contact_id = ? WHERE id = ?",
                        (int(choice) if choice else None, app_row["id"]))
            con.commit()
        finally:
            con.close()
        return back_to_job(job_id, f"Recorded: {name} referred you." if name
                           else "Recorded: no referral.", False)

    @app.post("/job/{job_id}/outreach")
    def draft_outreach(job_id: int, contact_id: int = Form(...),
                       channel: str = Form("linkedin_connect"),
                       purpose: str = Form("referral_ask")):
        """One paid model call, on your request. The draft is checked, then
        waits in Review; nothing here or anywhere in the dashboard sends it."""
        from .. import outreach
        from ..llm import LLMError
        from ..tailor import FabricationError
        if channel not in OUTREACH_CHANNELS or purpose not in OUTREACH_PURPOSES:
            return back_to_job(job_id, "Unknown channel or purpose.", True)
        prof = profile()
        if prof is None:
            return back_to_job(job_id, "Your profile could not be loaded.", True)
        con = connect()
        try:
            result = outreach.draft(con, prof, contact_id=contact_id, channel=channel,
                                    purpose=purpose, job_id=job_id)
            con.commit()
        except FabricationError as exc:
            con.commit()                  # the contact's refusal count, nothing else
            return back_to_job(job_id, f"Not drafted: {exc}", True)
        except (outreach.OutreachError, LLMError) as exc:
            return back_to_job(job_id, f"Not drafted: {exc}", True)
        finally:
            con.close()
        note = f" {result.thin_note}" if result.thin_note else ""
        return back_to_job(job_id, "Drafted and checked; it waits in Review for you to "
                           "read and approve. Nothing is sent: you send it yourself."
                           + note, False)

    @app.post("/job/{job_id}/tailor")
    def do_tailor(job_id: int, kind: str = Form("resume")):
        from ..drafting import DraftError, draft_document
        from ..llm import LLMError
        if kind not in ("resume", "cover_letter"):
            return back_to_job(job_id, f"Unknown document kind {kind!r}.", True)
        prof = profile()
        if prof is None:
            return back_to_job(job_id, "Your profile could not be loaded.", True)
        con = connect()
        try:
            # Pressing the button is the explicit request for a new version,
            # which is what --force means on the command line.
            result = draft_document(con, job_id, kind, force=True, profile=prof)
        except DraftError as exc:
            prefix = "Refused by a safety check: " if exc.refused else ""
            return back_to_job(job_id, prefix + str(exc), True)
        except LLMError as exc:
            # A failed model call was a 500 here (plan 16).
            return back_to_job(job_id, f"The model call failed: {exc}", True)
        finally:
            con.close()
        parts = [f"Drafted {kind.replace('_', ' ')} v{result.version}. "
                 "It is waiting in the review queue."]
        if result.revert_reasons:
            parts.append(f"{plural(len(result.revert_reasons), 'rewrite')} went back to "
                         "your own words.")
        if result.gaps:
            parts.append("Gaps: " + ", ".join(result.gaps) + ".")
        # Both were printed by `jsa tailor` and dropped here.
        if result.description_note:
            parts.append("Note: the " + result.description_note + ".")
        if result.thin_note:
            parts.append("Warning: " + result.thin_note)
        return back_to_job(job_id, " ".join(parts), False)

    @app.post("/job/{job_id}/fill")
    def fill_posting(job_id: int, text: str = Form(...), location: str = Form("")):
        """Paste the real posting into a stub, in place (ADR 0020)."""
        from .. import intake
        from ..config import Preferences
        prof = profile()
        if prof is None:
            return back_to_job(job_id, "Your profile could not be loaded, so the "
                                       "job cannot be scored.", True)
        con = connect()
        try:
            before = con.execute("SELECT match_score FROM jobs WHERE id = ?",
                                 (job_id,)).fetchone()
            if before is None:
                return not_found("job")
            filled = intake.fill(con, job_id, text, Preferences.from_profile(prof),
                                 location=location)
            con.commit()
            filled.enriched = intake.enrich(con, job_id)
            con.commit()
        except intake.IntakeError as exc:
            return back_to_job(job_id, str(exc), True)
        finally:
            con.close()
        parts = ["Posting saved to this job. Score "
                 f"{before['match_score'] or 0:.2f} -> {filled.score:.2f}."]
        if filled.enriched:
            parts.append(filled.enriched[0].upper() + filled.enriched[1:] + ".")
        parts.extend(filled.warnings)
        if filled.status:
            parts.append("Draft a new version to use it.")
        return back_to_job(job_id, " ".join(parts), False)

    @app.post("/job/{job_id}/answers")
    def draft_answers(job_id: int):
        """The button is the request, as with Tailor: one model call, the
        answers checked, a failed one built from your own sentences."""
        from .. import answers
        from ..llm import CallCapReached
        from ..tailor import IdentityLeakError
        prof = profile()
        if prof is None:
            return back_to_job(job_id, "Your profile could not be loaded.", True)
        con = connect()
        try:
            written = answers.write(con, job_id, prof)
            con.commit()
        except CallCapReached as exc:
            return back_to_job(job_id, f"Not drafted; your answers are unchanged: {exc}",
                               True)
        except (ValueError, IdentityLeakError) as exc:
            return back_to_job(job_id, str(exc), True)
        finally:
            con.close()
        checked = sum(a.source == "model" for a in written)
        return RedirectResponse(
            f"/job/{job_id}?" + urlencode({
                "msg": f"Drafted {len(written)} answers: {checked} checked, "
                       f"{len(written) - checked} from your own sentences.",
                "bad": 0}) + "#answers", status_code=303)

    @app.post("/job/{job_id}/prep")
    def draft_prep(job_id: int, round: str = Form(...)):
        """Pressing the button is the request (ADR 0003 decision 6), as with
        Tailor: the same steps as `jsa prep`, one model call, nothing else."""
        from .. import prep as prep_mod
        from ..llm import LLMError
        from ..tailor import UndecidedPreferenceError, require_decided_preferences

        if round not in INTERVIEW_ROUNDS:
            return back_to_job(job_id, f"{round} is not an interview round.", True)
        prof = profile()
        if prof is None:
            return back_to_job(job_id, "Your profile could not be loaded.", True)
        con = connect()
        try:
            app_row = con.execute("SELECT id FROM applications WHERE job_id = ?",
                                  (job_id,)).fetchone()
            if app_row is None:
                return back_to_job(job_id, "Save this job first.", True)
            require_decided_preferences(prof)
            prep_mod.generate(con, app_row["id"], round=round, profile=prof)
            prep_id = con.execute(
                "SELECT MAX(id) FROM interview_prep WHERE application_id = ?",
                (app_row["id"],)).fetchone()[0]
            con.commit()
        except (prep_mod.DegreeClaimError, UndecidedPreferenceError, LLMError,
                ValueError) as exc:
            return back_to_job(job_id, str(exc), True)
        finally:
            con.close()
        return RedirectResponse(f"/prep/{prep_id}", status_code=303)

    @app.get("/job/{job_id}/day-sheet", response_class=HTMLResponse)
    def day_sheet(job_id: int):
        """One printable page for an interview (plan competitor-gaps D2).
        Reads only; no model call."""
        from .. import interview
        con = connect()
        try:
            sheet = interview.day_sheet(con, job_id, profile() or {})
        finally:
            con.close()
        if sheet is None:
            return not_found("application for this job")
        return render("daysheet", "pipeline", title="Interview day sheet", s=sheet)

    def _self_check_job(job: str) -> dict | None:
        # isdecimal, not isdigit ("²" is a digit int() refuses), and short
        # enough for SQLite's integer (QA review, 2026-12-13).
        job = str(job or "")
        if not job.isdecimal() or len(job) > 18:
            return None
        con = connect()
        try:
            row = con.execute(
                "SELECT j.id, j.title, j.description, c.name AS company FROM jobs j "
                "LEFT JOIN companies c ON c.id = j.company_id WHERE j.id = ?",
                (int(job),)).fetchone()
        finally:
            con.close()
        return dict(row) if row else None

    def _self_check_page(job: dict | None, answer: str = "", found=None):
        from .. import interview
        return render("selfcheck", "pipeline", title="Check a practice answer",
                      job=job, answer=answer, found=found,
                      max_chars=interview.MAX_ANSWER_CHARS,
                      wpm=interview.WORDS_PER_MINUTE, long_minutes=interview.LONG_MINUTES)

    @app.get("/self-check", response_class=HTMLResponse)
    def self_check_form(job: str = ""):
        return _self_check_page(_self_check_job(job))

    @app.post("/self-check", response_class=HTMLResponse)
    def self_check(answer: str = Form(""), job: str = Form("")):
        """Checks a practice answer in memory (plan competitor-gaps D3). The
        answer is in this request and its response only: nothing is stored
        or logged."""
        from .. import interview
        found_job = _self_check_job(job)
        found = interview.self_check(answer, profile() or {}, found_job)
        return _self_check_page(found_job, answer[:interview.MAX_ANSWER_CHARS], found)

    @app.get("/prep/{prep_id}", response_class=HTMLResponse)
    def prep_detail(prep_id: int):
        con = connect()
        try:
            row = con.execute(
                "SELECT p.*, a.job_id, j.title, c.name AS company "
                "FROM interview_prep p JOIN applications a ON a.id = p.application_id "
                "JOIN jobs j ON j.id = a.job_id JOIN companies c ON c.id = j.company_id "
                "WHERE p.id = ?", (prep_id,)).fetchone()
        finally:
            con.close()
        if row is None:
            return not_found("interview prep")
        questions = [q for q in _json_list(row["questions"]) if isinstance(q, dict)]
        return render("prep", "matches", title="Interview prep",
                      prep=dict(row), questions=questions)

    @app.post("/job/{job_id}/stage")
    def do_stage(job_id: int, stage: str = Form(...), back: str = Form(""),
                 confirm_back: str = Form("")):
        """The same approvals call `jsa status` makes. ADR 0003 decision 5.
        From the job page (`back=job`) it returns there, from Today's stale
        list (`back=today`, 2026-12-04) to Today; else to Pipeline.
        A move back before applied is asked about first, on the job page."""
        from .. import prep

        def back_to_today(msg: str, bad: bool) -> RedirectResponse:
            return RedirectResponse("/today?" + urlencode({"msg": msg, "bad": int(bad)}),
                                    status_code=303)
        go = ((lambda msg, bad: back_to_job(job_id, msg, bad)) if back == "job"
              else back_to_today if back == "today" else back_to_pipeline)
        con = connect()
        try:
            row = con.execute("SELECT status FROM applications WHERE job_id = ?",
                              (job_id,)).fetchone()
            if (row is not None and stage in BEFORE_APPLIED
                    and row["status"] not in BEFORE_APPLIED and confirm_back != "1"):
                return RedirectResponse(f"/job/{job_id}?" + urlencode(
                    {"ask_back": stage}) + "#your-application", status_code=303)
            application_id, previous = approvals.set_stage(con, job_id, stage)
            con.commit()
            hint = prep.suggestion(con, application_id, stage)
        except approvals.ApprovalError as exc:
            return go(str(exc), True)
        finally:
            con.close()
        return go(
            f"Moved from {previous.replace('_', ' ')} to "
            f"{stage.replace('_', ' ')}." + (f" {hint}." if hint else ""), False)

    @app.post("/job/{job_id}/applied")
    def do_applied(job_id: int, via: str = Form(...), resume: str = Form(""),
                   cover: str = Form(""), confirm: str = Form("")):
        """Plan 22: the checklist's "I applied". The person's own statement,
        through set_stage -> mark_applied, as `jsa applied` records it."""
        resume_id, cover_id = (int(v) if v.strip().isdecimal() else None
                               for v in (resume, cover))
        con = connect()
        try:
            approved_resume = (resume_id not in (None, approvals.NOT_SENT)
                               and approvals.is_approved(con, "document", resume_id))
            if not approved_resume and confirm != "1":
                return back_to_job(job_id, "Nothing recorded. Record that you applied "
                                   "without an approved resume? Tick the box under "
                                   "\"I applied\" to confirm.", True)
            application_id, previous = approvals.set_stage(
                con, job_id, "applied", via=via, resume=resume_id, cover=cover_id)
            sent = approvals.submitted(con, application_id)
            con.commit()
        except approvals.ApprovalError as exc:
            return back_to_job(job_id, f"Nothing recorded: {exc}", True)
        finally:
            con.close()
        what = "; ".join(s.describe() for s in sent) or "no document recorded"
        return back_to_job(job_id, f"Recorded: you applied via {approvals.VIA_LABELS[via]}. "
                           f"Sent: {what}. This tool submitted nothing.", False)
