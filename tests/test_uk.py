"""The United Kingdom pack (ADR 0041): places, scoring, pay, setup and privacy.

Every location and pay shape here was measured on the 43 UK employers'
boards on 2026-12-08 (counts in the ADR); the rest are the ADR's decisions:
GB as the code with UK accepted, postcode districts only, miles, A4, the
right-to-work question.
"""

import unittest

from jsa import countries, places


def profile(**prefs):
    return {"job_search_preferences": {"target_titles": ["Support Engineer"],
                                       "locations": ["London"],
                                       "country": "GB", **prefs}}


class InTheUK(unittest.TestCase):
    def setUp(self):
        self.addCleanup(countries.activate, countries.DEFAULT)
        countries.activate("GB")


class TestCode(unittest.TestCase):
    def test_uk_is_accepted_and_means_gb(self):
        from jsa.config import parse_also_countries, parse_country
        self.assertIs(countries.get("uk"), countries.get("GB"))
        self.assertEqual(parse_country("UK"), "GB")
        self.assertEqual(parse_country("gb"), "GB")
        self.assertEqual(parse_also_countries(["uk", "CA"], "US"), ["GB", "CA"])
        self.assertEqual(parse_also_countries(["UK"], "GB"), [])

    def test_the_view_accepts_uk(self):
        from jsa import where
        self.assertEqual(where.view_of("uk", ["GB"]), "GB")
        self.assertIsNone(where.view_of("uk", ["CA"]))


class TestPlaces(InTheUK):
    def test_the_measured_location_shapes(self):
        for text, want in [
                ("London", ["London, ENG"]),
                ("London, United Kingdom", ["London, ENG"]),
                ("London, United Kingdom - Deliveroo", ["London, ENG"]),
                ("UK London, United Kingdom", ["London, ENG"]),
                ("London (Shoreditch)", ["London, ENG"]),
                ("London, England", ["London, ENG"]),
                ("Bristol, UK", ["Bristol, ENG"]),
                ("Cambridge, UK", ["Cambridge, ENG"]),
                ("Manchester, United Kingdom", ["Manchester, ENG"]),
                ("Edinburgh, Scotland", ["Edinburgh, SCT"]),
                ("Belfast, Northern Ireland", ["Belfast, NIR"]),
                ("Brighton", ["Brighton and Hove, ENG"]),
                ("Newcastle, UK", ["Newcastle upon Tyne, ENG"])]:
            with self.subTest(text):
                self.assertEqual([str(p) for p in places.parse(text).places], want)

    def test_a_welsh_name_finds_the_same_town(self):
        welsh, english = places.resolve("Caerdydd"), places.resolve("Cardiff")
        self.assertEqual((welsh.state, welsh.lat, welsh.lon),
                         (english.state, english.lat, english.lon))

    def test_two_towns_with_a_comma_and_remote(self):
        got = places.parse("Cardiff, London or Remote (UK)")
        self.assertEqual([str(p) for p in got.places], ["Cardiff, WLS", "London, ENG"])
        self.assertTrue(got.remote)
        # Every name must be a town, or none is taken.
        self.assertEqual(places.parse("London, Narnia").places, [])

    def test_a_town_list_is_read_only_in_the_uk(self):
        with countries.using("US"):
            self.assertEqual(places.parse("Austin, Seattle").places, [])

    def test_the_country_alone_is_no_place(self):
        for text in ("United Kingdom", "UK", "Remote (UK)"):
            with self.subTest(text):
                self.assertEqual(places.parse(text).places, [])

    def test_a_us_or_canadian_place_is_not_placed(self):
        for text in ("Austin, TX", "Cambridge, MA", "London, ON", "Birmingham, AL"):
            with self.subTest(text):
                self.assertEqual(places.parse(text).places, [])

    def test_postcode_districts_only(self):
        home = places.origin("SW1A 1AA")
        self.assertEqual(str(home), "SW1A")
        self.assertEqual(places.origin("sw1a1aa"), home)
        self.assertEqual(places.origin("SW1A"), home)
        self.assertAlmostEqual(home.lat, 51.50, places=1)
        self.assertEqual(str(places.origin("M1 1AE")), "M1")
        # Northern Ireland's postcodes are not shipped (their licence).
        self.assertIsNone(places.origin("BT1 1AA"))
        # A town is still a home.
        self.assertEqual(str(places.origin("Leeds")), "Leeds, ENG")

    def test_the_shipped_data_loads(self):
        self.assertTrue(places.data_is_present())


