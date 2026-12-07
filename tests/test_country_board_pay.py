"""A board's own pay field that leaves out the currency, on a posting in
Canada alone (review of the country switch, 2026-12-06).

Greenhouse, Ashby, Lever and Recruitee may omit the currency; the parsers
then take the working country's. A posting in Canada alone was stored as US
dollars, compared with the floor and ranked on. Its bare "$" is Canada's
dollar, opt-in or not; a currency the board states stays as stated.
Fictional boards and figures only.
"""

import copy
import sqlite3
import unittest
from unittest import mock

from jsa import countries, salary

from tests import country_fixture as fx


def ashby_pay(currency=None):
    comp = {"compensationType": "Salary", "interval": "1 YEAR",
            "minValue": 250000, "maxValue": 320000}
    if currency:
        comp["currencyCode"] = currency
    return salary.from_ashby({"summaryComponents": [comp]})


def greenhouse_pay():
    return salary.from_greenhouse([{"title": "Base Pay Range",
                                    "min_cents": 25000000, "max_cents": 32000000}])


def board_jobs():
    """What the fetchers hand discovery: the pay already parsed, at home."""
    shapes = [
        ("p1", "Canada - Remote", ashby_pay()),
        ("p2", "Canada - Remote", ashby_pay("USD")),
        ("p3", "Toronto, ON", greenhouse_pay()),
        ("p4", "Austin, TX", ashby_pay()),
        ("p5", "Remote (United States | Canada)", greenhouse_pay()),
    ]
    return [{"external_id": ext, "title": "Support Engineer", "location": where,
             "remote": "remote", "url": f"https://boards.example.test/{ext}",
             "description": fx.TEXT.format(pay=""), "pay": pay}
            for ext, where, pay in shapes]


def opted_in():
    profile = copy.deepcopy(fx.PROFILE)
    profile["job_search_preferences"]["also_countries"] = ["CA"]
    return profile


class Case(unittest.TestCase):
    profile = fx.PROFILE

    def setUp(self):
        self.addCleanup(countries.activate, countries.DEFAULT)
        folder, clean = fx.scratch()
        self.addCleanup(clean)
        self.path = folder / "t.db"
        with mock.patch.object(fx, "jobs", board_jobs):
            fx.run_discover(self.path, self.profile, min_score=0.0)
        con = sqlite3.connect(self.path)
        try:
            self.rows = {r[0]: r[1:] for r in con.execute(
                "SELECT external_id, salary_currency, salary_source, salary_text, "
                "match_reasons FROM jobs")}
        finally:
            con.close()

    def currency(self, ext):
        return self.rows[ext][0]


class TestNoOptIn(Case):
    def test_a_bare_dollar_in_canada_is_canadian(self):
        self.assertEqual(self.currency("p1"), "CAD")
        self.assertEqual(self.currency("p3"), "CAD")
        self.assertEqual(self.rows["p1"][1], "field")

    def test_a_stated_currency_stays(self):
        self.assertEqual(self.currency("p2"), "USD")

    def test_home_and_both_stay_in_dollars(self):
        self.assertEqual(self.currency("p4"), "USD")
        self.assertEqual(self.currency("p5"), "USD")


class TestOptedIn(Case):
    profile = opted_in()

    def test_a_bare_dollar_in_canada_is_canadian(self):
        self.assertEqual(self.currency("p1"), "CAD")
        self.assertEqual(self.currency("p3"), "CAD")
        self.assertEqual(self.currency("p2"), "USD")
        self.assertEqual(self.currency("p4"), "USD")

    def test_never_meets_the_floor_nor_ranked_on(self):
        for ext in ("p1", "p3"):
            reasons = self.rows[ext][3]
            self.assertNotIn("floor", reasons.replace("not compared with your floor", ""))
            self.assertNotIn("ranked on", reasons)
            self.assertIn("another currency", reasons)


if __name__ == "__main__":
    unittest.main()
