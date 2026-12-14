"""Which country a posting is in (country switch plan, step 2).

Every shape measured on 2026-12-06 in the tracker and on the Canadian
employer boards, with real place names and no postings: a naive rule put 18
tracker postings in Canada and only 5 were.
"""

import unittest

from jsa import countries, where


def of(location, kind="greenhouse"):
    return where.posting_countries(location, kind)


class TestTheUS(unittest.TestCase):
    def test_a_town_the_us_places(self):
        self.assertEqual(of("Austin, TX"), {"US"})
        self.assertEqual(of("Remote (US)"), {"US"})

    def test_a_bare_ca_is_california(self):
        self.assertEqual(of("San Jose, CA"), {"US"})
        self.assertEqual(of("Remote - CA"), {"US"})
        # A town neither pack places, then CA: still California.
        self.assertEqual(of("Nowheresville, CA"), {"US"})
        self.assertEqual(of("Ontario, CA"), {"US"})


class TestCanada(unittest.TestCase):
    def test_explicit_signs(self):
        self.assertEqual(of("Ontario, CAN"), {"CA"})
        self.assertEqual(of("Toronto, ON"), {"CA"})
        self.assertEqual(of("Canada - Remote"), {"CA"})
        self.assertEqual(of("Remote (Canada)"), {"CA"})
        self.assertEqual(of("Vancouver, British Columbia"), {"CA"})
        self.assertEqual(of("Kitchener Ontario"), {"CA"})

    def test_the_words_can_and_on_are_no_sign(self):
        # Review of 2026-12-06: "can" and "on" after a comma, a dash or a
        # paren are English words, not Canada's or Ontario's codes. These
        # postings keep their US work-authorization answer.
        for location in ("Hybrid, on site", "Remote, on call",
                         "Remote - can travel", "Remote (can be anywhere)",
                         "Remote (can relocate)", "Remote, ON call"):
            self.assertNotIn("CA", of(location), location)

    def test_a_code_ends_the_part(self):
        self.assertEqual(of("Remote (CAN)"), {"CA"})
        self.assertEqual(of("Kanata, ON, Canada"), {"CA"})
        self.assertEqual(of("Guelph, ON"), {"CA"})
        self.assertEqual(of("Guelph, ON; Austin, TX"), {"CA", "US"})
        self.assertEqual(of("Guelph, ON N1H"), {"CA"})

    def test_a_code_then_a_note_or_an_alternative(self):
        # Re-review of 2026-12-06: these were Canada before the fix above
        # and unknown after it.
        for location in ("Toronto, ON (Remote)", "Ottawa, ON (Hybrid)",
                         "Kitchener, ON (Hybrid)", "Mississauga, ON (Hybrid)",
                         "Montreal, QC (Remote)", "Vancouver, BC (Hybrid)",
                         "Calgary, AB (On-site)", "Toronto, ON - Hybrid",
                         "Toronto, ON – Remote", "Waterloo, ON - Remote",
                         "Halifax, NS - Remote", "Toronto, ON or Remote",
                         "Remote (CAN) - Hybrid"):
            self.assertEqual(of(location), {"CA"}, location)

    def test_a_code_or_a_us_city(self):
        self.assertEqual(of("Toronto, ON or New York, NY"), {"CA", "US"})

    def test_capital_words_are_still_no_sign(self):
        for location in ("Hybrid, ON site", "Remote, ON call"):
            self.assertNotIn("CA", of(location), location)

    def test_a_hyphenated_word_is_no_code(self):
        # Re-review of 2026-12-06: a dash right after the letters makes a
        # word, not a code then a note.
        for location in ("Hybrid, ON-SITE", "Remote, ON-SITE", "Remote, ON-site",
                         "Hybrid, ON-site / Remote", "Field, ON-call",
                         "Remote, CAN-do", "Remote - CAN-AM region"):
            self.assertNotIn("CA", of(location), location)

    def test_bare_larger_cities(self):
        for town in ("Calgary", "Mississauga", "Montréal", "Toronto (Hybrid)",
                     "Vancouver", "Hybrid - Ottawa"):
            self.assertEqual(of(town), {"CA"}, town)

    def test_a_canadian_board_writing_ca_for_canada(self):
        self.assertEqual(of("Toronto, CA"), {"CA"})

    def test_a_province_that_is_also_a_us_town_is_unknown(self):
        self.assertEqual(of("Ontario - Remote"), set())
        self.assertEqual(of("Ontario"), set())

    def test_small_towns_shared_with_abroad_are_not_canada(self):
        # Small Canadian municipalities that share a name with a city abroad.
        for town in ("Nantes", "Belfast", "London", "Paris"):
            self.assertNotIn("CA", of(town), town)


