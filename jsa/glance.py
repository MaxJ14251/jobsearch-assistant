"""Seven Seconds: what a real person keeps from your resume (sandbox, 2026-12-30).

Someone looks at the page for seven seconds, it goes dark, and they type what
they remember. This module finds which lines those memories came from, so the
page can come back with only those lit. No model: words, a small list of
everyday synonyms, near spellings and near numbers.

What keeps it honest:

- It reports what this reader typed and where it sits. No score, no percentage,
  no prediction. A friend is not a recruiter and one reader is one reader.
- A memory that fits nowhere is shown as that, not forced onto a line: what a
  reader thought they saw and didn't is worth knowing. The person can place it
  by hand, and a placed one is marked.
- It never changes a document. "Try it higher up" moves a line on the test page
  only, so the next reader can show whether the place was the problem.
- The address line is covered during the look, and never matched.
"""

from __future__ import annotations

import json
import math
import re
import sqlite3
import unicodedata
from collections import Counter
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

from .config import RESOURCES

SECONDS = (7, 15, 30)
MAX_SAID = 12                # memories read from one look
MAX_CHARS = 200              # of one memory
KEEP = ("yes", "maybe", "no")

HEADINGS = frozenset({"SUMMARY", "EXPERIENCE", "PROJECTS", "SKILLS", "CERTIFICATIONS", "EDUCATION"})
# What gives an address line away when it stands where the name should: the
# separator render.contact_line puts between its parts, seven digits, a link.
_CONTACT = re.compile(r"@|https?://|www\.|linkedin|github|  \|  |(?:\d\D{0,3}){7}|,\s*[A-Z]{2}\b", re.I)


@dataclass
class Line:
    n: int                   # its place in the document; never changes
    kind: str                # name | contact | heading | entry | meta | bullet | text
    text: str
    look: dict[str, Any] = field(default_factory=dict)   # how to draw it (review.layout)


@dataclass
class Page:
    lines: list[Line]
    title: str               # the job it is read for
    company: str = ""
    # (asked for, lines saying it, where in each the words are; None: the whole line)
    wants: list[tuple[str, list[int], dict[int, tuple[int, int]] | None]] = field(default_factory=list)
    sheet: dict[str, Any] = field(default_factory=dict)
    order: list[int] = field(default_factory=list)                     # as shown; line numbers

    def shown(self) -> list[Line]:
        return [self.lines[i] for i in self.order]

    @property
    def content(self) -> list[Line]:
        """The lines a reader could remember something from."""
        return [x for x in self.lines if x.kind not in ("contact", "heading") and x.text]


# --- the page ---------------------------------------------------------------------

def from_layout(sheet: dict[str, Any], title: str, company: str = "") -> Page:
    """A page from review.layout(): the .docx as it would print."""
    lines = []
    texts = ["".join(r["text"] for r in p["runs"]).strip() for p in sheet["paragraphs"]]
    # render_resume writes the name first and the address second, always. All
    # that comes before the first heading, but the name, is covered: by place,
    # so a phone number in a shape nobody listed is covered too.
    body = next((i for i, t in enumerate(texts) if t.upper() in HEADINGS), 2)
    for n, (p, text) in enumerate(zip(sheet["paragraphs"], texts)):
        p = {**p, "runs": _trimmed(p["runs"])}
        if text.upper() in HEADINGS:
            kind = "heading"
        elif n < body:
            kind = "name" if n == 0 and not _CONTACT.search(text) else "contact"
        elif p["bullet"]:
            kind = "bullet"
        elif p["runs"] and all(r["bold"] for r in p["runs"] if r["text"].strip()):
            kind = "entry"
        elif p["runs"] and all(r["italic"] for r in p["runs"] if r["text"].strip()):
            kind = "meta"
        else:
            kind = "text"
        lines.append(Line(n, kind, text, p))
    return Page(lines, title, company, [], {k: v for k, v in sheet.items() if k != "paragraphs"},
                [x.n for x in lines])