class TestScoring(InTheUK):
    def test_home_and_abroad(self):
        from jsa import scoring
        for loc in ("Austin, TX", "New York, NY", "Remote (US)", "Cambridge, MA",
                    "Toronto, ON", "London, ON", "Remote - Canada", "Berlin, Germany",
                    "Dublin, Ireland", "Sydney, New South Wales", "Remote - New England"):
            with self.subTest(loc):
                self.assertTrue(scoring.outside_home_country(loc))
        for loc in ("London", "Remote (UK)", "Edinburgh, Scotland", "Belfast, Northern Ireland",
                    "Remote (US or UK)", "Cardiff, Wales", "London, or remote"):
            with self.subTest(loc):
                self.assertFalse(scoring.outside_home_country(loc))

    def test_reasons_are_in_miles_and_name_the_uk(self):
        from jsa import scoring
        from jsa.config import Preferences
        prefs = Preferences.from_profile(profile(home_location="SW1A", radius=30))
        score, why = scoring.location_score("Croydon", "onsite", prefs)
        self.assertEqual(score, 1.0)
        self.assertRegex(why, r"^\d+ miles away, inside your 30-mile radius")
        self.assertEqual(scoring.location_score("Austin, TX", "onsite", prefs),
                         (0.0, "location 'Austin, TX' is outside the UK"))


class TestASuffixBeforeAWord(unittest.TestCase):
    """The k/m/b fix for "£27,700 base" must leave a suffix written against
    a word as it was in the US and Canada (red-team, 2026-12-08)."""

    def test_the_same_figures_as_before(self):
        from jsa import salary
        self.addCleanup(countries.activate, countries.DEFAULT)
        for code in ("US", "CA"):
            countries.activate(code)
            for text, low in (("Salary: $130KCAD", 130000), ("Salary: $95kUSD", 95000),
                              ("Salary $90kpa", 90000), ("Salary $120Kbase", 120000)):
                with self.subTest(code=code, text=text):
                    pay = salary.extract(text)
                    self.assertIsNotNone(pay)
                    self.assertEqual(pay.minimum, low)


class TestPay(InTheUK):
    def test_pounds_in_the_measured_shapes(self):
        from jsa import salary
        for text, want in [
                ("Salary: £55,000 - £65,000 per annum", (55000, 65000, "year")),
                ("The salary for this role is £60k-£80k + equity", (60000, 80000, "year")),
                ("£45,000 - £55,000 p.a. plus benefits", (45000, 55000, "year")),
                ("Base salary £70,000 per annum", (70000, 70000, "year")),
                ("We pay £14.50 - £16.00 per hour", (14, 16, "hour"))]:
            with self.subTest(text):
                pay = salary.extract(text)
                self.assertEqual((pay.minimum, pay.maximum, pay.period), want)
                self.assertEqual(pay.currency, "GBP")

    def test_a_single_figure_followed_by_base(self):
        # Deliveroo's shape (ADR 0041): the "b" of "base" is not billions.
        from jsa import salary
        pay = salary.extract("The Details Salary: £27,700 base + up to £6,000 annual "
                             "bonus (paid quarterly).")
        self.assertEqual((pay.minimum, pay.maximum, pay.period), (27700, 27700, "year"))
        self.assertIsNone(salary.extract("Salary: we raised £1.5b in our last round"))

    def test_a_money_bag_marks_pay(self):
        # Monzo heads its range with an emoji and no pay word (ADR 0041).
        from jsa import salary
        pay = salary.extract("📍London or Remote (UK)| | 💰 £42,500 - £55,000 ➕ incentive "
                             "awards tied to your performance")
        self.assertEqual((pay.minimum, pay.maximum), (42500, 55000))

    def test_per_annum_alone_is_a_pay_word(self):
        from jsa import salary
        pay = salary.extract("£48,000 - £56,000 per annum")
        self.assertEqual((pay.minimum, pay.currency), (48000, "GBP"))
        self.assertEqual(pay.label(), "£48,000–£56,000/yr")

    def test_a_dollar_range_stays_in_dollars(self):
        from jsa import salary
        pay = salary.extract("Pay range: £70,000 - £90,000 in London; "
                             "$120,000 - $150,000 USD in New York.")
        self.assertEqual((pay.minimum, pay.currency), (70000, "GBP"))

    def test_not_pay(self):
        from jsa import salary
        self.assertIsNone(salary.extract("We raised £40m in our Series B."))
        self.assertIsNone(salary.extract("A £1,000 learning budget per year."))

    def test_per_annum_is_read_only_in_the_uk(self):
        from jsa import salary
        with countries.using("US"):
            self.assertIsNone(salary.extract("$48,000 - $56,000 per annum"))


