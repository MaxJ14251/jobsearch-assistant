"""US assumptions stay in the US pack (country pack split, phase 4).

Everything the app assumes about a country lives in jsa/countries. These
fail when a string outside it names the US again: a dollar sign, USD, "the
US", a ZIP, "City, ST", "Remote (US)", a US state's name. Docstrings and
comments may talk about the US; what the app says and matches may not.
Canada's (ADR 0037) stay in the Canada pack the same way.
"""

import io
import re
import tokenize
import unittest
from pathlib import Path

from jsa.countries import au, ca, de, ie, nl, us

ROOT = Path(__file__).resolve().parents[1]
JSA = ROOT / "jsa"

_STATES = "|".join(re.escape(n) for n in us.SUBDIVISIONS.values())
PATTERNS = {
    "a dollar sign": re.compile(r"\$\s?\{?[\d,]|\\\$|^['\"]\$['\"]$"),
    "USD": re.compile(r"\bUSD\b"),
    "the US": re.compile(r"\b(the US|United States|U\.S\.)\b"),
    "a ZIP": re.compile(r"\bZIP\b|\\d\{5\}"),
    "City, ST": re.compile(r"City, ST\b"),
    "Remote (US)": re.compile(r"Remote \(US\)"),
    "the lower 48": re.compile(r"lower 48"),
    "a US state": re.compile(rf"\b({_STATES})\b"),
}

# Strings that name the US on purpose, each with its reason.
ALLOWED = {
    # Model prices in .env are the provider's, in dollars, whatever the country.
    ("jsa/ledger.py", "a dollar sign"),
    # USAJOBS is a US-only source (the US pack lists it in SOURCE_KINDS); its
    # pay is in dollars by definition.
    ("jsa/sources.py", "USD"),
}

TEMPLATE_PHRASES = ("Remote (US)", "City, ST", "ZIP", "in the US", "of the US",
                    "lower 48", "5-digit")


def _strings(path: Path):
    src = path.read_text(encoding="utf-8")
    for tok in tokenize.generate_tokens(io.StringIO(src).readline):
        if tok.type in (tokenize.STRING, getattr(tokenize, "FSTRING_MIDDLE", -1)):
            if tok.string.lstrip("rbfuRBFU").startswith(('"""', "'''")):
                continue                                  # a docstring
            yield tok.start[0], tok.string


# Canada's own assumptions (ADR 0037) stay in its pack the same way.
_PROVINCES = "|".join(re.escape(n) for n in ca.SUBDIVISIONS.values() if n != "Quebec")
CANADA_PATTERNS = {
    "Canada": re.compile(r"\bCanad(a|ian)\b"),
    "CAD": re.compile(r"\bCAD\b"),
    "a province": re.compile(rf"\b({_PROVINCES}|Québec|Quebec)\b"),
    "a postal area": re.compile(r"\bFSA\b|\bpostal area\b|\[A-Z\]\d\[A-Z\]"),
    "km": re.compile(r"\bkm\b"),
}


class TestNoCanadaOutsideItsPack(unittest.TestCase):
    def test_python_strings(self):
        found = []
        for path in sorted(JSA.rglob("*.py")):
            rel = path.relative_to(ROOT).as_posix()
            if rel.startswith("jsa/countries/"):
                continue
            for line, text in _strings(path):
                for name, rx in CANADA_PATTERNS.items():
                    if rx.search(text):
                        found.append(f"{rel}:{line} names {name}: {text[:70]}")
        self.assertEqual(found, [], "\n".join(found))

    def test_the_guard_bites(self):
        for text, name in (('"outside Canada"', "Canada"), ('"$90,000 CAD"', "CAD"),
                           ('"in Ontario"', "a province"), ('"12 km away"', "km")):
            self.assertTrue(CANADA_PATTERNS[name].search(text), text)


# The UK's (ADR 0041) stay in the UK pack the same way. "GBP" is allowed in
# salary.py's short list of other currencies, which predates the pack.
UK_PATTERNS = {
    "the UK": re.compile(r"\b(United Kingdom|the UK|Great Britain)\b"),
    "GBP": re.compile(r"\bGBP\b"),
    "a pound sign": re.compile(r"£"),
    "a postcode": re.compile(r"\bpostcodes?\b"),
    "a nation": re.compile(r"\b(Scotland|Wales|Northern Ireland)\b"),
}
UK_ALLOWED = {("jsa/salary.py", "GBP")}