def _trimmed(runs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The runs without the space before the first letter, so a place in the
    line's text is the same place in what is drawn."""
    runs = [dict(r) for r in runs]
    while runs and not runs[0]["text"].strip():
        runs.pop(0)
    if runs:
        runs[0]["text"] = runs[0]["text"].lstrip()
    return runs


@lru_cache(maxsize=1)
def _strangers() -> dict[str, dict[str, Any]]:
    rows = yaml.safe_load((RESOURCES / "strangers.yaml").read_text(encoding="utf-8")) or []
    return {r["id"]: r for r in rows}


def strangers() -> list[dict[str, Any]]:
    return list(_strangers().values())


_LOOKS = {"name": (17, True, False, "center", 0, 1), "contact": (9, False, False, "center", 0, 6),
          "heading": (11, True, False, "left", 9, 3), "entry": (10.5, True, False, "left", 4, 1),
          "bullet": (10.5, False, False, "left", 0, 2), "text": (10.5, False, False, "left", 0, 3)}


def stranger_page(stranger_id: str) -> Page | None:
    """A fictional person's resume, for trying the seven seconds yourself."""
    s = _strangers().get(stranger_id)
    if s is None:
        return None
    lines = []
    for n, p in enumerate(s["paragraphs"]):
        size, bold, italic, align, before, after = _LOOKS[p["kind"]]
        lines.append(Line(n, p["kind"], p["text"], {
            "runs": [{"text": p["text"], "bold": bold, "italic": italic, "size": size}],
            "align": align, "bullet": p["kind"] == "bullet", "before": before, "after": after, "empty": False}))
    return Page(lines, s["hiring_for"], "", [(w["text"], [w["line"]], None) for w in s["wants"]],
                {"font": "Calibri", "size": 10.5, "margin_left_pct": 8.5, "margin_right_pct": 8.5},
                [x.n for x in lines])


def add_wants(page: Page, description: str | None, profile: dict[str, Any] | None) -> None:
    """What the posting names that this page says somewhere: the terms the job
    page's own coverage finds, with the lines they are on."""
    from .listing import _term_regex, coverage
    from .tailor import profile_terms
    claimed, blocking = profile_terms(profile if isinstance(profile, dict) else {})
    terms = dict.fromkeys(t for r in coverage(description, claimed, blocking) for t in r.terms)
    for term in terms:
        pattern = _term_regex(term, False)
        on = {x.n: m.span() for x in page.content if pattern and (m := pattern.search(x.text))}
        if on:
            page.wants.append((term, list(on), on))


def can_move(page: Page, n: int) -> bool:
    """A bullet or plain line that isn't already first where it belongs."""
    return 0 <= n < len(page.lines) and n in page.order and _top_of(page, n) != page.order.index(n)


def _top_of(page: Page, n: int) -> int:
    """Where line n would go: first bullet of its own job, or first line of
    its section. Bullets never leave the job they are about."""
    at = page.order.index(n)
    line = page.lines[n]
    if line.kind not in ("bullet", "text"):
        return at
    while at > 0 and page.lines[page.order[at - 1]].kind == line.kind:
        at -= 1
    return at


def move_up(page: Page, n: int) -> None:
    """Show line n first in its place. The test page only; no document."""
    if can_move(page, n):
        to = _top_of(page, n)
        page.order.remove(n)
        page.order.insert(to, n)


# --- from words back to lines -------------------------------------------------------

_FILLER = frozenset("""
a an the and or of to in on at by for with from as is was were be been has have had do did does it its this that
they them their he she his her him who what where when i my me we you your some something somewhere someone stuff
thing things like maybe think thought guess probably sort kind type lot lots bit really very quite about around
over under more than less most also too just only not no yes there then but if so because into out up down
person guy woman man candidate resume cv page job jobs work worked working works experience experienced background
used using use uses did doing made make good great nice number high low wants want wanted knows know knew likes liked helps go goes funny weird looked look looks seemed seems remember saw mentioned
said says name named called wrote written lists listed section etc again big small many much few several
different various other others new old one's s t re ve ll d
year years month months time times place company percent pct per speaks speak spoke speaking people store shop stars star minutes minute hours hour
""".split())

# Words people swap for each other. Stems of any one stand for all.
_SAME = [g.split() for g in """
heating cooling hvac boiler furnace ac air-conditioning|sold sales sell selling salesperson seller
boss manager managed manage managing management supervisor supervised supervise lead leads led leading leader charge
taught teach teaching show showed showing explained trained train training trainer onboarded coached mentored|built build building created create made developed develop designed
fixed fix fixing repaired repair repairs repairing maintained maintenance mechanic|customers customer clients client guests guest people-facing service
nurse nursing nurses|patient patients resident residents|hospital hospitals|clinic clinics|doctor doctors physician|medical healthcare health
register till drawer|receptionist reception desk front-desk greeted|wifi wi-fi wireless network internet router|electric ebike ebikes e-bikes|scan scanned scanning digitized digitised|file files filing charts records paperwork|elderly seniors senior old|warehouse stock inventory stockroom depot
cook cooks cooking chef kitchen restaurant|driver drove driving drive|delivery deliveries delivered deliver|late delay delays delayed|hired hiring hire hires recruited recruiting|won award awards
computer computers it tech technical technology helpdesk|code coding programming programmer developer software script scripts python
data analyst analysis analytics analysed analyzed numbers|spreadsheet spreadsheets excel sheets|dashboard dashboards charts chart graphs report reports reporting
school|college university degree|course courses coursework class classes|certificate certification certified cert
phone phones call calls|schedule scheduling scheduled scheduler rota roster shifts shift|money budget cash payments payment billing bills invoice invoices finance
bike bikes bicycle bicycles cycling cycle|hotel hotels hospitality|team teams crew staff employees
saved save savings cut reduced reduce lowered dropped|increased increase grew grow raised improved improve
safety safe accident accidents incident incidents|order orders ordering purchasing bought buying supplier suppliers vendor vendors
error errors mistake mistakes|volunteer volunteers volunteered volunteering charity|spanish bilingual language languages
ticket tickets queue support supported|database databases sql|email emails|manual guide instructions checklist handbook|teeth dentist dental|website web site""".replace("\n", "|").split("|")]
_NUMBERS = {w: i for i, w in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen "
    "seventeen eighteen nineteen twenty".split())} | {"thirty": 30, "forty": 40, "fifty": 50, "sixty": 60,
    "seventy": 70, "eighty": 80, "ninety": 90, "hundred": 100, "dozen": 12, "thousand": 1000}
