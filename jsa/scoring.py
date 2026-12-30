"""Match scoring.

The score is deliberately simple and fully explainable — every point is
attributed to a reason string that ends up in `jobs.match_reasons` and on the
dashboard. No LLM call here: scoring thousands of listings with a model is slow,
expensive, and unauditable. The model's job starts at tailoring.

A job is *rejected* (score 0) only on hard signals: an excluded seniority in the
title, or a years-of-experience requirement well beyond the candidate's.
"""

from __future__ import annotations

import csv
import math
import re
import unicodedata
from contextlib import nullcontext
from functools import lru_cache
from typing import Any, NamedTuple

from . import countries
from .config import Preferences
from .salary import Salary, from_row

# Fit: how well the role matches. These four sum to 1.0.
W_TITLE = 0.45
W_LOCATION = 0.25
W_KEYWORDS = 0.20
W_SENIORITY = 0.10

# The final score is W_FIT * fit + W_COMPENSATION * pay. See ADR 0006.
#
# Fit is scaled, not re-weighted, so every job whose pay is unknown keeps its
# exact order relative to every other: any movement in the ranking is caused
# by pay and nothing else, which is what makes a before/after diff explainable.
# Pay can move a score by at most +/-0.05 around an unknown job's -- less than
# one weak-versus-strong title match -- so a well-paid role you cannot credibly
# do does not outrank a good fit. Hard rejects run before any of this.
W_FIT = 0.90
W_COMPENSATION = 0.10

# The pay component rises linearly across a band of ANNUAL pay, on the
# posting's minimum (the likeliest entry-level offer, and immune to a senior
# level inflating the range). The band is the working country's
# (countries.<pack>.PAY_LOW / PAY_HIGH): 50,000 to 200,000 dollars in the US,
# consistent with ADR 0002.
# ADR 0001 decision 4: unknown pay is neutral, which means the MIDPOINT of the
# pay component. Zero would sink the ~half of postings that state no pay.
PAY_UNKNOWN = 0.5
PAY_NOT_STATED = "pay not stated (scored neutral)"
# Added to it where the law asks most employers for pay in a posting. "Usually",
# because the rules start at a headcount the tool can't see. Words only: the
# score stays neutral (ADR 0001, note 2026-12-30).
PAY_USUALLY_STATED = "; postings here usually must state it"
# With less text than this stored, the pay may be on the real page and the
# feed just didn't carry it, so the words would blame the employer for the
# tool's gap (the owner's decision, 2026-12-29).
PAY_RULE_MIN_TEXT = 300

# "Must be 21 years of age or older" is an age, not experience. Lever keeps it
# in the requirement lists, and once those were stored it read as "asks for 21
# years" on 208 of Gopuff's 779 postings (measured 2026-09-28).
_YEARS_RE = re.compile(
    r"(\d+)\+?\s*(?:-\s*\d+\s*)?years?\b"
    r"(?!\s+(?:of\s+age|old\b|or\s+(?:older|over)))", re.I)

# Deliberately does NOT include "manager" or "architect": "Technical Account
# Manager" and "Solutions Architect" are target titles. Specific senior manager
# titles are handled by prefs.exclude_keywords instead.
_SENIOR_TITLE_RE = re.compile(
    r"\b(?:senior|sr\.?|staff|principal|distinguished|director|vp|"
    r"head\s+of|tech\s+lead|team\s+lead|engineering\s+lead|"
    r"(?:engineer|developer)\s+(?:iii|iv|v))\b",
    re.I,
)

# People-manager roles. The discriminator is where "Manager" sits: as the head
# noun ("Manager, Software Engineering" / "Manager of Support") it's a
# people-management job; trailing ("Technical Account Manager") it's an IC role
# and a legitimate target.
_PEOPLE_MANAGER_RE = re.compile(
    r"^\s*(?:senior\s+|sr\.?\s+)?manager\b|\bmanager\s+of\b|\bmanager\s*,",
    re.I,
)
_JUNIOR_HINT_RE = re.compile(
    r"\b(junior|jr\.?|entry[- ]level|associate|new ?grad|graduate|intern|i{1,2}\b|"
    r"early career|apprentice)\b",
    re.I,
)

# Fallback when the profile does not set job_search_preferences.max_years_experience.
DEFAULT_MAX_YEARS = 3


def _norm(text: str) -> str:
    return re.sub(r"[^a-z0-9+ ]", " ", (text or "").lower())




def dedup_key(company_id: int, title: str, location: str | None = None) -> str:
    """Collapse regional copies of one req -- and nothing else.

    Boards post one req per location: "Forward Deployed Engineer (Korea)",
    "... (West Coast)". Those are one job to a human, so a qualifier that
    says WHERE is stripped from the key.

    This used to strip every parenthetical, and SpaceX puts the TEAM there.
    Measured 2026-09-27 (n20): "Software Engineer (Starlink)", "(Platform
    Team)", "(AI Data Engineering)" and fifteen more folded into one card,
    and across the tracker 139 distinct titles were hidden behind 69 cards.
    A wrong fold hides a job, which is worse than showing one twice, so a
    qualifier is kept unless `regional_qualifier` can show it is a place.
    """
    base = title or ""
    for match in reversed(list(_QUALIFIER_RE.finditer(base))):
        if regional_qualifier(match.group(1), location):
            base = base[:match.start()] + " " + base[match.end():]
    base = _pattern(_pack().TITLE_REGION_SUFFIX).sub("", base)
    return f"{company_id}:{' '.join(_norm(base).split())}"


