"""QA for the Germany pack (ADR 0043): the resume import's privacy guard on
German contact details, Adzuna's German keys in status lines and links, and
the pack-gated pay readers staying out of every other pack. Every value here
is fictional (555 numbers, made-up keys, made-up names)."""

from __future__ import annotations

import unittest
from unittest import mock

from jsa import countries, discover, salary, sources
from jsa.resume_import import split_identity

from tests.test_uk_aggregators import FAKE_ID, FAKE_KEY, FakeClient, FakeResponse


def _redact(line: str, home: str) -> str:
    with countries.using(home):
        _, lines = split_identity(["Erika Beispiel", line, "Experience"])
    return lines[1]


def _body(line: str, home: str) -> str:
    """`line` as a line after the contact block (a bullet or a date span)."""
    with countries.using(home):
        _, lines = split_identity(["Erika Beispiel", "Experience", line])
    return lines[2]


GERMAN_PHONES = (
    "Tel.: +49 30 5550 1234",
    "Mobil: 0151 5550 1234",
    "Tel: 030/5550123",
    "+49 (0)30 5550123",
    "+49 151 55501234",
    "Telefon 030 5550 1234.",            # a sentence's full stop
    "Mobil: 0151-5550-1234",
)


class TestGermanPhonesNeverReachThePrompt(unittest.TestCase):
    def test_removed_in_a_german_home(self):
        for line in GERMAN_PHONES:
            with self.subTest(line):
                out = _redact(line, "DE")
                self.assertNotIn("5550", out, out)

    def test_removed_whatever_the_home(self):
        # A resume written in Germany, imported with another country's home.
        for home in ("US", "CA", "GB", "IE"):
            for line in GERMAN_PHONES:
                with self.subTest(home=home, line=line):
                    self.assertNotIn("5550", _redact(line, home))

    def test_removed_in_a_bullet_too(self):
        out = _body("Hotline unter 0151 5550 1234 aufgebaut", "DE")
        self.assertNotIn("5550", out, out)


class TestDateSpansAreKept(unittest.TestCase):
    SPANS = ("Analyst 01/2020-03/2023", "Analyst 01/2020 - 03/2023",
             "Analyst 01.2020 - 03.2023", "Analyst 02.2018-05.2020",
             "Analyst 01.02.2023-03.04.2024", "Analyst 10/2019 - heute",
             "Analyst 05/2019 - 08/2021", "Analyst 2019 - 2021")

    def test_in_every_home(self):
        for home in ("DE", "US", "GB", "IE", "CA"):
            for line in self.SPANS:
                with self.subTest(home=home, line=line):
                    self.assertEqual(_body(line, home), line)


class TestUsBulletsUntouched(unittest.TestCase):
    """The German patterns run on every resume; a US one's bullets keep
    their figures."""

    LINES = ("Grew revenue from $1,200,000 to $2,400,000 in 2021",
             "Cut latency 30% across 12 services (v2.0.1)",
             "Closed 0-60 day pipeline gaps for 45 accounts",
             "Jan 2019 - Mar 2021, Austin",
             "ISO 27001 audit lead, 2020 - 2022")

    def test_unchanged(self):
        for line in self.LINES:
            with self.subTest(line):
                self.assertEqual(_body(line, "US"), line)


class TestAdzunaGermanKeysStayHidden(unittest.TestCase):
    def setUp(self):
        self.addCleanup(countries.activate, countries.DEFAULT)
        countries.activate("DE")
        patcher = mock.patch("jsa.sources.time.sleep")
        patcher.start()
        self.addCleanup(patcher.stop)

    def _run(self, answers):
        entry = {"company": "Adzuna", "slug": "adzuna-de", "kind": "adzuna_de",
                 "verified": True, "locations": ["Berlin", "Leipzig"],
                 "titles": ["Backend Engineer"], "radius_miles": 30,
                 "app_id": FAKE_ID, "app_key": FAKE_KEY}
        client = FakeClient(answers)
        with mock.patch("jsa.sources._client", return_value=client):
            return sources.fetch_adzuna(entry), client

    @staticmethod
    def _item(ident):
        return {"id": ident, "title": "Backend Engineer (m/w/d)",
                "description": "Wir bauen APIs.", "created": "2026-12-01T09:00:00Z",
                "redirect_url": (f"https://www.adzuna.de/jobs/land/ad/{ident}"
                                 f"?se=x&utm_source={FAKE_ID}&v=1"),
                "company": {"display_name": "Beispiel GmbH"},
                "location": {"area": ["Deutschland", "Sachsen", "Leipzig"]}}

    def test_no_status_line_carries_a_key(self):
        cases = ([FakeResponse(401)], [FakeResponse(403)], [FakeResponse(429)],
                 [FakeResponse(500)],
                 [FakeResponse(200, {"results": [self._item("71")]}), FakeResponse(429)])
        for answers in cases:
            result, _ = self._run(answers)
            with self.subTest(status=result.status):
                self.assertNotIn(FAKE_ID, result.status)
                self.assertNotIn(FAKE_KEY, result.status)

    def test_the_stored_link_has_no_key_and_keeps_the_rest(self):
        result, client = self._run([FakeResponse(200, {"results": [self._item("72")]})])
        url = result.jobs[0]["url"]
        self.assertNotIn(FAKE_ID, url)
        self.assertNotIn(FAKE_KEY, url)
        self.assertIn("se=x", url)
        self.assertIn("v=1", url)
        # The keys go only as parameters, never in the address itself.
        self.assertNotIn(FAKE_KEY, client.calls[0]["url"])
        self.assertTrue(client.calls[0]["url"].startswith(
            "https://api.adzuna.com/v1/api/jobs/de/"))

    def test_skipped_without_a_request_in_any_other_home(self):
        entry = {"company": "Adzuna", "kind": "adzuna_de", "verified": True}
        for home in ("US", "CA", "GB", "IE"):
            countries.activate(home)
            with self.subTest(home), mock.patch("jsa.sources.fetch") as fetch:
                reports = discover.verify_sources([entry])
                fetch.assert_not_called()
                self.assertIn("another country", reports[0].status)


class TestPayReadersStayInGermany(unittest.TestCase):
    """The month, veto and European-number readers are Germany's alone."""

    TEXTS = ("Gehalt: 4.500 € pro Monat", "Salary €4,500 per month",
             "Salary: £4,500 monatlich", "Salary $4,500 mtl.",
             "Pay: €60.000 - €75.000 per year", "€20,000 budget, salary €60,000",
             "60.000 € - 75.000 € brutto pro Jahr")

    def test_no_other_pack_reads_a_month(self):
        for code in ("US", "CA", "GB", "IE"):
            for text in self.TEXTS:
                with self.subTest(code=code, text=text), countries.using(code):
                    got = salary.extract(text)
                    if got is not None:
                        self.assertNotIn(salary.MONTH_NOTE, str(salary.columns(got)))

    def test_other_packs_patterns_match_nothing_new(self):
        for code in ("US", "CA", "GB", "IE"):
            rx = salary._patterns(code)
            with self.subTest(code):
                for pattern in (rx.month_after, rx.month_before, rx.pack_veto):
                    self.assertIsNone(pattern.search("pro Monat monatlich Bonus Budget"))


if __name__ == "__main__":
    unittest.main()
