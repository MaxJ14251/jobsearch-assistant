"""Twenty Questions: the postings interview the person (ADR 0047).

Measured 2026-12-09 over 115 strong matches: 1,672 requirement sentences, of
which 196 (about 11%) name anything in the profile. Some of the rest are
things the person has done and never thought to write down. This module reads
the requirement sentences of the best open matches, works out which plain
"Have you ever ...?" question would give an answer to the most of them, and
recomputes that after every answer. No model anywhere.

The picture it feeds is a city at night: an employer is a building, and each
WINDOW is one requirement sentence. A window is dark, half lit or lit.

What keeps it honest:

- An answer is the person's own statement and changes only this page. It does
  not touch the profile, a resume, a stored score or the order of Matches.
- A window is fully lit only when every part of its sentence is answered. "A
  little" never does it. Nor does a "yes" when the sentence also states years,
  an amount, a level, a degree, a licence or a clearance, names a product the
  question didn't name, or has a clause no answer touches.
- The person's own "no" stands, whatever the profile says.
- A lit window means "you have something to say to this line", never "you
  qualify". Nothing here says otherwise.
- A term on the do-not-claim list is never asked about, and a sentence naming
  one is never fully lit.
"""

from __future__ import annotations

import json
import re
import sqlite3
from collections import Counter, OrderedDict
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Any

import yaml

from . import db
from .config import RESOURCES
from .listing import coverage

BANK_FILES = ("experiences_people.yaml", "experiences_work.yaml", "experiences_tech.yaml")

# The city: the best open matches, and no employer over a few storeys, so one
# large board (SpaceX posts thousands) can't be the whole skyline.
MAX_JOBS = 320
PER_COMPANY = 12
ROUND = 20               # questions before the page suggests stopping
ANSWERS = ("yes", "little", "no", "skip")
MAX_STORY_CHARS = 600

DARK, HALF, LIT = 0, 1, 2

# Asked in more than this share of the city, an experience is too common to be
# a memory worth jogging; it still gets asked, later.
COMMON_SHARE = 0.35
SPARK = {1: 0.6, 2: 1.0, 3: 1.6}
OPENING = 5              # the first few questions are about people's lives, not products


@dataclass(frozen=True)
class Experience:
    id: str
    ask: str
    short: str
    prompts: tuple[str, ...]
    tags: tuple[str, ...]
    spark: int
    names: tuple[str, ...]
    any: tuple[re.Pattern[str], ...]
    nots: tuple[re.Pattern[str], ...]
    products: tuple[str, ...] = ()     # other names its patterns know, not asked about
    like: str = ""                     # questions of one group don't share a round

    @property
    def confirms(self) -> tuple[str, ...]:
        """The names a "yes" vouches for. "SAP, Oracle or NetSuite" vouches
        for none of them: it doesn't say which."""
        return () if re.search(r"\bor\b", self.ask) else self.names

    def spans(self, sentence: str) -> list[tuple[int, int]]:
        return [m.span() for p in self.any for m in p.finditer(sentence)]

    def asked_by(self, sentence: str) -> bool:
        return any(p.search(sentence) for p in self.any) \
            and not any(p.search(sentence) for p in self.nots)


@lru_cache(maxsize=1)
def bank() -> dict[str, Experience]:
    """The question bank, by id. Written by hand; every entry carries its own
    examples of what must and must not match (tests/test_experience.py)."""
    out: dict[str, Experience] = {}
    for name in BANK_FILES:
        for e in yaml.safe_load((RESOURCES / name).read_text(encoding="utf-8")) or []:
            if e["id"] in out:
                raise ValueError(f"two questions share the id {e['id']}")
            out[e["id"]] = Experience(
                e["id"], e["ask"], e["short"], tuple(e["prompts"]), tuple(e["tags"]),
                int(e["spark"]), tuple(e.get("names") or ()),
                tuple(re.compile(p, re.I) for p in e["any"]),
                tuple(re.compile(p, re.I) for p in e.get("not") or ()),
                tuple(e.get("products") or ()), str(e.get("like") or ""))
    return out


# --- one requirement sentence -----------------------------------------------------

# What a "yes" to an experience can't answer by itself.
_N = (r"(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|"
      r"fifteen|sixteen|seventeen|eighteen|nineteen|twenty|thirty)")