class TestNoUKOutsideItsPack(unittest.TestCase):
    def test_python_strings(self):
        found = []
        for path in sorted(JSA.rglob("*.py")):
            rel = path.relative_to(ROOT).as_posix()
            if rel.startswith("jsa/countries/"):
                continue
            for line, text in _strings(path):
                for name, rx in UK_PATTERNS.items():
                    if rx.search(text) and (rel, name) not in UK_ALLOWED:
                        found.append(f"{rel}:{line} names {name}: {text[:70]}")
        self.assertEqual(found, [], "\n".join(found))

    def test_the_guard_bites(self):
        for text, name in (('"outside the UK"', "the UK"), ('"£55,000"', "a pound sign"),
                           ('"your postcode"', "a postcode"), ('"in Scotland"', "a nation")):
            self.assertTrue(UK_PATTERNS[name].search(text), text)

    def test_every_allowance_is_still_needed(self):
        for rel, name in UK_ALLOWED:
            hits = [t for _, t in _strings(ROOT / rel) if UK_PATTERNS[name].search(t)]
            self.assertTrue(hits, f"{rel} no longer names {name}: drop the allowance")


# Ireland's (ADR 0043) stay in the Irish pack the same way. "EUR" is allowed
# in salary.py's short list of other currencies, which predates the pack.
_COUNTIES = "|".join(re.escape(n) for n in ie.SUBDIVISIONS.values())
IE_PATTERNS = {
    "Ireland": re.compile(r"\b(Ireland|Irish|Éire|Eire)\b"),
    "EUR": re.compile(r"\bEUR\b"),
    "a euro sign": re.compile(r"€"),
    "an Eircode": re.compile(r"\bEircodes?\b"),
    "a county": re.compile(rf"\b(?:Co\.|County) ({_COUNTIES})\b|\b({_COUNTIES}), Ireland\b"),
}
IE_ALLOWED = {("jsa/salary.py", "EUR")}


class TestNoIrelandOutsideItsPack(unittest.TestCase):
    def test_python_strings(self):
        found = []
        for path in sorted(JSA.rglob("*.py")):
            rel = path.relative_to(ROOT).as_posix()
            if rel.startswith("jsa/countries/"):
                continue
            for line, text in _strings(path):
                for name, rx in IE_PATTERNS.items():
                    if rx.search(text) and (rel, name) not in IE_ALLOWED:
                        found.append(f"{rel}:{line} names {name}: {text[:70]}")
        self.assertEqual(found, [], "\n".join(found))

    def test_the_guard_bites(self):
        for text, name in (('"outside Ireland"', "Ireland"), ('"€55,000"', "a euro sign"),
                           ('"your Eircode"', "an Eircode"), ('"Co. Cork"', "a county")):
            self.assertTrue(IE_PATTERNS[name].search(text), text)

    def test_every_allowance_is_still_needed(self):
        for rel, name in IE_ALLOWED:
            hits = [t for _, t in _strings(ROOT / rel) if IE_PATTERNS[name].search(t)]
            self.assertTrue(hits, f"{rel} no longer names {name}: drop the allowance")


# Germany's (ADR 0044) the same way: its names, states, German pay words
# and title markers stay in the German pack.
_STATES_DE = "|".join(re.escape(n) for n in de.SUBDIVISIONS.values()
                      if n not in ("Berlin", "Hamburg", "Bremen"))
DE_PATTERNS = {
    "Germany": re.compile(r"\b(Germany|German|Deutschland)\b"),
    "a German state": re.compile(rf"\b({_STATES_DE}|Bavaria)\b"),
    "German pay words": re.compile(r"\b(brutto|Gehalt|pro Monat|pro Stunde|monatlich)\b",
                                   re.I),
    "a gender marker": re.compile(r"\(m/w/d\)", re.I),
}
DE_ALLOWED: set = set()


class TestNoGermanyOutsideItsPack(unittest.TestCase):
    def test_python_strings(self):
        found = []
        for path in sorted(JSA.rglob("*.py")):
            rel = path.relative_to(ROOT).as_posix()
            if rel.startswith("jsa/countries/"):
                continue
            for line, text in _strings(path):
                for name, rx in DE_PATTERNS.items():
                    if rx.search(text) and (rel, name) not in DE_ALLOWED:
                        found.append(f"{rel}:{line} names {name}: {text[:70]}")
        self.assertEqual(found, [], "\n".join(found))

    def test_the_guard_bites(self):
        for text, name in (('"outside Germany"', "Germany"), ('"Bayern"', "a German state"),
                           ('"4.500 € brutto"', "German pay words"),
                           ('"Engineer (m/w/d)"', "a gender marker")):
            self.assertTrue(DE_PATTERNS[name].search(text), text)


# The Netherlands' (ADR 0045) the same way: its names, provinces, Dutch pay
# words and title markers stay in the Dutch pack.
_STATES_NL = "|".join(re.escape(n) for n in nl.SUBDIVISIONS.values()
                      if n not in ("Utrecht", "Groningen", "Limburg"))
