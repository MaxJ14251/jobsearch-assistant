""""Can the extension fill this?" on saved Pipeline cards (plan
competitor-gaps D4, 2026-12-13). Read from the form's address by the host
rules the extension runs on. Fictional boards and postings only."""

import shutil
import tempfile
import unittest
from pathlib import Path

from jsa import db
from jsa.applyqueue import fill_badge

GH_API = "https://boards-api.greenhouse.io/v1/boards/riverton/jobs?content=true"
LEVER_API = "https://api.lever.co/v0/postings/riverton?mode=json"
ASHBY_API = "https://api.ashbyhq.com/posting-api/job-board/riverton"
WD_API = "https://riverton.wd5.myworkdayjobs.com/wday/cxs/riverton/External/jobs"
UUID = "0a1b2c3d-0000-4000-8000-000000000001"


class TestTheBadge(unittest.TestCase):
    def test_boards_the_extension_fills(self):
        self.assertEqual(fill_badge("greenhouse", GH_API, "4012345", None),
                         ("fillable", "Greenhouse"))
        self.assertEqual(fill_badge("lever", LEVER_API, UUID, None), ("fillable", "Lever"))
        self.assertEqual(fill_badge("ashby", ASHBY_API, UUID, None), ("fillable", "Ashby"))

    def test_a_job_added_by_its_link(self):
        self.assertEqual(fill_badge("manual", None, None,
                                    "https://job-boards.greenhouse.io/riverton/jobs/4012345"),
                         ("fillable", "Greenhouse"))

    def test_by_hand(self):
        self.assertEqual(fill_badge("workday", WD_API, "R-1",
                                    "https://riverton.wd5.myworkdayjobs.com/en-US/External/job/X_R-1"),
                         ("by_hand", "Workday"))
        # Workday's other host, found on a tracker copy 2026-12-13.
        self.assertEqual(fill_badge("custom", "https://careers.riverton.test/feed", None,
                                    "https://wd3.myworkdaysite.com/recruiting/riverton/External/job/X"),
                         ("by_hand", "Workday"))
        self.assertEqual(fill_badge("rss", None, None, "https://careers.riverton.test/1"),
                         ("by_hand", "other"))
        self.assertEqual(fill_badge(None, None, None, None), ("by_hand", "other"))

    def test_a_look_alike_host_is_not_a_board(self):
        self.assertEqual(fill_badge("manual", None, None,
                                    "https://jobs.lever.co.example.test/riverton/" + UUID),
                         ("by_hand", "other"))
        self.assertEqual(fill_badge("manual", None, None,
                                    "https://greenhouse.io.example.test/riverton/jobs/1"),
                         ("by_hand", "other"))


class TestPipelineCards(unittest.TestCase):
    def setUp(self):
        from fastapi.testclient import TestClient
        from jsa import web
        self.dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.path = self.dir / "t.db"
        db.init_db(self.path)
        self.con = db.connect(self.path)
        self.addCleanup(self.con.close)
        self.cid = db.upsert_company(self.con, name="Riverton Grid", slug="riverton")
        self.client = TestClient(web.create_app(db_path=self.path, output_dir=self.dir,
                                                profile_loader=lambda: {}),
                                 base_url="http://127.0.0.1:8765")

    def app(self, n, kind, api, external_id, url, status):
        sid = db.upsert_source(self.con, name=f"riverton-{kind}-{n}", kind=kind, url=api,
                               company_id=self.cid)
        self.con.execute(
            "INSERT INTO jobs (id, company_id, source_id, external_id, title, url) "
            "VALUES (?, ?, ?, ?, ?, ?)", (n, self.cid, sid, external_id, f"Role {n}", url))
        self.con.execute("INSERT INTO applications (job_id, status) VALUES (?, ?)", (n, status))
        self.con.commit()

    def card(self, page, n):
        start = page.index(f'id="app-{n}"')
        return page[start:page.find('<div class="card"', start + 1)]

    def test_saved_cards_say_which(self):
        self.app(1, "greenhouse", GH_API, "4012345",
                 "https://job-boards.greenhouse.io/riverton/jobs/4012345", "saved")
        self.app(2, "workday", WD_API, "R-1",
                 "https://riverton.wd5.myworkdayjobs.com/en-US/External/job/X_R-1", "ready")
        self.app(3, "rss", "https://careers.riverton.test/feed.xml", "r3", "https://careers.riverton.test/3", "drafting")
        self.app(4, "lever", LEVER_API, UUID, f"https://jobs.lever.co/riverton/{UUID}", "applied")
        page = self.client.get("/pipeline").text
        self.assertIn("fillable (Greenhouse)", self.card(page, 1))
        self.assertIn("fill by hand (Workday)", self.card(page, 2))
        self.assertIn("fill by hand (other)", self.card(page, 3))
        # Applied already: the badge has nothing left to say.
        self.assertNotIn("fillable", self.card(page, 4))
        self.assertNotIn("fill by hand", self.card(page, 4))


if __name__ == "__main__":
    unittest.main()
