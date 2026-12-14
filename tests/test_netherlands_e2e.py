"""A made-up Utrecht job seeker, end to end, and a made-up US one following
the Netherlands (Netherlands plan, Done-when 10; ADR 0045).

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

DUTCH = ("Wij zoeken een collega voor ons team. Je helpt onze klanten met de software en "
         "bent verantwoordelijk voor de kwaliteit van de antwoorden. Wij bieden jou een "
         "salaris dat bij je past, en een cultuur waar vertrouwen centraal staat. ")
POSTINGS = [
    # id, title, location, remote, description
    (1, "Support Engineer (m/v/x)", "Utrecht, Utrecht, Netherlands", "onsite",
     "Help customers in Utrecht. Salary: €55,000 - €65,000 per year."),
    (2, "Customer Support Engineer", "Amsterdam, Netherlands", "hybrid",
     "Answer technical questions. Salaris: €60.000 - €70.000 bruto per jaar."),
    (3, "Support Engineer", "Remote - The Netherlands", "remote",
     "Remote anywhere in the country. Salaris: €4.500,- bruto per maand."),
    (4, "Support Engineer", "Austin, TX", "onsite",
     "Help customers in Texas. Pay range: $120,000 - $150,000 USD."),
    (5, "Support Engineer", "Amersfoort, NL", "onsite",
     DUTCH + "Salaris: €52.000 - €60.000 bruto per jaar. "),
]


def utrecht_profile() -> dict:
    data = yaml.safe_load((ROOT / "jsa" / "resources" / "master_profile.example.yaml")
                          .read_text(encoding="utf-8"))
    data = copy.deepcopy(data)
    prefs = data.setdefault("job_search_preferences", {})
    prefs.update({"country": "NL", "target_titles": ["Support Engineer"],
                  "locations": ["Utrecht", "Remote (Netherlands)"], "home_location": "Utrecht",
                  "radius": 40, "work_authorization": "EU citizen"})
    prefs.pop("radius_miles", None)
    prefs.pop("compensation_floor_usd", None)
    prefs["compensation_floor"] = "no_floor"
    return data


class TestUtrechtEndToEnd(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from fastapi.testclient import TestClient

        from jsa import db, discover, sources, web
        from jsa.config import Preferences
        cls.addClassCleanup(countries.activate, countries.DEFAULT)
        countries.activate("NL")          # what loading an NL profile does
        cls.work = Path(tempfile.mkdtemp())
        cls.addClassCleanup(shutil.rmtree, cls.work, True)
        path, out = cls.work / "t.db", cls.work / "output"
        out.mkdir()
        db.init_db(path)
        con = db.connect(path)
        cls.addClassCleanup(con.close)
        con.execute("INSERT INTO companies (id,name,slug) VALUES (1,'Voorbeeld Support','voorbeeld')")
        for jid, title, loc, remote, text in POSTINGS:
            con.execute(
                "INSERT INTO jobs (id,company_id,title,location,remote,url,description,"
                "discovered_at,dedup_key,track) VALUES (?,?,?,?,?,?,?,?,?,?)",
                (jid, 1, title, loc, remote, f"https://jobs.ashbyhq.com/voorbeeld/{jid}",
                 text * 3, "2026-12-13T12:00:00Z", f"{jid}", "engineering"))
        cls.profile = utrecht_profile()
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

    def test_dutch_postings_score_and_the_us_is_abroad(self):
        for jid in (1, 2, 3, 5):
            with self.subTest(job=jid):
                self.assertGreater(self.jobs[jid]["match_score"], 0)
        self.assertEqual(self.jobs[4]["match_score"], 0)
        self.assertIn("outside the Netherlands", json.loads(self.jobs[4]["match_reasons"])[0])

    def test_countries_are_decided(self):
        self.assertEqual({j: self.jobs[j]["country"] for j in self.jobs},
                         {1: "NL", 2: "NL", 3: "NL", 4: "US", 5: "NL"})

    def test_pay_is_read_in_euros(self):
        for jid, low, high in ((1, 55000, 65000), (2, 60000, 70000), (3, 54000, 54000),
                               (5, 52000, 60000)):
            with self.subTest(job=jid):
                job = self.jobs[jid]
                self.assertEqual((job["salary_min"], job["salary_max"],
                                  job["salary_currency"]), (low, high, "EUR"))

    def test_distance_reasons_are_in_km(self):
        reasons = " ".join(json.loads(self.jobs[5]["match_reasons"]))
        self.assertRegex(reasons, r"\d+ km away, inside your 40-km radius")

    def test_the_title_marker_and_the_language(self):
        reasons = json.loads(self.jobs[1]["match_reasons"])
        self.assertTrue(reasons[0].startswith("title matches"), reasons[0])
        self.assertIn("Written in Dutch", json.loads(self.jobs[5]["match_reasons"]))
        self.assertNotIn("Written in Dutch", json.loads(self.jobs[2]["match_reasons"]))

    def test_matches_speak_km_and_the_netherlands(self):
        page = self.client.get("/").text
        self.assertIn("within 40 km of Utrecht", page)
        self.assertIn("Amersfoort", page)
        self.assertNotIn("Austin, TX", page)
        page = self.client.get("/?anywhere=1").text
        self.assertIn("anywhere in the Netherlands", page)

    def test_no_page_speaks_us_wording(self):
        import html
        terms = re.compile(r"\bZIP\b|\bzip code|\bmiles?\b|\bmi\b|USAJOBS|lower 48|\bU\.S\.|"
                           r"United States|\bUSD\b", re.I)
        # /about-data is left out: with no education data for the Netherlands it still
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


class TestAUSProfileFollowingTheNetherlands(unittest.TestCase):
    """Dutch cards appear only under ?country=NL, and a job in the
    Netherlands is answered only from authorized_to_work_nl."""

    def setUp(self):
        from tests import country_fixture as fx
        from tests.test_web_documents import make_client
        self.addCleanup(countries.activate, countries.DEFAULT)
        folder, clean = fx.scratch()
        self.addCleanup(clean)
        self.profile = copy.deepcopy(fx.PROFILE)
        self.profile["job_search_preferences"]["also_countries"] = ["NL"]
        postings = fx.POSTINGS + [("n1", "Support Engineer (m/v/x)", "Eindhoven, Netherlands",
                                   "onsite", "Salaris: €50.000 - €60.000 bruto per jaar.")]
        with mock.patch.object(fx, "POSTINGS", postings):
            fx.run_discover(folder / "t.db", self.profile)
        self.db = folder / "t.db"
        (folder / "output").mkdir()
        self.client, _ = make_client(self.db, folder / "output", profile=self.profile)
        self.addCleanup(self.client.close)

    def test_a_dutch_view_of_its_own(self):
        text = self.client.get("/?country=NL").text
        switch = text.split('id="country-switch"', 1)[1].split("</nav>", 1)[0]
        self.assertRegex(switch, r"Netherlands <span[^>]*>1</span>")
        self.assertIn("Eindhoven", text)
        self.assertIn("50,000-60,000 EUR", text)
        self.assertNotIn("Austin", text)
        home = self.client.get("/?anywhere=1").text
        self.assertNotIn("Eindhoven, Netherlands", home)
        self.assertIn("Austin", home)

    def test_the_right_to_work_comes_from_the_dutch_key_alone(self):
        import sqlite3

        from jsa import answers
        con = sqlite3.connect(self.db)
        self.addCleanup(con.close)
        con.row_factory = sqlite3.Row
        job = dict(con.execute("SELECT * FROM jobs WHERE external_id = 'n1'").fetchone())
        self.assertEqual(job["country"], "NL")
        prefs = self.profile["job_search_preferences"]
        prefs.update({"work_authorization": "Yes", "authorized_to_work_de": True})
        auth = answers.fact_answers(self.profile, job)[0]
        self.assertEqual(auth.question, "Do you have the right to work in the Netherlands?")
        self.assertEqual(auth.source, "undecided")
        prefs["authorized_to_work_nl"] = True
        auth = answers.fact_answers(self.profile, job)[0]
        self.assertEqual((auth.body, auth.source), ("Yes", "profile"))


if __name__ == "__main__":
    unittest.main()
