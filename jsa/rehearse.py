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


def told(answer: str, question: str, asks: tuple[str, ...], starts: tuple[str, ...]) -> Item:
    """An answer the profile already words exactly (education, a gap): its own
    sentences as notes, each beside the question it answers. `starts` are the
    openings that begin the next part."""
    parts: list[list[str]] = [[]]
    for line in _sentences(answer):
        if parts[-1] and len(parts) < len(asks) and line.startswith(starts[len(parts) - 1]):
            parts.append([])
        parts[-1].append(line)
    return _item(question, DREAD, [Beat(a, " ".join(p)) for a, p in zip(asks, parts)])


DREAD = "The ones you dread"
# What nearly everyone is asked. The parts are the help; there are no answers.
COMMON = (
    ("Why this kind of work, and why now?",
     ("What were you doing before?", "What pulled you this way?", "What carries over?")),
    ("Tell me about a mistake you made.",
     ("What happened?", "What did you do about it?", "What do you do differently now?")),
    ("Tell me about a time you disagreed with someone.",
     ("What was it about?", "How did you handle it?", "How did it end?")),
    ("What are you still learning?", ("What is it?", "How are you learning it?", "Where will you use it?")),
)
FOLLOW = ("What was hard about that?", "How did you go about it?", "What would you do differently now?")
FROM_POSTING = 4


def asked_by(job: dict[str, Any]) -> list[Item]:
    """What this posting's own requirement lines would have someone ask."""
    from . import experience as xp
    city = xp.build([job], {})
    out, seen = [], set()
    for w in city.windows:
        for name in w.asks[:1]:
            e = xp.bank()[name]
            if name in seen or (e.like and e.like in seen):
                continue
            seen |= {name, e.like or name}
            out.append(_item(f"Have you ever {e.ask}?", "What this job asks for", [
                Beat("When was it?", f"They wrote: “{w.text}”"), Beat("What did you do?"),
                Beat("How did it turn out?")]))
    return out[:FROM_POSTING]


def questions(con: sqlite3.Connection | None, profile: dict[str, Any] | None,
              job: dict[str, Any] | None = None) -> list[Item]:
    """What there is to practice, the hardest first. Never raises on a
    half-written profile: it gives fewer."""
    from . import experience as xp
    from . import facts
    from .tailor import collect_bullets, most_recent_job

    profile = profile if isinstance(profile, dict) else {}
    out: list[Item] = []

    def attempt(make):
        try:
            return make()
        except Exception:  # noqa: BLE001 - a malformed profile: skip what it breaks
            return None

    recent = attempt(lambda: most_recent_job(profile)) or {}
    now = " at ".join(str(recent[k]) for k in ("title", "company") if recent.get(k))
    targets = attempt(lambda: [str(t) for t in profile["job_search_preferences"]["target_titles"]]) or []
    bullets, source = [], ""
    if job and con is not None and job.get("application_id"):
        from .prep import sent_bullets
        bullets, source = attempt(lambda: sent_bullets(con, job["application_id"], profile)) or ([], "")
        # Said in full it reads like an error; the group's name says enough.
        source = "the resume you sent" if source and not source.startswith("the whole") else ""
    if not bullets:
        bullets = sorted((attempt(lambda: collect_bullets(profile)) or {}).values(),
                         key=lambda b: (b.strength, b.id))
    # An aim isn't something that happened yet.
    bullets = [b for b in bullets if not b.text.lower().startswith("goal:")]
    strong = bullets[0].text if bullets else ""

    start = "How they start"
    out.append(_item("Tell me about yourself.", start, [
        Beat("What do you do now?", now), Beat("What led you here?", strong),
        Beat("What do you want next, and why?", (job or {}).get("title") or (targets[0] if targets else ""))]))
    if job:
        where = f" at {job['company']}" if job.get("company") else ""
        out.append(_item(f"Why do you want this job{where}?", start, [
            Beat("What caught your eye?", job.get("title") or ""),
            Beat("What have you done that's close to it?", strong), Beat("What do you want to do there?")]))
        out += attempt(lambda: asked_by(job)) or []

    gap = attempt(lambda: facts.gap_since(profile))
    answer = attempt(lambda: facts.gap_answer(profile)) if gap else None
    if gap and answer:
        out.append(told(answer, f"Can you walk me through the gap since {gap[0]}?",
                        ("When did you leave, and what was it?", "What have you done since?"),
                        (("Since then", "I've also"),)))
    education = profile.get("education")
    if isinstance(education, list) and education and isinstance(education[0], dict) \
            and education[0].get("credential"):
        answer = attempt(lambda: facts.degree_answer(profile))
        if answer:
            out.append(told(answer, "Tell me about your educational background.",
                            ("What did you study, and where?", "How far did you get?",
                             "What have you done since?"), ("In my own words", ("Since then", "Where a posting"))))
    out += [_item(q, DREAD, [Beat(a, now if n == i == 0 else "") for i, a in enumerate(asks)])
            for n, (q, asks) in enumerate(COMMON)]

    kept = attempt(lambda: xp.stored(con)) if con is not None else None
    for r in [r for r in kept or [] if r["story"]][:MAX_STORIES]:
        out.append(story(r["story"], "Have you ever " + xp.bank()[r["experience_id"]].ask + "?",
                         "Things you remembered"))

    for n, b in enumerate(bullets[:MAX_BULLETS]):
        out.append(story(b.text, f"“{b.text}” {FOLLOW[n % len(FOLLOW)]}", "From " + (source or "your profile")))
    return list({i.id: i for i in out}.values())


def example() -> Item:
    """The shipped example: a computer's voice telling a made-up story, with
    the stumbles left in, for hearing what the page does without a microphone."""
    return Item("example", "Tell me about a problem you fixed.", "Example", (
        Beat("What was going on?", "Late arrivals got lost between two shifts."),
        Beat("What did you do?", "Made a one-page handover sheet and walked both shifts through it."),
        Beat("What changed?", "Missed arrivals went from nine a month to one.")))


def job_for(con: sqlite3.Connection, job_id: int) -> dict[str, Any] | None:
    row = con.execute("SELECT j.id, j.title, j.description, j.match_score AS score, c.name AS company, a.id AS application_id FROM jobs j "
                      "LEFT JOIN companies c ON c.id = j.company_id "
                      "LEFT JOIN applications a ON a.job_id = j.id WHERE j.id = ?", (job_id,)).fetchone()
    return dict(row) if row else None
