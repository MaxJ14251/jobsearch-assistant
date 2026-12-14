"""Adzuna's Australian API, through the adapter the UK's, Germany's and the
Netherlands' use (ADR 0046). No network: the responses are fictional, in the shape Adzuna
documents. Every name, figure, id and key here is made up."""

from __future__ import annotations

import os
import unittest
from unittest import mock

from jsa import countries, discover, sources

from tests.test_uk_aggregators import FAKE_ID, FAKE_KEY, FakeClient, FakeResponse


def item(ident="7100000001", area=("Australia", "South Australia", "Adelaide"), predicted="0",
         low=120000, high=140000):
    return {"id": ident, "title": "Backend Engineer",
            "description": "We build APIs in Python. $120,000 - $140,000 + super.", "created": "2026-12-01T09:00:00Z",
            "redirect_url": f"https://www.adzuna.com.au/details/{ident}?utm_source={FAKE_ID}",
            "company": {"display_name": "Example Pty Ltd"},
            "location": {"display_name": ", ".join(reversed(area)), "area": list(area)},
            "salary_min": low, "salary_max": high, "salary_is_predicted": predicted,
            "contract_time": "full_time", "category": {"label": "IT Jobs"}}


def entry(**extra):
    return {"company": "Adzuna", "slug": "adzuna-au", "kind": "adzuna_au", "verified": True,
            "locations": ["Adelaide", "Remote (Australia)"], "titles": ["Backend Engineer"],
            "radius_miles": 31, "app_id": FAKE_ID, "app_key": FAKE_KEY, **extra}


class Case(unittest.TestCase):
    def setUp(self):
        self.addCleanup(countries.activate, countries.DEFAULT)
        countries.activate("AU")
        patcher = mock.patch("jsa.sources.time.sleep")
        patcher.start()
        self.addCleanup(patcher.stop)

    def run_with(self, answers, **extra):
        client = FakeClient(answers)
        with mock.patch("jsa.sources._client", return_value=client):
            return sources.fetch_adzuna(entry(**extra)), client


class TestAdzunaAustralia(Case):
    def test_asks_the_australian_api(self):
        result, client = self.run_with([FakeResponse(200, {"results": [item()]})])
        self.assertTrue(result.ok, result.status)
        call = client.calls[0]
        self.assertEqual(call["url"], "https://api.adzuna.com/v1/api/jobs/au/search/1")
        self.assertEqual(call["params"]["distance"], 50)          # 31 miles in km
        self.assertEqual(call["params"]["where"], "Adelaide")

    def test_place_pay_and_link(self):
        result, _ = self.run_with([FakeResponse(200, {"results": [item()]})])
        job = result.jobs[0]
        self.assertEqual(job["location"], "Adelaide, Australia")
        self.assertEqual(job["dedup_in"], "AU")
        pay = job["pay"]
        self.assertEqual((pay.minimum, pay.maximum, pay.period, pay.currency),
                         (120000, 140000, "year", "AUD"))
        self.assertNotIn(FAKE_ID, job["url"])
        self.assertTrue(job["url"].startswith("https://www.adzuna.com.au/details/"))

    def test_the_most_specific_place(self):
        result, _ = self.run_with([FakeResponse(200, {"results": [
            item(area=("Australia", "New South Wales", "Sydney"))]})])
        self.assertEqual(result.jobs[0]["location"], "Sydney, Australia")

    def test_a_predicted_salary_is_never_pay(self):
        result, _ = self.run_with([FakeResponse(200, {"results": [item(predicted="1")]})])
        self.assertIsNone(result.jobs[0]["pay"])

    def test_the_key_never_shows(self):
        url_with_key = (f"https://api.adzuna.com/v1/api/jobs/au/search/1?"
                        f"app_id={FAKE_ID}&app_key={FAKE_KEY}")
        result, _ = self.run_with([RuntimeError(f"connection failed: {url_with_key}")])
        self.assertFalse(result.ok)
        self.assertNotIn(FAKE_KEY, result.status)
        self.assertNotIn(FAKE_ID, result.status)

    def test_credited_to_adzunas_australian_site(self):
        self.assertEqual(sources.CREDITS["adzuna_au"], ("Adzuna", "https://www.adzuna.com.au"))

    def test_the_uk_german_and_dutch_entries_are_unchanged(self):
        self.assertEqual(sources.CREDITS["adzuna_nl"], ("Adzuna", "https://www.adzuna.nl"))
        self.assertEqual(sources.CREDITS["adzuna_de"], ("Adzuna", "https://www.adzuna.de"))
        self.assertEqual(sources.ADZUNA_BASE, "https://api.adzuna.com/v1/api/jobs/gb/search/1")
        self.assertEqual(sources.CREDITS["adzuna"], ("Adzuna", "https://www.adzuna.co.uk"))


class TestOnlyForAnAustralianHome(unittest.TestCase):
    def test_another_country_skips_it(self):
        self.addCleanup(countries.activate, countries.DEFAULT)
        for code in ("US", "GB", "IE", "CA", "DE", "NL"):
            countries.activate(code)
            self.assertTrue(countries.source_is_elsewhere("adzuna_au"), code)
        countries.activate("AU")
        self.assertFalse(countries.source_is_elsewhere("adzuna_au"))
        self.assertTrue(countries.source_is_elsewhere("adzuna_nl"))
        self.assertTrue(countries.source_is_elsewhere("adzuna"))
        self.assertTrue(countries.source_is_elsewhere("adzuna_de"))
        self.assertEqual(countries.country_of_source("adzuna_au"), "AU")
        self.assertIn("adzuna_au", sources.WINDOWED_KINDS)

    def test_discovery_reads_the_same_keys(self):
        prefs = mock.Mock(locations=["Adelaide"], target_titles=["Backend Engineer"],
                          radius_miles=31.0)
        with mock.patch.dict(os.environ, {"ADZUNA_APP_ID": FAKE_ID, "ADZUNA_APP_KEY": FAKE_KEY}):
            got = discover._with_context({"kind": "adzuna_au"}, prefs)
        self.assertEqual((got["app_id"], got["app_key"]), (FAKE_ID, FAKE_KEY))
        self.assertEqual(got["titles"], ["Backend Engineer"])


if __name__ == "__main__":
    unittest.main()