_CONDITIONS = (
    ("years", re.compile(
        rf"\b(?:{_N}(?:\s*\(\d+\))?\s*(?:\+|plus|or more|full)?\s*(?:(?:-|–|—|to|or)\s*{_N}\s*\+?\s*)?"
        r"|a|an?\s+(?:full|solid|good)|several|many|multiple|some|couple of|few|half a)"
        r"[\s-]*(?:years?|yrs?|months?)\b|\bdecades?\b|\byears of\b", re.I)),
    ("a degree", re.compile(
        r"\b(?:(?<!high )(?<!great )(?<!strong )degree|diploma|ged|bachelor'?s?|master'?s|"
        r"associate'?s(?=\s+(?:degree|or|in)\b)(?!\s+in the)|college (?:graduate|education|coursework)|ph\.?d|mba|graduate of)\b"
        r"|\bassociate degree\b|(?-i:\b(?:B\.?[AS]\.?|M\.?S\.?|J\.?D\.?)(?=\W|$))", re.I)),
    ("a licence or certificate", re.compile(
        r"\b(?:licen[cs]e[ds]?|licensure|certifi(?:ed|cations?|cates?)|certs?|permit|bonded|"
        r"registered (?:nurse|dietitian)|green belt|black belt|cpa|cdl|cna|lpn|pmp|ccna|cissp|"
        r"security\+|network\+|osha[- ]\d+)\b|(?-i:\b(?:RN|MA|A\+)(?=\W|$))", re.I)),
    ("a clearance", re.compile(
        r"\b(?:security|secret|top[- ]secret|active|government|public trust)\s+clearance\b"
        r"|\bTS/SCI\b|\btop secret\b", re.I)),
    ("a level", re.compile(
        r"\b(?:expert(?:ise)?(?:-level)?|advanced|extensive(?:ly)?|mastery|in-depth|deep|fluen(?:t|cy)|native)\b", re.I)),
)
# Digits that aren't an amount: clock times, 24/7, grades, product versions.
_NOT_AMOUNTS = re.compile(
    r"\b\d{1,2}(?::\d\d)?\s*(?:-|–|to)?\s*(?:\d{1,2}(?::\d\d)?)?\s*(?:am|pm|a\.m\.?|p\.m\.?)(?=\W|$)"
    r"|\b24\s*[/x]\s*7\b|\bk-?12\b|\b(?:windows|office|microsoft|icd|m|tier|level|part|cfr|iso|d|web)[\s-]*\d[\d/.]*\b|\b401\s?\(?k\)?"
    r"|\b[A-Za-z]+\d+\b|\b\d+[A-Za-z]{1,2}\d*\b(?<!lb)", re.I)
_AMOUNT = re.compile(
    r"\d|\b(?:dozens|hundreds|thousands|millions)\b"
    r"|\b(?:team|staff|crew|department|group|caseload|portfolio)s? of (?:" + _N + r"|several)\b", re.I)


def conditions(sentence: str) -> tuple[str, ...]:
    """Years, a degree, a level ...: what a line states that no answer settles."""
    out = [name for name, p in _CONDITIONS if p.search(sentence)]
    rest = _NOT_AMOUNTS.sub(" ", _CONDITIONS[0][1].sub(" ", sentence))
    if _AMOUNT.search(rest):
        out.append("an amount")
    return tuple(out)


# Products and proper names, except where a sentence offers them as examples.
_NAME = re.compile(r"(?<![\w.])(?:[A-Z][A-Za-z0-9]*(?:[+#]+|\.[A-Za-z]+)?|[a-z]+[A-Z]\w*)(?:-[A-Z]\w+)*")
_EXAMPLES = re.compile(
    r"\b(?:such as|like|e\.g\.?,?|for example|for instance|similar to)\b[^.;)]*"
    r"|\([^)]*\b(?:or similar|or equivalent|etc|e\.g|or the like|or whatever|or comparable)\b[^)]*\)"
    r"|[^.;]*?,?\s*\bor (?:a |an )?(?:similar|equivalent|comparable|something like it)\b", re.I)
_NOT_NAMES = frozenset("""
i i'm i've i'd you your we our us english monday tuesday wednesday thursday friday saturday
sunday bonus plus nice preferred required ideally experience ability strong proven demonstrated comfort
comfortable familiarity knowledge must a an the and or if any some previous prior solid excellent good
working work hands-on us-based united states u.s ok pto am pm it hr pc pcs faq faqs saas b2b b2c kpi kpis
sla slas sop sops ai api apis ui ux qa roi crm erp ats lms pos poc rfp rfps csv pdf ci cd ticket ehr emr
rf ppe cv microsoft suite
""".split())
# Names people also write in lower case. Those that are everyday words too
# ("word", "teams", "square") are only names with their capital.
_LANGUAGES = ("spanish french mandarin cantonese chinese portuguese arabic russian vietnamese korean japanese "
              "german italian tagalog polish hindi haitian creole asl").split()
