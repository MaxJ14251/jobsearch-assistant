"""The interview day sheet and the self-check on a practice answer (plan
competitor-gaps D2 and D3, 2026-12-13).

Both read only and make no model call. The day sheet gathers what already
exists about one application at an interview stage onto one printable page;
the self-check flags, in a practice answer the person typed, what the
profile's rules care about. Neither writes anything: the answer is checked in
memory and handed back, never stored or logged.

The credential rule is the one `jsa/prep.py` keeps: when the profile holds no
degree, nothing shown in the person's voice may read as one, and the
standard drills word the credential exactly as the profile does.
"""

from __future__ import annotations

import re
import sqlite3
from dataclasses import dataclass, field
from typing import Any

from . import posting, prep
from .prep import INTERVIEW_ROUNDS

# Asked at the end of an interview. Fixed text, written once: a list drawn
# from the posting would need a model, and a guess is worse than a good
# general list. Nothing about pay or benefits: when to raise those is the
# person's call, not a sheet's.
QUESTIONS_TO_ASK = (
    "What would a strong first 90 days look like in this role?",
    "What problems is the team working on now that this role would take on?",
    "Who would I work with most closely, and how does the team decide what to work on?",
    "How is success in this role measured?",
    "What do the people who do well on this team have in common?",
    "What are the next steps in the process, and when should I expect to hear back?",
)

SUMMARY_LINES = 12          # qualifications lines shown before "and N more"
START_CHARS = 700           # the start of a posting with no qualifications section


@dataclass
class DaySheet:
    application_id: int
    job_id: int
    title: str
    company: str
    location: str
    stage: str
    at_interview: bool
    pay: str = ""
    years: str | None = None
    summary: list[str] = field(default_factory=list)
    summary_from: str = ""          # "qualifications" | "start" | ""
    summary_more: int = 0
    bullets: list[dict[str, Any]] = field(default_factory=list)
    other_bullets: int = 0
    held_back: int = 0
    drilled_from: str = ""
    drills: list[prep.Question] = field(default_factory=list)
    questions: tuple[str, ...] = QUESTIONS_TO_ASK
    history: list[dict[str, Any]] = field(default_factory=list)
    thin_note: str = ""


def _summary(description: str | None) -> tuple[list[str], str, int]:
    """The posting's qualifications lines, else its first lines. Employer text,
    shown as written, never reworded."""
    from .listing import lines
    wants = [l.text for l in lines(description) if l.section == "wants"]
    if wants:
        return wants[:SUMMARY_LINES], "qualifications", max(0, len(wants) - SUMMARY_LINES)
    text = " ".join((description or "").split())
    if not text:
        return [], "", 0
    cut = text[:START_CHARS]
    if len(text) > START_CHARS:
        cut = cut.rsplit(" ", 1)[0] + " …"
    return [cut], "start", 0


def _posting_terms(description: str | None, profile: dict[str, Any]) -> list[str]:
    """The profile's claimed terms (tailor.profile_terms) this posting names."""
    from .tailor import profile_terms, term_pattern
    claimed, _ = profile_terms(profile)
    text = description or ""
    return [t for t in claimed if term_pattern(t).search(text)]


def day_sheet(con: sqlite3.Connection, job_id: int,
              profile: dict[str, Any]) -> DaySheet | None:
    """The sheet for this job's application, or None with no application.
    Reads only."""
    from .salary import from_row
    from .scoring import stated_years, years_label
    from .tailor import term_pattern

    row = con.execute(
        "SELECT a.id AS app_id, a.status, j.id AS job_id, j.title, j.location, "
        "j.description, j.years_required, j.country, j.salary_min, j.salary_max, "
        "j.salary_period, j.salary_currency, c.name AS company "
        "FROM applications a JOIN jobs j ON j.id = a.job_id "
        "LEFT JOIN companies c ON c.id = j.company_id WHERE a.job_id = ?",
        (job_id,)).fetchone()
    if row is None:
        return None
    profile = profile or {}
    sheet = DaySheet(application_id=row["app_id"], job_id=row["job_id"],
                     title=row["title"] or "", company=row["company"] or "",
                     location=row["location"] or "", stage=row["status"],
                     at_interview=row["status"] in INTERVIEW_ROUNDS)
    if not sheet.at_interview:
        return sheet
    pay = from_row(dict(row))
    sheet.pay = pay.label() if pay is not None else ""
    sheet.years = years_label(row["years_required"],
                              stated_years(row["description"], row["country"]))
    sheet.summary, sheet.summary_from, sheet.summary_more = _summary(row["description"])
    sheet.thin_note = posting.thin(row["description"], row["job_id"], for_what="prep")

    bullets, sheet.drilled_from = prep.sent_bullets(con, row["app_id"], profile)
    terms = _posting_terms(row["description"], profile)
    edu = (profile.get("education") or [{}])[0] or {}
    checked = not prep.holds_degree(edu)
    for bullet in bullets:
        named = [t for t in terms if term_pattern(t).search(bullet.text)]
        if not named:
            sheet.other_bullets += 1
            continue
        # The same deny list prep holds model text to, for anyone without a
        # degree: a bullet that reads as one is left off, and counted.
        if checked and prep.degree_claims(bullet.text):
            sheet.held_back += 1
            continue
        sheet.bullets.append({"id": bullet.id, "text": bullet.text, "terms": named})

    sheet.drills = prep.standard_drills(profile)
    sheet.history = [
        {"from": e["from_status"], "to": e["to_status"], "at": e["occurred_at"],
         "actor": e["actor"]}
        for e in con.execute(
            "SELECT from_status, to_status, occurred_at, actor FROM application_events "
            "WHERE application_id = ? ORDER BY occurred_at, id", (row["app_id"],))]
    return sheet


