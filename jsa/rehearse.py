"""Best Take: an interview answer said out loud, a part at a time (sandbox,
2026-12-30).

This side only chooses the questions and the parts. Every one comes from the
profile, the resume that was sent, or a sentence the person wrote on "Have you
ever...?"; the cues are their own words, unchanged. No model.

The sound never comes here: it is recorded, cut and kept in the browser
(jsa/web/static/besttake.js), and no route accepts any.
"""

from __future__ import annotations

import hashlib
import re
import sqlite3
from dataclasses import dataclass
from typing import Any

MAX_BULLETS = 10
MAX_STORIES = 8


@dataclass(frozen=True)
class Beat:
    ask: str                 # what this part answers, in large type
    cue: str = ""            # the person's own words, small


@dataclass(frozen=True)
class Item:
    id: str                  # from the question's words, so recordings find it again
    question: str
    group: str
    beats: tuple[Beat, ...]


def _id(*words: str) -> str:
    return hashlib.sha256("\n".join(words).encode()).hexdigest()[:16]


def _item(question: str, group: str, beats: list[Beat]) -> Item:
    return Item(_id(question, *(b.cue for b in beats)), question, group, tuple(beats))


def _sentences(text: str) -> list[str]:
    return [s for s in re.split(r"(?<=[.!?])\s+", " ".join((text or "").split())) if s]


def story(text: str, question: str, group: str) -> Item:
    """Three parts for something the person did. With no figure in their own
    line, the last part asks how they knew."""
    counted = re.search(r"\d", text)
    return _item(question, group, [
        Beat("What was going on?", "" if text in question else text),
        Beat("What did you do?", "Your part, not the team's."),
        Beat("What changed?" if counted else "How did you know it worked?")])


def told(answer: str, question: str) -> Item:
    """An answer the profile already words exactly (education, a gap): said a
    sentence or two at a time, so it comes out the same way every time."""
    lines = _sentences(answer)
    size = max(1, -(-len(lines) // 3))
    parts = [" ".join(lines[i:i + size]) for i in range(0, len(lines), size)]
    names = ("Start here", "Then", "And finish") if len(parts) == 3 else (
        ("Start here", "And finish") if len(parts) == 2 else ("Say it plainly",))
    return _item(question, "The ones you dread", [Beat(n, p) for n, p in zip(names, parts)])


def questions(con: sqlite3.Connection | None, profile: dict[str, Any] | None,
              job: dict[str, Any] | None = None) -> list[Item]:
    """What there is to practise, the hardest first. Never raises on a
    half-written profile: it gives fewer."""
    from . import experience as xp
    from . import facts
    from .tailor import collect_bullets

    profile = profile if isinstance(profile, dict) else {}
    out: list[Item] = []
    where = f" at {job['company']}" if job and job.get("company") else ""
    out.append(_item(f"Why do you want this job{where}?" if job else "Tell me about yourself.",
                     "The one they start with", [
                         Beat("What caught your eye?" if job else "What do you do now?"),
                         Beat("What have you done that's close to it?" if job else "What led you here?"),
                         Beat("What do you want to do there?" if job else "What do you want next, and why?")]))

    def attempt(make):
        try:
            return make()
        except Exception:  # noqa: BLE001 - a malformed profile: skip what it breaks
            return None

    gap = attempt(lambda: facts.gap_since(profile))
    answer = attempt(lambda: facts.gap_answer(profile)) if gap else None
    if gap and answer:
        out.append(told(answer, f"Can you walk me through the gap since {gap[0]}?"))
    education = profile.get("education")
    if isinstance(education, list) and education and isinstance(education[0], dict) \
            and education[0].get("credential"):
        answer = attempt(lambda: facts.degree_answer(profile))
        if answer:
            out.append(told(answer, "Tell me about your educational background."))

    kept = attempt(lambda: xp.stored(con)) if con is not None else None
    for r in [r for r in kept or [] if r["story"]][:MAX_STORIES]:
        out.append(story(r["story"], "Have you ever " + xp.bank()[r["experience_id"]].ask + "?",
                         "Things you remembered"))

    bullets, source = [], ""
    if job and con is not None and job.get("application_id"):
        from .prep import sent_bullets
        bullets, source = attempt(lambda: sent_bullets(con, job["application_id"], profile)) or ([], "")
    if not bullets:
        bullets = sorted((attempt(lambda: collect_bullets(profile)) or {}).values(),
                         key=lambda b: (b.strength, b.id))
        source = "your profile"
    # An aim isn't something that happened yet.
    for b in [b for b in bullets if not b.text.lower().startswith("goal:")][:MAX_BULLETS]:
        out.append(story(b.text, f"“{b.text}” Tell me about that.", "Lines from " + (source or "your profile")))
    return list({i.id: i for i in out}.values())


def example() -> Item:
    """The shipped example: a computer's voice telling a made-up story, with
    the stumbles left in, for hearing what the page does without a microphone."""
    return Item("example", "Tell me about a problem you fixed.", "Example", (
        Beat("What was going on?", "Late arrivals got lost between two shifts."),
        Beat("What did you do?", "Made a one-page handover sheet and walked both shifts through it."),
        Beat("What changed?", "Missed arrivals went from nine a month to one.")))


def job_for(con: sqlite3.Connection, job_id: int) -> dict[str, Any] | None:
    row = con.execute("SELECT j.id, j.title, c.name AS company, a.id AS application_id FROM jobs j "
                      "LEFT JOIN companies c ON c.id = j.company_id "
                      "LEFT JOIN applications a ON a.job_id = j.id WHERE j.id = ?", (job_id,)).fetchone()
    return dict(row) if row else None