_PRODUCTS = ("marketo snowflake databricks airflow kafka looker tableau domo hubspot salesforce servicenow "
             "zendesk quickbooks netsuite workday jira confluence asana trello figma photoshop indesign "
             "illustrator mailchimp shopify wordpress kubernetes terraform docker jenkins github gitlab "
             "postgres postgresql mysql mongodb redis pandas django flask react angular vue typescript "
             "javascript python java sql excel sap oracle peoplesoft adp paychex greenhouse stata spss sas "
             "matlab").split()
_WORDS_TOO = frozenset("""
word excel access teams zoom slack epic square lever go r c swift rust ruby express outlook pages numbers
drive docs forms sheets power photo make notion linear monday concur stripe expensify indeed bash shell
buffer canva spark hive oracle sage gusto toast clover box office windows linux ring front chef puppet
analytics studio google apple meet sheet publisher project vision basecamp
""".split())


@lru_cache(maxsize=1)
def _known() -> re.Pattern[str]:
    names = {n.lower() for e in bank().values() for n in e.names + e.products}
    names = {n for n in names if n not in _WORDS_TOO and len(n) > 2} | set(_LANGUAGES) | set(_PRODUCTS) - _WORDS_TOO
    return re.compile(r"(?<![\w+#.])(?:" + "|".join(
        re.escape(n) for n in sorted(names, key=len, reverse=True)) + r")(?![\w+#])", re.I)


def other_names(sentence: str, covered: tuple[str, ...]) -> list[str]:
    """Names the sentence asks for outright that nothing in `covered` names.
    Its first word is only a name if it doesn't look like an ordinary one."""
    text = _EXAMPLES.sub(lambda m: " " * len(m.group()), sentence)
    have = {w for c in covered for w in re.findall(r"[a-z0-9+#.]+", c.lower())}
    whole = {c.lower() for c in covered}
    out: dict[str, None] = {}
    for m in _known().finditer(text):
        low = m.group().lower()
        if low not in whole and not set(re.findall(r"[a-z0-9+#.]+", low)) <= have:
            out[m.group()] = None
    for m in _NAME.finditer(text):
        word = m.group()
        low = word.lower()
        before = text[:m.start()].rstrip()
        opens = not before or before[-1] in ".!?:•(\"“"
        # "Built", "Calm": a sentence's first word, unless it can't be ordinary.
        odd = bool(re.search(r"[A-Z0-9+#]", word[1:]) or "." in word)
        if low in _NOT_NAMES or low in have or (opens and not odd) or len(word) < 2 \
                or any(low in x.lower() for x in out):
            continue
        out[word] = None
    return list(out)


# --- the parts of a sentence ------------------------------------------------------

_CLAUSE = re.compile(r"[,;:()/]|\s[-–—]\s|\b(?:and|plus|but|while|also|then|&)\b", re.I)
# Words that ask for nothing by themselves, so a part made only of them needs
# no answer.
_FILLER = frozenset("""
a an the and or of to in on at by for with from into as is are be been being was were it its this that these those
you your we our us they them their who whom which what when where how if any all some each every other others more
most very well much many etc not no without can could will would should must may able ability capable willing
willingness comfortable comfort comfortably confident confidence happy ready strong solid good great excellent
exceptional proven demonstrated demonstrable prior previous past recent relevant related similar direct
practical real real-world hands-on basic working general genuine experience experienced background history record
knowledge understanding familiarity familiar exposure skill skills skilled proficient proficiency competent
competency plus bonus nice ideal ideally preferred preferably required requirement helpful useful welcome
desired desirable advantage asset need needed needs have has had having do does did done doing use used using
work worked working works job jobs role roles position environment setting settings level levels within across
including include includes both either also just even still too so than then there here about around under over
least one own new day days daily time times regular regularly occasional occasionally track sense way ways
people person someone everyone team teams company something anything things thing least bit little lot
interest interested eager eagerness desire enthusiasm attitude enjoy enjoys like love effectively efficiently
quickly accurately independently professionally professional clearly carefully calm calmly
""".split())
_TOKEN = re.compile(r"[A-Za-z][A-Za-z0-9+#'’-]*")