# Where a posting is depends on the working country: its own signal ("Remote
# (US)"), the places abroad, the words a title uses for a region, and its
# states or provinces all come from its pack (jsa/countries), read at call time.
def _pack():
    return countries.active()


@lru_cache(maxsize=None)
def _pattern(text: str) -> re.Pattern:
    return re.compile(text, re.I)


_QUALIFIER_RE = re.compile(r"[\(\[]([^\)\]]*)[\)\]]")

_ARRANGEMENT_RE = re.compile(
    r"^(hybrid|remote|onsite|on-site|in[- ]office)\b\s*[-–—:]?\s*", re.I)
_CITY_ST_RE = re.compile(r"^[A-Za-z .'-]+,\s*[A-Za-z]{2}$")
_QUALIFIER_SPLIT_RE = re.compile(r"\s*[,/|]\s*|\s+or\s+|\s+&\s+", re.I)

# How close a qualifier's place must be to the posting's own to count as
# naming it: "(NYC)" on a posting in Jersey City is a regional copy.
_SAME_PLACE_MILES = 30


def regional_qualifier(qualifier: str, location: str | None) -> bool:
    """Whether "(this)" in a title says where the job is, rather than which.

    Looking a bare name up in the Gazetteer cannot decide it: "(Falcon)" is
    SpaceX's rocket program and also Falcon, Colorado; "(AI)", "(Oil and
    Gas)" and "(Farmer)" are all real towns. What decides it is whether the
    qualifier names WHERE THE POSTING ITSELF IS -- "(Chicago)" on a posting
    located in Chicago restates its location, "(Falcon)" on one in Hawthorne
    does not -- or is a word that can only mean a place: a region, a
    country, a US state, a "City, ST".
    """
    from . import places

    text = _ARRANGEMENT_RE.sub("", (qualifier or "").strip()).strip(" .")
    if not text:
        return bool((qualifier or "").strip())     # "(Remote)", "(Hybrid)"
    if _CITY_ST_RE.match(text):
        return bool(places.parse(text).places)
    parts = [p for p in _QUALIFIER_SPLIT_RE.split(text) if p.strip()]
    return bool(parts) and all(_names_a_place(p, location) for p in parts)


def _names_a_place(part: str, location: str | None) -> bool:
    from . import places

    part = _ARRANGEMENT_RE.sub("", part.strip()).strip(" .")
    if not part:
        return True
    lowered = part.lower()
    if lowered in _pack().REGION_WORDS:
        return True
    foreign = _pattern(_pack().ABROAD).search(part)
    if foreign and foreign.group(0).lower() == lowered:
        return True
    if lowered in places.region_by_name() or part.upper() in places.region_codes():
        return True
    if _CITY_ST_RE.match(part):
        return bool(places.parse(part).places)
    # A bare name counts only if it is where this posting is: whole-word in
    # its own location field ("ai" is inside "Mountain View"), or a place
    # within a commute of it.
    if re.search(r"(?<![a-z])" + re.escape(lowered) + r"(?![a-z])",
                 (location or "").lower()):
        return True
    spot = places.parse(part).places
    here = places.parse(location or "").places
    return bool(spot and here and min(
        places.miles(spot[0], h) for h in here) <= _SAME_PLACE_MILES)


def title_score(title: str, targets: list[str]) -> tuple[float, str | None]:
    t = _norm(title)
    best = 0.0
    best_target = None
    for target in targets:
        target_words = _norm(target).split()
        if not target_words:
            continue
        if _norm(target) in t:
            score = 1.0
        else:
            hits = sum(1 for w in target_words if w in t.split())
            # A single shared generic word ("Manager", "Engineer") is not a
            # match — "Manager, Globalization Production" is not a Technical
            # Account Manager. Require two words unless the target is one word.
            if hits < 2 and len(target_words) > 1:
                continue
            score = hits / len(target_words)
        if score > best:
            best, best_target = score, target
    return best, best_target


def _fold(text: str) -> str:
    """Strip diacritics so an accented city still matches its plain spelling.

    "São Paulo" was scored as a US location: the pattern holds "sao paulo",
    and the feed writes the a with a tilde. Every rule that compares a location
    against a written-out name has this problem, so it is fixed once here
    rather than by spelling each city twice.
    """
    return "".join(c for c in unicodedata.normalize("NFKD", text or "")
                   if not unicodedata.combining(c))


def outside_home_country(location: str) -> bool:
    """True when a location names somewhere clearly outside the working
    country: no signal of home ("Remote (US)"), and a place abroad named."""
    pack = _pack()
    loc = _fold(location)
    if _pattern(pack.HOME_SIGNAL).search(loc):
        return False
    return bool(_pattern(pack.ABROAD).search(loc))


# The name the docs and tests use; with the US pack it means exactly this.
is_non_us = outside_home_country


def _state_names() -> dict[str, str]:
    """The working country's states (or provinces) scoring counts, as
    lowercase code -> lowercase name: all fifty states and DC for the US.

    The first version held nineteen, because those were the states the
    author's own search touched -- which is exactly the kind of thing that
    makes a tool work for one person and quietly misrank for everyone else."""
    return {code.lower(): name.lower() for code, name in _pack().SCORING_REGIONS.items()}


