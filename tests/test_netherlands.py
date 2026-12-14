"""The Dutch pack (ADR 0044): places, postcodes, which country a posting is
in, titles, language, forms and employers. Pay is in
tests/test_netherlands_pay.py.

The location strings in tests/fixtures/nl_locations.json are public employer
location strings, read from the boards' own APIs on 2026-12-13 with main's
decision for each. Every other text here is fictional.
"""

import json
import re
import unittest
from pathlib import Path

from jsa import countries, places, where

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "nl_locations.json"


def profile(**prefs):
    return {"job_search_preferences": {"target_titles": ["Software Developer"],
                                       "locations": ["Utrecht"],
                                       "country": "NL", **prefs}}


class InTheNetherlands(unittest.TestCase):
    def setUp(self):
        self.addCleanup(countries.activate, countries.DEFAULT)
        countries.activate("NL")


class TestThePack(unittest.TestCase):
    def test_registered(self):
        pack = countries.get("nl")
        self.assertEqual((pack.CODE, pack.NAME, pack.CURRENCY), ("NL", "Netherlands", "EUR"))
        self.assertEqual(len(pack.STATES), 12)
        self.assertEqual(pack.AUTHORIZED_KEY, "authorized_to_work_nl")

    def test_the_shipped_files_load(self):
        pack = countries.get("NL")
        for path in (pack.PLACES_FILE, pack.POSTAL_FILE, pack.OUTLINE_FILE):
            self.assertTrue(path.is_file(), path)
        self.assertGreater(len(places._places_of("NL")[0]), 2_000)
        self.assertGreater(len(places._zips_of("NL")), 4_000)


class TestPlaces(InTheNetherlands):
    def test_the_hague_has_many_names(self):
        hague = places.resolve("'s-Gravenhage")
        self.assertEqual(str(hague), "'s-Gravenhage, ZH")
        for name in ("Den Haag", "The Hague", "Hague", "den haag"):
            with self.subTest(name):
                self.assertEqual(places.resolve(name), hague)
        self.assertEqual(places.resolve("Den Bosch"), places.resolve("'s-Hertogenbosch"))

    def test_the_measured_shapes(self):
        for text, want in [
                ("Amsterdam", ["Amsterdam, NH"]),
                ("Amsterdam, Netherlands", ["Amsterdam, NH"]),
                ("Amsterdam, North Holland, Netherlands", ["Amsterdam, NH"]),
                ("Amsterdam, The Netherlands", ["Amsterdam, NH"]),
                ("NL - Amsterdam", ["Amsterdam, NH"]),
                ("Rotterdam, South Holland, Netherlands", ["Rotterdam, ZH"]),
                ("Bleiswijk, South Holland, Netherlands", ["Bleiswijk, ZH"]),
                ("Utrecht", ["Utrecht, UT"]),
                ("Delft, NL", ["Delft, ZH"]),
                ("Amsterdam, Rotterdam", ["Amsterdam, NH", "Rotterdam, ZH"])]:
            with self.subTest(text):
                self.assertEqual([str(p) for p in places.parse(text).places], want)

    def test_the_country_alone_is_no_place(self):
        for text in ("Netherlands", "Remote - The Netherlands", "Nederland"):
            with self.subTest(text):
                self.assertEqual(places.parse(text).places, [])

    def test_a_home_postcode_keeps_only_its_area(self):
        pack = countries.get("NL")
        self.assertEqual(pack.postal_key("1012 AB"), "1012")
        self.assertEqual(pack.postal_key("1012AB"), "1012")
        home = places.origin("1012 AB")
        self.assertIsNotNone(home)
        self.assertEqual(home.name, "1012")
        self.assertLess(places.miles(home, places.resolve("Amsterdam")), 3)
        self.assertEqual(str(places.origin("Utrecht")), "Utrecht, UT")


