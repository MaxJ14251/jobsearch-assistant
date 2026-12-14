"""Everything the app assumes about one country, kept in one place.

A profile has one home country (`job_search_preferences.country`, default
US). Each country is a pack: a module here holding its regions, its shipped
data files and, as the split goes on, its pay, place and form conventions.
The rest of the app asks the pack instead of assuming the US.

The US is the only pack so far, so a profile that names no country behaves
exactly as before. docs/decisions (the country-pack ADR) records the split.
"""

from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
from types import ModuleType
from typing import Iterator

from . import au, ca, de, gb, ie, nl, us

PACKS: dict[str, ModuleType] = {us.CODE: us, ca.CODE: ca, gb.CODE: gb, ie.CODE: ie,
                               de.CODE: de, nl.CODE: nl,
                               au.CODE: au}
DEFAULT = us.CODE
# Codes people type that mean a pack under its ISO code: "UK" is the United
# Kingdom's everyday code, GB its ISO one (ADR 0041).
ALIASES = {"UK": gb.CODE}


def canonical(code: str | None) -> str:
    """"uk" -> "GB"; any other code upper-cased as typed."""
    text = (code or "").strip().upper()
    return ALIASES.get(text, text)


def get(code: str | None = None) -> ModuleType:
    """The pack for a country code ("US"); the default when none is given.
    An unknown code raises KeyError: callers turn it into a plain message."""
    return PACKS[canonical(code) or DEFAULT]


def codes() -> list[str]:
    return sorted(PACKS)


def country_of_source(kind: str) -> str | None:
    """The country a source kind searches, or None for an employer's own
    board, which belongs to no country."""
    for code, pack in PACKS.items():
        if kind in pack.SOURCE_KINDS:
            return code
    return None


def source_is_elsewhere(kind: str) -> bool:
    """A source that searches some other country than the working one."""
    home = country_of_source(kind)
    return home is not None and home != active().CODE


# The pack the running app works in. One profile is served at a time, so the
# country is set where the profile is loaded (config.load_profile) and read
# at call time by everything country-specific.
_active = DEFAULT

# A block's own country (`using`), per thread and per task: the web app runs
# sync routes on a thread pool and setup runs discovery in a thread, so one
# request working in Canada must not flip another's units or labels
# (country switch plan, 2026-12-06). It wins over `_active` while set.
_override: ContextVar[str | None] = ContextVar("jsa_country_override", default=None)


def active() -> ModuleType:
    return PACKS[_override.get() or _active]


def activate(code: str | None) -> ModuleType:
    """Make `code` the working country (unset: the default). Unknown codes
    raise KeyError, as get() does."""
    global _active
    pack = get(code)
    _active = pack.CODE
    return pack


def shown(miles: float) -> float:
    """A distance in miles (how the app measures) in the working country's
    unit (how a person reads it)."""
    return miles / active().MILES_PER_UNIT


def to_miles(value: float) -> float:
    """A distance typed in the working country's unit, in miles."""
    return value * active().MILES_PER_UNIT


def unit(n: float = 2) -> str:
    """"mile" or "miles" (or "km") for a count of `n` of them."""
    pack = active()
    return pack.DISTANCE_UNIT if n == 1 else pack.DISTANCE_UNITS


@contextmanager
def using(code: str) -> Iterator[ModuleType]:
    """Work in another country for a block, then put the previous one back.
    Only this thread (or task) sees it; `activate()` inside the block changes
    the process-wide country, which shows again once the block ends."""
    pack = get(code)
    token = _override.set(pack.CODE)
    try:
        yield pack
    finally:
        _override.reset(token)