_WORD = re.compile(r"[^\W\d_](?:[^\W\d_]|[+#'’])*(?:-[^\W\d_]+)*|\d[\d,]*(?:\.\d+)?[kK%]?")


def _root(word: str) -> str:
    w = "".join(c for c in unicodedata.normalize("NFKD", word.lower()) if not unicodedata.combining(c))
    w = w.replace("’", "'").replace("ß", "ss").removesuffix("'s").strip("'")
    for end in ("ings", "ing", "ers", "er", "ied", "ies", "ed", "es", "s", "ly"):
        if len(w) - len(end) >= 4 and w.endswith(end):
            w = w[:-len(end)] + ("y" if end in ("ied", "ies") else "")
            break
    if len(w) > 4 and w[-1] == w[-2] and w[-1] not in "aeiousl":
        w = w[:-1]
    return w.rstrip("e")


_GROUP = {}
for _i, _g in enumerate(_SAME):
    for _w in _g:
        _GROUP.setdefault(_root(_w), set()).add(_i)


def _number(word: str) -> float | None:
    w = word.lower().strip("%").replace(",", "")
    if w in _NUMBERS:
        return float(_NUMBERS[w])
    m = re.fullmatch(r"(\d+(?:\.\d+)?)(k?)", w)
    return float(m.group(1)) * (1000 if m.group(2) else 1) if m else None


def _near(a: str, b: str) -> bool:
    """One slip in a word of five letters or more, two in eight or more."""
    if a == b:
        return True
    allowed = 2 if min(len(a), len(b)) >= 8 else 1 if min(len(a), len(b)) >= 5 else 0
    if not allowed or abs(len(a) - len(b)) > allowed or a[0] != b[0]:
        return False
    row = list(range(len(b) + 1))
    two_ago: list[int] = []
    for i, x in enumerate(a, 1):
        new = [i]
        for j, y in enumerate(b, 1):
            cost = min(row[j] + 1, new[j - 1] + 1, row[j - 1] + (x != y))
            if i > 1 and j > 1 and x == b[j - 2] and a[i - 2] == y:
                cost = min(cost, two_ago[j - 2] + 1)
            new.append(cost)
        two_ago, row = row, new
    return row[-1] <= allowed