class TestSetupAndForms(InTheUK):
    def test_setup_keeps_only_the_postcode_district(self):
        from jsa import setup
        prefs, errors = setup.validate({"target_titles": "Support Engineer", "remote": "1",
                                        "home": "SW1A 1AA"})
        self.assertEqual(errors, {})
        self.assertEqual(prefs["home_location"], "SW1A")
        self.assertIn("Remote (UK)", prefs["locations"])
        self.assertEqual(prefs["radius"], 30)

    def test_the_right_to_work_question(self):
        from jsa import answers
        facts = answers.fact_answers(profile(), {})
        self.assertEqual(facts[0].question, "Do you have the right to work in the UK?")
        self.assertEqual(countries.get("GB").AUTHORIZED_KEY, "authorized_to_work_gb")

    def test_no_role_education_line(self):
        from jsa import roles
        self.assertFalse(roles.available())

    def test_the_extension_gets_the_nation_name(self):
        from jsa.web.routes_ext import identity
        ident = identity({"identity": {"full_name": "Robin Example",
                                       "location": {"city": "Swindon", "state": "eng"}}})
        self.assertEqual(ident["region_name"], "England")
        self.assertNotIn("postal_code", ident)


class TestEmployers(InTheUK):
    def test_the_uk_ships_its_own_43_employers_then_two_aggregators(self):
        from jsa import config
        self.assertEqual(config.companies_path().name, "companies_gb.yaml")
        entries = config.load_sources(countries.get("GB").SEED_COMPANIES)
        self.assertEqual(len(entries), 45)
        boards, last = entries[:43], entries[43:]
        self.assertTrue(all(e["verified"] and e["kind"] in ("greenhouse", "lever", "ashby")
                            for e in boards))
        # Last, so a job on both is stored as the employer's own (ADR 0041).
        self.assertEqual([e["kind"] for e in last], ["adzuna", "reed"])
        self.assertFalse(any(countries.source_is_elsewhere(e["kind"]) for e in entries))

    def test_the_us_keeps_its_list(self):
        from jsa import config
        countries.activate("US")
        self.assertEqual(config.companies_path(), config.SEED_COMPANIES)


class TestMap(InTheUK):
    def test_the_national_map_draws_the_uk(self):
        from jsa import mapview
        rows = [{"job_id": i, "title": "x", "location": loc, "remote": "onsite"}
                for i, loc in enumerate(["Cardiff, Wales", "London", "Edinburgh, Scotland"], 1)]
        view = mapview.national(rows)
        self.assertEqual(view.kind, "national")
        x = {b.place: b.x for b in view.bubbles}
        y = {b.place: b.y for b in view.bubbles}
        self.assertLess(x["Cardiff"], x["London"])
        self.assertLess(y["Edinburgh"], y["London"])


