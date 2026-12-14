"""The Australian pack (ADR 0046): places, postcodes, which country a posting
is in, pay, forms, employers, the map and contact patterns.

The location strings in tests/fixtures/au_locations.json are public employer
location strings, read from the boards' own APIs on 2026-12-13 with main's
decision for each. Every other text here is fictional.
"""

import json
import re
import unittest
from pathlib import Path

from jsa import countries, places, salary, where

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "au_locations.json"


def profile(**prefs):
    return {"job_search_preferences": {"target_titles": ["Software Developer"],
                                       "locations": ["Adelaide"],
                                       "country": "AU", **prefs}}


class InAustralia(unittest.TestCase):
    def setUp(self):
        self.addCleanup(countries.activate, countries.DEFAULT)
        countries.activate("AU")


class TestThePack(unittest.TestCase):
    def test_registered(self):
        pack = countries.get("au")
        self.assertEqual((pack.CODE, pack.NAME, pack.CURRENCY), ("AU", "Australia", "AUD"))
        self.assertEqual(len(pack.STATES), 8)
        self.assertEqual(pack.AUTHORIZED_KEY, "authorized_to_work_au")
        self.assertEqual(pack.HOURS_PER_YEAR, 38 * 52)

    def test_the_shipped_files_load(self):
        pack = countries.get("AU")
        for path in (pack.PLACES_FILE, pack.POSTAL_FILE, pack.OUTLINE_FILE):
            self.assertTrue(path.is_file(), path)
        self.assertGreater(len(places._places_of("AU")[0]), 1_500)
        self.assertGreater(len(places._zips_of("AU")), 2_500)


class TestPlaces(InAustralia):
    def test_the_measured_shapes(self):
        for text, want in [
                ("Sydney", ["Sydney, NSW"]),
                ("Sydney NSW 2000", ["Sydney, NSW"]),
                ("Sydney, Australia", ["Sydney, NSW"]),
                ("Sydney, Australia HQ", ["Sydney, NSW"]),
                ("Sydney, New South Wales, Australia", ["Sydney, NSW"]),
                ("AU - Melbourne", ["Melbourne, VIC"]),
                ("AU: Melbourne: (260 Burwood Rd)", ["Melbourne, VIC"]),
                ("AU: Sydney (45 Clarence St)", ["Sydney, NSW"]),
                ("Brisbane, Queensland", ["Brisbane, QLD"]),
                ("Perth, Western Australia, Australia", ["Perth, WA"]),
                ("Canberra", ["Canberra, ACT"])]:
            with self.subTest(text):
                self.assertEqual([str(p) for p in places.parse(text).places], want)

    def test_the_country_alone_is_no_place(self):
        for text in ("Australia", "Remote - Australia"):
            with self.subTest(text):
                self.assertEqual(places.parse(text).places, [])

    def test_a_home_postcode(self):
        home = places.origin("5000")
        self.assertIsNotNone(home)
        self.assertEqual(home.name, "5000")
        self.assertLess(places.miles(home, places.resolve("Adelaide")), 5)
        self.assertEqual(str(places.origin("Adelaide")), "Adelaide, SA")


class TestLargeCities(unittest.TestCase):
    def test_no_other_pack_claims_one_alone(self):
        for name in sorted(countries.get("AU").LARGE_CITIES):
            with self.subTest(name):
                others = {c for c in countries.PACKS if c != "AU" and where._claims(c, name)}
                self.assertEqual(others, set())

    def test_none_is_another_packs_large_city_or_alias(self):
        large = countries.get("AU").LARGE_CITIES
        for code, pack in countries.PACKS.items():
            if code != "AU":
                with self.subTest(code):
                    self.assertFalse(large & set(getattr(pack, "LARGE_CITIES", None) or ()))
                    self.assertFalse(large & set(pack.PLACE_ALIASES))

    def test_australia_places_each(self):
        with countries.using("AU"):
            for name in sorted(countries.get("AU").LARGE_CITIES):
                with self.subTest(name):
                    self.assertTrue(places.parse(name).places)

    def test_pinned(self):
        large = countries.get("AU").LARGE_CITIES
        for name in ("sydney", "melbourne", "adelaide"):
            self.assertIn(name, large)
        for name in ("brisbane", "perth", "newcastle", "albany", "central coast"):
            self.assertNotIn(name, large)


