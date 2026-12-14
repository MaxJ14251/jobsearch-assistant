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
- `CLAIM_BESIDE_SIGNAL` ("US, Canada"), only when another pack claims it.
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


def followed_alone(codes: set[str], home: str, also) -> str | None:
    """The one followed country a posting is in, when it is in no other
    country the profile lives in or follows. A country nobody follows does
    not count: "Dublin; London" is the UK's for a US profile following the
    UK and not Ireland (red-team, 2026-12-13, ADR 0042)."""
    if home in codes:
        return None
    mine = codes & set(also or [])
    return next(iter(mine)) if len(mine) == 1 else None


def followed_elsewhere(country: str | None, prefs) -> str | None:
    """The other country a posting is read in: set only when the profile
    follows it (`also_countries`) and the posting is in that country alone
    among the countries the profile lives in or follows. A posting in two of
    them, or in none we can tell, is read as at home."""
    return followed_alone(codes_of(country),
                          getattr(prefs, "country", countries.DEFAULT),
                          getattr(prefs, "also_countries", None) or [])


def followed(profile) -> tuple[str, list[str]]:
    """(home country, the other countries followed) from a profile dict. A
    profile that cannot be read follows nothing else: every page as before."""
    from .config import ConfigError, parse_also_countries, parse_country

    try:
        prefs = (profile or {}).get("job_search_preferences") or {}
        if not isinstance(prefs, dict):
            return countries.DEFAULT, []
        home = parse_country(prefs.get("country"))
        return home, parse_also_countries(prefs.get("also_countries"), home)
    except ConfigError:
        return countries.DEFAULT, []


def view_of(country: str | None, also: list[str]) -> str | None:
    """Which followed country a `?country=` asks for; None is the home view."""
    code = countries.canonical(country)
    return code if code in also else None


def view_clause(view: str | None, also: list[str], alias: str = "m",
                prefix: str = "ctry", home: str | None = None
                ) -> tuple[str | None, dict[str, str]]:
    """The SQL condition for one view of the cards, or None when the profile
    follows no other country (then nothing is filtered: every page as before).

    `alias` is a row of `jobs` or of `v_new_matches`: both have `country` and
    `dedup_key`. A folded card counts if any open copy does, as the radius
    reads copies. The home view keeps every card but those whose copies are
    all in a followed country alone; a followed country's view keeps cards
    with any copy in it.
    """
    if not also:
        return None, {}

    def any_copy(test: str) -> str:
        return (f"({test.format(c=alias)} OR ({alias}.dedup_key IS NOT NULL AND EXISTS ("
                f"SELECT 1 FROM jobs cc WHERE cc.dedup_key = {alias}.dedup_key "
                f"AND cc.archived_at IS NULL AND cc.closed_at IS NULL "
                f"AND {test.format(c='cc')})))")

    if view:
        return (any_copy("(' ' || COALESCE({c}.country, '') || ' ') LIKE :" + prefix),
                {prefix: f"% {view} %"})
    # Home keeps a card unless every copy is in one followed country alone
    # (followed_alone): home not among its codes, and exactly one of the
    # followed countries is.
    names = [f"{prefix}{n}" for n in range(len(also))]
    padded = "(' ' || COALESCE({c}.country, '') || ' ')"
    followed = " + ".join(f"({padded} LIKE :{n})" for n in names)
    alone = (f"({padded} NOT LIKE :{prefix}home AND ({followed}) = 1)")
    return (any_copy(f"NOT {alone}"),
            {**{n: f"% {code} %" for n, code in zip(names, also)},
             f"{prefix}home": f"% {home or countries.DEFAULT} %"})


def home_clause(profile, alias: str = "m", view: str | None = None
                ) -> tuple[str, dict[str, str]]:
    """The condition every count of matches uses (Today, Pipeline, the
    morning summary, `jsa matches`): the home view, or `view`'s. "1=1" when
    the profile follows no other country, so those numbers never move."""
    home, also = followed(profile)
    clause, params = view_clause(view_of(view, also), also, alias, home=home)
    return clause or "1=1", params


