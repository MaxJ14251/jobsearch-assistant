"""Blind tasting: choose jobs by the work alone, then by the label alone
(sandbox, 2026-12-30).

A pair of open postings from the person's own matches, three lines of each
posting's duties, nothing else. Then the same pairs again with only the title,
company, place and pay, and then where the two choices differ. It doesn't say
which was right: pay and place are good reasons, a familiar title may not be.

Everything shown is the posting's own words. Nothing is stored, scored or
sent: the choices live in the page's address. No model.
"""

from __future__ import annotations

import hashlib
import random
import re
import sqlite3
import unicodedata
from dataclasses import dataclass
from functools import cached_property

from . import listing, salary

PAIRS = 5                # plus one that comes round twice
SHOWN = 3                # duty lines on a card
POOL = 300               # the best-scoring open matches it deals from
WORDS = (5, 24)          # a duty shorter says nothing; longer can't be read at a glance

# A duty starts with what you'd do. "Support" and "design" are nouns too, so a
# line that also reads as a requirement is dropped (_WANTS).
_VERBS = frozenset("""
accept act adapt add address adjust administer advise aggregate align analyse analyze answer apply arrange
assemble assess assign assist attend audit author automate balance book brief bring build calculate
calibrate call capture care carry catch categorize chair chase check clean close coach code collaborate
collate collect combine communicate compare compile complete conduct configure confirm connect consolidate
construct consult contact contribute control convert coordinate co-ordinate correct counsel create cross-check
curate customise customize cut debug decide define deliver demo demonstrate deploy design detect determine
develop diagnose dig direct dispatch distribute document draft draw drive edit educate enable encourage enforce
engage engineer enrol enroll enter escalate establish estimate evaluate examine execute expand explain explore
extend extract facilitate feed field file fill find fix flag follow forecast format gather generate get give
greet grow guide hand handle help host hunt identify implement improve inform inspect install instruct
instrument integrate interpret interview introduce inventory investigate invite issue keep label launch
lay lead learn lift link listen load log look maintain make manage map mark match measure mediate meet mentor
migrate model moderate monitor move negotiate notify observe obtain onboard open operate optimise optimize
order organise organize orient own pack pair participate partner perform pick pitch place plan play post
prepare present price prioritise prioritize process procure produce program project promote proofread propose
prototype provide publish pull purchase push put qualify query raise read rebuild receive recommend reconcile
record recruit reduce refactor refer refine register remind repair replace reply report represent reproduce
request research resolve respond restock retire return review revise ride rotate route run scan schedule scope
score screen search secure select sell send serve set shadow shape share ship shoot show sign sit size sketch
solve sort source speak spot staff stage standardise standardize start step stock straighten streamline
structure study submit summarise summarize supervise supply support surface sync take talk tally teach tell test
time track train transcribe transfer translate transport treat triage troubleshoot tune turn uncover
understand unload update upgrade use validate verify visit walk warn watch weigh welcome work wrangle write
""".split())
_LEAD = re.compile(r"^(?:[\s\-•*·–—▪●]+)|^(?:in this role,? )?(?:you will|you['’]ll|you would|you['’]d)"
                   r"(?: also| be able to)? ", re.I)
# "Submissions and pitches: Organize ...": the heading in front goes, not the words after.
_HEADED = re.compile(r"^[A-Z][^:.!?]{2,60}(?::\s*|\s[–—]\s+)(?=[A-Z])")
_WANTS = re.compile(
    r"\d\+|\byears?['’]? (?:of )?(?:experience|in)\b|\bexperience (?:in|with|as|of|using|working)\b|\bability to\b"
    r"|\bdegree\b|\bpreferred\b|\ba (?:strong |big |huge )?plus\b|\bproficien|\bfamiliar(?:ity)? with\b|\bknowledge of\b"
    r"|\bskills?\b(?= (?:in|with|are))|\bother duties\b|\bas (?:assigned|needed|required)\b|\bequal opportunity\b"
    r"|\bthis (?:role|position|job)\b|\b(?:your|our) (?:benefits|perks|salary)\b|\bapply (?:now|today|for|here)\b"
    r"|\bcandidates?\b(?=.*\b(?:must|should|will)\b)|\?$|:$"
    # Words that look like verbs and aren't, and lines about you rather than the day.
    r"|^direct experience|^lead contributor|^project templates|^bring (?:your|a|strong)\b|^demonstrate\b"
    r"|^work alongside|\battitude\b", re.I)