class TestScoring(InAustralia):
    def test_home_and_abroad(self):
        from jsa import scoring
        for loc in ("Austin, TX", "Remote (US)", "Toronto, ON", "London, UK",
                    "Dublin, Ireland", "Berlin, Germany", "Amsterdam, Netherlands",
                    "Auckland, New Zealand", "Seattle, WA"):
            with self.subTest(loc):
                self.assertTrue(scoring.outside_home_country(loc))
        for loc in ("Sydney", "Remote - Australia", "Perth, WA", "Darwin, NT",
                    "Melbourne, Victoria", "APAC", "ANZ"):
            with self.subTest(loc):
                self.assertFalse(scoring.outside_home_country(loc))

    def test_reasons_are_in_kilometres_and_name_australia(self):
        from jsa import scoring
        from jsa.config import Preferences
        prefs = Preferences.from_profile(profile(home_location="Adelaide", radius=50))
        score, why = scoring.location_score("Mount Barker, SA", "onsite", prefs)
        self.assertEqual(score, 1.0)
        self.assertRegex(why, r"km away, inside your 50-km radius")
        self.assertEqual(scoring.location_score("Austin, TX", "onsite", prefs),
                         (0.0, "location 'Austin, TX' is outside Australia"))


class TestWhereAPostingIs(unittest.TestCase):
    def test_the_plans_table(self):
        """Plan Done-when 5."""
        for loc, want in [("Perth, WA", {"AU"}), ("Seattle, WA", {"US"}),
                          ("Spokane, WA", {"US"}), ("Darwin, NT", {"AU"}),
                          ("Yellowknife, NT", {"CA"}), ("Sydney, NS", {"CA"}),
                          ("Sydney, NSW", {"AU"}), ("Melbourne, VIC", {"AU"}),
                          ("Melbourne, FL", set()), ("Victoria, BC", {"CA"}),
                          ("Victoria", {"CA"}), ("Melbourne, Victoria", {"AU"}),
                          ("Perth, Scotland", {"GB"})]:
            with self.subTest(loc):
                self.assertEqual(where.posting_countries(loc), frozenset(want))

    def test_australian_shapes(self):
        for loc in ("Sydney", "Melbourne", "Adelaide", "Sydney, AU", "Australia",
                    "Remote - Australia", "Remote - AU", "AU - Sydney",
                    "AU: Brisbane (243 Edward St)", "Parramatta, NSW", "Canberra, ACT",
                    "Sydney, Brisbane, Melbourne", "Sydney Or Melbourne",
                    "Brisbane, Queensland", "Melbourne; Victoria; New South Wales",
                    "Victoria; New South Wales", "Victoria, Australia"):
            with self.subTest(loc):
                self.assertEqual(where.posting_countries(loc), frozenset({"AU"}))

    def test_rule_d_needs_australia_named(self):
        # "Victoria" beside a bare Australian city only is still Canada's too.
        self.assertEqual(where.posting_countries("Victoria; Sydney"), frozenset({"AU", "CA"}))
        self.assertEqual(where.posting_countries("Victoria; Toronto; Australia"),
                         frozenset({"AU", "CA"}))
        # Red team and reviewer, 2026-12-14: Canada named outright keeps it.
        for loc in ("Victoria, Canada; Sydney, Australia", "Victoria (BC); Australia",
                    "Victoria, CA; Australia", "Victoria - Canada; Sydney, Australia"):
            with self.subTest(loc):
                self.assertEqual(where.posting_countries(loc), frozenset({"AU", "CA"}))

    def test_washington_keeps_its_towns(self):
        """The tie guard: a Western Australian town that is also a Washington
        town stays US with ", WA" (plan step 3; the build lists them)."""
        self.assertEqual(where.posting_countries("Esperance, WA"), frozenset({"US"}))

    def test_a_state_code_alone_is_no_claim(self):
        for loc in ("Remote, WA", "Springfield, SA", "Lakeside, NT"):
            with self.subTest(loc):
                self.assertNotIn("AU", where.posting_countries(loc))

    def test_live_location_shapes(self):
        """Every measured string naming Australia, a state or an Australian
        LARGE_CITIES city has AU among its codes; none loses a code main gave
        it, except NL on "Australia/New Zealand" ("Zealand" is no longer a
        Dutch province name). "Brisbane" alone stays US (plan Done-when 4)."""
        rows = json.loads(FIXTURE.read_text(encoding="utf-8"))
        self.assertGreaterEqual(len(rows), 40)
        pack = countries.get("AU")
        signal = re.compile(pack.CLAIM_SIGNAL, re.I)
        for row in rows:
            loc, before = row["location"], set(row["main"])
            now = where.posting_countries(loc)
            with self.subTest(loc):
                lost = before - now
                allowed = {"NL"} if loc == "Australia/New Zealand" else set()
                self.assertFalse(lost - allowed, f"lost {lost}")
                with countries.using("AU"):
                    names_it = (signal.search(places.fold(loc)) or any(
                        where._bare(p) in pack.LARGE_CITIES
                        for p in places.SPLIT.split(loc) if p.strip()))
                if names_it:
                    self.assertIn("AU", now)
        decided = {r["location"]: where.posting_countries(r["location"]) for r in rows}
        self.assertEqual(decided["Brisbane"], frozenset({"US"}))
        self.assertEqual(decided["United States - West Coast or Australia"],
                         frozenset({"AU", "US"}))
        self.assertEqual(decided["Australia/New Zealand"], frozenset({"AU"}))


