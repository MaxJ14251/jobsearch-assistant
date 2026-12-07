"""Which country a posting is in, whatever country the app works in.

A profile has one home country (ADR 0036); with `also_countries` it follows
others too (the country switch, ADR 0040), and the dashboard shows each
country's postings apart. Deciding a posting's country is the hard part,
measured on 2026-12-06: a naive rule (a pack places a town, and it is not
abroad) put 18 tracker postings in Canada and only 5 were. "<town>, CA" is
California, "Ontario - Remote" may be Ontario, California, and small
Canadian towns share names with cities in Europe.

So each pack claims a location on its own terms, read from its pack:
- `CLAIM_SIGNAL`: an explicit sign ("Canada", "United States", a province
  code after a comma);
- a town it places (a pack with no `LARGE_CITIES`), or only a bare town in
  `LARGE_CITIES` that it does not list as abroad;
- with `CLAIM_REGION_NAMES`, a region's name, unless another pack has a town
  of that name and nothing else in the location is the pack's;
- `CLAIM_WEAK_SIGNAL` ("Remote - CA"), only when no other pack claims it.
When no pack claims it, a source that searches one country (USAJOBS) says
which; an employer's board belongs to no country, so the answer is unknown.

Each pack is read under `countries.using()`, which is per thread, so this is
safe in the web app and in setup's discovery thread.
"""

from __future__ import annotations

import re
from functools import lru_cache

from . import countries, places
from .scoring import _fold, outside_home_country


def codes_text(codes) -> str | None:
    """How `jobs.country` stores a set of codes: "CA US"; None for unknown."""
    return " ".join(sorted(codes)) or None


def codes_of(text: str | None) -> set[str]:
    return set((text or "").split())


def followed_elsewhere(country: str | None, prefs) -> str | None:
    """The other country a posting is read in: set only when the profile
    follows it (`also_countries`) and the posting is in that country alone.
    A posting in both, or in none we can tell, is read as at home."""
    codes = codes_of(country)
    also = getattr(prefs, "also_countries", None) or []
    if len(codes) == 1:
        (code,) = codes
        if code in also and code != getattr(prefs, "country", countries.DEFAULT):
            return code
    return None


@lru_cache(maxsize=None)
def _compiled(pattern: str) -> re.Pattern:
    return re.compile(pattern, re.I)


def _bare(part: str) -> str:
    """A fragment without its arrangement, remote words, notes and the working
    pack's country noise: "Hybrid - Ottawa (HQ)" -> "ottawa"."""
    part = places.ARRANGEMENT.sub("", part)
    part = places.REMOTE.sub("", part)
    part = re.sub(r"\s*\(.*?\)\s*", " ", part)
    part = places._noise(countries.active().COUNTRY_NOISE).sub("", part.strip(" ,-–—()"))
    return places.fold(part.strip(" ,-–—()"))


def _towns_of_others(code: str) -> set[str]:
    names: set[str] = set()
    for other in countries.PACKS:
        if other != code:
            names |= set(places._places_of(other)[1])
    return names


def _places_something(pack, text: str) -> bool:
    """A town of this pack named in `text`, read part by part; a part the
    pack itself lists as abroad does not count ("Vancouver" from the US)."""
    large = getattr(pack, "LARGE_CITIES", None)
    for part in places.SPLIT.split(text or ""):
        part = part.strip()
        if not part or outside_home_country(part):
            continue
        if large is None:
            stripped = places.REMOTE.sub("", part).strip(" ,-–—()")
            if stripped and places.parse(stripped).places:
                return True
        elif _bare(part) in large:
            return True
    return False


def _claims(code: str, location: str) -> bool:
    pack = countries.get(code)
    folded = _fold(location)
    with countries.using(code):
        signal = getattr(pack, "CLAIM_SIGNAL", pack.HOME_SIGNAL)
        if _compiled(signal).search(folded):
            return True
        if _places_something(pack, location):
            return True
        if not getattr(pack, "CLAIM_REGION_NAMES", False):
            return False
        named = [name for name in pack.REGION_BY_NAME
                 if re.search(r"(?<![\w-])" + re.escape(name) + r"(?![\w-])",
                              folded, re.I)]
        if not named:
            return False
        shared = _towns_of_others(code)
        if any(name not in shared for name in named):
            return True
        # Only names another country also has as a town: Canadian only if
        # something else in the location is ("Kitchener Ontario").
        rest = folded
        for name in named:
            rest = re.sub(r"(?<![\w-])" + re.escape(name) + r"(?![\w-])", " ", rest,
                          flags=re.I)
        rest = rest.strip(" ,-–—;|/")
        return bool(rest) and (bool(places.parse(rest).places)
                               or _places_something(pack, rest))


def _weak(code: str, location: str) -> bool:
    signal = getattr(countries.get(code), "CLAIM_WEAK_SIGNAL", None)
    return bool(signal and _compiled(signal).search(_fold(location)))


@lru_cache(maxsize=50_000)
def posting_countries(location: str | None, source_kind: str | None = None) -> frozenset:
    """The country codes a posting's location is in: {"US"}, {"CA"}, both, or
    empty when nobody can tell. Never depends on the working country."""
    location = (location or "").strip()
    found: set[str] = set()
    if location:
        found = {code for code in countries.PACKS if _claims(code, location)}
        if not found:
            found = {code for code in countries.PACKS if _weak(code, location)}
    if not found and source_kind:
        home = countries.country_of_source(source_kind)
        if home:
            found = {home}
    return frozenset(found)