def loose_ends(sentence: str, spans: list[tuple[int, int]]) -> bool:
    """Whether some part of the sentence says something no span touches:
    "recruit, interview and onboard" answered only for "onboard"."""
    text = _EXAMPLES.sub(lambda m: " " * len(m.group()), sentence)
    cuts = [0] + [x for m in _CLAUSE.finditer(text) for x in m.span()] + [len(text)]
    for start, end in zip(cuts[::2], cuts[1::2]):
        words = [w for w in _TOKEN.findall(text[start:end])
                 if len(w) > 2 and w.lower().strip("'’-") not in _FILLER]
        if words and not any(s < end and start < e for s, e in spans):
            return True
    return False


@dataclass(frozen=True)
class Window:
    """One requirement sentence of one job."""
    job: int                      # index into City.jobs
    text: str
    terms: tuple[str, ...]        # what it names from the profile today
    asks: tuple[str, ...]         # ids of the experiences it asks for
    conditions: tuple[str, ...]   # years, a degree ... which no answer here settles
    blocked: bool                 # names something on the do-not-claim list


@dataclass
class City:
    jobs: list[dict[str, Any]]
    windows: list[Window]
    asked_in: dict[str, list[int]]           # experience id -> window indexes
    held: frozenset[str]                     # experiences whose bullet is in the profile
    claimed: tuple[str, ...]
    barred: frozenset[str]                   # experiences never asked about
    unread: int = 0                          # jobs left out: no requirements section found
    left: dict[tuple[int, tuple[str, ...]], tuple[str, ...]] = field(default_factory=dict)


# --- reading the postings ---------------------------------------------------------

def _needles(tree) -> set[str] | None:
    """Lower-case strings of which any match must contain at least one, read
    from a parsed pattern; None when nothing of three letters or more is
    certain. Only ever a reason to skip a pattern, never to accept one."""
    from re import _constants as c
    best: set[str] | None = None
    run = ""

    def offer(found: set[str] | None) -> None:
        nonlocal best
        if found and min(map(len, found)) >= 3 and (
                best is None or min(map(len, found)) > min(map(len, best))):
            best = found

    for op, value in tree:
        if op is c.LITERAL:
            run += chr(value).lower()
            continue
        if op is c.AT:                   # \\b and the like take no letters
            continue
        offer({run} if run else None)
        run = ""
        if op is c.SUBPATTERN:
            offer(_needles(value[-1]))
        elif op is c.BRANCH:
            each = [_needles(b) for b in value[1]]
            offer(None if any(e is None for e in each) else set().union(*each))
        elif op in (c.MAX_REPEAT, c.MIN_REPEAT) and value[0] >= 1:
            offer(_needles(value[2]))
    offer({run} if run else None)
    return best


@lru_cache(maxsize=1)
def _filter() -> tuple[dict[str, list[str]], list[str]]:
    """(needle -> experiences it could mean, experiences always tried)."""
    from re import _parser
    index: dict[str, list[str]] = {}
    always = []
    for e in bank().values():
        found = [_needles(_parser.parse(p.pattern, re.I)) for p in e.any]
        if any(f is None for f in found):
            always.append(e.id)
            continue
        for needle in set().union(*found):
            index.setdefault(needle, []).append(e.id)
    return index, always


_SENTENCES: OrderedDict[str, tuple[str, ...]] = OrderedDict()
_MAX_CACHED = 60_000


# "Experience with X is not required", "we'll train you on X": asks for nothing.
_UNASKED = re.compile(
    r"\b(?:not|isn't|isn’t|never) (?:be )?(?:required|necessary|needed|expected|a requirement)\b"
    r"|\bno\b[^.;,]{0,40}\b(?:required|necessary|needed)\b|\b(?:we|we'll|we’ll|will) (?:will )?(?:train|teach)\b", re.I)
_MARKER = re.compile(r"^[\s\-*•·▪●◦–—]+")


def _asks(sentence: str) -> tuple[str, ...]:
    """The experiences a sentence asks for. Cached: the bank is about 200
    patterns wide and a posting's sentences don't change between pages."""
    found = _SENTENCES.get(sentence)
    if found is None:
        index, always = _filter()
        low, maybe = sentence.lower(), set(always)
        for needle, ids in index.items():
            if needle in low:
                maybe.update(ids)
        found = () if _UNASKED.search(sentence) else tuple(
            e.id for e in bank().values() if e.id in maybe and e.asked_by(sentence))
        _SENTENCES[sentence] = found
        if len(_SENTENCES) > _MAX_CACHED:
            _SENTENCES.popitem(last=False)
    return found


