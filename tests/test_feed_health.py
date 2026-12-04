"""Feed health across runs (plan 2026-12-03-feed-health).

Measured 2026-12-03: the last 10 daily runs were all "failed" on discovery,
because the same 13 feeds (12 Workday boards and The Muse) were refused for
a rate limit run after run. These tests use fictional feeds only.
"""

import shutil
import tempfile
import unittest
from pathlib import Path

from jsa import db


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

    def columns(self, con):
        return {r["name"] for r in con.execute("PRAGMA table_info(sources)")}


class TestSchema(TrackerCase):
    def make_old(self, rows):
        """A tracker from before the columns existed, with `rows` of
        (name, last_status, last_polled_at)."""
        con = self.con()
        con.execute("ALTER TABLE sources DROP COLUMN fail_streak")
        con.execute("ALTER TABLE sources DROP COLUMN last_ok_at")
        for name, status, polled in rows:
            con.execute("INSERT INTO sources (name, kind, url, last_status, last_polled_at) "
                        "VALUES (?, 'greenhouse', 'https://x.test', ?, ?)",
                        (name, status, polled))
        con.commit()

    def test_upgrading_an_old_tracker_adds_both_columns_and_keeps_rows(self):
        self.make_old([("a-greenhouse", "ok", "2026-11-01T07:00:00Z"),
                       ("b-greenhouse", "FAIL rate limited (429)", "2026-11-02T07:00:00Z"),
                       ("c-greenhouse", None, None)])
        self.assertNotIn("fail_streak", self.columns(self.con()))
        applied = db.upgrade(self.path)
        self.assertIn("sources.fail_streak", applied)
        self.assertIn("sources.last_ok_at", applied)
        con = self.con()
        self.assertTrue({"fail_streak", "last_ok_at"} <= self.columns(con))
        rows = {r["name"]: r for r in con.execute(
            "SELECT name, fail_streak, last_ok_at FROM sources")}
        self.assertEqual(len(rows), 3)
        # What the old columns already say is carried over, and no more: a
        # feed whose last poll worked was ok then; one whose last poll failed
        # has failed at least once; when it last worked is not known.
        self.assertEqual((rows["a-greenhouse"]["fail_streak"],
                          rows["a-greenhouse"]["last_ok_at"]), (0, "2026-11-01T07:00:00Z"))
        self.assertEqual((rows["b-greenhouse"]["fail_streak"],
                          rows["b-greenhouse"]["last_ok_at"]), (1, None))
        self.assertEqual((rows["c-greenhouse"]["fail_streak"],
                          rows["c-greenhouse"]["last_ok_at"]), (0, None))
        self.assertEqual(db.upgrade(self.path), [])


class TestMarkPolled(TrackerCase):
    def source(self, con):
        return db.upsert_source(con, name="acme-greenhouse", kind="greenhouse",
                                url="https://x.test", company_id=None)

    def row(self, con, sid):
        return con.execute("SELECT fail_streak, last_ok_at, last_status, last_polled_at "
                           "FROM sources WHERE id = ?", (sid,)).fetchone()

    def test_a_failure_adds_one_and_ok_resets_and_stamps(self):
        con = self.con()
        sid = self.source(con)
        self.assertEqual(self.row(con, sid)["fail_streak"], 0)
        db.mark_source_polled(con, sid, "FAIL rate limited (429)")
        db.mark_source_polled(con, sid, "FAIL rate limited (429)")
        row = self.row(con, sid)
        self.assertEqual(row["fail_streak"], 2)
        self.assertIsNone(row["last_ok_at"])
        db.mark_source_polled(con, sid, "ok")
        row = self.row(con, sid)
        self.assertEqual(row["fail_streak"], 0)
        self.assertEqual(row["last_ok_at"], row["last_polled_at"])
        db.mark_source_polled(con, sid, "FAIL HTTP 503")
        row = self.row(con, sid)
        self.assertEqual(row["fail_streak"], 1)
        self.assertIsNotNone(row["last_ok_at"])        # kept from the ok poll


if __name__ == "__main__":
    unittest.main()
