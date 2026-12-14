"""The Irish pack (ADR 0042): places, which country a posting is in, pay,
forms and employers.

The location strings in tests/fixtures/ie_locations.json are public employer
location strings, read from the boards' own APIs on 2026-12-13 with main's
decision for each. Pay texts are fictional, in the measured shapes.
"""

import json
import unittest
from pathlib import Path

from jsa import countries, places, where

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "ie_locations.json"


def profile(**prefs):
    return {"job_search_preferences": {"target_titles": ["Support Engineer"],
                                       "locations": ["Galway"],
                                       "country": "IE", **prefs}}


class InIreland(unittest.TestCase):
    def setUp(self):
        self.addCleanup(countries.activate, countries.DEFAULT)
        countries.activate("IE")


class TestThePack(unittest.TestCase):
    def test_registered(self):
        pack = countries.get("ie")
        self.assertEqual((pack.CODE, pack.NAME, pack.CURRENCY), ("IE", "Ireland", "EUR"))
        self.assertEqual(len(pack.STATES), 26)
        self.assertEqual(pack.AUTHORIZED_KEY, "authorized_to_work_ie")

    def test_the_shipped_places_load(self):
        self.assertTrue(countries.get("IE").PLACES_FILE.is_file())
        self.assertTrue(countries.get("IE").OUTLINE_FILE.is_file())
        self.assertGreater(len(places._places_of("IE")[0]), 800)


class TestPlaces(InIreland):
    def test_the_measured_shapes(self):
        for text, want in [
                ("Dublin", ["Dublin, D"]),
                ("Dublin, Ireland", ["Dublin, D"]),
                ("Dublin, IE", ["Dublin, D"]),
                ("Dublin, Dublin, Ireland", ["Dublin, D"]),
                ("Ireland - Dublin", ["Dublin, D"]),
                ("Cork, Ireland", ["Cork, CO"]),
                ("Galway", ["Galway, G"]),
                ("Limerick, Co. Limerick", ["Limerick, LK"]),
                ("Mallow, County Cork", ["Mallow, CO"]),
                ("Dublin 2", ["Dublin, D"]),
                ("Dublin 6W, Ireland", ["Dublin, D"]),
                ("D02", ["Dublin, D"]),
                ("Dún Laoghaire", ["Dublin, D"]),
                ("Dun Laoghaire, Ireland", ["Dublin, D"])]:
            with self.subTest(text):
                self.assertEqual([str(p) for p in places.parse(text).places], want)

    def test_accents_fold(self):
        self.assertEqual(places.resolve("An Spideal"), places.resolve("An Spidéal"))
        self.assertIsNotNone(places.resolve("An Spidéal"))

    def test_a_county_alone_is_its_town_when_they_share_a_name(self):
        self.assertEqual(str(places.resolve("Wexford")), "Wexford, WX")
        self.assertIsNone(places.resolve("Kerry"))          # no town of that name

    def test_the_country_alone_is_no_place(self):
        for text in ("Ireland", "Remote - Ireland", "Northern Ireland"):
            with self.subTest(text):
                self.assertEqual(places.parse(text).places, [])

    def test_a_home_is_a_town_not_an_eircode(self):
        self.assertEqual(str(places.origin("Galway")), "Galway, G")
        self.assertIsNone(places.origin("H91 ABCD"))       # Eircodes are not shipped


class TestScoring(InIreland):
    def test_home_and_abroad(self):
        from jsa import scoring
        for loc in ("Austin, TX", "Remote (US)", "Toronto, ON", "London, UK",
                    "Belfast, Northern Ireland", "Berlin, Germany", "Remote - UK"):
            with self.subTest(loc):
                self.assertTrue(scoring.outside_home_country(loc))
        for loc in ("Dublin", "Remote - Ireland", "Cork, Ireland", "UK & Ireland",
                    "EMEA", "Remote - Europe", "Dublin, IE"):
            with self.subTest(loc):
                self.assertFalse(scoring.outside_home_country(loc))

    def test_reasons_are_in_kilometres_and_name_ireland(self):
        from jsa import scoring
        from jsa.config import Preferences
        prefs = Preferences.from_profile(profile(home_location="Dublin", radius=50))
        score, why = scoring.location_score("Naas", "onsite", prefs)
        self.assertEqual(score, 1.0)
        self.assertRegex(why, r"^\d+ km away, inside your 50-km radius")
        self.assertEqual(scoring.location_score("Austin, TX", "onsite", prefs),
                         (0.0, "location 'Austin, TX' is outside Ireland"))