def _same(said: str, there: str) -> float:
    """How well a remembered word stands for one on the page: 1, or less for a
    synonym, a near spelling or a near number; 0 for no."""
    a, b = _number(said), _number(there)
    if a is not None or b is not None:
        if a is None or b is None:
            return 0.0
        return 1.0 if a == b else 0.7 if a >= 10 and abs(a - b) <= 0.15 * max(a, b) else 0.0
    x, y = _root(said), _root(there)
    if x == y:
        return 1.0
    if _GROUP.get(x, set()) & _GROUP.get(y, set()):
        return 0.8
    if len(x) >= 4 and len(y) >= 4 and (x.startswith(y) or y.startswith(x)) \
            and min(len(x), len(y)) >= 0.6 * max(len(x), len(y)):
        return 0.8
    # Half a name, not quite right: "Braken" for Brackenfold.
    if len(x) >= 6 and len(y) > len(x) and any(_near(x, y[:k]) for k in (len(x), len(x) + 1)):
        return 0.7
    return 0.75 if _near(x, y) else 0.0


MAYBE = 0.22             # enough to ask "this line?", not to say so
MOST = 2                 # lines one memory may light
PLACED = 0.51            # of a memory's weight that one line must carry
CLOSE = 0.85             # lines this near the best are lit as well


def _tokens(text: str) -> list[tuple[str, int, int]]:
    out = []
    for m in _WORD.finditer(text):
        out.append((m.group(), m.start(), m.end()))
        if "-" in m.group():                 # "front-desk" is also "front" and "desk"
            at = m.start()
            for part in m.group().split("-"):
                if _number(part) is None:    # but "ten-minute" isn't a ten
                    out.append((part, at, at + len(part)))
                at += len(part) + 1
    return out


def find(said: str, page: Page) -> dict[int, list[tuple[int, int]]]:
    """{line: [spans of the words remembered]} for one memory; {} when the
    page says nothing like it."""
    lines, sure = guess(said, page)
    return lines if sure else {}


def guess(said: str, page: Page) -> tuple[dict[int, list[tuple[int, int]]], bool]:
    """(lines, sure). Not sure: part of the memory fits one or two lines, so
    it's worth asking the person. Rare words on this page count for more: "HVAC"
    says which line, "team" hardly does."""
    words = [w for w, _, _ in _tokens(said) if "-" not in w and w.lower() not in _FILLER]
    # "fork lift" for forklift: two words the page writes as one.
    there = {_root(t) for x in page.content for t, _, _ in _tokens(x.text)}
    for a, b in zip(words, words[1:]):
        if a.isalpha() and b.isalpha() and _root(a + b) in there and a in words and b in words:
            words[words.index(a)] = a + b
            words.remove(b)
    if not words:
        return {}, True
    lines = [(x.n, _tokens(x.text)) for x in page.content]
    total = len(lines)
    # "CNA" for Certified Nursing Assistant: the initials of words in a row.
    for i, w in enumerate(words):
        if 3 <= len(w) <= 5 and w.isalpha() and _root(w) not in there:
            for x in page.content:
                m = re.search(r"\b" + r"[\s-]+".join(re.escape(c) + r"[A-Za-z]+" for c in w), x.text, re.I)
                if m:
                    words[i] = m.group().split()[0]
                    words.extend(m.group().split()[1:])
                    break
    weight, hits = 0.0, {n: 0.0 for n, _ in lines}
    spans: dict[int, list[tuple[int, int]]] = {n: [] for n, _ in lines}
    for word in dict.fromkeys(w.lower() for w in words):
        found = {}
        for n, tokens in lines:
            each = [(_same(word, t), s, e) for t, s, e in tokens if t.lower() not in _FILLER
                    or t.lower() == word]
            best = max((x[0] for x in each), default=0.0)
            if best:
                found[n] = (best, [(s, e) for how, s, e in each if how >= best - 0.05])
        rare = math.log(1 + total / max(1, len(found)))
        weight += rare
        for n, (how, where) in found.items():
            hits[n] += rare * how
            spans[n] += where
    top = max(hits.values(), default=0.0)
    if not weight or top / weight < MAYBE:
        return {}, True
    # One memory is of one place, two at the most: the closest, and among
    # equals what an eye lands on first (a job's line, then the summary).
    first = {"entry": 0, "name": 0, "text": 1}
    near = sorted((n for n, h in hits.items() if h >= CLOSE * top),
                  key=lambda n: (-round(hits[n], 6), first.get(page.lines[n].kind, 2), n))[:MOST]
    return {n: _whole(spans[n]) for n in sorted(near)}, top / weight >= PLACED