def preferred_states(locations: list[str]) -> set[str]:
    """The states the reader's own location list names.

    "Austin, TX" gives {"tx"}; "Columbus, Ohio" gives {"oh"}. Used for the
    consolation prize below: your state, but not your city.
    """
    names = _state_names()
    by_name = {name: abbr for abbr, name in names.items()}
    found: set[str] = set()
    for entry in locations or []:
        parts = [p.strip().lower() for p in str(entry).split(",")]
        for part in parts[1:] or parts:
            if part in names:
                found.add(part)
            elif part in by_name:
                found.add(by_name[part])
    return found


def in_state(location: str, state: str) -> bool:
    """Is this location in `state`? Matched on ", XX" or the full state name.

    A bare two-letter test would read "Berlin, DE" as Delaware. is_non_us()
    catches that first, and requiring the comma keeps the rest honest.

    `state` is accepted in any case. It used to be compared against a
    lowercased location without being lowercased itself, so `in_state(loc,
    "CA")` was always False and said nothing about why. Its one caller passes
    the lowercase form that `preferred_states` emits, so nothing was broken --
    which is precisely the shape of a function that breaks its next caller.
    """
    loc = _fold(location).lower()
    state = (state or "").strip().lower()
    full = _state_names().get(state, state)
    return bool(re.search(r",\s*" + re.escape(state) + r"\b", loc)
                or re.search(r"\b" + re.escape(full) + r"\b", loc))


def _matches_city(location: str, pref: str) -> bool:
    """Is `location` in the preferred city?

    A bare substring test is wrong in a way that bites: "York, NE" matches
    inside "New York, NY". So require the city as a whole word AND the state
    to appear too — the state is what actually separates York from New York.

    That guard was then applied even to postings that name no state at all,
    and 27% of the author's tracker names none: 143 of 514, across 16 distinct
    strings, 117 of them one feed writing "San Francisco". Every one scored
    0.0, "outside your list" — the same as another state — for a reader whose
    own profile said "San Francisco, CA".

    So the state has to agree only when the posting states one. There is no
    ambiguity to resolve when it does not, and demanding a resolution throws
    the posting away. The residual risk is a bare "Columbus" that is Georgia
    reading as Ohio; the location is shown to the reader either way, and
    ranking a real posting slightly too high beats hiding it.
    """
    loc = _fold(location).lower()
    parts = [p.strip().lower() for p in _fold(pref).split(",")]
    city = parts[0]
    if not city or city.startswith("remote"):
        return False
    if not re.search(rf"\b{re.escape(city)}\b", loc):
        return False
    if len(parts) < 2:
        return True
    state = parts[1]
    full = _state_names().get(state, state)
    if (re.search(rf"\b{re.escape(state)}\b", loc)
            or re.search(rf"\b{re.escape(full)}\b", loc)):
        return True
    return not names_a_state(loc)


def names_a_state(location: str) -> bool:
    """Does this location name one of the working country's states (or
    provinces) at all, by code or by name?"""
    loc = _fold(location).lower()
    names = _state_names()
    return bool(
        any(re.search(rf",\s*{abbr}\b", loc) for abbr in names)
        or any(re.search(rf"\b{re.escape(name)}\b", loc)
               for name in names.values()))


# How a posting scores by distance. Beyond the radius it is ranked lower, not
# rejected: a job 50 miles away is a real job, and the operator decides
# whether the drive is worth it. Nothing here ever returns 0 for distance
# alone -- that is reserved for the hard rejects above.
def distance_score(miles: float, radius: float) -> tuple[float, str]:
    # Measured in miles; said in the working country's unit.
    away, ring = countries.shown(miles), countries.shown(radius)
    near = f"{away:.0f} {countries.unit(round(away))} away"
    if miles <= radius:
        return 1.0, f"{near}, inside your {ring:.0f}-{countries.unit(1)} radius"
    if miles <= radius * 2:
        return 0.65, f"{near}, just outside your {ring:.0f}-{countries.unit(1)} radius"
    return 0.35, f"{near}"


def location_score(
    location: str, remote: str, prefs: Preferences
) -> tuple[float, str]:
    loc = (location or "").lower()
    if outside_home_country(location):
        return 0.0, f"location {location!r} is outside {_pack().IN_TEXT}"
    if remote == "remote":
        if any("remote" in p.lower() for p in prefs.locations):
            return 1.0, "remote role and remote is acceptable"
        return 0.7, "remote role"

    for pref in prefs.locations:
        if _matches_city(loc, pref):
            return 1.0, f"located in {pref}"
    # Distance, for a town the operator never listed. This is the whole point
    # of placing postings on a map: nobody should have to write down every
    # suburb they would commute to, and the old `regions` block asked them to.
    #
    # It sits BELOW the explicit list -- a city you named is a city you want,
    # whatever the mileage -- and it stops at five radii. Beyond that the
    # explicit lists decide, so a Los Angeles posting still scores zero for
    # somebody in Texas who never mentioned California.
    from . import places

    home = prefs.home() if hasattr(prefs, "home") else None
    distance = (places.nearest(home, location or "") if home is not None
                else None)

    # Your state, but not your city: worth something, not everything. This
    # used to be a hardcoded California bonus, which ranked the author's home
    # state above a reader's own city.
    for state in sorted(preferred_states(prefs.locations)):
        if in_state(location, state):
            named = (f"in {_state_names()[state].title()}, "
                     f"a {_pack().REGION_WORD} you listed")
            if distance is None:
                return 0.6, named
            # Both are true. Take the better score and say both things: a
            # Dallas posting for somebody in Austin is in their state AND 182
            # miles away, and the mileage is the part they can act on.
            value, why = distance_score(distance, prefs.radius_miles)
            return max(value, 0.6), f"{why}, {named}"

    if distance is not None and distance <= prefs.radius_miles * 5:
        return distance_score(distance, prefs.radius_miles)
    if not loc:
        return 0.4, "location not stated"
    if home is not None and not places.parse(location or "").places:
        # Placed nowhere and matched nothing: say which, because "outside
        # your list" would be a claim about a place nobody identified.
        return 0.2, f"location {location[:40]!r} could not be placed on a map"
    return 0.0, f"location {location!r} is outside your list"