# Copies of one req fold into one card by dedup_key, whatever their city. A
# copy read in another followed country gets its own group, marked with the
# country, so the US card stays the US card it was (its best copy is never a
# Canadian one) and Canada's copies fold among themselves. Only discovery
# and rescore with the opt-in mark a key; rescore without it unmarks it.
GROUP_MARK = " @"


def group_key(key: str | None, elsewhere: str | None) -> str | None:
    """A dedup_key with the other country's mark, or without any."""
    if key is None:
        return None
    base = key.split(GROUP_MARK, 1)[0]
    return f"{base}{GROUP_MARK}{elsewhere}" if elsewhere else base


def group_mark(key: str | None) -> str | None:
    """The country a dedup_key is marked with, or None."""
    if not key or GROUP_MARK not in key:
        return None
    return key.split(GROUP_MARK, 1)[1] or None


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
        elif getattr(pack, "CLAIM_TOWN_LISTS", False) and "," in part:
            # "Hamburg, Berlin": a comma list of the pack's large cities, for
            # a pack that opts in (Germany, ADR 0043; the UK does not, so
            # "Manchester, Leeds" is decided as before).
            bits = [_bare(b) for b in part.split(",") if b.strip()]
            if len(bits) > 1 and all(b in large for b in bits):
                return True
            # "Amsterdam, Rotterdam": one large city and the rest the pack's
            # own places, for a pack that opts in (the Netherlands, ADR 0044).
            if (len(bits) > 1 and getattr(pack, "CLAIM_TOWN_LIST_PLACES", False)
                    and any(b in large for b in bits)
                    and all(b in large or places.resolve(b) is not None
                            for b in bits if b not in places_noise(pack))):
                return True
    return False


def places_noise(pack) -> set[str]:
    """Words a town list may carry that are no town ("hybrid")."""
    return set(getattr(pack, "REGION_WORDS", ()))


_TOWN_AND_CODE = re.compile(r"(.+?),\s*([A-Z]{1,3})")


def _town_code_parts(location: str):
    """(town, code) for each part written "Town, XX" with XX in capitals:
    "Naas, IE", "Hybrid - Perth, WA (HQ)"."""
    for part in places.SPLIT.split(location or ""):
        part = places.ARRANGEMENT.sub("", places.REMOTE.sub("", part))
        part = re.sub(r"\s*\(.*?\)\s*", " ", part).strip(" ,-–—()")
        m = _TOWN_AND_CODE.fullmatch(part)
        if m:
            yield m.group(1).strip(" ,-–—"), m.group(2)


def _placed_under(code: str, town: str, region: str) -> bool:
    """This pack's own data has `town` under `region` (one of its region
    codes) or, when `region` is its country code, anywhere in it."""
    pack = countries.get(code)
    with countries.using(code):
        if region == pack.CODE:
            return places.resolve(town) is not None
        return region in pack.SUBDIVISIONS and places.resolve(town, region) is not None


def _claims_town_and_code(code: str, location: str) -> bool:
    """CLAIM_TOWN_CODES (ADR 0042): "Town, XX" is the pack's when XX is one
    of the codes it lists and the town one of its places. Not when another
    pack also has that town under that code: then the location is decided as
    it was before (a tie is not ours to break)."""
    codes = getattr(countries.get(code), "CLAIM_TOWN_CODES", None)
    if not codes:
        return False
    for town, region in _town_code_parts(location):
        if region not in codes or not _placed_under(code, town, region):
            continue
        if any(_placed_under(other, town, region) for other in countries.PACKS
               if other != code):
            continue
        return True
    return False


def _claims(code: str, location: str) -> bool:
    pack = countries.get(code)
    folded = _fold(location)
    with countries.using(code):
        signal = getattr(pack, "CLAIM_SIGNAL", pack.HOME_SIGNAL)
        if _compiled(signal).search(folded):
            return True
        if _claims_town_and_code(code, location):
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
        shared = _towns_of_others(code) | set(
            getattr(pack, "CLAIM_REGION_NAMES_SHARED", ()))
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


