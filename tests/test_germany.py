"""The German pack (ADR 0044): places, which country a posting is in,
titles, language, forms and employers. Pay is in tests/test_germany_pay.py.

The location strings in tests/fixtures/de_locations.json are public employer
location strings, read from the boards' own APIs on 2026-12-13 with main's
decision for each. Every other text here is fictional.
"""

import json
import re
import unittest
from pathlib import Path

from jsa import countries, places, where

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "de_locations.json"


def profile(**prefs):
    return {"job_search_preferences": {"target_titles": ["Software Developer"],
                                       "locations": ["München"],
                                       "country": "DE", **prefs}}


class InGermany(unittest.TestCase):
    def setUp(self):
        self.addCleanup(countries.activate, countries.DEFAULT)
        countries.activate("DE")


class TestThePack(unittest.TestCase):
    def test_registered(self):
        pack = countries.get("de")
        self.assertEqual((pack.CODE, pack.NAME, pack.CURRENCY), ("DE", "Germany", "EUR"))
        self.assertEqual(len(pack.STATES), 16)
        self.assertEqual(pack.AUTHORIZED_KEY, "authorized_to_work_de")

    def test_the_shipped_places_load(self):
        self.assertTrue(countries.get("DE").PLACES_FILE.is_file())
        self.assertTrue(countries.get("DE").OUTLINE_FILE.is_file())
        self.assertGreater(len(places._places_of("DE")[0]), 10_000)


class TestPlaces(InGermany):
    def test_one_city_many_names(self):
        munich = places.resolve("München")
        self.assertEqual(str(munich), "München, BY")
        for name in ("Muenchen", "Munchen", "Munich", "munich"):
            with self.subTest(name):
                self.assertEqual(places.resolve(name), munich)
        self.assertEqual(places.resolve("Cologne"), places.resolve("Köln"))
        giessen = places.resolve("Gießen")
        self.assertIsNotNone(giessen)
        other = places.resolve("Giessen")
        self.assertEqual((other.state, other.lat, other.lon), (giessen.state, giessen.lat, giessen.lon))

    def test_the_two_frankfurts(self):
        self.assertEqual(str(places.resolve("Frankfurt")), "Frankfurt am Main, HE")
        self.assertEqual(str(places.resolve("Frankfurt am Main")), "Frankfurt am Main, HE")
        self.assertEqual(str(places.resolve("Frankfurt (Oder)")), "Frankfurt (Oder), BB")
        self.assertEqual([str(p) for p in places.parse("Frankfurt (Oder)").places],
                         ["Frankfurt (Oder), BB"])

    def test_the_measured_shapes(self):
        for text, want in [
                ("Berlin", ["Berlin, BE"]),
                ("Berlin, Germany", ["Berlin, BE"]),
                ("Berlin, Berlin, Germany", ["Berlin, BE"]),
                ("Berlin, DE", ["Berlin, BE"]),
                ("Munich, Bavaria, Germany", ["München, BY"]),
                ("München, Bayern", ["München, BY"]),
                ("Hamburg, Germany", ["Hamburg, HH"]),
                ("Stuttgart", ["Stuttgart, BW"]),
                ("Düsseldorf", ["Düsseldorf, NW"]),
                ("Hamburg, Berlin", ["Hamburg, HH", "Berlin, BE"])]:
            with self.subTest(text):
                self.assertEqual([str(p) for p in places.parse(text).places], want)

    def test_the_country_alone_is_no_place(self):
        for text in ("Germany", "Remote - Germany", "Deutschland"):
            with self.subTest(text):
                self.assertEqual(places.parse(text).places, [])

    def test_a_home_is_a_town_not_a_postcode(self):
        self.assertEqual(str(places.origin("Leipzig")), "Leipzig, SN")
        self.assertIsNone(places.origin("04109"))          # no PLZ data shipped


