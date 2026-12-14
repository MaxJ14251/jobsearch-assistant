"""QA for the Australia pack (ADR 0045): an Australian resume head leaves no
phone, postcode, street or town under any home country, ordinary resume
lines survive, and Adzuna's Australian listings never carry its key and are
always credited. Every name, number and address here is made up."""

from __future__ import annotations

import re
import unittest
from unittest import mock

from jsa import countries, resume_import, sources

from tests.test_uk_aggregators import FAKE_ID, FAKE_KEY, FakeClient, FakeResponse

# (head lines, values that must not survive anywhere in the output)
HEADS = [
    (["Alex Example", "Exampleton NSW 2999 | 0491 570 156 | alex@example.com"],
     ["Exampleton", "2999", "0491", "570 156"]),
    (["Alex Example", "12 Example Street", "Exampleton, Victoria 3999", "+61 4 9157 0156"],
     ["12 Example Street", "Exampleton", "3999", "9157"]),
    (["Alex Example", "12 Example Rd, Exampleton, QLD 4999", "(07) 5550 1234"],
     ["Example Rd", "Exampleton", "4999", "5550"]),
    (["Alex Example", "Exampleton WA 6999", "0491-570-156"],
     ["Exampleton", "6999", "570-156"]),
    (["Alex Example", "Exampleton SA 5999 · M: 0491570156"],
     ["Exampleton", "5999", "0491570156"]),
    (["Alex Example", "Port Example, Tasmania 7999", "+61 (0)3 5550 1234"],
     ["Port Example", "7999", "5550"]),
    (["Alex Example", "12/34 Example Parade, Exampleton NSW 2999", "+61491570156"],
     ["Example Parade", "Exampleton", "2999", "+61491570156", "491570156"]),
    (["Alex Example", "Exampleton ACT 2999", "Ph: (02) 5550 1234"],
     ["Exampleton", "2999", "5550 1234"]),
    (["Alex Example", "Exampleton NT 0899", "0491 570 156"],
     ["Exampleton", "0899", "570 156"]),
    (["Alex Example", "Exampleton New South Wales 2999", "04 9157 0156"],
     ["Exampleton", "2999", "9157 0156"]),
    (["Alex Example", "Exampleton, Australia", "0061 491 570 156"],
     ["Exampleton", "570 156"]),
]

# Lines a resume body carries that are not contact details.
ORDINARY = [
    "Support engineer, 2019-09-01 2020-08-31",
    "QA lead, SA region, 01/2019 - 03/2023",
    "Since 2021 QA lead",
    "Jan 2019 - Present",
    "2016 - 2023",
    "2019-09-01 - 2020-08-31",
    "Managed SA and NT accounts in 2020",
    "QA Engineer, SA Health, 2018-2021",
    "Reduced tickets by 30% in 2021",
    "Led the 08/2019 - 12/2020 rollout",
    "2019 2020 2021 2022",
    "WA 2019 graduate programme",
    "ISO 9001 audit, 2022",
]


class TestAustralianHeads(unittest.TestCase):
    def setUp(self):
        self.addCleanup(countries.activate, countries.DEFAULT)

    def test_no_contact_detail_survives_under_any_home(self):
        for code in countries.codes():
            countries.activate(code)
            for head, gone in HEADS:
                with self.subTest(home=code, head=head[1]):
                    _, lines = resume_import.split_identity(
                        head + ["EXPERIENCE", "Support engineer, 2019 - 2023"])
                    text = "\n".join(lines)
                    for value in gone:
                        self.assertNotIn(value, text)

    def test_ordinary_lines_survive_under_any_home(self):
        for code in countries.codes():
            countries.activate(code)
            with self.subTest(home=code):
                _, lines = resume_import.split_identity(
                    ["Alex Example", "Exampleton NSW 2999", "0491 570 156", "EXPERIENCE"]
                    + ORDINARY)
                self.assertEqual(lines[4:], ORDINARY)

    def test_the_au_phone_pattern_eats_no_date_or_year(self):
        phone = countries.get("AU").CONTACT_PHONE
        for line in ORDINARY + ["03/2019 - 04/2021", "2020-01-01 01:02:03", "01/02/2023",
                                "1999-2003", "Grade 08 1990"]:
            with self.subTest(line):
                self.assertIsNone(re.search(phone, line))