def _whole(spans: list[tuple[int, int]]) -> list[tuple[int, int]]:
    """Spans in order, those that touch or overlap as one."""
    out: list[tuple[int, int]] = []
    for s, e in sorted(set(spans)):
        if out and s < out[-1][1]:
            out[-1] = (out[-1][0], max(e, out[-1][1]))
        else:
            out.append((s, e))
    return out


def in_browser(text: str, spans: list[tuple[int, int]]) -> list[list[int]]:
    """Spans counted the way a browser counts letters (an emoji is two)."""
    size = lambda k: len(text[:k].encode("utf-16-le")) // 2  # noqa: E731
    return [[size(s), size(e)] for s, e in spans]


def split_said(text: str) -> list[str]:
    """One memory a line; a single line is also cut at commas and "and"."""
    rows = [" ".join(r.split())[:MAX_CHARS] for r in (text or "").splitlines()]
    rows = [r.strip(" -•*,.;") for r in rows]
    rows = [r for r in rows if r]
    if len(rows) == 1:
        rows = [r.strip(" .") for r in re.split(r"[,;]|\.\s| and ", rows[0]) if r.strip(" .")]
    return list(dict.fromkeys(rows))[:MAX_SAID]


# --- looks, kept -------------------------------------------------------------------

def _where(document_id: int | None, stranger: str) -> tuple[str, tuple]:
    return ("document_id = ?", (document_id,)) if document_id is not None else ("stranger = ?", (stranger,))


def save(con: sqlite3.Connection, *, document_id: int | None = None, stranger: str = "", seconds: int = 7,
         moved: int | None = None, role: str = "", keep: str = "", said: str = "",
         unseen: list[int] | None = None) -> int:
    return int(con.execute(
        "INSERT INTO glances (document_id, stranger, seconds, moved, role, keep_reading, said, unseen) "
        "VALUES (?,?,?,?,?,?,?,?)",
        (document_id, stranger or None, seconds if seconds in SECONDS else SECONDS[0], moved,
         " ".join(role.split())[:MAX_CHARS] or None, keep if keep in KEEP else None,
         json.dumps(split_said(said), ensure_ascii=False), json.dumps(unseen) if unseen else None)).lastrowid)


def looks(con: sqlite3.Connection, page: Page, document_id: int | None = None,
          stranger: str = "") -> list[dict[str, Any]]:
    """Every look at this page, oldest first, with where each memory landed."""
    clause, args = _where(document_id, stranger)
    out = []
    for r in con.execute(f"SELECT * FROM glances WHERE {clause} AND archived_at IS NULL ORDER BY id", args):
        by_hand = json.loads(r["placed"] or "{}")
        memories = []
        for i, said in enumerate(json.loads(r["said"] or "[]")):
            hand = by_hand.get(str(i))
            maybe: list[int] = []
            if hand is None:
                lines, sure = guess(said, page)
                if not sure:
                    lines, maybe = {}, sorted(lines)
            else:
                lines = {hand: []} if 0 <= hand < len(page.lines) else {}
            memories.append({"said": said, "lines": lines, "maybe": maybe, "by_hand": hand is not None and bool(lines)})
        out.append({"id": r["id"], "seconds": r["seconds"], "moved": r["moved"], "role": r["role"] or "",
                    "keep": r["keep_reading"] or "", "memories": memories, "at": r["looked_at"],
                    "unseen": set(json.loads(r["unseen"] or "[]")),
                    "lines": sorted({n for m in memories for n in m["lines"]})})
    return out


def owns(con: sqlite3.Connection, look_id: int, document_id: int | None, stranger: str) -> bool:
    """Whether this look was at this resume."""
    clause, args = _where(document_id, stranger)
    return 0 < look_id < 2 ** 63 and con.execute(
        f"SELECT 1 FROM glances WHERE id = ? AND {clause} AND archived_at IS NULL",
        (look_id, *args)).fetchone() is not None


def place(con: sqlite3.Connection, look_id: int, memory: int, line: int | None) -> bool:
    """Put a memory on a line by hand; None takes that back; -1 says nowhere."""
    row = con.execute("SELECT said, placed FROM glances WHERE id = ? AND archived_at IS NULL",
                      (look_id,)).fetchone()
    if row is None or not 0 <= memory < len(json.loads(row["said"] or "[]")):
        return False
    placed = json.loads(row["placed"] or "{}")
    placed.pop(str(memory), None)
    if line is not None:
        placed[str(memory)] = line
    con.execute("UPDATE glances SET placed = ? WHERE id = ?", (json.dumps(placed) if placed else None, look_id))
    return True