class TestPay(InAustralia):
    def read(self, text):
        pay = salary.extract(text)
        return pay and (pay.minimum, pay.maximum, pay.period, pay.currency)

    def test_the_plans_table(self):
        """Plan Done-when 6. Every pack needs a cue for a range ("Pay:")."""
        self.assertEqual(self.read("Salary: $120,000 + super"),
                         (120000, 120000, "year", "AUD"))
        self.assertEqual(self.read("$110k - $130k plus super"),
                         (110000, 130000, "year", "AUD"))
        self.assertEqual(self.read("Pay: $65 - $80 per hour"), (65, 80, "hour", "AUD"))
        self.assertIsNone(self.read("$900 per day"))
        self.assertIsNone(self.read("Day rate: $900 per day"))
        self.assertEqual(self.read("Salary: $150,000 USD"), (150000, 150000, "year", "USD"))
        self.assertIsNone(self.read("Series A: $20M"))

    def test_a_figure_including_super_is_kept_and_said(self):
        pay = salary.extract("$140,000 package incl. super")
        self.assertEqual((pay.minimum, pay.currency), (140000, "AUD"))
        self.assertTrue(pay.text.endswith("(includes super)"))
        plus = salary.extract("Salary: $120,000 + super")
        self.assertNotIn("includes super", plus.text)
        # Red team and reviewer, 2026-12-14: after "p.a.", tied to the figure
        # read, and not when negated.
        self.assertIn("(includes super)", salary.extract("$140,000 p.a. incl. super").text)
        for text in ("Salary: $120,000 not including super",
                     "Salary: $120,000 per annum. Bonus of $5,000 including super"):
            with self.subTest(text):
                self.assertNotIn("includes super", salary.extract(text).text)

    def test_other_packs_have_no_super_note(self):
        for code in ("US", "CA", "GB"):
            with self.subTest(code), countries.using(code):
                pay = salary.extract("Salary: $140,000 including super")
                self.assertTrue(pay is None or "includes super" not in pay.text)


class TestSetupAndForms(InAustralia):
    def test_the_right_to_work_question(self):
        from jsa import answers
        facts = answers.fact_answers(profile(), {})
        self.assertEqual(facts[0].question, "Do you have the right to work in Australia?")

    def test_setup_takes_a_postcode(self):
        from jsa import setup
        prefs, errors = setup.validate({"target_titles": "Software Developer", "remote": "1",
                                        "home": "5000"})
        self.assertEqual(errors, {})
        self.assertIn("Remote (Australia)", prefs["locations"])
        self.assertEqual(prefs["radius"], 50)

    def test_no_role_education_line(self):
        from jsa import roles
        self.assertFalse(roles.available())


class TestEmployers(InAustralia):
    def test_australia_ships_its_own_employers(self):
        from jsa import config
        self.assertEqual(config.companies_path().name, "companies_au.yaml")
        entries = config.load_sources(countries.get("AU").SEED_COMPANIES)
        boards = [e for e in entries if e["kind"] in ("greenhouse", "lever", "ashby")]
        enabled = [e for e in boards if e.get("enabled", True)]
        self.assertTrue(all(e["verified"] for e in enabled))
        self.assertEqual((len(enabled), len(boards)), (13, 16))
        self.assertEqual(entries[-1]["kind"], "adzuna_au")      # the aggregator last