_MONEY = re.compile(r"\bper (?:hour|annum)\b|https?://|\bwww\.|@\w", re.I)
# Words that could be in any posting. They only rank: a card shows its
# plainest lines first.
_VAGUE = re.compile(
    r"\b(?:cross[- ]functional\w*|stakeholders?|excellence|leverag\w+|strateg\w+|best[- ]practices?|cultures?"
    r"|continuous\w*|high[- ]quality|align\w*|fast[- ]paced|initiatives?|drive|ensur\w+|solutions?|impact\w*"
    r"|scal(?:e|able|ing)|world[- ]class|innovat\w+|collaborat\w+|vision|roadmaps?|seamless\w*|effective\w*"
    r"|efficien\w+|end[- ]to[- ]end|holistic|synerg\w+|value|outcomes?|partner(?:ing)? with|key|various"
    r"|robust|transform\w*|difference|excellent|exceptional\w*)\b", re.I)
_PLAIN = frozenset("the and inc llc ltd group company corp health software systems services solutions technologies "
                   "labs global international data home care first north south east west new city county university "
                   "college school bank credit union insurance foods medical dental hotel hotels of for".split())
_TITLE_THIN = frozenset("senior junior associate assistant lead entry level early career i ii iii remote part full time "
                        "the and of for to in".split())


def _words(text: str) -> list[str]:
    return re.findall(r"[a-z0-9][a-z0-9+#-]*", re.sub(r"['’]s?\b", "", text.lower()))


def _gives_away(text: str, title: str, company: str, place: str) -> bool:
    """Whether a duty line names the employer, the job's title or the place."""
    low, words = f" {' '.join(_words(text))} ", set(_words(text))
    names = _words(company)
    if names and f" {' '.join(names)} " in low:
        return True
    if words & {w for w in names if len(w) > 2 and w not in _PLAIN}:
        return True
    city = _words((place or "").split(",")[0])
    if city and city[0] not in ("remote", "hybrid") and f" {' '.join(city)} " in low:
        return True
    head = _words(re.split(r"[,(\-–/|:]\s*", title.strip("[( "))[0])
    # By their first six letters, so "coordinate" is seen as "coordinator".
    stems = lambda t: {w[:6] for w in listing._stems(t)}  # noqa: E731
    named = stems(" ".join(w for w in _words(title) if w not in _TITLE_THIN))
    # One word in common is the work ("tickets"); two are the title ("help desk").
    return len(named & stems(text)) >= 2 or f" {' '.join(head)} " in low


def _duty(raw: str) -> str:
    """The part of a line that says what you'd do, or ''. Only what stands in
    front of it is taken off; no word after it is changed."""
    text = " ".join(raw.split())
    text = _HEADED.sub("", _LEAD.sub("", text))
    text = listing._sentences(_LEAD.sub("", text).strip())[0]
    words = text.split()
    if not words or not WORDS[0] <= len(words) <= WORDS[1] or _WANTS.search(text) or _MONEY.search(text) \
            or any(unicodedata.category(c) == "Sc" for c in text):      # any currency's sign
        return ""
    if re.sub(r"[^a-z-]", "", words[0].lower()) not in _VERBS:
        return ""
    text = text.rstrip(";, ")
    if "." not in words[-1].rstrip(".;, "):          # "by 10 a.m." keeps its dot
        text = text.rstrip(".;, ")
    return text[0].upper() + text[1:]