NL_PATTERNS = {
    "the Netherlands": re.compile(r"\b(Netherlands|Dutch|Nederland)\b"),
    "a Dutch province": re.compile(rf"\b({_STATES_NL}|North Holland|South Holland)\b"),
    "Dutch pay words": re.compile(r"\b(bruto|salaris|per maand|per uur|vakantiegeld)\b",
                                  re.I),
    "a gender marker": re.compile(r"\(m/v(?:/x)?\)", re.I),
}
NL_ALLOWED: set = set()


class TestNoNetherlandsOutsideItsPack(unittest.TestCase):
    def test_python_strings(self):
        found = []
        for path in sorted(JSA.rglob("*.py")):
            rel = path.relative_to(ROOT).as_posix()
            if rel.startswith("jsa/countries/"):
                continue
            for line, text in _strings(path):
                for name, rx in NL_PATTERNS.items():
                    if rx.search(text) and (rel, name) not in NL_ALLOWED:
                        found.append(f"{rel}:{line} names {name}: {text[:70]}")
        self.assertEqual(found, [], "\n".join(found))

    def test_the_guard_bites(self):
        for text, name in (('"outside the Netherlands"', "the Netherlands"),
                           ('"Noord-Holland"', "a Dutch province"),
                           ('"€ 4.000 bruto per maand"', "Dutch pay words"),
                           ('"Engineer (m/v/x)"', "a gender marker")):
            self.assertTrue(NL_PATTERNS[name].search(text), text)

    def test_every_allowance_is_still_needed(self):
        for rel, name in NL_ALLOWED:
            hits = [t for _, t in _strings(ROOT / rel) if NL_PATTERNS[name].search(t)]
            self.assertTrue(hits, f"{rel} no longer names {name}: drop the allowance")


_STATES_AU = "|".join(re.escape(n) for n in au.STATES.values()
                       if n != "Victoria")
AU_PATTERNS = {
    "Australia": re.compile(r"\b(Australia|Australian)\b"),
    "an Australian state": re.compile(rf"\b({_STATES_AU})\b"),
    "Australian pay words": re.compile(r"\b(super(?:annuation)?)\b", re.I),
}
# Adzuna's Australian kind is named in the shared source tables (ADR 0046);
# its comments name the country, as the Dutch and German ones do.
AU_ALLOWED: set = set()


class TestNoAustraliaOutsideItsPack(unittest.TestCase):
    def test_python_strings(self):
        found = []
        for path in sorted(JSA.rglob("*.py")):
            rel = path.relative_to(ROOT).as_posix()
            if rel.startswith("jsa/countries/"):
                continue
            for line, text in _strings(path):
                for name, rx in AU_PATTERNS.items():
                    if rx.search(text) and (rel, name) not in AU_ALLOWED:
                        found.append(f"{rel}:{line} names {name}: {text[:70]}")
        self.assertEqual(found, [], "\n".join(found))

    def test_the_guard_bites(self):
        for text, name in (('"outside Australia"', "Australia"),
                           ('"New South Wales"', "an Australian state"),
                           ('"$120,000 + super"', "Australian pay words")):
            self.assertTrue(AU_PATTERNS[name].search(text), text)

    def test_every_allowance_is_still_needed(self):
        for rel, name in AU_ALLOWED:
            hits = [t for _, t in _strings(ROOT / rel) if AU_PATTERNS[name].search(t)]
            self.assertTrue(hits, f"{rel} no longer names {name}: drop the allowance")


class TestNoUSOutsideThePack(unittest.TestCase):
    def test_python_strings(self):
        found = []
        for path in sorted(JSA.rglob("*.py")):
            rel = path.relative_to(ROOT).as_posix()
            if rel.startswith("jsa/countries/"):
                continue
            for line, text in _strings(path):
                for name, rx in PATTERNS.items():
                    if rx.search(text) and (rel, name) not in ALLOWED:
                        found.append(f"{rel}:{line} names {name}: {text[:70]}")
        self.assertEqual(found, [], "\n".join(found))

    def test_templates(self):
        found = []
        for path in sorted((JSA / "web" / "templates").glob("*.html")):
            for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                for phrase in TEMPLATE_PHRASES:
                    if phrase in line:
                        found.append(f"{path.name}:{n} says {phrase!r}")
        self.assertEqual(found, [], "\n".join(found))

    def test_the_guard_bites(self):
        """A planted US string is caught: the patterns are not dead."""
        for text, name in (('"$90,000"', "a dollar sign"), ('"outside the US"', "the US"),
                           ('"Remote (US)"', "Remote (US)"), ('"in Texas"', "a US state")):
            self.assertTrue(PATTERNS[name].search(text), text)

    def test_every_allowance_is_still_needed(self):
        for rel, name in ALLOWED:
            hits = [t for _, t in _strings(ROOT / rel) if PATTERNS[name].search(t)]
            self.assertTrue(hits, f"{rel} no longer names {name}: drop the allowance")


if __name__ == "__main__":
    unittest.main()