class TestLargeCities(unittest.TestCase):
    def test_every_town_on_the_map_is_a_large_city(self):
        import gzip
        import json

        from jsa.countries import ca
        from jsa.places import fold
        with gzip.open(ca.basemap_file("fine"), "rt", encoding="utf-8") as fh:
            names = {fold(c[0]) for c in json.load(fh)["cities"]}
        self.assertEqual(len(names), 42)
        self.assertLessEqual(names, ca.LARGE_CITIES)


class TestBoth(unittest.TestCase):
    def test_both_named(self):
        self.assertEqual(of("Remote (United States | Canada)"), {"CA", "US"})
        self.assertEqual(
            of("Edmonton-Alberta-Canada; York-Pennsylvania-United States of America"),
            {"CA", "US"})
        # The UK is a pack since ADR 0041, and Germany since ADR 0044.
        self.assertEqual(of("Canada; United States; United Kingdom; Germany"),
                         {"CA", "US", "GB", "DE"})
        self.assertEqual(of("Austin, TX; Toronto, ON"), {"CA", "US"})

    def test_us_beside_canada_in_a_list(self):
        # Review of 2026-12-06: these were decided Canada only.
        for location in ("US, Canada", "Canada, US", "US & Canada",
                         "Remote: US, Canada", "North America (US, Canada)",
                         "US or Canada", "USA or Canada"):
            self.assertEqual(of(location), {"CA", "US"}, location)

    def test_the_word_us_is_no_sign(self):
        self.assertEqual(of("Canada (join us)"), {"CA"})
        self.assertEqual(of("US"), set())  # alone, decided as before


class TestNeither(unittest.TestCase):
    def test_unknown(self):
        self.assertEqual(of(""), set())
        self.assertEqual(of(None), set())
        self.assertEqual(of("Remote"), set())
        self.assertEqual(of("Paris, France"), set())        # Germany: ADR 0044

    def test_a_countrys_own_source_decides_only_when_nothing_else_does(self):
        self.assertEqual(of("Remote", "usajobs"), {"US"})
        self.assertEqual(of("Remote", "themuse"), {"US"})
        self.assertEqual(of("Toronto, ON", "themuse"), {"CA"})
        # An employer board belongs to no country (ADR 0036 decision 5).
        self.assertEqual(of("Remote", "ashby"), set())


class TestATownAndItsCode(unittest.TestCase):
    """CLAIM_TOWN_CODES (Ireland plan, step 3; ADR 0043): "Town, XX" is a
    pack's when XX is one of its codes and the town one of its places."""

    def test_ireland(self):
        self.assertEqual(of("Dublin, IE"), {"IE"})
        self.assertEqual(of("Dublin, CA"), {"US"})           # unchanged
        self.assertEqual(of("Dublin, OH"), set())            # unchanged
        self.assertEqual(of("Cork, Ireland"), {"IE"})
        self.assertEqual(of("Remote - Ireland"), {"IE"})
        self.assertEqual(of("Belfast"), {"GB"})               # unchanged
        self.assertEqual(of("Northern Ireland"), {"GB"})
        self.assertEqual(of("UK & Ireland"), {"GB", "IE"})

    def test_a_smaller_town_with_the_code(self):
        self.assertEqual(of("Naas, IE"), {"IE"})
        self.assertEqual(of("Hybrid - Naas, IE (HQ)"), {"IE"})
        self.assertEqual(of("Naas, ie"), set())               # the code is in capitals

    def test_a_code_after_a_town_it_does_not_have_is_no_claim(self):
        self.assertEqual(of("Springfield, IE"), set())


