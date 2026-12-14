"""A made-up Adelaide job seeker, end to end, and a made-up US one following
Australia (Australia plan, Done-when 9; ADR 0046).

Every name, figure and link is fictional. Nothing reaches the network.
"""

import copy
import json
import re
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import yaml

from jsa import countries

ROOT = Path(__file__).resolve().parents[1]
BASE = "http://127.0.0.1:8765"

POSTINGS = [
    # id, title, location, remote, description
    (1, "Support Engineer", "Adelaide, South Australia, Australia", "onsite",
     "Help customers in Adelaide. Salary: $90,000 - $105,000 + super."),
    (2, "Customer Support Engineer", "Sydney, Australia", "hybrid",
     "Answer technical questions. Salary: $100,000 - $120,000 plus super."),
    (3, "Support Engineer", "Remote - Australia", "remote",
     "Remote anywhere in the country. Pay: $55 - $65 per hour."),
    (4, "Support Engineer", "Austin, TX", "onsite",
     "Help customers in Texas. Pay range: $120,000 - $150,000 USD."),
    (5, "Support Engineer", "Mount Barker, SA", "onsite",
     "Help customers in the hills. Salary: $95,000 package incl. super."),
]


def adelaide_profile() -> dict:
    data = yaml.safe_load((ROOT / "jsa" / "resources" / "master_profile.example.yaml")
                          .read_text(encoding="utf-8"))
    data = copy.deepcopy(data)
    prefs = data.setdefault("job_search_preferences", {})
    prefs.update({"country": "AU", "target_titles": ["Support Engineer"],
                  "locations": ["Adelaide", "Remote (Australia)"], "home_location": "5000",
                  "radius": 50, "work_authorization": "Australian citizen"})
    prefs.pop("radius_miles", None)
    prefs.pop("compensation_floor_usd", None)
    prefs["compensation_floor"] = "no_floor"
    return data