# A posting in another followed country with a place to go to: there is no
# home there to measure from, so its location counts neutral and title,
# keywords and pay decide (owner's decision 3, 2026-12-06). A place not
# stated scores 0.4 at home; this is a stated place, so a little more.
ELSEWHERE_ONSITE = 0.5


def elsewhere_location_score(country: str, remote: str,
                             prefs: Preferences) -> tuple[float, str]:
    """The location part for a posting in another followed country."""
    where = countries.get(country).IN_TEXT
    if remote == "remote":
        if any("remote" in p.lower() for p in prefs.locations):
            return 1.0, f"remote role in {where} and remote is acceptable"
        return 0.7, f"remote role in {where}"
    return ELSEWHERE_ONSITE, f"in {where}, where you have no home: location scored neutral"


def keyword_score(description: str, have: list[str]) -> tuple[float, list[str]]:
    if not have:
        return 0.0, []
    blob = _norm(description)
    matched = [k for k in have if _norm(k) and _norm(k) in blob]
    # 6 overlapping keywords is a strong signal; more adds nothing.
    return min(len(matched) / 6.0, 1.0), matched


def required_years(description: str) -> int | None:
    """Largest 'N years' requirement mentioned, if any."""
    values = [int(m.group(1)) for m in _YEARS_RE.finditer(description or "")]
    extra = getattr(_pack(), "YEARS_ASKED", None)     # a pack's other language
    if extra:
        values += [int(m.group(1)) for m in _pattern(extra).finditer(description or "")]
    values = [v for v in values if v <= 30]
    return max(values) if values else None


# --- the years a card shows (plan: years on every card, 2026-12-07) ------------
# required_years() above is the loose reading: the largest figure anywhere,
# good for scoring and the years filter. A card shows one figure as a fact, so
# it needs the stricter reading below. They may differ on one posting; that is
# accepted, and each docstring says which it is.
_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?;])\s+")
_IN_LIEU_RE = re.compile(r"\b(?:in\s+lieu\s+of|instead\s+of|in\s+place\s+of)\b", re.I)
_DEGREE_WORD_RE = re.compile(r"\b(?:degree|diploma|bachelor)", re.I)
_NOT_EXPERIENCE_AFTER_RE = re.compile(r"\s*(?:in\s+business|ago|of\s+history|old)\b", re.I)
_FOUNDED_RE = re.compile(r"\bfounded\b", re.I)
_OPTIONAL_LINE_RE = re.compile(r"(?:preferred|nice\s+to\s+haves?|bonus)\b", re.I)
_BULLET_RE = re.compile(r"^[\s\-*•·▪●◦–—]+")
STATED_YEARS_MAX = 30
# Like _YEARS_RE, but a range reads from its low end whatever the dash
# ("7-10+ years", "7–10+ years", "7 to 10 years") and "1 year" counts.
_STATED_RE = re.compile(
    r"(\d+)\+?\s*(?:(?:-|–|—|to)\s*\d+\+?\s*)?years?\b"
    r"(?!\s+(?:of\s+age|old\b|or\s+(?:older|over)))", re.I)
# "in 2-3 years", "within 3 years", "over the next 5 years": a time frame.
_TIME_FRAME_BEFORE_RE = re.compile(
    r"\b(?:in|within|after|every|next|past|last)\s+(?:the\s+)?$", re.I)
_OF_AFTER_RE = re.compile(r"\s+of\b", re.I)
_COMMA_AFTER_RE = re.compile(r"\s*,")
_FOR_BEFORE_RE = re.compile(r"\bfor\s+$", re.I)
# "12 years at Northwind Traders": a history, not a requirement (found on
# sample C, 2026-12-07). Case-sensitive on purpose: "3 years at a software
# company" is still a requirement.
_AT_EMPLOYER_AFTER_RE = re.compile(r"\s+at\s+(?:the\s+)?[A-Z]")
# The sentence ends by calling the figure optional ("... is preferred",
# "(preferred)"). Only at the end, so "preferred locations" and
# "eligible for a bonus" later in a sentence do not hide a figure.
_OPTIONAL_END_RE = re.compile(
    r"\b(?:preferred|nice\s+to\s+have)\b[\s)\].,!]*$", re.I)
