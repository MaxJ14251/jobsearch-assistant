"""A made-up Galway job seeker, end to end, and a made-up US one following
Ireland (Ireland plan, Done-when 8; ADR 0042).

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
    (1, "Support Engineer", "Galway, Ireland", "onsite",
     "Help customers in Galway. Salary: €45,000 - €55,000 per annum."),
    (2, "Customer Support Engineer", "Dublin 2, Ireland", "hybrid",
     "Answer technical questions. Salary €50k - €60k plus benefits."),
    (3, "Support Engineer", "Remote - Ireland", "remote",
     "Remote anywhere in Ireland. €50,000 - €62,000 per annum."),
    (4, "Support Engineer", "Austin, TX", "onsite",
     "Help customers in Texas. Pay range: $120,000 - $150,000 USD."),
    (5, "Support Engineer", "Oranmore, IE", "onsite",
     "Near Galway city. Salary: €44,000 - €52,000 per annum."),
]


def galway_profile() -> dict:
    data = yaml.safe_load((ROOT / "jsa" / "resources" / "master_profile.example.yaml")
                          .read_text(encoding="utf-8"))
    data = copy.deepcopy(data)
    prefs = data.setdefault("job_search_preferences", {})
    prefs.update({"country": "IE", "target_titles": ["Support Engineer"],
                  "locations": ["Galway", "Remote (Ireland)"], "home_location": "Galway",
                  "radius": 50, "work_authorization": "Irish citizen"})
    prefs.pop("radius_miles", None)
    prefs.pop("compensation_floor_usd", None)
    prefs["compensation_floor"] = "no_floor"
    return data


class TestGalwayEndToEnd(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from fastapi.testclient import TestClient

        from jsa import db, discover, sources, web
        from jsa.config import Preferences
        cls.addClassCleanup(countries.activate, countries.DEFAULT)
        countries.activate("IE")          # what loading an IE profile does
        cls.work = Path(tempfile.mkdtemp())
        cls.addClassCleanup(shutil.rmtree, cls.work, True)
        path, out = cls.work / "t.db", cls.work / "output"
        out.mkdir()
        db.init_db(path)
        con = db.connect(path)
        cls.addClassCleanup(con.close)
        con.execute("INSERT INTO companies (id,name,slug) VALUES (1,'Shamrock Support','sham')")
        for jid, title, loc, remote, text in POSTINGS:
            con.execute(
                "INSERT INTO jobs (id,company_id,title,location,remote,url,description,"
                "discovered_at,dedup_key,track) VALUES (?,?,?,?,?,?,?,?,?,?)",
                (jid, 1, title, loc, remote, f"https://jobs.ashbyhq.com/sham/{jid}",
                 text * 3, "2026-12-13T12:00:00Z", f"{jid}", "engineering"))
        cls.profile = galway_profile()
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

    def test_irish_postings_score_and_the_us_is_abroad(self):
        for jid in (1, 2, 3, 5):
            with self.subTest(job=jid):
                self.assertGreater(self.jobs[jid]["match_score"], 0)
        self.assertEqual(self.jobs[4]["match_score"], 0)
        self.assertIn("outside Ireland", json.loads(self.jobs[4]["match_reasons"])[0])

    def test_countries_are_decided(self):
        self.assertEqual({j: self.jobs[j]["country"] for j in self.jobs},
                         {1: "IE", 2: "IE", 3: "IE", 4: "US", 5: "IE"})

    def test_pay_is_read_in_euros(self):
        for jid, low, high in ((1, 45000, 55000), (2, 50000, 60000), (3, 50000, 62000)):
            with self.subTest(job=jid):
                job = self.jobs[jid]
                self.assertEqual((job["salary_min"], job["salary_max"],
                                  job["salary_currency"]), (low, high, "EUR"))

    def test_distance_reasons_are_in_km(self):
        reasons = " ".join(json.loads(self.jobs[5]["match_reasons"]))
        self.assertRegex(reasons, r"\d+ km away, inside your 50-km radius")

    def test_matches_speak_km_and_ireland(self):
        page = self.client.get("/").text
        self.assertIn("within 50 km of Galway", page)
        self.assertIn("Oranmore", page)
        self.assertNotIn("Austin, TX", page)
        page = self.client.get("/?anywhere=1").text
        self.assertIn("anywhere in Ireland", page)

    def test_no_page_speaks_us_wording(self):
        import html
        terms = re.compile(r"\bZIP\b|\bzip code|\bmiles?\b|\bmi\b|USAJOBS|lower 48|\bU\.S\.|"
                           r"United States|\bstates?\b|\bUSD\b", re.I)
        # /about-data is left out: with no education data for Ireland it still
        # credits the US sources, as it does for the UK (left open, ADR 0042).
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


class TestAUSProfileFollowingIreland(unittest.TestCase):
    """Irish cards appear only under ?country=IE, and a job in Ireland is
    answered only from authorized_to_work_ie."""

    def setUp(self):
        from tests import country_fixture as fx
        from tests.test_web_documents import make_client
        self.addCleanup(countries.activate, countries.DEFAULT)
        folder, clean = fx.scratch()
        self.addCleanup(clean)
        self.profile = copy.deepcopy(fx.PROFILE)
        self.profile["job_search_preferences"]["also_countries"] = ["IE"]
        postings = fx.POSTINGS + [("i1", "Support Engineer", "Cork, Ireland", "onsite",
                                   "Salary: €45,000 - €55,000 per annum.")]
        with mock.patch.object(fx, "POSTINGS", postings):
            fx.run_discover(folder / "t.db", self.profile)
        self.db = folder / "t.db"
        (folder / "output").mkdir()
        self.client, _ = make_client(self.db, folder / "output", profile=self.profile)
        self.addCleanup(self.client.close)

    def test_an_irish_view_of_its_own(self):
        text = self.client.get("/?country=IE").text
        switch = text.split('id="country-switch"', 1)[1].split("</nav>", 1)[0]
        self.assertRegex(switch, r"Ireland <span[^>]*>1</span>")
        self.assertIn("Cork", text)
        self.assertIn("45,000-55,000 EUR", text)
        self.assertNotIn("Austin", text)
        home = self.client.get("/?anywhere=1").text
        self.assertNotIn("Cork, Ireland", home)
        self.assertIn("Austin", home)

    def test_the_right_to_work_comes_from_the_irish_key_alone(self):
        import sqlite3

        from jsa import answers
        con = sqlite3.connect(self.db)
        self.addCleanup(con.close)
        con.row_factory = sqlite3.Row
        job = dict(con.execute("SELECT * FROM jobs WHERE external_id = 'i1'").fetchone())
        self.assertEqual(job["country"], "IE")
        prefs = self.profile["job_search_preferences"]
        prefs.update({"work_authorization": "Yes", "authorized_to_work_gb": True})
        auth = answers.fact_answers(self.profile, job)[0]
        self.assertEqual(auth.question, "Do you have the right to work in Ireland?")
        self.assertEqual(auth.source, "undecided")
        prefs["authorized_to_work_ie"] = True
        auth = answers.fact_answers(self.profile, job)[0]
        self.assertEqual((auth.body, auth.source), ("Yes", "profile"))


if __name__ == "__main__":
    unittest.main()