class TestWhereAPostingIs(unittest.TestCase):
    """jsa/where.py with the UK registered: the UK claims its own shapes and
    nothing of the US's or Canada's (ADR 0041)."""

    def test_london_beside_canada_is_canadas_unless_the_uk_is_named(self):
        # Red-team 2026-12-08: these were Canada only before the UK pack.
        from jsa import where
        for loc in ("Toronto; London", "Hamilton, ON; London", "London; Toronto, ON"):
            with self.subTest(loc):
                self.assertEqual(where.posting_countries(loc), {"CA"})
        self.assertEqual(where.posting_countries("London, UK; Toronto, ON"), {"CA", "GB"})
        self.assertEqual(where.posting_countries("Austin, TX; London"), {"GB", "US"})

    def test_uk_shapes(self):
        from jsa import where
        for loc in ("London", "London, United Kingdom - Deliveroo", "Zilch UK", "UK",
                    "Remote (UK)", "England - Cambridge", "Leeds", "Glasgow", "Belfast",
                    "Cardiff, London or Remote (UK)", "London, GB", "Edinburgh, Scotland"):
            with self.subTest(loc):
                self.assertEqual(where.posting_countries(loc), frozenset({"GB"}))

    def test_not_the_uk(self):
        from jsa import where
        for loc, want in [("London, ON", {"CA"}), ("Toronto, ON", {"CA"}),
                          ("Vancouver, British Columbia", {"CA"}),
                          ("Cambridge, MA", {"US"}), ("Birmingham, AL", {"US"}),
                          ("Austin, TX", {"US"}), ("Remote - New England", set()),
                          ("Sydney, New South Wales", {"AU"}), ("Birmingham", set()),
                          ("Cambridge", set()), ("Remote - can travel to the UKG office",
                                                  set())]:
            with self.subTest(loc):
                self.assertEqual(where.posting_countries(loc), frozenset(want))

    def test_several_countries(self):
        from jsa import where
        self.assertEqual(where.posting_countries("Remote (US or UK)"), frozenset({"US", "GB"}))
        self.assertEqual(
            where.posting_countries("London, UK; Ontario, CAN; Remote-Friendly, United States"),
            frozenset({"US", "CA", "GB"}))


if __name__ == "__main__":
    unittest.main()


class TestTheSwitch(unittest.TestCase):
    """A US profile following the UK (and Canada) gets a UK view of its own;
    `UK` in the address is read as GB. Fictional board, no network."""

    def setUp(self):
        import copy
        from unittest import mock
        from tests import country_fixture as fx
        from tests.test_web_documents import make_client
        self.addCleanup(countries.activate, countries.DEFAULT)
        folder, clean = fx.scratch()
        self.addCleanup(clean)
        self.profile = copy.deepcopy(fx.PROFILE)
        self.profile["job_search_preferences"]["also_countries"] = ["CA", "UK"]
        postings = fx.POSTINGS + [("u1", "Support Engineer", "London, United Kingdom",
                                   "onsite", "Salary: £45,000 - £55,000 per annum.")]
        with mock.patch.object(fx, "POSTINGS", postings):
            fx.run_discover(folder / "t.db", self.profile)
        (folder / "output").mkdir()
        self.client, _ = make_client(folder / "t.db", folder / "output", profile=self.profile)
        self.addCleanup(self.client.close)

    def test_a_uk_view_beside_canada(self):
        text = self.client.get("/?country=UK").text
        switch = text.split('id="country-switch"', 1)[1].split("</nav>", 1)[0]
        self.assertRegex(switch, r"United Kingdom <span[^>]*>1</span>")
        self.assertRegex(switch, r"Canada <span[^>]*>\d+</span>")
        self.assertIn("London", text)
        self.assertIn("45,000-55,000 GBP", text)            # its own currency, not compared
        self.assertNotIn("Toronto", text)
        us = self.client.get("/?anywhere=1").text
        self.assertNotIn("London, United Kingdom", us)