# "Bachelor's degree; OR 2+ years ...": the years are the way round the
# degree, not the requirement (the clause begins with "or", or "or" sits
# right before the figure after a degree word).
_CLAUSE_SPLIT_RE = re.compile(r"[;:,(]\s*")
_OR_START_RE = re.compile(r"or\b", re.I)
_OR_BEFORE_FIGURE_RE = re.compile(r"\bor\s+(?:an?\s+|at\s+least\s+)?$", re.I)
# A heading over a list of what the person will do: figures under it are not
# the requirement ("In this role, you will: - 7+ years of ...").
_DUTIES_HEADING_RE = re.compile(
    r"(?:in\s+this\s+role|you\s+will|what\s+you(?:['’]ll|\s+will)\s+do|"
    r"responsibilities|key\s+responsibilities|the\s+role|your\s+role|"
    r"day[\s-]to[\s-]day|duties)\b", re.I)


def _is_heading(line: str) -> bool:
    """A short line that names a section: no bullet, no closing period, and
    either ends in a colon, is all capitals or is in title case."""
    text = line.strip()
    if not text or len(text) > 60 or text.endswith("."):
        return False
    if _BULLET_RE.match(line.lstrip(" \t")) and line.lstrip(" \t")[0] in "-*•·▪●◦–—":
        return False
    return text.endswith(":") or text.isupper() or text.istitle()


def stated_years(description: str | None, country: str | None = None) -> int | None:
    """The years of experience the text asks for, as a card shows them.

    The first figure (1 to 30) that is plausibly the requirement, in text
    order; a range reads from its low end. Skipped: an "or N years in lieu of
    a degree" alternative (the sentence pairs in lieu of / instead of / in
    place of with a degree), a company's age ("N years in business", "ago",
    "of history", "old", "founded", or "For N years, we ..."), a time frame
    ("in 2-3 years", "within 3 years"), a decimal's tail ("1.5 years"), any
    line that starts with "preferred", "nice to have" or "bonus", and, when
    such a line is a heading, the section under it up to the next heading.
    A level ladder therefore shows its first, lowest level. `country` is the
    posting's own code text ("CA", "CA US"): a single known pack reads its
    own language ("5 ans d'expérience"), anything else the working pack.
    Display only: scoring and the years filter keep using required_years().
    """
    if not description:
        return None
    pack = _pack()
    codes = (country or "").split()
    if len(codes) == 1 and codes[0].upper() in countries.PACKS:
        pack = countries.get(codes[0])
    patterns = [_STATED_RE]
    extra = getattr(pack, "YEARS_ASKED", None)
    if extra:
        patterns.append(_pattern(extra))
    in_optional_section = False
    in_duties_section = False
    previous = ""                                    # the sentence before this one
    for line in description.splitlines():
        optional_line = bool(_OPTIONAL_LINE_RE.match(_BULLET_RE.sub("", line).lower()))
        if _is_heading(line):
            in_optional_section = optional_line
            in_duties_section = bool(_DUTIES_HEADING_RE.match(_BULLET_RE.sub("", line).strip()))
        if optional_line or in_optional_section or in_duties_section:
            continue
        for sentence in _SENTENCE_SPLIT_RE.split(line):
            prior, previous = previous, sentence
            if _IN_LIEU_RE.search(sentence) and _DEGREE_WORD_RE.search(sentence):
                continue
            found = sorted((m for pat in patterns for m in pat.finditer(sentence)),
                           key=lambda m: m.start())
            for m in found:
                value = int(m.group(1))
                before = sentence[:m.start()]
                after = sentence[m.end():]
                if not 1 <= value <= STATED_YEARS_MAX:
                    continue
                if re.search(r"\d\.$", before):         # the "5 years" of "1.5 years"
                    continue
                if _FOUNDED_RE.search(before):
                    continue
                if _NOT_EXPERIENCE_AFTER_RE.match(after):
                    continue
                if _AT_EMPLOYER_AFTER_RE.match(after):   # a person's or firm's history
                    continue
                if _OPTIONAL_END_RE.search(after) and not re.search(r"\d", after):
                    continue
                if _TIME_FRAME_BEFORE_RE.search(before) and not _OF_AFTER_RE.match(after):
                    continue
                if _FOR_BEFORE_RE.search(before) and _COMMA_AFTER_RE.match(after):
                    continue
                if _DEGREE_WORD_RE.search(prior + " " + before):
                    clause = _CLAUSE_SPLIT_RE.split(before)[-1]
                    if (_OR_START_RE.match(clause.lstrip())
                            or _OR_BEFORE_FIGURE_RE.search(before)):
                        continue
                return value
    return None


def years_label(years_required: int | None, text_years: int | None) -> str | None:
    """The one place the years flag's words are made. The enrichment's figure
    is shown plain; the text's figure says where it came from. A plain str,
    never markup. None when neither figure exists."""
    if years_required is not None:
        return f"{int(years_required)}+ yrs"
    if text_years is not None:
        return f"{int(text_years)}+ yrs (from the text)"
    return None


TEXT_YEARS_CHUNK = 500        # ids per query, well under SQLite's variable limit


def text_years(con, ids) -> dict[int, int]:
    """stated_years() for these jobs, read-only: {job id: years} for the ones
    whose enrichment figure is empty and whose text states one. Placeholders,
    chunked, and an empty list is an empty answer (no query)."""
    wanted = sorted({int(i) for i in ids or [] if i is not None})
    found: dict[int, int] = {}
    for start in range(0, len(wanted), TEXT_YEARS_CHUNK):
        chunk = wanted[start:start + TEXT_YEARS_CHUNK]
        marks = ",".join("?" * len(chunk))
        for row in con.execute(
                f"SELECT id, description, country FROM jobs WHERE id IN ({marks}) "
                "AND years_required IS NULL AND description IS NOT NULL", chunk):
            value = stated_years(row[1], row[2])
            if value is not None:
                found[row[0]] = value
    return found


