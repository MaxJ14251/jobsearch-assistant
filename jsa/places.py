"""Where a posting actually is, in miles from where you actually are.

Location was string matching: a `regions` block listing towns by hand, a
city-substring test, a state test. It took three goals to work outside
California and it still cannot answer "is this an hour away".

This places a posting on the map instead. The data ships with the tool --
Census Gazetteer centroids, public domain, 32,109 towns and 33,791 ZIP codes
in about 690 KB -- so nothing here calls a geocoding service. A geocoder
would need a key, and it would send every posting's location and the
operator's own home ZIP to somebody else. A home ZIP is identity.

What it will NOT do is guess. A posting placed in the wrong town is worse
than one left unplaced, because the operator cannot see that it happened:
"Bellevue" is a real city in Washington and a real city in Nebraska, so a
bare "Bellevue" resolves to neither. Everything it declines to place is
counted and reported rather than dropped.
"""

from __future__ import annotations

import csv
import gzip
import math
import re
import unicodedata
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Iterable

from . import countries

EARTH_MILES = 3958.7613


# What a place means depends on the country: its regions, the names postings
# use for its towns, the noise around them and its postal codes all come from
# the working country's pack (jsa/countries), read at call time.
def _pack():
    return countries.active()


def region_by_name() -> dict[str, str]:
    """Lowercase region name -> code ("california" -> "CA")."""
    return _pack().REGION_BY_NAME


def region_codes() -> set[str]:
    return set(_pack().SUBDIVISIONS)


@lru_cache(maxsize=None)
def _noise(pattern: str) -> re.Pattern:
    return re.compile(pattern, re.I)


# "Remote", "Flexible", "Anywhere" -- a place-shaped word that is not a place.
REMOTE = re.compile(
    r"\b(remote|flexible|anywhere|work from home|wfh|virtual|telecommute)\b", re.I)

SPLIT = re.compile(r"\s*(?:;|\||/(?!\s*\d)| or )\s*", re.I)

# "1 Market St", "110 110th Ave NE": a street address, not a place.
ADDRESS = re.compile(r"^\d+\s+\S")

# "Hybrid - San Francisco", "Onsite - Austin, TX": an arrangement, then a
# place. 25 postings in the author's tracker start this way.
ARRANGEMENT = re.compile(
    r"^(hybrid|onsite|on-site|in[- ]office|in[- ]person|office)\s*[-–—:,]\s*", re.I)


def fold(text: str) -> str:
    """"Montréal" -> "montreal": the accents a posting may leave off."""
    return unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()


@dataclass(frozen=True)
class Place:
    name: str
    state: str
    lat: float
    lon: float

    def __str__(self) -> str:
        # A ZIP has no state attached; "90401," reads like a bug.
        return f"{self.name}, {self.state}" if self.state else self.name


@dataclass
class Placement:
    """Everything one location string turned out to mean."""

    places: list[Place] = field(default_factory=list)
    remote: bool = False
    unplaced: list[str] = field(default_factory=list)

    @property
    def placed(self) -> bool:
        return bool(self.places)


def _places() -> tuple[dict[tuple[str, str], Place], dict[str, list[Place]]]:
    return _places_of(_pack().CODE)