class TestLargeCities(unittest.TestCase):
    def test_no_other_pack_claims_one_alone(self):
        for name in sorted(countries.get("NL").LARGE_CITIES):
            with self.subTest(name):
                others = {c for c in countries.PACKS if c != "NL" and where._claims(c, name)}
                self.assertEqual(others, set())

    def test_none_is_another_packs_large_city_or_alias(self):
        large = countries.get("NL").LARGE_CITIES
        for code, pack in countries.PACKS.items():
            if code != "NL":
                with self.subTest(code):
                    self.assertFalse(large & set(getattr(pack, "LARGE_CITIES", None) or ()))
                    self.assertFalse(large & set(pack.PLACE_ALIASES))

    def test_the_netherlands_places_each(self):
        with countries.using("NL"):
            for name in sorted(countries.get("NL").LARGE_CITIES):
                with self.subTest(name):
                    self.assertTrue(places.parse(name).places)

    def test_pinned(self):
        large = countries.get("NL").LARGE_CITIES
        for name in ("amsterdam", "utrecht", "eindhoven", "the hague", "den haag", "groningen"):
            self.assertIn(name, large)
        for name in ("rotterdam", "breda", "zwolle", "hague"):
            self.assertNotIn(name, large)


class TestScoring(InTheNetherlands):
    def test_home_and_abroad(self):
        from jsa import scoring
        for loc in ("Austin, TX", "Remote (US)", "Toronto, ON", "London, UK",
                    "Dublin, Ireland", "Berlin, Germany", "Brussels, Belgium",
                    "Wilmington, DE"):
            with self.subTest(loc):
                self.assertTrue(scoring.outside_home_country(loc))
        for loc in ("Amsterdam", "Remote - The Netherlands", "Delft, NL",
                    "Utrecht, Utrecht", "EMEA", "Remote - Europe", "Benelux"):
            with self.subTest(loc):
                self.assertFalse(scoring.outside_home_country(loc))

    def test_reasons_are_in_kilometres_and_name_the_netherlands(self):
        from jsa import scoring
        from jsa.config import Preferences
        prefs = Preferences.from_profile(profile(home_location="Utrecht", radius=40))
        score, why = scoring.location_score("Amersfoort", "onsite", prefs)
        self.assertEqual(score, 1.0)
        self.assertRegex(why, r"^\d+ km away, inside your 40-km radius")
        self.assertEqual(scoring.location_score("Austin, TX", "onsite", prefs),
                         (0.0, "location 'Austin, TX' is outside the Netherlands"))


class TestWhereAPostingIs(unittest.TestCase):
    def test_dutch_shapes(self):
        for loc in ("Amsterdam", "Amsterdam, Netherlands", "Amsterdam, NL", "Delft, NL",
                    "The Hague", "Den Haag", "Utrecht", "Groningen", "NL - Amsterdam",
                    "Remote - The Netherlands", "Netherlands", "Amsterdam, Rotterdam",
                    "Rotterdam, Amsterdam, Veenendaal, Zwolle, Maastricht",
                    "Bleiswijk, South Holland, Netherlands", "Nederland",
                    "Maastricht, Limburg"):
            with self.subTest(loc):
                self.assertEqual(where.posting_countries(loc), frozenset({"NL"}))

    def test_not_the_netherlands(self):
        for loc, want in [("St. John's, NL", {"CA"}), ("Amsterdam, NY", set()),
                          ("Limburg, Belgium", set()), ("Limburg", set()),
                          ("Holland, MI", {"US"}), ("Rotterdam, NY", {"US"}),
                          ("Rotterdam", {"US"}), ("Hague", {"US"}),
                          ("Amsterdam; Chicago; New York", {"NL", "US"})]:
            with self.subTest(loc):
                self.assertEqual(where.posting_countries(loc), frozenset(want))

    def test_live_location_shapes(self):
        """Every measured string naming the Netherlands, a province or a
        Dutch LARGE_CITIES city has NL among its codes; none loses a code
        main gave it, except CA on "Delft, NL" (rule B; plan Done-when 4)."""
        rows = json.loads(FIXTURE.read_text(encoding="utf-8"))
        self.assertGreaterEqual(len(rows), 50)
        pack = countries.get("NL")
        signal = re.compile(pack.CLAIM_SIGNAL, re.I)
        for row in rows:
            loc, before = row["location"], set(row["main"])
            now = where.posting_countries(loc)
            with self.subTest(loc):
                lost = before - now
                self.assertFalse(lost - ({"CA"} if loc == "Delft, NL" else set()),
                                 f"lost {lost}")
                with countries.using("NL"):
                    names_it = (signal.search(places.fold(loc)) or any(
                        where._bare(p) in pack.LARGE_CITIES
                        for p in places.SPLIT.split(loc) if p.strip()))
                if names_it:
                    self.assertIn("NL", now)
        decided = {r["location"]: where.posting_countries(r["location"]) for r in rows}
        self.assertEqual(decided["Rotterdam"], frozenset({"US"}))
        self.assertEqual(decided["Delft, NL"], frozenset({"NL"}))