class TestWhereAPostingIs(unittest.TestCase):
    def test_irish_shapes(self):
        for loc in ("Dublin", "Dublin, Ireland", "Dublin, IE", "Cork, Ireland",
                    "Remote - Ireland", "Ireland", "Dublin 2", "Limerick",
                    "Hybrid - Dublin, Ireland"):
            with self.subTest(loc):
                self.assertEqual(where.posting_countries(loc), frozenset({"IE"}))

    def test_not_ireland(self):
        for loc, want in [("Dublin, CA", {"US"}), ("Dublin, OH", set()),
                          ("Belfast", {"GB"}), ("Northern Ireland", {"GB"}),
                          ("Belfast, Northern Ireland", {"GB"}),
                          ("Galway", {"US"})]:
            with self.subTest(loc):
                self.assertEqual(where.posting_countries(loc), frozenset(want))

    def test_northern_ireland_written_short_is_not_ireland(self):
        for loc in ("Belfast, N. Ireland", "N Ireland", "Northern-Ireland", "Derry, N.Ireland"):
            with self.subTest(loc):
                self.assertNotIn("IE", where.posting_countries(loc))

    def test_both(self):
        self.assertEqual(where.posting_countries("UK & Ireland"), frozenset({"GB", "IE"}))
        self.assertEqual(where.posting_countries("London, UK; Dublin, Ireland"),
                         frozenset({"GB", "IE"}))

    def test_live_location_shapes(self):
        """Every measured string that names Ireland or an Irish LARGE_CITIES
        town is decided with IE among its codes, and none loses a code main
        gave it (plan Done-when 5)."""
        rows = json.loads(FIXTURE.read_text(encoding="utf-8"))
        self.assertGreaterEqual(len(rows), 50)
        large = countries.get("IE").LARGE_CITIES
        for row in rows:
            loc, before = row["location"], set(row["main"])
            now = where.posting_countries(loc)
            with self.subTest(loc):
                self.assertTrue(before <= now, f"lost {before - now}")
                folded = places.fold(loc)
                names_ireland = ("ireland" in folded.replace("northern ireland", "")
                                 or any(where._bare(p) in large
                                        for p in places.SPLIT.split(loc) if p.strip()))
                if names_ireland:
                    self.assertIn("IE", now)


class TestPay(InIreland):
    def test_euros_in_the_measured_shapes(self):
        from jsa import salary
        for text, want in [
                ("Salary: €55,000 - €65,000 per annum", (55000, 65000, "year")),
                ("€55,000 - €65,000 per annum", (55000, 65000, "year")),
                ("Salary €40k - €50k plus benefits", (40000, 50000, "year")),
                ("€40k - €50k p.a.", (40000, 50000, "year")),
                ("€40 - €50 ph", (40, 50, "hour")),
                ("Contract rate €40 - €50 ph, 6 months", (40, 50, "hour"))]:
            with self.subTest(text):
                pay = salary.extract(text)
                self.assertIsNotNone(pay)
                self.assertEqual((pay.minimum, pay.maximum, pay.period), want)
                self.assertEqual(pay.currency, "EUR")

    def test_dollars_stay_dollars(self):
        from jsa import salary
        pay = salary.extract("Salary: $120,000 USD")
        self.assertTrue(pay is None or pay.currency == "USD")
        pay = salary.extract("Pay range: €70,000 - €90,000 in Dublin; "
                             "$120,000 - $150,000 USD in New York.")
        self.assertEqual((pay.minimum, pay.currency), (70000, "EUR"))

    def test_a_day_rate_is_not_read(self):
        from jsa import salary
        self.assertIsNone(salary.extract("€450 per day"))
        self.assertIsNone(salary.extract("Day rate: €450 per day"))

    def test_a_phd_after_a_figure_is_no_hour(self):
        from jsa import salary
        self.assertIsNone(salary.extract("€40 - €50 Ph.D. stipend top-up"))

    def test_ph_is_read_only_in_ireland(self):
        from jsa import salary
        for code in ("US", "GB", "CA"):
            with self.subTest(code), countries.using(code):
                sym = countries.get(code).CURRENCY_SYMBOL
                self.assertIsNone(salary.extract(f"{sym}40 - {sym}50 ph"))


class TestSetupAndForms(InIreland):
    def test_the_right_to_work_question(self):
        from jsa import answers
        facts = answers.fact_answers(profile(), {})
        self.assertEqual(facts[0].question, "Do you have the right to work in Ireland?")

    def test_a_job_in_ireland_asks_irelands_question_from_its_own_key(self):
        from jsa import answers
        countries.activate("US")
        job = {"country": "IE"}

        def us_profile(**extra):
            return {"job_search_preferences": {
                "target_titles": ["Support Engineer"], "locations": ["Austin, TX"],
                "country": "US", "also_countries": ["IE"], "work_authorization": "Yes",
                "needs_visa_sponsorship": False, **extra}}

        for extra, want in [({"authorized_to_work_ie": True}, "Yes"),
                            ({"authorized_to_work_ie": False}, "No")]:
            with self.subTest(extra):
                auth = answers.fact_answers(us_profile(**extra), job)[0]
                self.assertEqual(auth.question, "Do you have the right to work in Ireland?")
                self.assertEqual((auth.body, auth.source), (want, "profile"))
        # Nothing else answers it: not the home answer, not another country's key.
        for extra in ({}, {"authorized_to_work_gb": True}, {"authorized_to_work_ca": True}):
            with self.subTest(extra):
                auth = answers.fact_answers(us_profile(**extra), job)[0]
                self.assertEqual(auth.source, "undecided")
                self.assertIn("authorized_to_work_ie", auth.body)

    def test_setup_keeps_a_town_home(self):
        from jsa import setup
        prefs, errors = setup.validate({"target_titles": "Support Engineer", "remote": "1",
                                        "home": "Galway"})
        self.assertEqual(errors, {})
        self.assertIn("Remote (Ireland)", prefs["locations"])
        self.assertEqual(prefs["radius"], 50)

    def test_no_role_education_line(self):
        from jsa import roles
        self.assertFalse(roles.available())