@lru_cache(maxsize=None)
def _places_of(code: str) -> tuple[dict[tuple[str, str], Place], dict[str, list[Place]]]:
    """(by name+state, by name). Loaded once per country, from its shipped file."""
    pack = countries.get(code)
    by_key: dict[tuple[str, str], Place] = {}
    by_name: dict[str, list[Place]] = {}
    path = pack.PLACES_FILE
    if not path.exists():
        return by_key, by_name
    with gzip.open(path, "rt", encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            place = Place(row["name"], row["state"],
                          float(row["lat"]), float(row["lon"]))
            key = place.name.lower()
            by_key[(key, place.state)] = place
            by_name.setdefault(key, []).append(place)
            for short in _also_known_as(key, pack):
                by_key.setdefault((short, place.state), place)
                by_name.setdefault(short, []).append(place)
            if pack.FOLD_ACCENTS and fold(key) != key:
                by_key.setdefault((fold(key), place.state), place)
                by_name.setdefault(fold(key), []).append(place)
    return by_key, by_name


def _also_known_as(key: str, pack=None) -> list[str]:
    """Other names for the same town, from the Census name alone.

    The Gazetteer records the legal name of a place, and a job posting uses
    the name people say. Two shapes account for nearly all of the gap:

    - "Boise City" is Idaho's capital; everybody writes Boise.
    - a consolidated city-county government carries both names --
      "Nashville-Davidson", "Macon-Bibb County", "Louisville/Jefferson
      County", "Butte-Silver Bow" -- and a posting says Nashville, Macon,
      Louisville, Butte. Six of the twenty were unreachable before this.

    Every alias is a name the Census file itself contains, split at a
    punctuation mark it put there. Nothing is invented, and a STATE name is
    never produced: "Oklahoma City" must not answer to "Oklahoma", or a
    posting that named the state lands 1,100 miles from it.
    """
    pack = pack or _pack()
    out = []
    candidates = [re.sub(r"\s+city$", "", key),
                  re.sub(r"\s+county$", "", key),
                  re.split(pack.ALIAS_SPLIT, key, 1)[0].strip()]
    head, _, tail = key.partition(" ")
    if tail:
        for short, long in pack.FIRST_WORD:
            if head == short:
                candidates.append(f"{long} {tail}")
            elif head == long:
                candidates.append(f"{short} {tail}")
    for short in candidates:
        if short and short != key and short not in pack.REGION_BY_NAME:
            if short not in out:
                out.append(short)
    return out


def _zips() -> dict[str, Place]:
    return _zips_of(_pack().CODE)


@lru_cache(maxsize=None)
def _zips_of(code: str) -> dict[str, Place]:
    """Postal code -> its centre, for the country's shipped postal file."""
    pack = countries.get(code)
    out: dict[str, Place] = {}
    path = pack.POSTAL_FILE
    if not path.exists():
        return out
    column = pack.POSTAL_COLUMN
    with gzip.open(path, "rt", encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            out[row[column]] = Place(row[column], "", float(row["lat"]),
                                     float(row["lon"]))
    return out


def data_is_present() -> bool:
    """False when the shipped data is missing, so callers can say so."""
    return bool(_places()[0]) and bool(_zips())


def miles(a: Place, b: Place) -> float:
    """Great-circle distance. Good to a fraction of a mile at these ranges."""
    lat1, lon1, lat2, lon2 = map(math.radians, (a.lat, a.lon, b.lat, b.lon))
    h = (math.sin((lat2 - lat1) / 2) ** 2
         + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2)
    return 2 * EARTH_MILES * math.asin(math.sqrt(h))


def resolve(name: str, state: str | None = None) -> Place | None:
    """A town, or None when the name does not identify exactly one.

    With a state it is a lookup. Without one it resolves only if the name is
    unique in the whole country -- "Seattle" is, "Bellevue" is not, and
    guessing the bigger Bellevue would put a job 1,600 miles from where the
    operator thinks it is.
    """
    pack = _pack()
    by_key, by_name = _places()
    key = (name or "").strip().lower()
    if not key:
        return None
    # A bare state name is a state. Pennsylvania has a borough called
    # Oklahoma, and placing a posting that said "Oklahoma" there would be
    # 1,100 miles wrong and invisible. Unless the pack names the town on
    # purpose: Ireland's "Galway" is the city, not the county (ADR 0043).
    if state is None and key in pack.REGION_BY_NAME and key not in pack.PLACE_ALIASES:
        return None
    if key in pack.PLACE_ALIASES:
        alias_name, alias_state = pack.PLACE_ALIASES[key]
        name, key = alias_name, alias_name.lower()
        state = state or alias_state
    if pack.FOLD_ACCENTS and key not in by_name:
        key = fold(key)
    if state:
        state = state.strip().upper()
        if state not in pack.SUBDIVISIONS:
            state = pack.REGION_BY_NAME.get(state.lower(), "")
        return by_key.get((key, state)) if state else None
    matches = by_name.get(key) or []
    return matches[0] if len(matches) == 1 else None


def from_zip(code: str) -> Place | None:
    return _zips().get(_pack().postal_key(code))


def origin(text: str) -> Place | None:
    """Where the operator is: a postal code (a ZIP in the US), or a
    "City, ST" / "City, State"."""
    text = (text or "").strip()
    if not text:
        return None
    if re.fullmatch(_pack().POSTAL_CODE, text):
        return from_zip(text)
    return _one(text)


def _state_of(token: str) -> str | None:
    pack = _pack()
    token = token.strip().rstrip(".")
    if token.upper() in pack.SUBDIVISIONS:
        return token.upper()
    return pack.REGION_BY_NAME.get(token.lower())


def _one(part: str) -> Place | None:
    """One comma-separated fragment: "Los Angeles, California", "Bellevue - 1 Main"."""
    part = ARRANGEMENT.sub("", part)
    part = _noise(_pack().COUNTRY_NOISE).sub("", part).strip(" ,-–—")
    if not part:
        return None
    # "US - California - San Diego": a state named in the middle, the town at
    # one end. Only attempted when a US state is actually named, so that
    # "Berlin - Mitte" cannot land in Berlin, New Hampshire.
    dashed = [b.strip() for b in re.split(r"\s*[-–—]\s*", part) if b.strip()]
    if len(dashed) > 1:
        states = [b for b in dashed if _state_of(b)]
        if states:
            state = _state_of(states[-1])
            for bit in dashed:
                if bit in states:
                    continue
                found = resolve(re.split(r"\s*,\s*", bit)[-1].strip(), state)
                if found:
                    return found
    # "Bellevue - 110 110th Ave NE": the street address is not a
    # place, so the head is. But "England - Cambridge" is two place names,
    # and taking its head put a Cambridge (UK) posting in England, Arkansas.
    # A tail only counts as an address when it reads like one.
    head = part
    pieces = re.split(r"\s+[-–—]\s+", part)
    if len(pieces) == 2 and ADDRESS.match(pieces[1].strip()):
        head = pieces[0].strip()
    # "Frankfurt (Oder)", "Halle (Saale)": a name whose parentheses are part
    # of it (ADR 0044) is tried whole first. Only an exact name in the
    # pack's data matches, so "Boise (HQ)" still falls through to the note.
    if "(" in head:
        whole = [b.strip() for b in head.split(",") if b.strip()]
        found = None
        if len(whole) == 1:
            found = resolve(whole[0])
        elif len(whole) == 2 and _state_of(whole[1]):
            found = resolve(whole[0], _state_of(whole[1]))
        if found:
            return found
    # "NYC (SoHo)", "Boise (HQ)": the parenthetical is a note, not a place.
    head_no_paren = re.sub(r"\s*\(.*?\)\s*", " ", head).strip()

    bits = [b.strip() for b in re.split(r",", head_no_paren) if b.strip()]
    if not bits:
        return None
    # "SW1A": a postcode district standing for a place, where the working
    # pack's postings write one (POSTCODES_IN_LOCATIONS, the UK's Reed postings,
    # ADR 0041). Every other pack reads locations as before.
    if (len(bits) == 1 and getattr(_pack(), "POSTCODES_IN_LOCATIONS", False)
            and re.fullmatch(_pack().POSTAL_CODE, bits[0])):
        return from_zip(bits[0])
    # "San Francisco, New York City, Austin" is a LIST of cities, not one
    # city and a state. Only when nothing in it is a state: otherwise
    # "Los Angeles, CA" would be read as two cities.
    if len(bits) >= 3 and not any(_state_of(b) for b in bits):
        for bit in bits:
            found = resolve(bit)
            if found:
                return found
        return None
    if len(bits) >= 2:
        state = _state_of(bits[-1])
        if state:
            return resolve(", ".join(bits[:-1]), state)
        # "Long Beach, California, United States" already had its country
        # stripped; anything else with three parts is not something to guess at.
        state = _state_of(bits[-2]) if len(bits) >= 3 else None
        if state:
            return resolve(", ".join(bits[:-2]), state)
        return None
    return resolve(bits[0])


def parse(text: str) -> Placement:
    """Everything one posting's location field means: places, remote, neither."""
    out = Placement()
    text = (text or "").strip()
    if not text:
        return out
    for part in SPLIT.split(text):
        part = part.strip()
        if not part:
            continue
        if REMOTE.search(part):
            out.remote = True
            # "Mesa, AZ (Remote)" still names a place; "US Remote" does not.
            stripped = REMOTE.sub("", part).strip(" ,-–—()")
            for place in (_many(stripped) if stripped else []):
                if place not in out.places:
                    out.places.append(place)
            continue
        found = _many(part)
        if not found:
            out.unplaced.append(part)
        for place in found:
            if place not in out.places:
                out.places.append(place)
    return out


def _region_groups(part: str) -> list[str] | None:
    """"Vancouver, BC, Toronto, ON" -> ["Vancouver, BC", "Toronto, ON"]: a
    list of towns written with commas only, each closed by its region. None
    unless every town is one name followed by its region and there are two or
    more; the country's own name between them is dropped."""
    pack = _pack()
    bits = [b.strip() for b in re.sub(r"\s*\(.*?\)\s*", " ", part).split(",")]
    bits = [b for b in bits if b and fold(b) != fold(pack.NAME)]
    groups, pending = [], []
    for bit in bits:
        region = _state_of(bit)
        if region is None:
            # "Kitchener Ontario": the region written without its comma.
            head, _, tail = bit.rpartition(" ")
            if head and not pending and _state_of(tail):
                groups.append(f"{head}, {_state_of(tail)}")
            else:
                pending.append(bit)
            continue
        if not pending and groups:
            continue                 # "..., Toronto, Ontario, Ontario": said twice
        if len(pending) != 1:
            return None
        groups.append(f"{pending[0]}, {region}")
        pending = []
    return groups if len(groups) >= 2 and not pending else None


def _many(part: str) -> list[Place]:
    """The places one fragment names: usually one, or a comma-only list of
    towns where the working country's pack reads them (ADR 0037)."""
    groups = _region_groups(part) if getattr(_pack(), "CITY_LISTS", False) else None
    if groups:
        found = [p for p in map(_one, groups) if p]
        if found:
            return list(dict.fromkeys(found))
    place = _one(part)
    if place is None and getattr(_pack(), "TOWN_LISTS", False):
        return _town_list(part)
    return [place] if place else []


def _town_list(part: str) -> list[Place]:
    """"Cardiff, London": towns joined by commas with no region, where the
    working country's pack reads them (TOWN_LISTS, the UK, ADR 0041). Every
    name must be a town found on its own, or none is taken."""
    text = _noise(_pack().COUNTRY_NOISE).sub("", ARRANGEMENT.sub("", part)).strip(" ,-–—")
    text = re.sub(r"\s*\(.*?\)\s*", " ", text)
    bits = [b.strip() for b in text.split(",") if b.strip()]
    # A region's name that the pack names as a town on purpose ("Berlin",
    # "Hamburg": Germany's city-states, ADR 0044) is a town here.
    aliases = _pack().PLACE_ALIASES
    if len(bits) < 2 or any(_state_of(b) and b.lower() not in aliases for b in bits):
        return []
    found = [resolve(b) for b in bits]
    return list(dict.fromkeys(found)) if all(found) else []


def nearest(home: Place, placement: Placement | str) -> float | None:
    """Miles to the closest place on the posting, or None if it has none."""
    if isinstance(placement, str):
        placement = parse(placement)
    if not placement.places or home is None:
        return None
    return min(miles(home, place) for place in placement.places)


def within(home: Place, radius_miles: float, locations: Iterable[str]) -> int:
    """How many of these locations fall inside the radius. For reporting."""
    count = 0
    for text in locations:
        distance = nearest(home, text)
        if distance is not None and distance <= radius_miles:
            count += 1
    return count