class TestTitles(InTheNetherlands):
    def test_a_gender_marker_is_read_past(self):
        from jsa import scoring
        for title in ("Software Engineer (m/v/x)", "Software Engineer (m/v)",
                      "Software Engineer (v/m/x)", "Software Engineer (m/v/d)",
                      "Software Engineer (m/w/d)", "Software Engineer (M/V)"):
            with self.subTest(title):
                self.assertEqual(scoring.scoring_title(title), "Software Engineer")

    def test_scores_like_the_plain_title(self):
        from jsa import scoring
        from jsa.config import Preferences
        prefs = Preferences.from_profile(profile(target_titles=["Software Engineer"]))
        job = {"location": "Utrecht", "remote": "onsite", "description": "Python."}
        plain = scoring.score_job({**job, "title": "Software Engineer"}, prefs)
        marked = scoring.score_job({**job, "title": "Software Engineer (m/v/x)"}, prefs)
        self.assertEqual(plain[0], marked[0])

    def test_dutch_job_words_meet_an_english_target(self):
        from jsa import scoring
        self.assertEqual(scoring.scoring_title("Medewerker Klantenservice"),
                         "associate customer service")
        self.assertGreater(scoring.title_score(scoring.scoring_title(
            "Medewerker Klantenservice"), ["Customer Service Associate"])[0], 0.5)
        self.assertEqual(scoring.scoring_title("Ontwikkelaar (m/v/x)"), "developer")

    def test_an_english_title_is_left_alone(self):
        from jsa import scoring
        self.assertEqual(scoring.scoring_title("Support Engineer"), "Support Engineer")


DUTCH = ("Wij zoeken een collega voor ons team in Utrecht. Je werkt met ons aan het "
         "platform en bent verantwoordelijk voor de kwaliteit van de software. Wij bieden "
         "jou een salaris dat bij je past, en een cultuur waar vertrouwen centraal staat. "
         "Bij ons is iedereen welkom en je krijgt ook de ruimte om te groeien.")
ENGLISH = ("We are looking for an engineer to join our team in Utrecht. You will work "
           "with us on the platform and be responsible for the quality of the software.")


class TestLanguage(InTheNetherlands):
    def test_a_dutch_description_is_tagged_and_scored_the_same(self):
        from jsa import scoring
        from jsa.config import Preferences
        prefs = Preferences.from_profile(profile())
        job = {"title": "Software Developer", "location": "Utrecht", "remote": "onsite"}
        nl = scoring.score_job({**job, "description": DUTCH}, prefs)
        self.assertIn("Written in Dutch", nl[1])
        en = scoring.score_job({**job, "description": ENGLISH}, prefs)
        self.assertNotIn("Written in Dutch", en[1])
        self.assertEqual(nl[0], en[0])

    def test_german_is_not_dutch(self):
        from jsa import scoring
        from tests.test_germany import GERMAN
        self.assertIsNone(scoring.written_in(GERMAN))
        with countries.using("DE"):
            self.assertIsNone(scoring.written_in(DUTCH))


class TestSetupAndForms(InTheNetherlands):
    def test_the_right_to_work_question(self):
        from jsa import answers
        facts = answers.fact_answers(profile(), {})
        self.assertEqual(facts[0].question,
                         "Do you have the right to work in the Netherlands?")

    def test_setup_keeps_a_postcode_area(self):
        from jsa import setup
        prefs, errors = setup.validate({"target_titles": "Software Developer", "remote": "1",
                                        "home": "3511 AB"})
        self.assertEqual(errors, {})
        self.assertIn("Remote (Netherlands)", prefs["locations"])
        self.assertEqual(prefs["radius"], 40)
        self.assertNotIn("AB", json.dumps(prefs))

    def test_no_role_education_line(self):
        from jsa import roles
        self.assertFalse(roles.available())


class TestEmployers(InTheNetherlands):
    def test_the_netherlands_ships_its_own_employers(self):
        from jsa import config
        self.assertEqual(config.companies_path().name, "companies_nl.yaml")
        entries = config.load_sources(countries.get("NL").SEED_COMPANIES)
        boards = [e for e in entries if e["kind"] in ("greenhouse", "lever", "ashby")]
        enabled = [e for e in boards if e.get("enabled", True)]
        self.assertTrue(all(e["verified"] for e in enabled))
        self.assertEqual(len(enabled), 5)
        self.assertEqual(entries[-1]["kind"], "adzuna_nl")      # the aggregator last