class TestLargeCities(unittest.TestCase):
    def test_no_other_pack_claims_one_alone(self):
        """The removal rule of plan step 3, run on the code as it is: no
        other pack claims any of Germany's large cities written alone."""
        for name in sorted(countries.get("DE").LARGE_CITIES):
            with self.subTest(name):
                others = {c for c in countries.PACKS if c != "DE" and where._claims(c, name)}
                self.assertEqual(others, set())

    def test_none_is_another_packs_large_city_or_alias(self):
        large = countries.get("DE").LARGE_CITIES
        for code, pack in countries.PACKS.items():
            if code != "DE":
                with self.subTest(code):
                    self.assertFalse(large & set(getattr(pack, "LARGE_CITIES", None) or ()))
                    self.assertFalse(large & set(pack.PLACE_ALIASES))

    def test_germany_places_each(self):
        with countries.using("DE"):
            for name in sorted(countries.get("DE").LARGE_CITIES):
                with self.subTest(name):
                    self.assertTrue(places.parse(name).places)

    def test_pinned(self):
        large = countries.get("DE").LARGE_CITIES
        for name in ("berlin", "munchen", "hamburg", "koln", "frankfurt am main",
                     "stuttgart", "dusseldorf", "munich"):
            self.assertIn(name, large)
        for name in ("karlsruhe", "nurnberg", "nuremberg"):
            self.assertNotIn(name, large)


class TestScoring(InGermany):
    def test_home_and_abroad(self):
        from jsa import scoring
        for loc in ("Austin, TX", "Remote (US)", "Toronto, ON", "London, UK",
                    "Dublin, Ireland", "Vienna, Austria", "Zürich, Switzerland",
                    "Wilmington, Delaware"):
            with self.subTest(loc):
                self.assertTrue(scoring.outside_home_country(loc))
        for loc in ("Berlin", "Remote - Germany", "München, Bayern", "Berlin, DE",
                    "EMEA", "Remote - Europe", "DACH"):
            with self.subTest(loc):
                self.assertFalse(scoring.outside_home_country(loc))

    def test_reasons_are_in_kilometres_and_name_germany(self):
        from jsa import scoring
        from jsa.config import Preferences
        prefs = Preferences.from_profile(profile(home_location="München", radius=50))
        score, why = scoring.location_score("Freising", "onsite", prefs)
        self.assertEqual(score, 1.0)
        self.assertRegex(why, r"^\d+ km away, inside your 50-km radius")
        self.assertEqual(scoring.location_score("Austin, TX", "onsite", prefs),
                         (0.0, "location 'Austin, TX' is outside Germany"))


class TestWhereAPostingIs(unittest.TestCase):
    def test_german_shapes(self):
        for loc in ("Berlin", "Berlin, Germany", "Berlin, DE", "Munich", "München",
                    "Remote - Germany", "Germany", "Frankfurt", "Hamburg, Berlin",
                    "Hybrid - Berlin, Germany", "Munich, Bavaria", "Deutschland"):
            with self.subTest(loc):
                self.assertEqual(where.posting_countries(loc), frozenset({"DE"}))

    def test_not_germany(self):
        for loc, want in [("Wilmington, DE", {"US"}), ("Hamburg, NY", {"US"}),
                          ("Hanover, NH", {"US"}), ("Karlsruhe", {"US"}),
                          ("Nuremberg", {"US"}), ("Berlin, CT", set())]:
            with self.subTest(loc):
                self.assertEqual(where.posting_countries(loc), frozenset(want))

    def test_live_location_shapes(self):
        """Every measured string that names Germany, a German state or a
        German LARGE_CITIES city has DE among its codes, and none loses a
        code main gave it, except the US on strings whose only US claim is
        German towns (rule C; plan Done-when 4)."""
        rows = json.loads(FIXTURE.read_text(encoding="utf-8"))
        self.assertGreaterEqual(len(rows), 100)
        pack = countries.get("DE")
        signal = re.compile(pack.CLAIM_SIGNAL, re.I)
        # Rule C's measured string ("Remote; Frankfurt am Main; ...;
        # Karlsruhe") is no longer on the boards; it is pinned in test_where.
        rule_c: set = set()
        for row in rows:
            loc, before = row["location"], set(row["main"])
            now = where.posting_countries(loc)
            with self.subTest(loc):
                lost = before - now
                self.assertFalse(lost - ({"US"} if loc in rule_c else set()),
                                 f"lost {lost}")
                with countries.using("DE"):
                    names_germany = (signal.search(places.fold(loc)) or any(
                        where._bare(p) in pack.LARGE_CITIES
                        for p in places.SPLIT.split(loc) if p.strip()))
                if names_germany:
                    self.assertIn("DE", now)
        decided = {r["location"]: where.posting_countries(r["location"]) for r in rows}
        self.assertEqual(decided.get("Karlsruhe"), frozenset({"US"}))
        self.assertEqual(decided.get("Nuremberg"), frozenset({"US"}))


