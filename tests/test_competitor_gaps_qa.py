"""QA and security probes for plan competitor-gaps (2026-12-13).
Fictional data only. Input that reaches SQL, a URL or a page."""

import copy
import logging
import shutil
import tempfile
import unittest
from pathlib import Path

from jsa import applyqueue, db
from tests.test_interview_kit import PROFILE, POSTING


class QA(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.path = self.dir / "t.db"
        db.init_db(self.path)
        self.con = db.connect(self.path)
        self.addCleanup(self.con.close)
        cid = db.upsert_company(self.con, name="Riverton Grid", slug="riverton")
        self.con.execute(
            "INSERT INTO jobs (id, company_id, title, location, url, description) "
            "VALUES (1, ?, 'Support Engineer', 'Austin, TX', 'https://x.test/1', ?)",
            (cid, POSTING))
        self.con.execute("INSERT INTO applications (id, job_id, status) VALUES (5, 1, 'phone_screen')")
        self.con.commit()
        self.profile = copy.deepcopy(PROFILE)
        from fastapi.testclient import TestClient
        from jsa import web
        self.client = TestClient(web.create_app(db_path=self.path, output_dir=self.dir,
                                                profile_loader=lambda: self.profile),
                                 base_url="http://127.0.0.1:8765",
                                 raise_server_exceptions=False)
        self.csrf = self.client.app.state.csrf_token


class TestSelfCheckInput(QA):
    def test_a_job_param_that_is_not_an_id_never_errors(self):
        # str.isdigit() is true for "²" and for 30-digit numbers; int() or
        # sqlite then raise. A bad query string must give a page, not a 500.
        for job in ("²", "٣", "9" * 30, "1; DROP TABLE jobs", "-1", "1 OR 1=1", ""):
            with self.subTest(job=job):
                self.assertEqual(self.client.get("/self-check", params={"job": job}).status_code, 200)
                r = self.client.post("/self-check", data={"csrf": self.csrf, "answer": "hi", "job": job})
                self.assertEqual(r.status_code, 200)
        self.assertEqual(self.con.execute("SELECT COUNT(*) FROM jobs").fetchone()[0], 1)

    def test_the_answer_is_not_logged_or_stored(self):
        marker = "zebra-quartz-7741"
        with self.assertLogs(level="DEBUG") as logs:
            logging.getLogger("probe").debug("start")
            self.client.post("/self-check", data={"csrf": self.csrf, "answer": marker})
        self.assertFalse([l for l in logs.output if marker in l])
        self.assertNotIn(marker, "\n".join(self.con.iterdump()))
        self.assertFalse([p for p in self.dir.rglob("*") if p.is_file()
                          and marker.encode() in p.read_bytes()])

    def test_markup_in_the_answer_and_the_posting_is_escaped(self):
        self.con.execute("UPDATE jobs SET title = '<img src=x onerror=alert(1)>', "
                         "description = ? WHERE id = 1", ("<script>bad()</script>\nWhat you'll bring\n- <b>SQL</b>\n",))
        self.con.commit()
        self.profile["experience"][0]["bullets"][0]["text"] = "Used <i>SQL</i> daily to fix <script>x</script> things."
        pages = [self.client.get("/job/1/day-sheet").text,
                 self.client.post("/self-check", data={"csrf": self.csrf, "job": "1",
                      "answer": "</textarea><script>x()</script> I used <i>SQL</i> daily to fix things."}).text,
                 self.client.get("/self-check?job=1").text]
        for page in pages:
            for raw in ("<script>bad()", "<script>x", "<img src=x", "</textarea><script", "<i>SQL"):
                self.assertNotIn(raw, page)

    def test_post_without_the_token_is_refused(self):
        for data in ({"answer": "x"}, {"csrf": "wrong", "answer": "x"}):
            self.assertEqual(self.client.post("/self-check", data=data).status_code, 403)

    def test_an_oversized_answer_is_cut_not_crashing(self):
        r = self.client.post("/self-check", data={"csrf": self.csrf, "answer": "word " * 30000})
        self.assertEqual(r.status_code, 200)
        self.assertIn("Only the first", r.text)


class TestDaySheetInput(QA):
    def test_odd_ids_give_a_page_or_a_refusal_never_a_crash(self):
        for jid in ("abc", "0", "-1", "99999", "1%20OR%201=1", "1;--"):
            with self.subTest(jid=jid):
                self.assertIn(self.client.get(f"/job/{jid}/day-sheet").status_code, (404, 422))


class TestBadgeHosts(unittest.TestCase):
    def badge(self, url, kind="greenhouse"):
        return applyqueue.fill_badge(kind, None, None, url)

    def test_hostile_urls_are_never_fillable(self):
        for url in ("https://jobs.lever.co.evil.test/x", "https://evil.test/jobs.lever.co/x",
                    "https://jobs.lever.co@evil.test/x", "https://evilgreenhouse.io/x",
                    "https://boards.greenhouse.io.evil.test/x",
                    "http://[bad/greenhouse.io", "https://jobs.ashbyhq.com.evil.test/",
                    "javascript:alert(1)", "", None):
            with self.subTest(url=url):
                self.assertEqual(self.badge(url, kind=None)[0], "by_hand")


if __name__ == "__main__":
    unittest.main()