class TestMap(InTheNetherlands):
    def test_the_national_map_draws_the_netherlands(self):
        from jsa import mapview
        rows = [{"job_id": i, "title": "x", "location": loc, "remote": "onsite"}
                for i, loc in enumerate(["Amsterdam", "Maastricht", "Groningen", "Delft"], 1)]
        view = mapview.national(rows)
        self.assertEqual(view.kind, "national")
        x = {b.place: b.x for b in view.bubbles}
        y = {b.place: b.y for b in view.bubbles}
        self.assertLess(x["Delft"], x["Groningen"])
        self.assertLess(y["Groningen"], y["Maastricht"])


class TestContactPatterns(unittest.TestCase):
    def test_shapes(self):
        pack = countries.get("NL")
        for number in ("020 555 0142", "+31 20 555 0142", "+31 (0)20 5550142",
                       "06-12345678", "06 1234 5678", "+31 6 1234 5678", "(020) 555 0142",
                       # red team, 2026-12-13
                       "0031 6 1234 5678", "(+31) 6 1234 5678", "020 - 555 1234",
                       "06.12.34.56.78"):
            with self.subTest(number):
                self.assertRegex(number, pack.CONTACT_PHONE)
        for text in ("01/2020-03/2023", "Analyst 01.02.2023-03.04.2024", "03/2025",
                     "2019 - 2023", "0123"):
            with self.subTest(text):
                self.assertIsNone(re.search(pack.CONTACT_PHONE, text))
        self.assertRegex("9999 ZZ Lindedorp", pack.CONTACT_POSTAL)
        self.assertRegex("9999ZZ", pack.CONTACT_POSTAL)
        for text in ("2020 BA in Economics", "2019 MSc", "Since 2021 QA lead",
                     "2021 QA Lead", "2019 UX Designer"):
            with self.subTest(text):
                self.assertIsNone(re.search(pack.CONTACT_POSTAL, text))
        self.assertRegex("Lindenlaan 7", pack.CONTACT_STREET)
        self.assertRegex("Keizersgracht 123a", pack.CONTACT_STREET)
        for line in ("Lindedorp, The Netherlands", "Lindedorp, the Netherlands",
                     "Lindedorp, Nederland", "Lindedorp, Drenthe"):
            with self.subTest(line):
                self.assertRegex(line, pack.CONTACT_CITY_REGION)

    def test_no_packs_phone_takes_a_pair_of_dates(self):
        # Red team, 2026-12-13: every pack's phone pattern runs on every line.
        for code in countries.PACKS:
            pack = countries.get(code)
            for text in ("2019-09-01 2020-08-31", "2020-02-01 2021-03-01",
                         "01.02.2023-03.04.2024", "01/2020-03/2023"):
                with self.subTest(code=code, text=text):
                    self.assertIsNone(re.search(pack.CONTACT_PHONE, text))

    def test_a_number_after_a_label_and_a_hyphen_is_still_a_number(self):
        # Reviewer, 2026-12-13: the ISO-date fix must not let these through.
        for code, text in (("DE", "Mobil-0151 5550 1234"), ("NL", "Mob-06-12345678"),
                           ("IE", "Ph:-01 555 0142")):
            with self.subTest(code=code, text=text):
                self.assertRegex(text, countries.get(code).CONTACT_PHONE)

    def test_a_dutch_resume_head_is_redacted(self):
        from jsa import resume_import
        ident, lines = resume_import.split_identity(
            ["Sanne Voorbeeld", "Lindenlaan 7, 9999 ZZ Lindedorp",
             "Lindedorp, The Netherlands | 0031 6 1234 5678", "EXPERIENCE",
             "Support engineer, 2019-09-01 2020-08-31"])
        text = "\n".join(lines)
        for value in ("Lindenlaan 7", "9999 ZZ", "Lindedorp, The Netherlands",
                      "0031 6 1234 5678"):
            self.assertNotIn(value, text)
        self.assertIn("2019-09-01 2020-08-31", text)


if __name__ == "__main__":
    unittest.main()