class TestTitles(InGermany):
    def test_a_gender_marker_is_read_past(self):
        from jsa import scoring
        for title in ("Senior Software Engineer (m/w/d)", "Senior Software Engineer (w/m/d)",
                      "Senior Software Engineer (m/f/d)", "Senior Software Engineer (d/m/w)",
                      "Senior Software Engineer (all genders)",
                      "Senior Software Engineer (gn)", "Senior Software Engineer (M/W/X)"):
            with self.subTest(title):
                self.assertEqual(scoring.scoring_title(title), "Senior Software Engineer")

    def test_scores_like_the_plain_title(self):
        from jsa import scoring
        from jsa.config import Preferences
        prefs = Preferences.from_profile(profile(target_titles=["Software Engineer"]))
        job = {"location": "Berlin", "remote": "onsite", "description": "Python."}
        plain = scoring.score_job({**job, "title": "Software Engineer"}, prefs)
        marked = scoring.score_job({**job, "title": "Software Engineer (m/w/d)"}, prefs)
        self.assertEqual(plain[0], marked[0])

    def test_german_job_words_meet_an_english_target(self):
        from jsa import scoring
        self.assertEqual(scoring.scoring_title("Softwareentwickler (w/m/d)"),
                         "software developer")
        self.assertGreater(scoring.title_score(scoring.scoring_title(
            "Softwareentwickler (w/m/d)"), ["Software Developer"])[0], 0.5)
        self.assertEqual(scoring.scoring_title("Werkstudent Datenanalyst (m/w/d)"),
                         "working student data analyst")

    def test_an_english_title_is_left_alone(self):
        from jsa import scoring
        self.assertEqual(scoring.scoring_title("Support Engineer"), "Support Engineer")

    def test_other_packs_do_not_read_past_markers(self):
        from jsa import scoring
        with countries.using("US"):
            self.assertEqual(scoring.scoring_title("Engineer (m/w/d)"), "Engineer (m/w/d)")


GERMAN = ("Wir suchen dich für unser Team in Berlin. Du arbeitest mit uns an der "
          "Plattform und bist für die Qualität der Software verantwortlich. Wir bieten "
          "dir ein Gehalt, das zu dir passt, und eine Kultur, die auf Vertrauen setzt. "
          "Bei uns sind alle willkommen.")
ENGLISH = ("We are looking for an engineer to join our team in Berlin. You will work "
           "with us on the platform and be responsible for the quality of the software.")


class TestLanguage(InGermany):
    def test_a_german_description_is_tagged_and_scored_the_same(self):
        from jsa import scoring
        from jsa.config import Preferences
        prefs = Preferences.from_profile(profile())
        job = {"title": "Software Developer", "location": "Berlin", "remote": "onsite"}
        de = scoring.score_job({**job, "description": GERMAN}, prefs)
        self.assertIn("Written in German", de[1])
        en = scoring.score_job({**job, "description": ENGLISH}, prefs)
        self.assertNotIn("Written in German", en[1])
        countries.activate("US")
        self.assertIsNone(scoring.written_in(GERMAN))
        countries.activate("DE")
        self.assertEqual(scoring.written_in(GERMAN), "German")

    def test_the_tag_does_not_move_the_score(self):
        from jsa import scoring
        from jsa.config import Preferences
        prefs = Preferences.from_profile(profile())
        job = {"title": "Software Developer", "location": "Berlin", "remote": "onsite",
               "description": GERMAN}
        tagged = scoring.score_job(job, prefs)[0]
        pack = countries.get("DE")
        saved = pack.LANGUAGE_TAG
        self.addCleanup(setattr, pack, "LANGUAGE_TAG", saved)
        pack.LANGUAGE_TAG = None
        self.assertEqual(scoring.score_job(job, prefs)[0], tagged)

    def test_no_other_pack_tags(self):
        from jsa import scoring
        from jsa.config import Preferences
        for code in ("US", "CA", "GB", "IE"):
            with self.subTest(code), countries.using(code):
                prefs = Preferences.from_profile({"job_search_preferences": {
                    "target_titles": ["Software Developer"], "locations": ["Remote"],
                    "country": code}})
                reasons = scoring.score_job({"title": "Software Developer", "location": "",
                                             "remote": "remote", "description": GERMAN},
                                            prefs)[1]
                self.assertNotIn("Written in German", reasons)