def pay_score(pay: Salary | None) -> tuple[float, str]:
    """The pay component in 0..1, and why."""
    if pay is None:
        return PAY_UNKNOWN, PAY_NOT_STATED
    annual = pay.annual_minimum()
    pack = _pack()
    value = (annual - pack.PAY_LOW) / (pack.PAY_HIGH - pack.PAY_LOW)
    value = min(max(value, 0.0), 1.0)
    note = f"pays {pay.label()}"
    if pay.period == "hour":
        note += f" (about {pack.CURRENCY_SYMBOL}{annual:,}/yr)"
    elif pay.minimum != pay.maximum:
        note += " (ranked on the low end)"
    return value, note


@lru_cache(maxsize=None)
def _pay_law_regions(code: str) -> frozenset[str]:
    """The regions whose own law asks for pay in a posting, from the country's
    <code>_pay_disclosure.csv (source and read date on every row). A city's
    row is there for the record: New York City's state already covers it. No
    file, or one that can't be read, is an empty list, never an error."""
    path = countries.get(code).DATA / f"{code.lower()}_pay_disclosure.csv"
    try:
        with path.open(encoding="utf-8-sig", newline="") as fh:
            return frozenset(row["region"] for row in csv.DictReader(fh)
                             if row["region"] and not row["city"])
    except (OSError, UnicodeDecodeError, csv.Error, KeyError):
        return frozenset()


def pay_rule_applies(location: str | None, remote: str | None) -> bool:
    """Whether a posting is clearly in places whose law asks for pay in it:
    not remote, every part of its location read, and every place covered."""
    from . import places

    regions = _pay_law_regions(_pack().CODE)
    if not regions or not location or remote == "remote":
        return False
    found = places.parse(location)
    if (found.remote or found.unplaced or not found.places
            or any(place.state not in regions for place in found.places)):
        return False
    # parse() keeps the first town of "San Francisco, New York City, Austin"
    # and drops "(or Austin, TX)" without saying so (found 2026-12-30). So
    # each part must be one name, or end in its region, and name no other.
    noise = _pattern(_pack().COUNTRY_NOISE)
    for part in places.SPLIT.split(location):
        part = noise.sub("", part)
        bits = [b.strip() for b in re.sub(r"\(.*?\)", " ", part).split(",") if b.strip()]
        if len(bits) > 1 and places._state_of(bits[-1]) is None:
            return False
        named = {places._state_of(b) for b in re.split(r"[,()]", part)}
        if named - {None} - regions:
            return False
    return True


def job_region(location: str, regions: dict[str, list[str]]) -> str | None:
    """The first of the profile's regions whose places appear in `location`."""
    loc = (location or "").lower()
    for name, places in (regions or {}).items():
        if any(str(p).lower() in loc for p in places or []):
            return name
    return None


def title_matches(title: str | None, query: str | None) -> bool:
    """Whether a job title answers a role search (Plan 7).

    Commas mean "or", words mean "and": "support engineer, solutions
    architect" matches either phrase. Each word must START a word in the
    title, case-insensitively, in any order: "engineer" matches "Software
    Engineering", "ai" matches "AI Engineer" but not "Maintenance", "data"
    matches "Data Analyst" but not "Metadata". A word that starts with a
    symbol (".net", "#") matches anywhere. An empty query matches everything.

    Shared by the dashboard's search box and `jsa matches --search`, and
    registered on the SQLite connection so the cards, the map and your own
    applications all filter through this one function.
    """
    terms = [t.split() for t in (query or "").split(",") if t.strip()]
    if not terms:
        return True
    text = title or ""

    def word_ok(word: str) -> bool:
        lead = r"(?<![A-Za-z0-9])" if word[0].isalnum() else ""
        return re.search(lead + re.escape(word), text, re.I) is not None

    return any(all(word_ok(w) for w in words) for words in terms)


def scoring_title(title: str | None) -> str:
    """The title as scoring reads it: in the working country's other language
    (a French title in Canada), its words in English; otherwise as written."""
    read = getattr(_pack(), "title_in_english", None)
    return (read(title) if read else None) or (title or "")


def title_rejection(title: str, prefs: Preferences) -> str | None:
    """Why the TITLE alone rejects a posting, or None.

    The three hard rejects that need nothing but the title. Shared with the
    Workday fetcher, which skips a posting's detail request when this says
    no (Plan 3): its score would be 0 whatever the description says. A title
    that merely matches no target role is NOT here: such postings are kept on
    location, keywords and seniority.
    """
    read = scoring_title(title)          # the reasons quote the title as posted
    for bad in prefs.exclude_keywords:
        if _norm(bad) and (_norm(bad) in _norm(title) or _norm(bad) in _norm(read)):
            return f"rejected: title contains {bad!r}"
    if _SENIOR_TITLE_RE.search(read) and not _JUNIOR_HINT_RE.search(read):
        return f"rejected: {title!r} reads as a senior/lead title"
    if _PEOPLE_MANAGER_RE.search(read):
        return f"rejected: {title!r} is a people-management role"
    return None