def adzuna_item(ident="7100000009"):
    return {"id": ident, "title": "Data Engineer",
            "description": "Python and SQL. $110,000 - $130,000 + super.",
            "created": "2026-12-01T09:00:00Z",
            # Adzuna's links carry the app id as utm_source (never the key).
            "redirect_url": (f"https://www.adzuna.com.au/details/{ident}"
                             f"?se=x&utm_medium=api&utm_source={FAKE_ID}&v=1"),
            "company": {"display_name": "Example Pty Ltd"},
            "location": {"display_name": "Exampleton, Australia",
                         "area": ["Australia", "Victoria", "Exampleton"]},
            "salary_min": 110000, "salary_max": 130000, "salary_is_predicted": "0"}


class TestAdzunaAustraliaKeyAndCredit(unittest.TestCase):
    def setUp(self):
        self.addCleanup(countries.activate, countries.DEFAULT)
        countries.activate("AU")
        patcher = mock.patch("jsa.sources.time.sleep")
        patcher.start()
        self.addCleanup(patcher.stop)

    def fetch(self, answers):
        client = FakeClient(answers)
        entry = {"company": "Adzuna", "slug": "adzuna-au", "kind": "adzuna_au",
                 "verified": True, "locations": ["Exampleton"],
                 "titles": ["Data Engineer"], "radius_miles": 31,
                 "app_id": FAKE_ID, "app_key": FAKE_KEY}
        with mock.patch("jsa.sources._client", return_value=client):
            return sources.fetch_adzuna(entry)

    def test_no_stored_field_carries_the_key_or_id(self):
        result = self.fetch([FakeResponse(200, {"results": [adzuna_item()]})])
        self.assertTrue(result.ok, result.status)
        self.assertTrue(result.jobs)
        for job in result.jobs:
            blob = repr(job)
            self.assertNotIn(FAKE_KEY, blob)
            self.assertNotIn(FAKE_ID, blob)
        self.assertNotIn(FAKE_KEY, result.status)

    def test_an_http_error_status_hides_the_key(self):
        result = self.fetch([FakeResponse(401, {"exception": "AUTH_FAIL"})])
        self.assertFalse(result.ok)
        self.assertNotIn(FAKE_KEY, result.status)
        self.assertNotIn(FAKE_ID, result.status)

    def test_the_key_is_never_logged(self):
        with self.assertLogs("jsa", level="DEBUG") as logs:
            import logging
            logging.getLogger("jsa").debug("qa marker")
            self.fetch([FakeResponse(200, {"results": [adzuna_item()]})])
            self.fetch([RuntimeError(f"boom app_key={FAKE_KEY} app_id={FAKE_ID}")])
        joined = "\n".join(logs.output)
        self.assertNotIn(FAKE_KEY, joined)
        self.assertNotIn(FAKE_ID, joined)

    def test_every_adzuna_kind_is_credited(self):
        for kind in sources.ADZUNA_COUNTRY:
            with self.subTest(kind):
                name, link = sources.CREDITS[kind]
                self.assertEqual(name, "Adzuna")
                self.assertTrue(link.startswith("https://www.adzuna."))
        self.assertEqual(sources.CREDITS["adzuna_au"][1], "https://www.adzuna.com.au")

    def test_a_stored_adzuna_au_listing_is_credited_on_the_dashboard(self):
        import sqlite3

        from jsa.web import source_credits
        con = sqlite3.connect(":memory:")
        self.addCleanup(con.close)
        # The two columns source_credits reads, nothing else.
        con.executescript(
            "CREATE TABLE jobs (id INTEGER PRIMARY KEY, source_id INTEGER);"
            "CREATE TABLE sources (id INTEGER PRIMARY KEY, kind TEXT);"
            "INSERT INTO sources VALUES (1, 'adzuna_au');"
            "INSERT INTO jobs VALUES (7, 1);")
        self.assertEqual(source_credits(con, [7]), {7: ("Adzuna", "https://www.adzuna.com.au")})


if __name__ == "__main__":
    unittest.main()