class TestSetupAndForms(InGermany):
    def test_the_right_to_work_question(self):
        from jsa import answers
        facts = answers.fact_answers(profile(), {})
        self.assertEqual(facts[0].question, "Do you have the right to work in Germany?")

    def test_a_job_in_germany_asks_germanys_question_from_its_own_key(self):
        from jsa import answers
        countries.activate("US")
        job = {"country": "DE"}

        def us_profile(**extra):
            return {"job_search_preferences": {
                "target_titles": ["Support Engineer"], "locations": ["Austin, TX"],
                "country": "US", "also_countries": ["DE"], "work_authorization": "Yes",
                "needs_visa_sponsorship": False, **extra}}

        for extra, want in [({"authorized_to_work_de": True}, "Yes"),
                            ({"authorized_to_work_de": False}, "No")]:
            with self.subTest(extra):
                auth = answers.fact_answers(us_profile(**extra), job)[0]
                self.assertEqual(auth.question, "Do you have the right to work in Germany?")
                self.assertEqual((auth.body, auth.source), (want, "profile"))
        for extra in ({}, {"authorized_to_work_ie": True}, {"authorized_to_work_gb": True}):
            with self.subTest(extra):
                auth = answers.fact_answers(us_profile(**extra), job)[0]
                self.assertEqual(auth.source, "undecided")
                self.assertIn("authorized_to_work_de", auth.body)

    def test_setup_keeps_a_town_home(self):
        from jsa import setup
        prefs, errors = setup.validate({"target_titles": "Software Developer", "remote": "1",
                                        "home": "Leipzig"})
        self.assertEqual(errors, {})
        self.assertIn("Remote (Germany)", prefs["locations"])
        self.assertEqual(prefs["radius"], 50)

    def test_no_role_education_line(self):
        from jsa import roles
        self.assertFalse(roles.available())


class TestEmployers(InGermany):
    def test_germany_ships_its_own_employers(self):
        from jsa import config
        self.assertEqual(config.companies_path().name, "companies_de.yaml")
        entries = config.load_sources(countries.get("DE").SEED_COMPANIES)
        boards = [e for e in entries if e["kind"] in ("greenhouse", "lever", "ashby")]
        enabled = [e for e in boards if e.get("enabled", True)]
        self.assertTrue(all(e["verified"] for e in enabled))
        self.assertGreaterEqual(len(enabled), 15)
        self.assertEqual(entries[-1]["kind"], "adzuna_de")      # the aggregator last


class TestMap(InGermany):
    def test_the_national_map_draws_germany(self):
        from jsa import mapview
        rows = [{"job_id": i, "title": "x", "location": loc, "remote": "onsite"}
                for i, loc in enumerate(["Berlin", "München", "Köln", "Hamburg"], 1)]
        view = mapview.national(rows)
        self.assertEqual(view.kind, "national")
        x = {b.place: b.x for b in view.bubbles}
        y = {b.place: b.y for b in view.bubbles}
        self.assertLess(x["Köln"], x["Berlin"])
        self.assertLess(y["Hamburg"], y["München"])


class TestContactPatterns(unittest.TestCase):
    def test_phone_shapes(self):
        pack = countries.get("DE")
        for number in ("030 5550 1234", "+49 30 5550 1234", "+49 (0)30 5550123",
                       "0151 5550 1234", "+49 151 55501234", "030/5550123"):
            with self.subTest(number):
                self.assertRegex(number, pack.CONTACT_PHONE)
        for text in ("01/2020-03/2023", "Analyst 01.02.2023-03.04.2024", "03/2025"):
            with self.subTest(text):
                self.assertIsNone(re.search(pack.CONTACT_PHONE, text))


if __name__ == "__main__":
    unittest.main()