class TestAdelaideEndToEnd(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from fastapi.testclient import TestClient

        from jsa import db, discover, sources, web
        from jsa.config import Preferences
        cls.addClassCleanup(countries.activate, countries.DEFAULT)
        countries.activate("AU")          # what loading an AU profile does
        cls.work = Path(tempfile.mkdtemp())
        cls.addClassCleanup(shutil.rmtree, cls.work, True)
        path, out = cls.work / "t.db", cls.work / "output"
        out.mkdir()
        db.init_db(path)
        con = db.connect(path)
        cls.addClassCleanup(con.close)
        con.execute("INSERT INTO companies (id,name,slug) VALUES (1,'Example Support','example')")
        for jid, title, loc, remote, text in POSTINGS:
            con.execute(
                "INSERT INTO jobs (id,company_id,title,location,remote,url,description,"
                "discovered_at,dedup_key,track) VALUES (?,?,?,?,?,?,?,?,?,?)",
                (jid, 1, title, loc, remote, f"https://jobs.ashbyhq.com/example/{jid}",
                 text * 3, "2026-12-13T12:00:00Z", f"{jid}", "engineering"))
        cls.profile = adelaide_profile()
        discover.rescore(con, Preferences.from_profile(cls.profile))
        con.commit()
        cls.jobs = {r["id"]: dict(r) for r in con.execute("SELECT * FROM jobs")}
        app = web.create_app(db_path=path, output_dir=out,
                             profile_loader=lambda: cls.profile)
        offline = [mock.patch("jsa.inbox.settings", return_value=None),
                   mock.patch("jsa.config.PROFILE_PATH", cls.work / "p" / "m.yaml"),
                   mock.patch("jsa.sources.fetch",
                              return_value=sources.FetchResult(False, [], "offline")),
                   mock.patch("jsa.llm.api_key", return_value="")]
        for patch in offline:
            patch.start()
            cls.addClassCleanup(patch.stop)
        cls.client = TestClient(app, base_url=BASE)
        cls.addClassCleanup(cls.client.close)

    def test_australian_postings_score_and_the_us_is_abroad(self):
        for jid in (1, 2, 3, 5):
            with self.subTest(job=jid):
                self.assertGreater(self.jobs[jid]["match_score"], 0)
        self.assertEqual(self.jobs[4]["match_score"], 0)
        self.assertIn("outside Australia", json.loads(self.jobs[4]["match_reasons"])[0])

    def test_countries_are_decided(self):
        self.assertEqual({j: self.jobs[j]["country"] for j in self.jobs},
                         {1: "AU", 2: "AU", 3: "AU", 4: "US", 5: "AU"})

    def test_pay_is_read_in_australian_dollars(self):
        for jid, low, high in ((1, 90000, 105000), (2, 100000, 120000), (3, 55, 65),
                               (5, 95000, 95000)):
            with self.subTest(job=jid):
                job = self.jobs[jid]
                self.assertEqual((job["salary_min"], job["salary_max"],
                                  job["salary_currency"]), (low, high, "AUD"))

    def test_distance_reasons_are_in_km(self):
        reasons = " ".join(json.loads(self.jobs[5]["match_reasons"]))
        self.assertRegex(reasons, r"\d+ km away, inside your 50-km radius")

    def test_a_figure_including_super_says_so(self):
        self.assertIsNone(self.jobs[1]["salary_text"] and
                          re.search("includes super", self.jobs[1]["salary_text"]))
        self.assertIn("(includes super)", self.jobs[5]["salary_text"])

    def test_matches_speak_km_and_australia(self):
        page = self.client.get("/").text
        self.assertIn("within 50 km of 5000", page)
        self.assertIn("Mount Barker", page)
        self.assertNotIn("Austin, TX", page)
        page = self.client.get("/?anywhere=1").text
        self.assertIn("anywhere in Australia", page)

    def test_no_page_speaks_us_wording(self):
        import html
        terms = re.compile(r"\bZIP\b|\bzip code|\bmiles?\b|\bmi\b|USAJOBS|lower 48|\bU\.S\.|"
                           r"United States|\bUSD\b", re.I)
        # /about-data is left out: with no education data for Australia it still
        # credits the US sources, as it does for the UK and Ireland (left open,
        # ADR 0043).
        paths = ["/", "/?anywhere=1", "/companies", "/pipeline", "/setup",
                 "/today", "/turbo", "/job/1", "/job/2", "/job/3", "/job/5"]
        for path in paths:
            with self.subTest(path):
                page = self.client.get(path)
                self.assertEqual(page.status_code, 200)
                text = re.sub(r"(?is)<(script|style)\b.*?</\1>|<!--.*?-->", " ", page.text)
                hover = " ".join(re.findall(
                    r'(?:placeholder|title|aria-label|alt)="([^"]*)"', text))
                text = html.unescape(re.sub(r"<[^>]+>", " ", text) + " " + hover)
                self.assertEqual(terms.findall(text), [])


class TestAUSProfileFollowingAustralia(unittest.TestCase):
    """Australian cards appear only under ?country=AU, "$" on them is
    AUD, and a job in Australia is answered only from authorized_to_work_au."""

    def setUp(self):
        from tests import country_fixture as fx
        from tests.test_web_documents import make_client
        self.addCleanup(countries.activate, countries.DEFAULT)
        folder, clean = fx.scratch()
        self.addCleanup(clean)
        self.profile = copy.deepcopy(fx.PROFILE)
        self.profile["job_search_preferences"]["also_countries"] = ["AU"]
        postings = fx.POSTINGS + [("a1", "Support Engineer", "Brisbane, Queensland, Australia",
                                   "onsite", "Salary: $110,000 - $125,000 + super.")]
        with mock.patch.object(fx, "POSTINGS", postings):
            fx.run_discover(folder / "t.db", self.profile)
        self.db = folder / "t.db"
        (folder / "output").mkdir()
        self.client, _ = make_client(self.db, folder / "output", profile=self.profile)
        self.addCleanup(self.client.close)

    def test_an_australian_view_of_its_own(self):
        text = self.client.get("/?country=AU").text
        switch = text.split('id="country-switch"', 1)[1].split("</nav>", 1)[0]
        self.assertRegex(switch, r"Australia <span[^>]*>1</span>")
        self.assertIn("Brisbane", text)
        self.assertIn("110,000-125,000 AUD", text)
        self.assertNotIn("Austin", text)
        home = self.client.get("/?anywhere=1").text
        self.assertNotIn("Brisbane, Queensland", home)
        self.assertIn("Austin", home)

    def test_the_right_to_work_comes_from_the_australian_key_alone(self):
        import sqlite3

        from jsa import answers
        con = sqlite3.connect(self.db)
        self.addCleanup(con.close)
        con.row_factory = sqlite3.Row
        job = dict(con.execute("SELECT * FROM jobs WHERE external_id = 'a1'").fetchone())
        self.assertEqual(job["country"], "AU")
        prefs = self.profile["job_search_preferences"]
        prefs.update({"work_authorization": "Yes", "authorized_to_work_nl": True})
        auth = answers.fact_answers(self.profile, job)[0]
        self.assertEqual(auth.question, "Do you have the right to work in Australia?")
        self.assertEqual(auth.source, "undecided")
        prefs["authorized_to_work_au"] = True
        auth = answers.fact_answers(self.profile, job)[0]
        self.assertEqual((auth.body, auth.source), ("Yes", "profile"))


if __name__ == "__main__":
    unittest.main()