# --- the self-check ---------------------------------------------------------------

WORDS_PER_MINUTE = 150      # a common speaking pace
LONG_MINUTES = 2            # the usual ceiling for a behavioural answer
MAX_ANSWER_CHARS = 20000    # more than any spoken answer; the rest is not read

_HIGHER_DEGREE = re.compile(r"\b(ph\.?\s?d|doctorate|doctoral|master'?s|msc|mba)\b", re.I)
_COMPLETION = re.compile(
    r"\b(completed|finished|earned|passed|got certified in|am certified in|"
    r"i'?m certified in)\b", re.I)
_SENTENCE = re.compile(r"(?<=[.!?])\s+")


def _sentences(text: str) -> list[str]:
    return [s.strip() for s in _SENTENCE.split(" ".join(text.split())) if s.strip()]


def _degree_findings(answer: str, profile: dict[str, Any]) -> list[str]:
    edu = (profile.get("education") or [{}])[0] or {}
    if not prep.holds_degree(edu):
        return sorted(set(prep.degree_claims(answer)))
    # Someone who holds a degree may say so; a higher one than the credential
    # line names is still a claim nothing records.
    credential = str(edu.get("credential") or "")
    return sorted({m.group(0) for m in _HIGHER_DEGREE.finditer(answer)
                   if not _HIGHER_DEGREE.search(credential)})


def _relied_on(sentences: list[str], profile: dict[str, Any]) -> list[dict[str, str]]:
    """Profile bullets a sentence (or two in a row) keeps most of the words of."""
    from .tailor import MIN_SOURCE_OVERLAP, collect_bullets, source_overlap
    windows = sentences + [" ".join(p) for p in zip(sentences, sentences[1:])]
    out = []
    for bullet in collect_bullets(profile).values():
        if any(source_overlap(w, bullet.text) >= MIN_SOURCE_OVERLAP for w in windows):
            out.append({"id": bullet.id, "text": bullet.text})
    return out


def _claimable(profile: dict[str, Any]) -> dict[str, Any]:
    """The profile with what it keeps but does not claim taken out, so those
    words count as unsupported (skills.unverified_candidates)."""
    from .tailor import UNPRINTED_SKILLS
    skills = profile.get("skills") if isinstance(profile.get("skills"), dict) else {}
    return {**profile, "skills": {k: v for k, v in skills.items() if k not in UNPRINTED_SKILLS}}


def _not_to_claim(answer: str, profile: dict[str, Any]) -> list[str]:
    from .tailor import UNPRINTED_SKILLS, do_not_claim, term_pattern
    skills = profile.get("skills") if isinstance(profile.get("skills"), dict) else {}
    held = [(t, "on your do-not-claim list") for t in do_not_claim(profile)]
    for key in UNPRINTED_SKILLS:
        held += [(t, "unverified in your profile") for t in skills.get(key) or []]
    out = []
    for term, why in held:
        if isinstance(term, str) and term.strip() and term_pattern(term.strip()).search(answer):
            out.append(f"{term.strip()}: {why}")
    return out


def _completion(sentences: list[str], profile: dict[str, Any]) -> list[str]:
    """Sentences that say something was completed, naming no certification
    the profile records as issued and no project it lists."""
    certs = profile.get("certifications") or []
    names = lambda c: [str(c.get(k)) for k in ("display_name", "name") if c.get(k)]
    done = [n for c in certs if c.get("issued") for n in names(c)]
    done += [str(p.get("name") or "") for p in profile.get("projects") or []]
    done = [d.lower() for d in done if d.strip()]
    pending = [n.lower() for c in certs if not c.get("issued") for n in names(c)]
    out = []
    for s in sentences:
        if not _COMPLETION.search(s):
            continue
        low = s.lower()
        # One not recorded as issued, even beside one that is.
        if any(p in low for p in pending) or not any(d in low for d in done):
            out.append(s)
    return out


def self_check(answer: str, profile: dict[str, Any],
               job: dict[str, Any] | None = None) -> dict[str, Any]:
    """What a practice answer leans on and where it says more than the profile.

    Flags only, each quoting the answer's own words or naming a profile entry.
    It never rewrites the answer and never suggests wording. Nothing is kept.
    """
    from .letter import checked_sentences

    profile = profile or {}
    text = (answer or "")[:MAX_ANSWER_CHARS]
    words = len(text.split())
    sentences = _sentences(text)
    unsupported = []
    if sentences:
        job = job or {}
        for s in checked_sentences(text, _claimable(profile), job,
                                   job.get("description") or ""):
            unsupported += s["problems"]
    return {
        "degree": _degree_findings(text, profile),
        "degree_checked": not prep.holds_degree(
            (profile.get("education") or [{}])[0] or {}),
        "bullets": _relied_on(sentences, profile),
        "unsupported": unsupported,
        "not_to_claim": _not_to_claim(text, profile),
        "completion": _completion(sentences, profile),
        "length": {"words": words,
                   "minutes": round(words / WORDS_PER_MINUTE, 1),
                   "long": words > WORDS_PER_MINUTE * LONG_MINUTES,
                   "cut": len(answer or "") > MAX_ANSWER_CHARS},
    }
