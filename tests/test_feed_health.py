"""Feed health across runs (plan 2026-12-03-feed-health).

Measured 2026-12-03: the last 10 daily runs were all "failed" on discovery,
because the same 13 feeds (12 Workday boards and The Muse) were refused for
a rate limit run after run. These tests use fictional feeds only.
"""

import shutil
import tempfile
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

from jsa import db, sources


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


GREENHOUSE = {"company": "Acme", "slug": "acme", "kind": "greenhouse",
              "verified": True, "board": "acme"}
PROFILE = {"job_search_preferences": {"target_titles": ["Software Engineer"],
                                      "locations": ["Remote (US)"],
                                      "compensation_floor_usd": "no_floor"}}


class DiscoverCase(TrackerCase):
    """discover() against the temp tracker, with `fetch` answering for the feed."""

    def discover(self, entries, fetch):
        from jsa import discover
        real = db.connect
        self.calls = []

        def counted(entry):
            self.calls.append(entry["company"])
            return fetch(entry)
        with mock.patch("jsa.discover.load_profile", return_value=PROFILE), \
             mock.patch("jsa.discover.load_sources", return_value=entries), \
             mock.patch("jsa.db.upgrade", return_value=[]), \
             mock.patch("jsa.db.connect", side_effect=lambda *a, **k: real(self.path)), \
             mock.patch("jsa.sources.fetch", side_effect=counted):
            return discover.discover(min_score=0.0)

    def age(self, days):
        """Move every poll `days` back, as if the last run was then."""
        when = (datetime.now(timezone.utc) - timedelta(days=days)).strftime(
            "%Y-%m-%dT%H:%M:%SZ")
        con = self.con()
        con.execute("UPDATE sources SET last_polled_at = ?", (when,))
        con.commit()


def limited(_entry):
    return sources.FetchResult(False, [], "rate limited by Acme (429)")


def works(_entry):
    return sources.FetchResult(True, [], "ok")


def broken(_entry):
    return sources.FetchResult(False, [], "HTTPStatusError: 404")


class TestBackOff(DiscoverCase):
    def test_two_rate_limits_in_a_row_skip_the_next_run_inside_the_window(self):
        self.discover([GREENHOUSE], limited)
        self.discover([GREENHOUSE], limited)
        self.assertEqual(self.calls, ["Acme"])
        (report,) = self.discover([GREENHOUSE], limited)
        self.assertEqual(self.calls, [])                 # not requested at all
        tomorrow = (date.today() + timedelta(days=1)).isoformat()
        self.assertEqual(report.status,
                         f"skipped: rate limited 2 runs in a row, next try {tomorrow}")
        self.assertTrue(report.known)
        # A skip is not a poll: the streak stays as it was.
        row = self.con().execute("SELECT fail_streak FROM sources").fetchone()
        self.assertEqual(row["fail_streak"], 2)

    def test_one_rate_limit_is_not_enough(self):
        self.discover([GREENHOUSE], limited)
        self.discover([GREENHOUSE], limited)
        self.assertEqual(self.calls, ["Acme"])

    def test_the_window_grows_1_2_4_7_and_stops_at_7(self):
        from jsa import discover
        self.assertEqual(discover.BACKOFF_DAYS, (1, 2, 4, 7))
        expected = {1: None, 2: 1, 3: 2, 4: 4, 5: 7, 6: 7, 9: 7}
        for streak, wait in expected.items():
            row = {"fail_streak": streak, "last_status": "FAIL rate limited (429)",
                   "last_polled_at": "2026-11-01T12:00:00Z"}
            want = None if wait is None else (
                db.local_date(row["last_polled_at"]) + timedelta(days=wait))
            self.assertEqual(discover.next_try(row), want, streak)

    def test_outside_the_window_it_is_tried_again(self):
        self.discover([GREENHOUSE], limited)
        self.discover([GREENHOUSE], limited)
        self.age(1)
        (report,) = self.discover([GREENHOUSE], works)
        self.assertEqual(self.calls, ["Acme"])
        self.assertEqual(report.status, "ok")
        row = self.con().execute("SELECT fail_streak, last_ok_at FROM sources").fetchone()
        self.assertEqual(row["fail_streak"], 0)
        self.assertIsNotNone(row["last_ok_at"])

    def test_other_failures_are_not_backed_off(self):
        # Only a rate limit is a reason to ask less often; a broken feed is
        # still tried each run so the failure stays in front of the owner.
        for _ in range(3):
            self.discover([GREENHOUSE], broken)
        self.assertEqual(self.calls, ["Acme"])

    def test_a_repeated_rate_limit_is_known_and_a_first_one_is_not(self):
        (first,) = self.discover([GREENHOUSE], limited)
        self.assertTrue(first.status.startswith("FAIL"))
        self.assertFalse(first.known)
        self.age(3)
        (second,) = self.discover([GREENHOUSE], limited)
        self.assertTrue(second.known)
        self.assertEqual(second.streak, 2)
        self.age(3)
        (third,) = self.discover([GREENHOUSE], broken)
        self.assertFalse(third.known)                    # a new kind of failure


if __name__ == "__main__":
    unittest.main()