def forget(con: sqlite3.Connection, look_id: int) -> None:
    con.execute("UPDATE glances SET archived_at = strftime('%Y-%m-%dT%H:%M:%SZ','now') "
                "WHERE id = ? AND archived_at IS NULL", (look_id,))


def summary(page: Page, seen: list[dict[str, Any]]) -> dict[str, Any]:
    """Counts of what readers did: how many caught each line, and what the job
    asks for that is on the page and nobody mentioned."""
    caught = Counter(n for look in seen for n in look["lines"])
    missed, landed, below = [], [], []
    skills = _section(page, "SKILLS")
    for text, on, words in page.wants:
        got = sum(1 for look in seen if _caught(look, on, words))
        row = {"text": text, "line": on[0], "on": on, "got": got,
               "row": 1 + [x.n for x in page.shown() if x.text].index(on[0]),
               "can_move": can_move(page, on[0]), "trials": _trials(seen, on, words)}
        row["only_listed"] = set(on) <= skills
        # Nobody can miss what was never on their screen.
        shown = [x for x in seen if not set(on) <= x["unseen"]]
        row["shown"] = len(shown)
        (landed if got else missed if shown else below).append(row)
    return {"readers": len(seen), "caught": dict(caught), "lines": len(page.content),
            "missed": missed, "landed": landed, "below": below, "rows": sum(1 for x in page.lines if x.text)}


def _section(page: Page, heading: str) -> set[int]:
    out, inside = set(), False
    for x in page.lines:
        if x.kind == "heading":
            inside = x.text.upper() == heading
        elif inside:
            out.add(x.n)
    return out


def _caught(look: dict[str, Any], on: list[int], words: dict[int, tuple[int, int]] | None) -> bool:
    """Whether this reader kept it. In a list of skills that means the word
    itself: remembering Python isn't remembering the Excel beside it."""
    for m in look["memories"]:
        for n in on:
            if n in m["lines"] and (words is None or m["by_hand"] or any(
                    s < words[n][1] and words[n][0] < e for s, e in m["lines"][n])):
                return True
    return False


def _trials(seen: list[dict[str, Any]], on: list[int],
            words: dict[int, tuple[int, int]] | None) -> dict[str, int] | None:
    """Where it is against moved up, once both have had a reader."""
    up = [x for x in seen if x["moved"] in on]
    still = [x for x in seen if x["moved"] not in on]
    if not up or not still:
        return None
    caught = lambda rows: sum(1 for x in rows if _caught(x, on, words))  # noqa: E731
    return {"up": len(up), "up_caught": caught(up), "still": len(still), "still_caught": caught(still)}


def documents(con: sqlite3.Connection) -> list[dict[str, Any]]:
    """Resumes that can be tried: the newest version for each job, newest first."""
    return [dict(r) for r in con.execute(
        "SELECT d.id, d.version, d.path, d.generated_at, j.id AS job_id, j.title, c.name AS company, "
        "(SELECT COUNT(*) FROM glances g WHERE g.document_id = d.id AND g.archived_at IS NULL) AS readers "
        "FROM documents d JOIN jobs j ON j.id = d.job_id LEFT JOIN companies c ON c.id = j.company_id "
        "WHERE d.kind = 'resume' AND d.version = (SELECT MAX(x.version) FROM documents x "
        "WHERE x.job_id = d.job_id AND x.kind = 'resume') ORDER BY d.id DESC LIMIT 12")]


def document_page(con: sqlite3.Connection, document_id: int, out_dir: Path,
                  profile: dict[str, Any] | None) -> Page | None:
    """The page of a drafted resume, read from the .docx itself. None when
    there is no such resume or its file is missing or unreadable."""
    from . import review
    row = con.execute("SELECT d.path, j.title, j.description, c.name AS company FROM documents d "
                      "LEFT JOIN jobs j ON j.id = d.job_id LEFT JOIN companies c ON c.id = j.company_id "
                      "WHERE d.id = ? AND d.kind = 'resume'", (document_id,)).fetchone()
    path = review.safe_document_path(row["path"], out_dir) if row else None
    if path is None:
        return None
    try:
        page = from_layout(review.layout(path), row["title"] or "this job", row["company"] or "")
    except Exception:  # noqa: BLE001 - a corrupt file has no page to show
        return None
    add_wants(page, row["description"], profile)
    return page