def _in_other_country(country: str | None):
    """The block a posting in another followed country is read in: its pack
    for the title (a French title in Canada); a no-op for the home country."""
    if country and country != _pack().CODE:
        return countries.using(country)
    return nullcontext()


# The five weighted parts, in the order score_parts() gives its reasons.
PART_NAMES = ("title", "location", "keywords", "seniority", "pay")


class Scored(NamedTuple):
    """A score, its reasons, and what each weighted part added to it:
    [name, points, most] in reason order, [] for a rejected posting."""
    score: float
    reasons: list[str]
    parts: list[list]


def score_job(job: dict[str, Any], prefs: Preferences,
              country: str | None = None) -> tuple[float, list[str]]:
    """(score, reasons) of score_parts(): every caller that stores no parts."""
    scored = score_parts(job, prefs, country)
    return scored.score, scored.reasons


def score_parts(job: dict[str, Any], prefs: Preferences,
                country: str | None = None) -> Scored:
    """Return (score in 0..1, reasons, parts). Score 0 means rejected.

    Reads pay from job["salary_min"/"salary_max"/"salary_period"], which the
    caller fills from jsa.salary.extract. Absent means unknown, never zero.

    `country`: the one other country the posting is in, when the profile
    follows it as well (also_countries, ADR 0040). Then it is not rejected as
    abroad, its location scores without a distance (there is no home there),
    and its title is read in that country's pack. Unset: exactly as before.
    """
    elsewhere = country if country and country != _pack().CODE else None
    with _in_other_country(elsewhere):
        title = scoring_title(job.get("title"))
        rejected = title_rejection(job.get("title") or "", prefs)
    description = job.get("description") or ""
    reasons: list[str] = []

    # --- hard rejects --------------------------------------------------
    if rejected is not None:
        return Scored(0.0, [rejected], [])

    ceiling = prefs.max_years_experience
    years = required_years(description)
    years_filter = getattr(prefs, "years_filter", "reject")
    if years is not None and years > ceiling and years_filter == "reject":
        return Scored(0.0, [f"rejected: requires {years}+ years of experience"], [])

    if elsewhere is None and is_non_us(job.get("location") or ""):
        return Scored(0.0, [f"rejected: {job.get('location')!r} is outside {_pack().IN_TEXT}"], [])

    # The floor is a threshold the operator opted into (ADR 0001 decision 7).
    # A job is rejected only when even its TOP figure is below it; unknown pay
    # is never rejected (decision 4).
    pay = from_row(job)
    floor_setting = prefs.compensation_floor
    if pay is not None and floor_setting is not None:
        region = job_region(job.get("location") or "", prefs.regions)
        floor = floor_setting.for_region(region)
        if floor is not None and pay.annual_maximum() < floor:
            where = f" for {region}" if region else ""
            sym = _pack().CURRENCY_SYMBOL
            return Scored(0.0, [f"rejected: pays at most {sym}{pay.annual_maximum():,}/yr, "
                                f"below your floor of {sym}{floor:,}{where}"], [])

    # --- weighted signals ----------------------------------------------
    # Engineering titles are tier 1. Only if none match do we consider the
    # sales-track fallbacks, and those get scaled down at the end so an
    # engineering role always outranks a sales role of equivalent quality.
    track = "engineering"
    t_score, t_match = title_score(title, prefs.target_titles)
    if t_score == 0 and prefs.fallback_titles:
        f_score, f_match = title_score(title, prefs.fallback_titles)
        if f_score > 0:
            track, t_score, t_match = "sales", f_score, f_match

    if t_match and t_score >= 0.5:
        label = f"title matches {t_match!r} ({t_score:.0%})"
        if track == "sales":
            label += " — sales track, ranked below engineering"
        reasons.append(label)
    elif t_score > 0:
        reasons.append(f"weak title overlap with {t_match!r}")
    else:
        reasons.append("title does not match any target role")

    if elsewhere is None:
        l_score, l_reason = location_score(
            job.get("location") or "", job.get("remote") or "unknown", prefs
        )
    else:
        l_score, l_reason = elsewhere_location_score(
            elsewhere, job.get("remote") or "unknown", prefs)
    reasons.append(l_reason)

    k_score, matched = keyword_score(description, prefs.have_keywords)
    if matched:
        reasons.append("JD mentions " + ", ".join(matched[:6]))
    else:
        reasons.append("no overlap with your keyword bank")

    if _JUNIOR_HINT_RE.search(title):
        s_score = 1.0
        reasons.append("explicitly entry-level / junior")
    elif years is not None and years_filter == "off":
        # Ignored means ignored: scored as if the posting had not said.
        s_score = 0.5
        reasons.append(f"asks for {years} year{'' if years == 1 else 's'} (you set years to be ignored)")
    elif years is not None:
        s_score = 1.0 if years <= ceiling else 0.0
        if years <= ceiling:
            reasons.append(f"asks for {years} year{'' if years == 1 else 's'}")
        else:
            reasons.append(f"asks for {years} year{'' if years == 1 else 's'}, more than your {ceiling}: "
                           "ranked lower, not dropped")
    else:
        s_score = 0.5
        reasons.append("seniority unstated")

    p_score, p_reason = pay_score(pay)
    if elsewhere is not None and pay is None and job.get("salary_min") is not None:
        # Stated in the other country's currency: shown as stated, never
        # compared with the floor or ranked (ADR 0040).
        from .salary import _money
        low = job["salary_min"]
        stated = _money(low, job.get("salary_max") or low,
                        job.get("salary_period") or "year", job.get("salary_currency") or "")
        p_reason = (f"pays {stated} (another currency: scored neutral, "
                    "not compared with your floor)")
    elif (elsewhere is None and pay is None and job.get("salary_min") is None
            and len(" ".join(description.split())) >= PAY_RULE_MIN_TEXT
            and pay_rule_applies(job.get("location"), job.get("remote"))):
        p_reason += PAY_USUALLY_STATED      # same line: a card pairs parts with reasons
    reasons.append(p_reason)

    fit = (
        W_TITLE * t_score
        + W_LOCATION * l_score
        + W_KEYWORDS * k_score
        + W_SENIORITY * s_score
    )
    if track == "sales":
        fit *= prefs.fallback_weight
    # The sales discount applies to fit only. Applied to the whole score it
    # also scaled the neutral pay term, and a sales job and an engineering job
    # that both state no pay could swap places -- a reordering caused by
    # nothing. Found by test_unknown_pay_keeps_the_old_order.
    score = W_FIT * fit + W_COMPENSATION * p_score
    # What each part added (plan competitor-gaps D1, 2026-12-13). The score
    # above is computed exactly as before, so no stored score moves; these
    # are the same terms, split out, and sum to it within its rounding.
    scale = W_FIT * (prefs.fallback_weight if track == "sales" else 1.0)
    parts = [[name, round(scale * weight * value, 4), round(scale * weight, 4)]
             for name, weight, value in (("title", W_TITLE, t_score),
                                         ("location", W_LOCATION, l_score),
                                         ("keywords", W_KEYWORDS, k_score),
                                         ("seniority", W_SENIORITY, s_score))]
    parts.append(["pay", round(W_COMPENSATION * p_score, 4), W_COMPENSATION])
    with _in_other_country(elsewhere):
        language = written_in(description)
    if language:
        reasons.append(f"Written in {language}")    # said, never scored (ADR 0044)
    return Scored(round(score, 3), reasons, parts)