def _only_shared_cities(code: str, location: str, found: set[str]) -> bool:
    """True when `code` claims `location` only through bare large-city names
    that another claiming country lists as large cities of its own."""
    pack = countries.get(code)
    large = getattr(pack, "LARGE_CITIES", None)
    if not large:
        return False
    if _compiled(getattr(pack, "CLAIM_SIGNAL", pack.HOME_SIGNAL)).search(_fold(location)):
        return False                       # "London, UK": named outright
    with countries.using(code):
        parts = [p.strip() for p in places.SPLIT.split(location) if p.strip()]
        names = {_bare(p) for p in parts
                 if not outside_home_country(p) and _bare(p) in large}
        if not names:
            return False
        rest = "; ".join(p for p in parts if _bare(p) not in names)
    if rest and _claims(code, rest):
        return False
    others = [getattr(countries.get(o), "LARGE_CITIES", None) or set()
              for o in found - {code}]
    return all(any(name in other for other in others) for name in names)


def _town_parts(pack, location: str) -> list[str]:
    """The parts of `location` this pack places as a town (_places_something,
    part by part)."""
    out = []
    with countries.using(pack.CODE):
        for part in places.SPLIT.split(location or ""):
            part = part.strip()
            if not part or outside_home_country(part):
                continue
            stripped = places.REMOTE.sub("", part).strip(" ,-–—()")
            if stripped and places.parse(stripped).places:
                out.append(part)
    return out


def _named_outright(code: str, location: str) -> bool:
    """`code` claims `location` by its signal or one of its LARGE_CITIES."""
    pack = countries.get(code)
    if _compiled(getattr(pack, "CLAIM_SIGNAL", pack.HOME_SIGNAL)).search(_fold(location)):
        return True
    large = getattr(pack, "LARGE_CITIES", None) or ()
    with countries.using(code):
        return any(_bare(p) in large for p in places.SPLIT.split(location or "") if p.strip())


def _only_their_towns(code: str, location: str, found: set[str]) -> bool:
    """Rule C (ADR 0043): a pack with no LARGE_CITIES (the US) that claims
    `location` only through bare town parts loses it when another claiming
    pack that opts in (CLAIM_OVER_BARE_TOWNS: Germany only) names it
    outright and has every one of those parts as a town too. Canada and the
    UK do not opt in: "Edmonton" stays both Canada's and the US's, as it was
    (red-team, 2026-12-13).
    "Remote; Frankfurt am Main; Ulm; ...; Karlsruhe" is Germany's, not the
    US's through small US towns of those names; "Amsterdam; Chicago" keeps
    the US, for Chicago is no German town."""
    pack = countries.get(code)
    if getattr(pack, "LARGE_CITIES", None) is not None:
        return False
    if _compiled(getattr(pack, "CLAIM_SIGNAL", pack.HOME_SIGNAL)).search(_fold(location)):
        return False
    if _claims_town_and_code(code, location):
        return False
    parts = _town_parts(pack, location)
    if not parts:
        return False
    rest = "; ".join(p for p in places.SPLIT.split(location) if p.strip() and p.strip() not in parts)
    if rest.strip() and _claims(code, rest):
        return False
    for other in found - {code}:
        if not getattr(countries.get(other), "CLAIM_OVER_BARE_TOWNS", False):
            continue
        if not _named_outright(other, location):
            continue
        theirs = set(_town_parts(countries.get(other), location))
        theirs |= {p for p in parts
                   if _bare_in(other, p) in (getattr(countries.get(other), "LARGE_CITIES", None)
                                             or ())}
        if all(p in theirs for p in parts):
            return True
    return False


def _bare_in(code: str, part: str) -> str:
    with countries.using(code):
        return _bare(part)