def duties(job) -> list[str]:
    """Three lines of the work, or [] when the posting doesn't have three that
    keep its name to itself."""
    found: list[str] = []
    for line in listing.lines(job["description"]):
        text = _duty(line.text) if line.section == "role" else ""
        if text and text not in found and not _gives_away(text, job["title"] or "", job["company"] or "", job["location"] or ""):
            found.append(text)
    best = sorted(range(len(found)), key=lambda i: (len(_VAGUE.findall(found[i])), len(found[i].split()) > 17, i))[:SHOWN]
    return [found[i] for i in sorted(best)] if len(best) == SHOWN else []


@dataclass(frozen=True)
class Card:
    id: int
    title: str
    company: str
    place: str
    remote: str
    url: str
    key: str
    lines: tuple[str, ...]
    pay: salary.Salary | None
    pay_label: str
    closed: bool = False

    @property
    def where(self) -> str:
        arrangement = {"remote": "Remote", "hybrid": "Hybrid", "onsite": "On site"}.get(self.remote or "", "")
        return " · ".join(x for x in (self.place, arrangement if arrangement.lower() not in self.place.lower() else "") if x)


def _card(row) -> Card | None:
    lines = duties(row)
    if not lines:
        return None
    label = ""
    if row["salary_min"] is not None and row["salary_max"] is not None:
        label = salary.Salary(row["salary_min"], row["salary_max"], row["salary_period"] or "year", "",
                              *([row["salary_currency"].upper()] if row["salary_currency"] else [])).label()
    return Card(row["id"], row["title"], row["company"], row["location"] or "", row["remote"] or "", row["url"],
                row["dedup_key"] or str(row["id"]), tuple(lines), salary.from_row(row), label, bool(row["closed_at"]))


_SELECT = ("SELECT j.id, j.title, j.location, j.remote, j.url, j.dedup_key, j.description, j.salary_min, j.salary_max, "
           "j.salary_period, j.salary_text, j.salary_currency, j.salary_source, j.closed_at, c.name AS company "
           "FROM jobs j JOIN companies c ON c.id = j.company_id ")


def pool(con: sqlite3.Connection) -> list[Card]:
    """The best-scoring open matches that have three duty lines, one per role.
    Anything passed or already applied for is left out."""
    rows = con.execute(
        _SELECT + "WHERE j.archived_at IS NULL AND j.closed_at IS NULL AND j.passed_at IS NULL AND j.match_score > 0 "
        "AND NOT EXISTS (SELECT 1 FROM applications a WHERE a.job_id = j.id AND a.status != 'saved') "
        "ORDER BY j.match_score DESC, j.id LIMIT ?", (POOL,)).fetchall()
    out: dict[str, Card] = {}
    for row in rows:
        if (row["dedup_key"] or str(row["id"])) not in out:
            card = _card(row)
            if card:
                out[card.key] = card
    return list(out.values())


def _role(title: str) -> set[str]:
    return listing._stems(" ".join(w for w in _words(title) if w not in _TITLE_THIN))


def deal(cards: list[Card], seed: int, pairs: int = PAIRS) -> list[tuple[Card, Card]]:
    """Pairs of different employers and differently named jobs, no job twice, and
    no employer twice while there are others. Fewer when there isn't enough."""
    rng = random.Random(seed)
    left = list(cards)
    rng.shuffle(left)
    out: list[tuple[Card, Card]] = []
    used: set[str] = set()
    while left and len(out) < pairs:
        left.sort(key=lambda c: c.company in used)      # stable: the shuffle holds within each half
        a = left.pop(0)
        b = next((c for c in left if c.company != a.company and not _role(c.title) & _role(a.title)), None)
        if b:
            left.remove(b)
            out.append((a, b))
            used |= {a.company, b.company}
    return out


# ---- the address -----------------------------------------------------------

@dataclass(frozen=True)
class Round:
    a: Card
    b: Card
    blind: Card              # chosen by the work
    line: str                # the line they tapped
    label: Card | None       # chosen by the label; None before that half, or "can't choose"

    @property
    def changed(self) -> bool:
        return self.label is not None and self.label.id != self.blind.id


_ROUND = re.compile(r"(\d{1,9})-(\d{1,9})\.([ab])([0-9a-f]{4})(?:\.([abn]))?")