def open_jobs(con: sqlite3.Connection) -> list[dict[str, Any]]:
    """The best open postings, copies folded: new matches, and jobs saved or
    ready that haven't been applied to. At most PER_COMPANY from one employer."""
    rows = [dict(r) for r in con.execute(
        "SELECT v.job_id AS id, v.company, v.title, v.location, v.match_score AS score, "
        "j.description FROM v_new_matches v JOIN jobs j ON j.id = v.job_id "
        "UNION ALL "
        "SELECT j.id, c.name, j.title, j.location, j.match_score, j.description "
        "FROM applications a JOIN jobs j ON j.id = a.job_id "
        "JOIN companies c ON c.id = j.company_id "
        "WHERE a.archived_at IS NULL AND a.status IN ('saved','drafting','ready') "
        "AND j.closed_at IS NULL AND j.archived_at IS NULL")]
    rows.sort(key=lambda r: (-(r["score"] or 0), r["id"]))
    seen: Counter[str] = Counter()
    out = []
    for r in rows:
        name = r["company"] or ""
        if seen[name] >= PER_COMPANY:
            continue
        seen[name] += 1
        out.append(r)
    return out


def _bullet_ids(profile: dict[str, Any]) -> set[str]:
    out = set()
    for group in ("experience", "projects"):
        entries = profile.get(group)
        for entry in entries if isinstance(entries, list) else []:
            bullets = entry.get("bullets") if isinstance(entry, dict) else None
            for b in bullets if isinstance(bullets, list) else []:
                if isinstance(b, dict) and b.get("id"):
                    out.add(str(b["id"]))
    return out


def bullet_id(experience_id: str) -> str:
    return "b_" + experience_id.removeprefix("exp_")


def never_claim(profile: dict[str, Any]) -> list[str]:
    """The do-not-claim list, whatever shape the profile gives it."""
    keywords = profile.get("ats_keywords")
    value = keywords.get("aspirational_do_not_claim") if isinstance(keywords, dict) else None
    value = [value] if isinstance(value, str) else value if isinstance(value, list) else []
    return [str(t).strip() for t in value if isinstance(t, (str, int)) and str(t).strip()]


def build(jobs: list[dict[str, Any]], profile: dict[str, Any] | None) -> City:
    """The city for these postings. Pure: reads nothing but its arguments."""
    from .tailor import profile_terms, term_pattern

    profile = profile if isinstance(profile, dict) else {}
    claimed, blocking = profile_terms(profile)
    never_pats = [term_pattern(t) for t in never_claim(profile)]
    ids = _bullet_ids(profile)

    # Held only when the bullet this page wrote is in the profile. Reading the
    # profile's own bullets with patterns made for postings was tried and gave
    # "closed the day's accounts" as having closed a deal.
    held: set[str] = set()
    barred: set[str] = set()
    for e in bank().values():
        if any(p.search(x) for x in (e.ask, e.short, *e.names) for p in never_pats):
            barred.add(e.id)
        elif bullet_id(e.id) in ids:
            held.add(e.id)

    city = City([], [], {}, frozenset(held), tuple(claimed), frozenset(barred))
    for job in jobs:
        if len(city.jobs) >= MAX_JOBS:
            break
        # coverage() is what the job page shows, so the two agree. It answers
        # [] for a profile that claims nothing, hence the stand-in term.
        found = coverage(job.get("description"), claimed or ["\0"], blocking)
        if not found:
            city.unread += 1
            continue
        at = len(city.jobs)
        city.jobs.append({k: job.get(k) for k in ("id", "company", "title", "location", "score")})
        for r in found:
            text = _MARKER.sub("", r.text)
            w = Window(at, text, r.terms, _asks(text),
                       conditions(text),
                       any(p.search(text) for p in never_pats))
            for x in w.asks:
                city.asked_in.setdefault(x, []).append(len(city.windows))
            city.windows.append(w)
    return city


# --- what an answer lights --------------------------------------------------------

def reading(city: City, at: int, answers: dict[str, str]) -> tuple[int, tuple[str, ...]]:
    """(DARK, HALF or LIT, what a half-lit line still asks for)."""
    w = city.windows[at]
    # The person's own answer first; a bullet written from this page counts as
    # a yes. That the profile names a product is `w.terms`, and never stands
    # in for an answer: naming Excel is not having written a macro.
    states = [answers.get(x) or ("yes" if x in city.held else None) for x in w.asks]
    yes = tuple(x for x, st in zip(w.asks, states) if st == "yes")
    if not (w.terms or yes or "little" in states):
        return DARK, ()
    key = (at, yes)
    if key not in city.left:
        city.left[key] = tuple(_left(city, w, yes))
    still = list(city.left[key])
    if "little" in states:
        still.append("more than a little of it")
    if any(st in (None, "no", "skip") for st in states):
        still.append("something you haven't said yes to")
    return (HALF if still else LIT), tuple(still)