class TestEmployers(InIreland):
    def test_ireland_ships_its_own_employers(self):
        from jsa import config
        self.assertEqual(config.companies_path().name, "companies_ie.yaml")
        entries = config.load_sources(countries.get("IE").SEED_COMPANIES)
        enabled = [e for e in entries if e.get("enabled", True)]
        self.assertEqual(len(enabled), 4)
        self.assertTrue(all(e["verified"] and e["kind"] in ("greenhouse", "lever", "ashby")
                            for e in enabled))
        self.assertEqual(len(entries), 16)


class TestMap(InIreland):
    def test_the_national_map_draws_ireland(self):
        from jsa import mapview
        rows = [{"job_id": i, "title": "x", "location": loc, "remote": "onsite"}
                for i, loc in enumerate(["Galway", "Dublin", "Cork, Ireland"], 1)]
        view = mapview.national(rows)
        self.assertEqual(view.kind, "national")
        x = {b.place: b.x for b in view.bubbles}
        y = {b.place: b.y for b in view.bubbles}
        self.assertLess(x["Galway"], x["Dublin"])
        self.assertLess(y["Dublin"], y["Cork"])


if __name__ == "__main__":
    unittest.main()


class TestAPostingInAFollowedCountryAndAnUnfollowedOne(unittest.TestCase):
    """Red-team, 2026-12-13: a UK board's "Dublin, Ireland; London, England"
    was GB alone before the Irish pack and is GB and IE with it. A US profile
    following CA and GB (not IE) must still read it in the UK, in the UK's
    view, not at home: a country nobody follows does not count."""

    def prefs(self, also):
        from jsa.config import Preferences
        return Preferences.from_profile({"job_search_preferences": {
            "target_titles": ["Support Engineer"], "locations": ["Austin, TX"],
            "also_countries": also}})

    def test_read_in_the_followed_country(self):
        self.assertEqual(where.followed_elsewhere("GB IE", self.prefs(["CA", "GB"])), "GB")
        # Unchanged: in two followed countries, or at home too, it is home's.
        self.assertIsNone(where.followed_elsewhere("GB IE", self.prefs(["GB", "IE"])))
        self.assertIsNone(where.followed_elsewhere("IE US", self.prefs(["CA", "GB"])))
        self.assertIsNone(where.followed_elsewhere("CA GB", self.prefs(["CA", "GB"])))
        self.assertEqual(where.followed_elsewhere("GB", self.prefs(["CA", "GB"])), "GB")
        self.assertIsNone(where.followed_elsewhere("IE", self.prefs(["CA", "GB"])))

    def test_the_views_agree(self):
        import sqlite3
        con = sqlite3.connect(":memory:")
        self.addCleanup(con.close)
        con.execute("CREATE TABLE jobs (id INTEGER, country TEXT, dedup_key TEXT, "
                    "archived_at TEXT, closed_at TEXT)")
        rows = [(1, "US"), (2, "GB"), (3, "GB IE"), (4, "CA GB"), (5, "IE"), (6, "IE US"),
                (7, None), (8, "CA US")]
        con.executemany("INSERT INTO jobs VALUES (?, ?, ?, NULL, NULL)",
                        [(i, c, str(i)) for i, c in rows])

        def view(code):
            clause, params = where.view_clause(code, ["CA", "GB"], alias="m", home="US")
            return {r[0] for r in con.execute(
                f"SELECT id FROM jobs m WHERE {clause} ORDER BY id", params)}

        self.assertEqual(view(None), {1, 4, 5, 6, 7, 8})
        self.assertEqual(view("GB"), {2, 3, 4})
        self.assertEqual(view("CA"), {4, 8})


class TestContactPatterns(unittest.TestCase):
    def test_a_date_span_is_not_a_phone_number(self):
        import re
        pack = countries.get("IE")
        self.assertIsNone(re.search(pack.CONTACT_PHONE, "Analyst 01.02.2023-03.04.2024"))
        for number in ("087 555 0142", "+353 87 555 0142", "01 555 0142", "(01) 555 0142"):
            with self.subTest(number):
                self.assertRegex(number, pack.CONTACT_PHONE)