def shown_parts(score: Any, parts: Any, reasons: Any) -> list[dict[str, str]] | None:
    """The parts as a card shows them, one per reason in order, or None when
    the row has none that line up with its stored reasons (an old row, a
    rejected one, bad data). The card is decoded before the swipe-learned
    nudge adds its reasons; those show with no part (card.html).

    Each part and its ceiling are shown to two places. The parts are rounded
    by largest remainder so they sum exactly to the score as the card prints
    it ("%.2f"), and a part is not rounded past its shown ceiling while
    another can take the cent: "+0.41 of 0.405" read wrong on a tracker
    copy (2026-12-13), so a full title reads "+0.41 of 0.41"."""
    if isinstance(reasons, list):
        # A trailing language note is said, never scored, so it has no part.
        while reasons and str(reasons[-1]).startswith("Written in "):
            reasons = reasons[:-1]
    if not isinstance(score, (int, float)) or not isinstance(parts, list) \
            or not parts or not isinstance(reasons, list) or len(parts) != len(reasons):
        return None
    try:
        raw = [(str(p[0]), float(p[1]) * 100, float(p[2])) for p in parts]
    except (TypeError, ValueError, IndexError):
        return None
    target = round(float("%.2f" % score) * 100)
    caps = [round(most * 100) for _, _, most in raw]
    cents = [min(int(math.floor(r + 1e-9)), cap) for (_, r, _), cap in zip(raw, caps)]
    order = sorted(range(len(raw)), key=lambda i: raw[i][1] - cents[i], reverse=True)
    left = target - sum(cents)
    for capped in (True, False):               # past a ceiling only if nothing else can
        step = 0
        while left != 0 and step < 10 * len(order):
            i = order[step % len(order)]
            if left > 0 and not (capped and cents[i] >= caps[i]):
                cents[i] += 1
                left -= 1
            elif left < 0 and cents[i] > 0:
                cents[i] -= 1
                left += 1
            step += 1
    return [{"name": name, "points": f"+{c / 100:.2f}", "most": f"{most:.2f}"}
            for (name, _, most), c in zip(raw, cents)]


# English's commonest short words, to weigh against a pack's LANGUAGE_TAG.
_ENGLISH_STOP = re.compile(
    r"\b(?:the|and|is|are|with|for|we|you|your|our|to|of|in|on|a|an|this|that|will|"
    r"be|as|or|at|by|from|have)\b", re.I)
LANGUAGE_MIN_HITS = 10


def written_in(description: str) -> str | None:
    """The working pack's LANGUAGE_TAG name when the description is written
    in that language: at least 10 of its stop words, more than English's.
    None for every pack that sets no tag (ADR 0044)."""
    tag = getattr(_pack(), "LANGUAGE_TAG", None)
    if not tag or not description:
        return None
    name, pattern = tag
    hits = len(re.findall(pattern, description, re.I))
    return name if hits >= LANGUAGE_MIN_HITS and hits > len(
        _ENGLISH_STOP.findall(description)) else None


def job_track(title: str, prefs: Preferences) -> str:
    """'engineering' or 'sales' — which title tier this role came from."""
    title = scoring_title(title)
    if title_score(title, prefs.target_titles)[0] > 0:
        return "engineering"
    if prefs.fallback_titles and title_score(title, prefs.fallback_titles)[0] > 0:
        return "sales"
    return "engineering"
