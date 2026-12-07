"""Discovery and rescore with and without `also_countries` (country switch
plan, step 5), on a fictional board mixing US and Canadian postings.

tests/fixtures/country_switch_before.json is what the code on main before
this plan stored for the same board (generated 2026-12-06 by running this
fixture against that code): with no opt-in, nothing may move.
"""

import copy
import json
import sqlite3
import unittest
from pathlib import Path

from jsa import countries, db, discover
from jsa.config import Preferences

from tests import country_fixture as fx

BEFORE = json.loads((Path(__file__).parent / "fixtures" /
                     "country_switch_before.json").read_text(encoding="utf-8"))


def as_json(rows):
    return json.loads(json.dumps(rows))


def opted_in():
    profile = copy.deepcopy(fx.PROFILE)
    profile["job_search_preferences"]["also_countries"] = ["CA"]
    return profile


class Case(unittest.TestCase):
    def setUp(self):
        self.addCleanup(countries.activate, countries.DEFAULT)
        self.dir, clean = fx.scratch()
        self.addCleanup(clean)
        self.path = self.dir / "t.db"

    def country(self, ext):
        con = sqlite3.connect(self.path)
        try:
            return con.execute("SELECT country FROM jobs WHERE external_id = ?",
                               (ext,)).fetchone()[0]
        finally:
            con.close()


class TestNoOptIn(Case):
    def test_keeps_and_scores_exactly_as_before(self):
        fx.run_discover(self.path, fx.PROFILE)
        self.assertEqual(as_json(fx.stored(self.path)), BEFORE)

    def test_an_empty_list_is_the_same(self):
        profile = copy.deepcopy(fx.PROFILE)
        profile["job_search_preferences"]["also_countries"] = []
        fx.run_discover(self.path, profile)
        self.assertEqual(as_json(fx.stored(self.path)), BEFORE)

    def test_rescore_changes_nothing(self):
        fx.run_discover(self.path, fx.PROFILE)
        con = db.connect(self.path)
        try:
            report = discover.rescore(con, Preferences.from_profile(fx.PROFILE))
            con.commit()
        finally:
            con.close()
        self.assertEqual(report.changed, 0)
        self.assertEqual(as_json(fx.stored(self.path)), BEFORE)


class TestOptedIn(Case):
    def setUp(self):
        super().setUp()
        fx.run_discover(self.path, opted_in())
        self.rows = fx.stored(self.path)

    def test_canadian_postings_are_kept(self):
        self.assertTrue({"a2", "a4", "a7", "a9"} <= set(self.rows))
        for ext in ("a2", "a4", "a7", "a9"):
            self.assertEqual(self.country(ext), "CA", ext)

    def test_the_rest_is_as_before(self):
        # Calgary (a4) was kept before as a town the US could not place; now
        # it is read as Canada's (owner's decision 6). Nothing else moves.
        for ext, row in BEFORE.items():
            if ext == "a4":
                continue
            self.assertEqual(as_json(self.rows[ext]) if ext in self.rows else None,
                             row, ext)
        self.assertNotIn("a1", self.rows)          # under the floor, as before

    def test_a_bare_dollar_is_canadian_and_never_meets_the_floor(self):
        score, reasons, currency = self.rows["a2"]
        self.assertEqual(currency, "CAD")           # 115k CAD, under a 125k floor
        self.assertGreater(score, 0)
        self.assertFalse(any(r.startswith("rejected") for r in reasons))
        self.assertIn("pays 95,000-115,000 CAD/yr (another currency: scored neutral, "
                      "not compared with your floor)", reasons)

    def test_a_stated_usd_stays_usd(self):
        self.assertEqual(self.rows["a4"][2], "USD")

    def test_the_location_is_worded_for_canada_with_no_distance(self):
        self.assertIn("in Canada, where you have no home: location scored neutral",
                      self.rows["a2"][1])
        self.assertTrue(any(r.startswith("remote role in Canada") for r in self.rows["a7"][1]))
        for _, reasons, _ in self.rows.values():
            self.assertFalse(any("away" in r or "outside" in r for r in reasons))

    def keys(self):
        con = sqlite3.connect(self.path)
        try:
            return dict(con.execute("SELECT external_id, dedup_key FROM jobs"))
        finally:
            con.close()

    def test_canadas_copies_fold_apart_from_the_us_card(self):
        keys = self.keys()
        self.assertTrue(keys["a2"].endswith(" @CA"))
        self.assertEqual(keys["a2"], keys["a7"])
        self.assertFalse(keys["a3"].endswith(" @CA"))
        self.assertEqual(keys["a3"], keys["a2"].split(" @")[0])

    def test_an_upgrade_keeps_the_mark_and_rescore_without_the_opt_in_drops_it(self):
        before = self.keys()
        db.upgrade(self.path)
        self.assertEqual(self.keys(), before)
        con = db.connect(self.path)
        try:
            discover.rescore(con, Preferences.from_profile(fx.PROFILE))
            con.commit()
        finally:
            con.close()
        self.assertFalse(any(" @" in k for k in self.keys().values()))

    def test_rescore_is_stable(self):
        con = db.connect(self.path)
        try:
            report = discover.rescore(con, Preferences.from_profile(opted_in()))
            con.commit()
        finally:
            con.close()
        self.assertEqual(report.changed, 0)
        self.assertEqual(fx.stored(self.path), self.rows)

    def test_rescore_without_the_opt_in_scores_them_as_abroad_again(self):
        con = db.connect(self.path)
        try:
            discover.rescore(con, Preferences.from_profile(fx.PROFILE))
            con.commit()
        finally:
            con.close()
        rows = fx.stored(self.path)
        self.assertEqual(rows["a2"][0], 0.0)
        for ext, row in BEFORE.items():
            self.assertEqual(as_json(rows[ext]), row, ext)


class TestFrenchTitles(unittest.TestCase):
    def test_a_french_title_is_read_in_canadas_pack(self):
        from jsa.scoring import score_job
        prefs = Preferences.from_profile({"job_search_preferences": {
            "target_titles": ["Graphic Designer"], "locations": ["Remote"],
            "also_countries": ["CA"]}})
        job = {"title": "Graphiste", "location": "Montréal, QC", "remote": "onsite",
               "description": ""}
        at_home, _ = score_job(dict(job), prefs)
        there, reasons = score_job(dict(job), prefs, country="CA")
        self.assertEqual(at_home, 0.0)
        self.assertIn("title matches 'Graphic Designer' (100%)", reasons)
        self.assertGreater(there, 0.0)
        self.assertIs(countries.active(), countries.get("US"))


if __name__ == "__main__":
    unittest.main()