def _left(city: City, w: Window, yes: tuple[str, ...]) -> list[str]:
    """What the line asks for beyond these yeses and the profile's terms."""
    entries = bank()
    still = list(w.conditions)
    if w.blocked:
        still.append("something on your do-not-claim list")
    names = other_names(w.text, city.claimed + tuple(n for x in yes for n in entries[x].confirms))
    still += names[:3]
    spans = [m.span() for t in w.terms for m in re.finditer(re.escape(t), w.text, re.I)]
    spans += [sp for x in yes for sp in entries[x].spans(w.text)]
    if not names and loose_ends(w.text, spans):
        still.append("something else in the same line")
    return still


def light(city: City, at: int, answers: dict[str, str]) -> int:
    return reading(city, at, answers)[0]


def lights(city: City, answers: dict[str, str]) -> list[int]:
    return [light(city, i, answers) for i in range(len(city.windows))]


def next_question(city: City, answers: dict[str, str], asked: list[str],
                  now: list[int] | None = None) -> dict[str, Any] | None:
    """The unanswered experience whose "yes" would light the most, in the
    postings that matter most. None when nothing is left to ask.

    gain = the light a yes adds, weighted by each posting's match score, times
    how likely it is to be a forgotten memory (`spark`). Then: products wait
    until a few human questions have landed, a kind of question that keeps
    getting "no" is asked less, and two of a kind don't come in a row."""
    now = lights(city, answers) if now is None else now
    entries = bank()
    noes = Counter(entries[x].tags[0] for x, a in answers.items()
                   if a == "no" and x in entries)
    last = entries[asked[-1]].tags[0] if asked and asked[-1] in entries else None
    # Two of a kind in one round feel like a quiz that isn't listening.
    recent = {entries[x].like for x in asked[-(len(asked) % ROUND or ROUND):]
              if x in entries and entries[x].like} if asked else set()
    done = set(answers) | set(asked) | set(city.held) | city.barred
    best: tuple[float, str] | None = None
    for x, where in city.asked_in.items():
        if x in done:
            continue
        e = entries[x]
        where = [i for i in where if not city.windows[i].blocked]
        gain = sum((light(city, i, {**answers, x: "yes"}) - now[i])
                   * (city.jobs[city.windows[i].job]["score"] or 0.3) for i in where)
        if gain <= 0:
            continue
        jobs = len({city.windows[i].job for i in where})
        gain *= SPARK.get(e.spark, 1.0)
        if jobs > COMMON_SHARE * len(city.jobs):
            gain *= 0.7
        if e.names and len(asked) < OPENING:
            gain *= 0.2
        gain *= 0.7 ** noes[e.tags[0]]
        if e.tags[0] == last:
            gain *= 0.6
        if e.like and e.like in recent:
            gain *= 0.02
        if best is None or (gain, x) > best:
            best = (gain, x)
    return None if best is None else question(city, best[1])


def question(city: City, experience_id: str) -> dict[str, Any]:
    """The question with one real sentence that prompted it. The employer is
    named only after the answer, so it's the work being answered for."""
    e = bank()[experience_id]
    where = city.asked_in.get(experience_id, [])

    def rank(i: int):
        w = city.windows[i]
        size = len(w.text)
        # A plain, readable sentence about this and little else, from a good match.
        return (w.blocked, len(w.asks) > 1, loose_ends(w.text, e.spans(w.text)), bool(w.conditions), not 30 <= size <= 150,
                -(city.jobs[w.job]["score"] or 0), i)
    quoted = min(where, key=rank) if where else None
    return {"id": e.id, "ask": e.ask, "short": e.short,
            "jobs": len({city.windows[i].job for i in where}), "windows": where,
            "quote": city.windows[quoted].text if quoted is not None else "",
            "from": quoted}


# --- the person's answers -----------------------------------------------------------

def stored(con: sqlite3.Connection) -> list[dict[str, Any]]:
    """Live answers, oldest first. An experience the bank no longer has is
    kept in the tracker and left out here."""
    try:
        rows = con.execute(
            "SELECT id, experience_id, answer, story, place, answered_at FROM experience_answers "
            "WHERE archived_at IS NULL ORDER BY id").fetchall()
    except sqlite3.OperationalError:          # an older tracker: no table until `jsa serve` restarts
        return []
    return [dict(r) for r in rows if r["experience_id"] in bank()]