class TestMap(InAustralia):
    def test_the_national_map_draws_australia(self):
        from jsa import mapview
        rows = [{"job_id": i, "title": "x", "location": loc, "remote": "onsite"}
                for i, loc in enumerate(["Perth", "Sydney", "Darwin", "Hobart"], 1)]
        view = mapview.national(rows)
        self.assertEqual(view.kind, "national")
        x = {b.place: b.x for b in view.bubbles}
        y = {b.place: b.y for b in view.bubbles}
        self.assertLess(x["Perth"], x["Sydney"])
        self.assertLess(y["Darwin"], y["Hobart"])


class TestContactPatterns(unittest.TestCase):
    def test_shapes(self):
        pack = countries.get("AU")
        for number in ("0491 570 156", "0491570156", "+61 491 570 156", "(02) 5550 1234",
                       "0491.570.156", "+61.491.570.156",
                       "02 5550 1234", "+61 (0)2 5550 1234", "0061 491 570 156"):
            with self.subTest(number):
                self.assertRegex(number, pack.CONTACT_PHONE)
        for text in ("01/2020-03/2023", "03/2025", "2019 - 2023", "0123",
                     "2019-09-01 2020-08-31", "0.95", "01.02.2023-03.04.2024"):
            with self.subTest(text):
                self.assertIsNone(re.search(pack.CONTACT_PHONE, text))
        self.assertRegex("Exampleton NSW 2999", pack.CONTACT_POSTAL)
        self.assertIsNone(re.search(pack.CONTACT_POSTAL, "Since 2021 QA lead"))
        self.assertRegex("12 Example St", pack.CONTACT_STREET)
        self.assertRegex("3/14 Sample Road", pack.CONTACT_STREET)
        for line in ("Exampleton, NSW", "Exampleton, Australia", "Exampleton, Queensland"):
            with self.subTest(line):
                self.assertRegex(line, pack.CONTACT_CITY_REGION)

    def test_states_written_with_a_full_stop(self):
        # QA, 2026-12-14: "Vic." loses its postcode too.
        pack = countries.get("AU")
        for text in ("Exampleton Vic. 3999", "Exampleton Qld. 4999", "Exampleton Tas. 7999"):
            with self.subTest(text):
                self.assertRegex(text, pack.CONTACT_POSTAL)
                m = re.search(pack.CONTACT_CITY_REGION, text)
                self.assertEqual(m.group(0), text)

    def test_sa_wa_and_nt_need_a_postcode_or_the_country(self):
        # QA, 2026-12-14: a job headline is not a town.
        pack = countries.get("AU")
        for text in ("QA Lead, SA Health", "Analyst, WA Police", "Nurse, NT Health"):
            with self.subTest(text):
                self.assertIsNone(re.search(pack.CONTACT_CITY_REGION, text))
        for text in ("Exampleton SA 5999", "Exampleton, WA, Australia", "Exampleton NT 0899"):
            with self.subTest(text):
                self.assertRegex(text, pack.CONTACT_CITY_REGION)

    def test_a_headline_survives_redaction(self):
        from jsa import resume_import
        _, lines = resume_import.split_identity(
            ["Alex Example", "Exampleton Vic. 3999 | 0491 570 156", "EXPERIENCE",
             "QA Lead, SA Health, 2019 - 2023"])
        text = "\n".join(lines)
        for value in ("Exampleton", "3999", "0491 570 156"):
            self.assertNotIn(value, text)
        self.assertIn("QA Lead, SA Health, 2019 - 2023", text)

    def test_samples_are_in_acmas_fictional_range(self):
        self.assertTrue(countries.get("AU").CONTACT_SAMPLE["phone"].startswith("0491 570 "))

    def test_an_australian_resume_head_is_redacted(self):
        from jsa import resume_import
        ident, lines = resume_import.split_identity(
            ["Alex Example", "12 Example St, Exampleton NSW 2999",
             "0491 570 156", "EXPERIENCE",
             "Support engineer, 2019-09-01 2020-08-31"])
        text = "\n".join(lines)
        for value in ("12 Example St", "2999", "Exampleton", "0491 570 156"):
            self.assertNotIn(value, text)
        self.assertIn("2019-09-01 2020-08-31", text)


if __name__ == "__main__":
    unittest.main()