class TestGermany(unittest.TestCase):
    """Germany plan, step 4 (ADR 0044): rule C and "Town, DE"."""

    def test_rule_c_drops_a_claim_made_only_through_german_towns(self):
        self.assertEqual(of("Remote; Frankfurt am Main; Ulm; Stuttgart; München; "
                            "Nürnberg; Ingolstadt; Karlsruhe"), {"DE"})

    def test_rule_c_is_germanys_alone(self):
        # Red-team, 2026-12-13: Canada and the UK do not take bare US towns.
        self.assertEqual(of("Edmonton"), {"CA", "US"})
        self.assertEqual(of("Perth; London"), {"GB", "US"})
        # Nor does a UK comma list of towns become a UK claim.
        self.assertEqual(of("Manchester, Leeds"), set())

    def test_rule_c_keeps_a_claim_with_a_town_of_its_own(self):
        self.assertIn("US", of("Amsterdam; Chicago; New York"))
        self.assertNotIn("DE", of("Amsterdam; Chicago; New York"))

    def test_a_bare_name_germany_does_not_claim_stays_as_on_main(self):
        self.assertEqual(of("Karlsruhe"), {"US"})
        self.assertEqual(of("Nuremberg"), {"US"})

    def test_a_town_and_the_code(self):
        self.assertEqual(of("Berlin, DE"), {"DE"})
        self.assertEqual(of("Wilmington, DE"), {"US"})
        self.assertEqual(of("Berlin, CT"), set())               # as on main
        self.assertEqual(of("Hanover, NH"), {"US"})
        self.assertEqual(of("Hamburg, NY"), {"US"})

    def test_the_country(self):
        self.assertEqual(of("Germany; Remote"), {"DE"})
        self.assertEqual(of("Berlin, Germany"), {"DE"})
        self.assertEqual(of("Munich"), {"DE"})
        self.assertEqual(of("München, Bayern, Deutschland"), {"DE"})



class TestNetherlands(unittest.TestCase):
    """Netherlands plan, step 4 (ADR 0045): rule B and "Town, NL"."""

    def test_rule_b_a_dutch_town_and_its_code(self):
        self.assertEqual(of("Delft, NL"), {"NL"})                 # main: CA
        self.assertEqual(of("Amsterdam, NL"), {"NL"})
        self.assertEqual(of("Hybrid - Delft, NL"), {"NL"})

    def test_rule_b_leaves_newfoundland_its_towns(self):
        self.assertEqual(of("St. John's, NL"), {"CA"})
        self.assertEqual(of("Corner Brook, NL"), {"CA"})

    def test_rule_b_keeps_a_claim_made_elsewhere_in_the_location(self):
        self.assertEqual(of("Delft, NL; Toronto, ON"), {"CA", "NL"})

    def test_us_towns_of_dutch_names_stay_as_on_main(self):
        self.assertEqual(of("Amsterdam, NY"), set())
        self.assertEqual(of("Holland, MI"), {"US"})
        self.assertEqual(of("Rotterdam, NY"), {"US"})
        self.assertEqual(of("Rotterdam"), {"US"})
        self.assertEqual(of("Amsterdam; Chicago; New York"), {"NL", "US"})

class TestStorageForm(unittest.TestCase):
    def test_codes_text(self):
        self.assertEqual(where.codes_text({"US", "CA"}), "CA US")
        self.assertEqual(where.codes_text({"US"}), "US")
        self.assertIsNone(where.codes_text(set()))
        self.assertEqual(where.codes_of("CA US"), {"CA", "US"})
        self.assertEqual(where.codes_of(None), set())


class TestTheWorkingCountryDoesNotMatter(unittest.TestCase):
    def setUp(self):
        self.addCleanup(countries.activate, countries.DEFAULT)

    def test_same_answer_working_in_canada(self):
        shapes = ["Austin, TX", "Remote - CA", "Ontario - Remote", "Calgary",
                  "Remote (United States | Canada)", "Nantes", "Toronto, CA"]
        before = [of(s) for s in shapes]
        where.posting_countries.cache_clear()
        countries.activate("CA")
        self.assertEqual([of(s) for s in shapes], before)
        self.assertIs(countries.active(), countries.get("CA"))


if __name__ == "__main__":
    unittest.main()