def as_map(rows: list[dict[str, Any]]) -> dict[str, str]:
    return {r["experience_id"]: r["answer"] for r in rows if r["answer"] != "skip"}


def record(con: sqlite3.Connection, experience_id: str, answer: str) -> None:
    """One live answer per experience; a different answer replaces it, keeping
    any sentence already written (the old row is archived, not deleted)."""
    if experience_id not in bank():
        raise ValueError("no such question")
    if answer not in ANSWERS:
        raise ValueError("answer yes, little, no or skip")
    old = con.execute("SELECT id, answer, story, place FROM experience_answers "
                      "WHERE experience_id = ? AND archived_at IS NULL", (experience_id,)).fetchone()
    if old is not None and old["answer"] == answer:
        return
    if old is not None:
        con.execute("UPDATE experience_answers SET archived_at = ? WHERE id = ?",
                    (db.utcnow(), old["id"]))
    con.execute("INSERT INTO experience_answers (experience_id, asked, answer, story, place, replaces) "
                "VALUES (?,?,?,?,?,?)",
                (experience_id, bank()[experience_id].ask, answer,
                 *((old["story"], old["place"], old["id"]) if old is not None else (None, None, None))))


def undo(con: sqlite3.Connection) -> str | None:
    """Take back the latest answer. One it had replaced comes back; else its
    question comes round again."""
    row = con.execute("SELECT id, experience_id, replaces FROM experience_answers "
                      "WHERE archived_at IS NULL ORDER BY id DESC LIMIT 1").fetchone()
    if row is None:
        return None
    con.execute("UPDATE experience_answers SET archived_at = ? WHERE id = ?",
                (db.utcnow(), row["id"]))
    con.execute("UPDATE experience_answers SET archived_at = NULL WHERE id = ?", (row["replaces"],))
    return row["experience_id"]


def reset(con: sqlite3.Connection) -> None:
    con.execute("UPDATE experience_answers SET archived_at = ? WHERE archived_at IS NULL",
                (db.utcnow(),))


def keep_story(con: sqlite3.Connection, experience_id: str, story: str, place: str) -> bool:
    """The person's sentence for a "yes" or "a little", as they typed it.
    False when that answer is no longer there to hold it."""
    return con.execute("UPDATE experience_answers SET story = ?, place = ? WHERE experience_id = ? "
                "AND archived_at IS NULL AND answer IN ('yes','little')",
                (" ".join(story.split())[:MAX_STORY_CHARS] or None, place or None,
                 experience_id)).rowcount > 0


# --- writing it down ----------------------------------------------------------------

def places(profile: dict[str, Any] | None) -> list[tuple[str, str]]:
    """(id, label) of each job and project a new bullet could go under."""
    out = []
    for group, name in (("experience", "company"), ("projects", "name")):
        entries = (profile or {}).get(group)
        for i, entry in enumerate(entries if isinstance(entries, list) else []):
            if not isinstance(entry, dict):
                continue
            label = " at ".join(str(x) for x in (
                (entry.get("title"), entry.get(name)) if group == "experience"
                else (entry.get(name),)) if x)
            out.append((str(entry.get("id") or f"{group}-{i}"), label or f"{group} {i + 1}"))
    return out


def as_yaml(experience_id: str, story: str) -> str:
    """The bullet to paste into the profile, in its own format. The text is
    the person's, untouched."""
    e = bank()[experience_id]
    entry = {"id": bullet_id(e.id), "strength": 2, "text": story, "tags": list(e.tags)}
    text = yaml.safe_dump([entry], sort_keys=False, allow_unicode=True, width=78,
                          default_flow_style=None)
    return "".join("      " + line + "\n" for line in text.splitlines())