def _lost_to_a_town_and_code(code: str, location: str, found: set[str]) -> bool:
    """Rule B (ADR 0044): "Delft, NL" is the Netherlands' (a Dutch town and
    its code, CLAIM_TOWN_CODES), not Newfoundland's through ", NL" alone.
    `code` loses its claim when every part another claiming pack takes as
    its own town and code is a part `code` holds only through the code (the
    town is not one of `code`'s under that code), and nothing else in the
    location is `code`'s. "St. John's, NL" stays Canada's: the Netherlands
    has no St. John's."""
    taken = []
    for other in found - {code}:
        codes = getattr(countries.get(other), "CLAIM_TOWN_CODES", None)
        if not codes:
            continue
        for part in places.SPLIT.split(location or ""):
            if part.strip() and _claims_town_and_code(other, part):
                taken.append(part.strip())
    if not taken:
        return False
    for part in taken:
        for town, region in _town_code_parts(part):
            if _placed_under(code, town, region):
                return False                 # the town is ours too: a tie
    rest = "; ".join(p.strip() for p in places.SPLIT.split(location)
                     if p.strip() and p.strip() not in taken)
    return not (rest and _claims(code, rest))


def _only_their_region(code: str, location: str, found: set[str]) -> bool:
    """Rule D (ADR 0045): "Melbourne; Victoria; New South Wales" is
    Australia's alone. `code` loses its claim when every part it claims is a
    bare large city of its own whose name is a region of another claiming
    pack that sets CLAIM_REGION_OVER_CITIES and names itself outright in the
    location (its CLAIM_SIGNAL). "Victoria" alone and "Victoria, BC" stay
    Canada's."""
    pack = countries.get(code)
    large = getattr(pack, "LARGE_CITIES", None)
    if not large:
        return False
    # "Victoria, Canada; Sydney, Australia": named outright, Canada keeps it
    # (red team and reviewer, 2026-12-14).
    if _compiled(getattr(pack, "CLAIM_SIGNAL", pack.HOME_SIGNAL)).search(_fold(location)):
        return False
    for other in found - {code}:
        rival = countries.get(other)
        if not getattr(rival, "CLAIM_REGION_OVER_CITIES", False):
            continue
        if not _compiled(getattr(rival, "CLAIM_SIGNAL", rival.HOME_SIGNAL)).search(
                _fold(location)):
            continue
        regions = set(rival.REGION_BY_NAME)
        with countries.using(code):
            parts = [p.strip() for p in places.SPLIT.split(location) if p.strip()]
            ours = [p for p in parts if _claims(code, p)]
            # The part as written, with only arrangement and remote words
            # removed: "Victoria (BC)" and "Victoria, CA" are not bare.
            plain = [places.fold(places.REMOTE.sub("", places.ARRANGEMENT.sub("", p))
                                 .strip(" ,-–—")) for p in ours]
            if ours and all(p in large and p in regions for p in plain):
                return True
    return False


def _weak(code: str, location: str) -> bool:
    signal = getattr(countries.get(code), "CLAIM_WEAK_SIGNAL", None)
    return bool(signal and _compiled(signal).search(_fold(location)))


def _beside(code: str, location: str) -> bool:
    signal = getattr(countries.get(code), "CLAIM_BESIDE_SIGNAL", None)
    return bool(signal and _compiled(signal).search(_fold(location)))


@lru_cache(maxsize=50_000)
def posting_countries(location: str | None, source_kind: str | None = None) -> frozenset:
    """The country codes a posting's location is in: {"US"}, {"CA"}, both, or
    empty when nobody can tell. Never depends on the working country."""
    location = (location or "").strip()
    found: set[str] = set()
    if location:
        found = {code for code in countries.PACKS if _claims(code, location)}
        if len(found) > 1:
            found = {code for code in found
                     if not _lost_to_a_town_and_code(code, location, found)} or found
        if len(found) > 1:
            found = {code for code in found
                     if not _only_their_towns(code, location, found)} or found
        if len(found) > 1:
            found = {code for code in found
                     if not _only_their_region(code, location, found)} or found
        if len(found) > 1:
            # "Toronto; London": London is the UK's only as a bare large
            # city, and Canada has a large London too (red-team, 2026-12-08).
            kept = {code for code in found if not _only_shared_cities(code, location, found)}
            found = kept or found
        if found:
            found |= {code for code in countries.PACKS
                      if _beside(code, location)}
        if not found:
            found = {code for code in countries.PACKS if _weak(code, location)}
    if not found and source_kind:
        home = countries.country_of_source(source_kind)
        if home:
            found = {home}
    return frozenset(found)
