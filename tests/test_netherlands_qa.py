"""QA and security checks on the Dutch pack (ADR 0044), from the council's
qa-security review. Every name, number, postcode and key here is fictional.

What these pin:
- resume redaction: every pack's contact patterns run on every resume line
  whatever the home, so Dutch contact details must go and dates must stay;
- the English-way pay readings of the US, Canada, the UK and Ireland do not
  move with the MIXED_DECIMALS readers;
- adzuna_nl is asked only for a Dutch home and its key never shows;
- the scanner's skip list grows by the three Dutch public-data files only;
- the Dutch data build reads its cache and asks the network nothing.
"""

from __future__ import annotations

import importlib.util
import json
import re
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from jsa import countries, discover, resume_import, salary, sources

ROOT = Path(__file__).resolve().parents[1]


def _load_tool(name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "tools" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def redacted(head: list[str], body: list[str] | None = None) -> list[str]:
    _, lines = resume_import.split_identity(head + ["EXPERIENCE"] + (body or []))
    return lines


class TestDutchContactDetailsLeaveTheResume(unittest.TestCase):
    """split_identity runs before the import's model call; what it leaves is
    sent. Under every home, since every pack's patterns run."""

    HEADS = [
        (["Sanne Voorbeeld", "Lindenlaan 7, 9999 ZZ Lindedorp", "06-12345678"],
         ("Lindenlaan 7", "9999 ZZ", "06-12345678")),
        (["Sanne Voorbeeld", "Tel: +31 (0)6 1234 5678 | 9999ZZ, Lindedorp"],
         ("+31 (0)6 1234 5678", "9999ZZ")),
        (["Sanne Voorbeeld", "Lindedorp, Zuid-Holland", "0031-20-5550142"],
         ("Lindedorp, Zuid-Holland", "0031-20-5550142")),
        (["Sanne Voorbeeld", "Lindenlaan 7 | 9999 ZZ | Lindedorp", "(+31) 20-5550142"],
         ("Lindenlaan 7", "9999 ZZ", "(+31) 20-5550142")),
        (["Sanne Voorbeeld", "Lindedorp, the Netherlands", "06.12.34.56.78"],
         ("Lindedorp, the Netherlands", "06.12.34.56.78")),
        # PostNL's own address form: the town in capitals, two spaces after
        # the postcode (qa-security, 2026-12-13: missed by CONTACT_POSTAL).
        (["Sanne Voorbeeld", "Lindenlaan 7", "9999 ZZ  LINDEDORP"], ("9999 ZZ",)),
        (["Sanne Voorbeeld", "Lindenlaan 7, 9999 ZZ LINDEDORP"], ("9999 ZZ",)),
    ]

    def test_removed_under_every_home(self):
        self.addCleanup(countries.activate, countries.DEFAULT)
        for code in countries.PACKS:
            countries.activate(code)
            for head, values in self.HEADS:
                text = "\n".join(redacted(head))
                for value in values:
                    with self.subTest(home=code, value=value):
                        self.assertNotIn(value.lower(), text.lower())


class TestDatesStayInTheResume(unittest.TestCase):
    SPANS = ["2019-09-01 2020-08-31", "2019-09-01 - 2020-08-31", "2019-09-01 – 2020-08-31",
             "2019-09-01/2020-08-31", "01/2020 - 03/2023", "01.2020 - 03.2023",
             "09/2019 – 08/2020", "2019-09 - 2020-08", "01.02.2023 - 03.04.2024",
             "06/2019 - 08/2020 07/2021 - 09/2022", "2010-2012 2013-2015 2016-2018",
             "Q1 2020 - Q3 2022", "GPA 3.8/4.0 2016-2020"]

    def test_no_packs_phone_takes_a_date_span(self):
        for code in countries.PACKS:
            pack = countries.get(code)
            for text in self.SPANS:
                with self.subTest(code=code, text=text):
                    self.assertIsNone(re.search(pack.CONTACT_PHONE, text))

    def test_a_dutch_head_leaves_the_body_dates_alone(self):
        self.addCleanup(countries.activate, countries.DEFAULT)
        for code in ("NL", "US", "DE"):
            countries.activate(code)
            body = [f"Analyst, {span}" for span in self.SPANS]
            lines = redacted(["Sanne Voorbeeld", "Lindenlaan 7, 9999 ZZ Lindedorp",
                              "+31 6 1234 5678"], body)
            with self.subTest(home=code):
                self.assertEqual(lines[-len(body):], body)


class TestEnglishPayReadsAsBefore(unittest.TestCase):
    """Readings taken on the branch's merge base (HEAD) and pinned: the
    MIXED_DECIMALS readers must not move the US, Canada, the UK or Ireland."""

    PINNED = {
        "US": {"Salary: $60,000 to $75,000 per year": (60000, 75000, "year"),
               "$60,000 tot $75,000": None,
               "Pay: $60,000 en $75,000": (60000, 75000, "year"),
               "Salary €18,50 per uur": None, "Salary: €4.000,- p/m": None,
               "Pay range EUR 60,000 - EUR 70,000": None,
               "Salary $25 per hour": (25, 25, "hour")},
        "CA": {"Salary: $60,000 to $75,000 per year": (60000, 75000, "year"),
               "$60,000 tot $75,000": None,
               "Compensation: CA$90,000 – CA$110,000": (90000, 110000, "year"),
               "Salary: €4.000 per maand": None},
        "GB": {"£40,000,- per annum": None, "Pay: £20 p/u": None,
               "Pay range EUR 60,000 - EUR 70,000": None},
        "IE": {"€45,000 per annum": (45000, 45000, "year"),
               "Salary: €60,000-€75,000": (60000, 75000, "year"),
               "€40 - €50 ph": (40, 50, "hour"),
               "€40,000 - €50,000 tot": None, "Salary €18,50 per uur": None,
               "Salary: €4.000,- p/m": None,
               "Pay range EUR 60,000 - EUR 70,000": None},
    }

    def test_pinned(self):
        for code, cases in self.PINNED.items():
            with countries.using(code):
                for text, want in cases.items():
                    with self.subTest(code=code, text=text):
                        pay = salary.extract(text)
                        got = None if pay is None else (pay.minimum, pay.maximum, pay.period)
                        self.assertEqual(got, want)


class TestAdzunaNetherlandsOnlyAtHome(unittest.TestCase):
    def test_verify_never_asks_it_for_another_home(self):
        self.addCleanup(countries.activate, countries.DEFAULT)
        entry = {"company": "Adzuna", "slug": "adzuna-nl", "kind": "adzuna_nl"}
        for code in countries.PACKS:
            if code == "NL":
                continue
            countries.activate(code)
            with mock.patch("jsa.sources.fetch") as fetch, self.subTest(home=code):
                reports = discover.verify_sources([dict(entry)])
                fetch.assert_not_called()
                self.assertIn("another country", reports[0].status)

    def test_registered_like_germanys(self):
        for table in (sources.FETCHERS, sources.URL_BUILDERS, sources.REQUIRED_FIELDS,
                      sources.CREDITS, sources.ADZUNA_COUNTRY):
            self.assertIn("adzuna_nl", table)
        self.assertEqual(discover.NATIONWIDE["adzuna_nl"], discover.NATIONWIDE["adzuna_de"])
        self.assertIn("adzuna_nl", discover.BY_TITLE)
        self.assertNotIn("?", sources.adzuna_url({"kind": "adzuna_nl"}))

    def test_a_refused_key_says_nothing_of_it(self):
        from tests.test_uk_aggregators import FAKE_ID, FAKE_KEY, FakeClient, FakeResponse
        self.addCleanup(countries.activate, countries.DEFAULT)
        countries.activate("NL")
        entry = {"company": "Adzuna", "slug": "adzuna-nl", "kind": "adzuna_nl",
                 "locations": ["Utrecht"], "titles": ["Backend Engineer"],
                 "radius_miles": 25, "app_id": FAKE_ID, "app_key": FAKE_KEY}
        for answer in (FakeResponse(401, {}), FakeResponse(429, {}), FakeResponse(500, {})):
            with mock.patch("jsa.sources._client", return_value=FakeClient([answer])), \
                    mock.patch("jsa.sources.time.sleep"):
                result = sources.fetch_adzuna(dict(entry))
            with self.subTest(status=answer.status_code):
                self.assertFalse(result.ok)
                self.assertNotIn(FAKE_KEY, result.status)
                self.assertNotIn(FAKE_ID, result.status)


class TestScannerSkipList(unittest.TestCase):
    def test_only_the_three_dutch_public_data_files(self):
        scan = _load_tool("scan_secrets")
        dutch = {n for n in scan.SKIP_PERSONAL_FILES if n.startswith("nl_")}
        self.assertEqual(dutch, {"nl_places.csv.gz", "nl_pc4.csv.gz", "nl_outline.json.gz"})
        shipped = {p.name for p in (ROOT / "jsa" / "resources" / "data" / "nl").iterdir()
                   if p.is_file()}
        self.assertEqual(shipped, dutch)


class TestDutchDataBuildCache(unittest.TestCase):
    def test_a_cached_run_asks_nothing(self):
        build = _load_tool("build_nl_data")
        with tempfile.TemporaryDirectory() as tmp:
            cache = Path(tmp)
            (cache / "nl_test_0.json").write_text(json.dumps(
                {"features": [{"properties": {}}],
                 "links": [{"rel": "next", "href": "https://example.invalid/next"}]}))
            (cache / "nl_test_1.json").write_text(json.dumps({"features": [], "links": []}))
            with mock.patch.object(build.urllib.request, "urlopen",
                                   side_effect=AssertionError("network")), \
                    mock.patch.object(build.time, "sleep") as sleep:
                got = build._pages("https://example.invalid/items", "nl_test", cache)
            self.assertEqual(len(got), 1)
            sleep.assert_not_called()
            self.assertEqual(sorted(p.name for p in cache.iterdir()),
                             ["nl_test_0.json", "nl_test_1.json"])


if __name__ == "__main__":
    unittest.main()