def check_story(story: str, profile: dict[str, Any] | None) -> tuple[list[str], list[str]]:
    """(claims to settle before using it, writing tips). The practice answer's
    own rules (jsa/interview.py) that make sense for something NEW: that a word
    isn't in the profile yet is the point, so that check is left out."""
    from . import interview
    if not story.strip():
        return [], []
    try:
        found = interview.self_check(story, profile if isinstance(profile, dict) else {})
    except Exception:  # noqa: BLE001 - a malformed profile: nothing to check against
        return ["Your profile couldn't be read, so this sentence wasn't checked against it."], []
    claims = [f"It reads as a degree your profile doesn't record: “{x}”." for x in found["degree"]]
    claims += [f"{x}." for x in found["not_to_claim"]]
    claims += ["It says something was completed that your profile doesn't record as finished."
               ] * bool(found["completion"])
    tips = []
    if not re.search(r"\d", story) and not re.search(
            r"\b(one|two|three|four|five|six|seven|eight|nine|ten|dozen|hundred)\b", story, re.I):
        tips.append("There's no number in it. If you honestly know one (how many, how often, how long), "
                    "it will say more.")
    if re.search(r"\bwe\b", story, re.I) and not re.search(r"\bI\b", story):
        tips.append("It says “we”. Which part was yours?")
    return claims, tips


# --- what the pages show ------------------------------------------------------------

def tally(city: City, now: list[int], before: list[int]) -> dict[str, int]:
    """Counts the page prints. Each is a count of what is drawn: pale, gold and
    dark windows add up to all of them."""
    better = {city.windows[i].job for i, (a, b) in enumerate(zip(before, now)) if b > a}
    return {"windows": len(now), "jobs": len(city.jobs),
            "before": sum(1 for x in before if x), "now": sum(1 for x in now if x),
            "pale": sum(1 for a, b in zip(before, now) if b and b <= a),
            "lit": sum(1 for x in now if x == LIT),
            "gained": sum(1 for a, b in zip(before, now) if b > a), "moved": len(better)}


def movers(city: City, now: list[int], before: list[int], limit: int = 8) -> list[dict[str, Any]]:
    """The jobs with the most windows newly lit, then the best match."""
    gained = Counter(city.windows[i].job for i, (a, b) in enumerate(zip(before, now)) if b > a)
    total = Counter(w.job for w in city.windows)
    have = Counter(city.windows[i].job for i, b in enumerate(now) if b)
    had = Counter(city.windows[i].job for i, b in enumerate(before) if b)
    order = sorted(gained, key=lambda j: (-gained[j], -(city.jobs[j]["score"] or 0)))
    return [{**city.jobs[j], "gained": gained[j], "have": have[j], "had": had[j],
             "total": total[j]}
            for j in order[:limit]]


def job_lines(city: City, job_id: int, answers: dict[str, str]) -> dict[str, Any] | None:
    """One job's requirement sentences with what lights each, for a click."""
    at = next((i for i, j in enumerate(city.jobs) if j["id"] == job_id), None)
    if at is None:
        return None
    entries, out = bank(), []
    for i, w in enumerate(city.windows):
        if w.job != at:
            continue
        state, still = reading(city, i, answers)
        why = []
        if w.terms:
            why.append("your profile names " + ", ".join(w.terms))
        why += ["you said: " + entries[x].short[0].lower() + entries[x].short[1:]
                + (" (a little)" if answers.get(x) == "little" else "")
                for x in w.asks if answers.get(x) in ("yes", "little") and x not in city.held]
        why += ["your profile says so" for x in w.asks if x in city.held and not w.terms][:1]
        out.append({"i": i, "text": w.text, "state": state, "why": why, "still": list(still)})
    return {**city.jobs[at], "lines": out}


def answered_lines(city: City, experience_id: str, limit: int = 3) -> list[dict[str, Any]]:
    """Real lines this experience answers, plain ones first, one per employer."""
    e, out, seen = bank()[experience_id], [], set()
    for i in sorted(city.asked_in.get(experience_id, []), key=lambda i: (
            len(city.windows[i].asks) > 1, loose_ends(city.windows[i].text, e.spans(city.windows[i].text)),
            -(city.jobs[city.windows[i].job]["score"] or 0), i)):
        job = city.jobs[city.windows[i].job]
        if job["company"] not in seen:
            seen.add(job["company"])
            out.append({**job, "text": city.windows[i].text})
    return out[:limit]


def most_asked_noes(city: City, answers: dict[str, str], limit: int = 5) -> list[dict[str, Any]]:
    """What the postings ask for most among the things answered "no": counts,
    with no advice attached."""
    rows = [{"short": bank()[x].ask, "jobs": len({city.windows[i].job
                                                  for i in city.asked_in.get(x, [])})}
            for x, a in answers.items() if a == "no"]
    return sorted((r for r in rows if r["jobs"]), key=lambda r: -r["jobs"])[:limit]


def dumps(value: Any) -> str:
    """JSON that is safe inside a <script> element: posting text is third-party."""
    return (json.dumps(value, ensure_ascii=False, separators=(",", ":"))
            .replace("<", "\\u003c").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029"))
