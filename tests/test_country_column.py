"""`jobs.country` (country switch plan, step 3): which country each stored
posting is in, "US", "CA", "CA US", or NULL for unknown. Fictional rows,
no network."""

import shutil
import tempfile
import unittest
from pathlib import Path

from jsa import db

ROWS = [("Austin, TX", "greenhouse", "US"),
        ("Toronto, ON", "greenhouse", "CA"),
        ("Remote (United States | Canada)", "ashby", "CA US"),
        ("Remote", "ashby", None),
        ("Remote", "usajobs", "US")]


class TrackerCase(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.path = self.dir / "t.db"
        db.init_db(self.path)

    def con(self):
        con = db.connect(self.path)
        self.addCleanup(con.close)
        return con

    def add_rows(self, con, with_country=True):
        cid = db.upsert_company(con, name="Example Co", slug="example-co")
        for n, (location, kind, _) in enumerate(ROWS):
            sid = con.execute(
                "INSERT INTO sources (company_id, name, kind, url) VALUES (?, ?, ?, ?)",
                (cid, f"s{n}", kind, f"https://board{n}.test")).lastrowid
            con.execute("INSERT INTO jobs (company_id, source_id, external_id, title, "
                        "location, url) VALUES (?, ?, ?, 'Support Engineer', ?, ?)",
                        (cid, sid, f"x{n}", location, f"https://board{n}.test/{n}"))
        con.commit()

    def countries(self, con):
        return [r["country"] for r in con.execute("SELECT country FROM jobs ORDER BY id")]


class TestTheColumn(TrackerCase):
    def test_a_fresh_tracker_has_it(self):
        cols = {r["name"] for r in self.con().execute("PRAGMA table_info(jobs)")}
        self.assertIn("country", cols)

    def test_an_old_tracker_is_upgraded_and_filled(self):
        con = self.con()
        con.execute("DROP VIEW v_new_matches")      # an old one never named it
        con.execute("ALTER TABLE jobs DROP COLUMN country")
        self.add_rows(con)
        con.close()
        applied = db.upgrade(self.path)
        self.assertIn("jobs.country", applied)
        self.assertEqual(self.countries(self.con()), [c for *_, c in ROWS])
        cols = {r["name"] for r in self.con().execute("PRAGMA table_info(v_new_matches)")}
        self.assertIn("country", cols)

    def test_backfill_reads_the_location_and_the_source(self):
        con = self.con()
        self.add_rows(con)
        con.execute("UPDATE jobs SET country = NULL")
        self.assertEqual(db.backfill_country(con), len(ROWS))
        self.assertEqual(self.countries(con), [c for *_, c in ROWS])

    def test_rescore_fills_it(self):
        from jsa import discover
        from jsa.config import Preferences
        con = self.con()
        self.add_rows(con)
        con.execute("UPDATE jobs SET country = NULL")
        prefs = Preferences.from_profile({"job_search_preferences": {
            "target_titles": ["Support Engineer"], "locations": ["Remote"]}})
        discover.rescore(con, prefs)
        self.assertEqual(self.countries(con), [c for *_, c in ROWS])

    def test_upsert_fills_it(self):
        con = self.con()
        cid = db.upsert_company(con, name="Example Co", slug="example-co")
        jid, _ = db.upsert_job(con, {"company_id": cid, "title": "Analyst",
                                     "location": "Calgary", "url": "https://x.test/1"})
        self.assertEqual(con.execute("SELECT country FROM jobs WHERE id = ?",
                                     (jid,)).fetchone()[0], "CA")
        jid, _ = db.upsert_job(con, {"company_id": cid, "title": "Analyst 2",
                                     "location": "Remote", "country": "US",
                                     "url": "https://x.test/2"})
        self.assertEqual(con.execute("SELECT country FROM jobs WHERE id = ?",
                                     (jid,)).fetchone()[0], "US")


if __name__ == "__main__":
    unittest.main()
