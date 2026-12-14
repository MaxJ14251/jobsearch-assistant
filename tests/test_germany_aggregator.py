"""Adzuna's German API, through the adapter the UK's uses (ADR 0044,
decision 12). No network: the responses are fictional, in the shape Adzuna
documents. Every name, figure, id and key here is made up."""

from __future__ import annotations

import os
import unittest
from unittest import mock

from jsa import countries, discover, sources

from tests.test_uk_aggregators import FAKE_ID, FAKE_KEY, FakeClient, FakeResponse


def item(ident="7100000001", area=("Deutschland", "Berlin", "Berlin"), predicted="0",
         low=60000, high=75000):
    return {"id": ident, "title": "Backend Engineer (m/w/d)",
            "description": "Wir bauen APIs in Python.", "created": "2026-12-01T09:00:00Z",
            "redirect_url": f"https://www.adzuna.de/jobs/land/ad/{ident}?utm_source={FAKE_ID}",
            "company": {"display_name": "Beispiel GmbH"},
            "location": {"display_name": ", ".join(reversed(area)), "area": list(area)},
            "salary_min": low, "salary_max": high, "salary_is_predicted": predicted,
            "contract_time": "full_time", "category": {"label": "IT-Jobs"}}


def entry(**extra):
    return {"company": "Adzuna", "slug": "adzuna-de", "kind": "adzuna_de", "verified": True,
            "locations": ["Berlin", "Remote (Germany)"], "titles": ["Backend Engineer"],
            "radius_miles": 31, "app_id": FAKE_ID, "app_key": FAKE_KEY, **extra}


class Case(unittest.TestCase):
    def setUp(self):
        self.addCleanup(countries.activate, countries.DEFAULT)
        countries.activate("DE")
        patcher = mock.patch("jsa.sources.time.sleep")
        patcher.start()
        self.addCleanup(patcher.stop)

    def run_with(self, answers, **extra):
        client = FakeClient(answers)
        with mock.patch("jsa.sources._client", return_value=client):
            return sources.fetch_adzuna(entry(**extra)), client


class TestAdzunaGermany(Case):
    def test_asks_the_german_api(self):
        result, client = self.run_with([FakeResponse(200, {"results": [item()]})])
        self.assertTrue(result.ok, result.status)
        call = client.calls[0]
        self.assertEqual(call["url"], "https://api.adzuna.com/v1/api/jobs/de/search/1")
        self.assertEqual(call["params"]["distance"], 50)          # 31 miles in km
        self.assertEqual(call["params"]["where"], "Berlin")

    def test_place_pay_and_link(self):
        result, _ = self.run_with([FakeResponse(200, {"results": [item()]})])
        job = result.jobs[0]
        self.assertEqual(job["location"], "Berlin, Germany")
        self.assertEqual(job["dedup_in"], "DE")
        pay = job["pay"]
        self.assertEqual((pay.minimum, pay.maximum, pay.period, pay.currency),
                         (60000, 75000, "year", "EUR"))
        self.assertNotIn(FAKE_ID, job["url"])
        self.assertTrue(job["url"].startswith("https://www.adzuna.de/jobs/land/ad/"))

    def test_the_most_specific_place(self):
        result, _ = self.run_with([FakeResponse(200, {"results": [
            item(area=("Deutschland", "Bayern", "München"))]})])
        self.assertEqual(result.jobs[0]["location"], "München, Germany")

    def test_a_predicted_salary_is_never_pay(self):
        result, _ = self.run_with([FakeResponse(200, {"results": [item(predicted="1")]})])
        self.assertIsNone(result.jobs[0]["pay"])

    def test_the_key_never_shows(self):
        url_with_key = (f"https://api.adzuna.com/v1/api/jobs/de/search/1?"
                        f"app_id={FAKE_ID}&app_key={FAKE_KEY}")
        result, _ = self.run_with([RuntimeError(f"connection failed: {url_with_key}")])
        self.assertFalse(result.ok)
        self.assertNotIn(FAKE_KEY, result.status)
        self.assertNotIn(FAKE_ID, result.status)

    def test_credited_to_adzunas_german_site(self):
        self.assertEqual(sources.CREDITS["adzuna_de"], ("Adzuna", "https://www.adzuna.de"))

    def test_the_uk_entry_is_unchanged(self):
        self.assertEqual(sources.ADZUNA_BASE, "https://api.adzuna.com/v1/api/jobs/gb/search/1")
        self.assertEqual(sources.CREDITS["adzuna"], ("Adzuna", "https://www.adzuna.co.uk"))


class TestOnlyForAGermanHome(unittest.TestCase):
    def test_another_country_skips_it(self):
        self.addCleanup(countries.activate, countries.DEFAULT)
        for code in ("US", "GB", "IE", "CA"):
            countries.activate(code)
            self.assertTrue(countries.source_is_elsewhere("adzuna_de"), code)
        countries.activate("DE")
        self.assertFalse(countries.source_is_elsewhere("adzuna_de"))
        self.assertTrue(countries.source_is_elsewhere("adzuna"))
        self.assertEqual(countries.country_of_source("adzuna_de"), "DE")
        self.assertIn("adzuna_de", sources.WINDOWED_KINDS)

    def test_discovery_reads_the_same_keys(self):
        prefs = mock.Mock(locations=["Berlin"], target_titles=["Backend Engineer"],
                          radius_miles=31.0)
        with mock.patch.dict(os.environ, {"ADZUNA_APP_ID": FAKE_ID, "ADZUNA_APP_KEY": FAKE_KEY}):
            got = discover._with_context({"kind": "adzuna_de"}, prefs)
        self.assertEqual((got["app_id"], got["app_key"]), (FAKE_ID, FAKE_KEY))
        self.assertEqual(got["titles"], ["Backend Engineer"])


if __name__ == "__main__":
    unittest.main()