def mark(line: str) -> str:
    """Four letters for a line in the address, so a posting edited since can't
    show a line nobody tapped."""
    return hashlib.sha256(line.encode()).hexdigest()[:4]


def count(address: str) -> int:
    return sum(bool(_ROUND.fullmatch(p)) for p in (address or "")[:600].split("_")[:PAIRS * 2])


def read(con: sqlite3.Connection, address: str) -> list[Round]:
    """The rounds in an address like "12-40.b7f3c.a": the pair, the card and line
    chosen blind, the card chosen by its label. Junk and postings that are gone
    are left out."""
    out: list[Round] = []
    for piece in (address or "")[:600].split("_")[:PAIRS * 2]:
        m = _ROUND.fullmatch(piece)
        if not m or m[1] == m[2]:
            continue
        cards = []
        for job_id in (m[1], m[2]):
            row = con.execute(_SELECT + "WHERE j.id = ?", (int(job_id),)).fetchone()
            cards.append(_card(row) if row else None)
        if not all(cards):
            continue
        a, b = cards
        pick = {"a": a, "b": b}
        line = next((x for x in pick[m[3]].lines if mark(x) == m[4]), None)
        if line:
            out.append(Round(a, b, pick[m[3]], line, pick.get(m[5] or "n")))
    return out


def read_again(address: str, rounds: list[Round]) -> tuple[Round | None, bool]:
    """The pair that came round twice and whether it went the other way the
    second time: "12.40" is the job chosen first, then second."""
    m = re.fullmatch(r"(\d{1,9})\.(\d{1,9})", (address or "")[:24])
    pair = next((r for r in rounds if m and int(m[1]) == r.blind.id), None)
    if not pair or int(m[2]) not in (pair.a.id, pair.b.id):
        return None, False
    return pair, m[1] != m[2]


# ---- what it shows ---------------------------------------------------------

@dataclass(frozen=True)
class Result:
    rounds: tuple[Round, ...]
    twice: Round | None = None    # the pair shown twice with the labels covered
    twice_other: bool = False     # and the other job chosen the second time
    lost: int = 0                 # pairs whose posting changed or went since

    @property
    def close(self) -> Round | None:
        """The pair shown twice, when it went a different way the second time.
        It can't be said to have changed or stayed, so it counts as neither."""
        return self.twice if self.twice and self.twice_other else None

    @cached_property
    def compared(self) -> list[Round]:
        return [r for r in self.rounds if r.label and r is not self.close]

    @cached_property
    def changed(self) -> list[Round]:
        return [r for r in self.compared if r.changed]

    @property
    def kept(self) -> list[Round]:
        return [r for r in self.compared if not r.changed]

    @property
    def headline(self) -> str:
        n, of = len(self.changed), len(self.compared)
        if not of:
            return "Nothing to compare this time."
        if not n:
            return "With the labels on, you chose the same jobs."
        if n == of:
            return "With the labels on, you chose differently every time." if n > 1 else "With the labels on, you chose differently."
        return f"With the labels on, you chose differently {_times(n)} out of {of}."

    @property
    def pay_sentence(self) -> str:
        """Which way the changes went on posted pay, only where both state it
        in the same money."""
        both = [r for r in self.changed if r.blind.pay and r.label.pay]
        up = sum(r.label.pay.annual_maximum() > r.blind.pay.annual_maximum() for r in both)
        down = sum(r.label.pay.annual_maximum() < r.blind.pay.annual_maximum() for r in both)
        if not up and not down:
            return ""
        n = len(both)
        if n == 1:
            where = "Both state pay" if len(self.changed) == 1 else "In the one pair where both state pay"
            return f"{where}, {'and ' if len(self.changed) == 1 else ''}the one you'd open pays {'more' if up else 'less'}."
        ways = [f"the {which} top figure {_times(k)}" for which, k in (("higher", up), ("lower", down)) if k]
        return f"Where both state pay ({n} of them), you'd open the one with {' and '.join(ways)}."


def _times(n: int) -> str:
    return {0: "never", 1: "once", 2: "twice"}.get(n, f"{n} times")
