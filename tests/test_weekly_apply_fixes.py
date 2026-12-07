"""Two bugs the council found in weekly-apply (2026-12-06): Keep hid a dated
follow-up, and a crashed first run cost the week its line."""

from __future__ import annotations

import sqlite3
import tempfile
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

from jsa import approvals, daily, db
from tests.test_daily import Tracker, local_noon


class TestKeepHidesAnOwnerSetFollowUp(unittest.TestCase):
    """(b) Keep sets snoozed_until; due_items skips snoozed rows before it
    looks at an owner-set next_action_due."""

    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.path = self.dir / "jobsearch.db"
        db.init_db(self.path)
        self.con = db.connect(self.path)
        self.addCleanup(self.con.close)
        self.con.execute("INSERT INTO companies (id,name,slug) VALUES (1,'Acme','acme')")
        self.con.execute("INSERT INTO jobs (id,company_id,title,url) VALUES "
                         "(1,1,'Support Engineer','https://acme.test/1')")
        self.today = date(2026, 12, 6)
        self.con.execute(
            "INSERT INTO applications (id,job_id,status,next_action,next_action_due,"
            "last_activity_at,saved_at) VALUES (1,1,'saved','Email the recruiter',?,?,?)",
            ((self.today + timedelta(days=2)).isoformat(),
             "2026-11-01T12:00:00Z", "2026-11-01T12:00:00Z"))
        self.con.commit()

    def test_follow_up_due_in_two_days_is_listed_before_keep(self):
        items = approvals.due_items(self.con, today=self.today)
        self.assertEqual([i.job_id for i in items], [1])

    def test_keep_does_not_hide_a_follow_up_the_owner_dated(self):
        until = (self.today + timedelta(days=7)).isoformat()
        self.con.execute("UPDATE applications SET snoozed_until = ? WHERE job_id = 1",
                         (until,))
        self.con.commit()
        items = approvals.due_items(self.con, today=self.today)
        self.assertEqual([i.job_id for i in items], [1],
                         "Keep hid a follow-up the owner dated for 2 days out")

    def test_kept_job_moved_to_applied_with_a_due_date_is_listed(self):
        until = (self.today + timedelta(days=7)).isoformat()
        self.con.execute("UPDATE applications SET status='applied', snoozed_until = ? "
                         "WHERE job_id = 1", (until,))
        self.con.commit()
        items = approvals.due_items(self.con, today=self.today)
        self.assertEqual([i.job_id for i in items], [1])

    def test_keep_still_hides_a_quiet_undated_saved_job(self):
        until = (self.today + timedelta(days=7)).isoformat()
        self.con.execute("UPDATE applications SET next_action_due=NULL, "
                         "snoozed_until = ? WHERE job_id = 1", (until,))
        self.con.commit()
        self.assertEqual(approvals.due_items(self.con, today=self.today), [])


class TestACrashedFirstRunKeepsTheWeeksLine(Tracker):
    """(a) last_run counts an unfinished daily_runs row, so a first run of the
    week that crashed before finishing means no later run that week reports."""

    def test_a_crashed_first_run_does_not_cost_the_week_its_line(self):
        con = self.con()
        # Monday 2026-11-30: a run started and never finished (finished_at NULL).
        con.execute("INSERT INTO daily_runs (started_at) VALUES (?)",
                    (local_noon(date(2026, 11, 30), 7),))
        con.commit()
        with mock.patch("jsa.daily._backup", return_value=daily.Step("backup", "ok")), \
             mock.patch("jsa.daily._discover", return_value=daily.Step("discover", "ok")), \
             mock.patch("jsa.daily._inbox", return_value=daily.Step("inbox", "ok")):
            now = datetime.fromisoformat(
                local_noon(date(2026, 12, 1), 7).replace("Z", "+00:00"))
            result = daily.run(db_path=self.path, now=now)
        self.assertIn("week", result.summary,
                      "the crashed Monday run was never reported, and Tuesday's "
                      "run skipped the weekly line")


class TestDueBeforeTheUpgrade(unittest.TestCase):
    """Passing check, kept: jsa due on a tracker without snoozed_until."""

    def test_due_items_on_a_tracker_with_no_snoozed_column(self):
        con = sqlite3.connect(":memory:")
        self.addCleanup(con.close)   # CI's 3.13 job fails on an unclosed connection
        con.row_factory = sqlite3.Row
        con.executescript(
            "CREATE TABLE companies (id INTEGER PRIMARY KEY, name TEXT);"
            "CREATE TABLE jobs (id INTEGER PRIMARY KEY, company_id INTEGER, title TEXT);"
            "CREATE TABLE applications (id INTEGER PRIMARY KEY, job_id INTEGER, status TEXT,"
            " next_action TEXT, next_action_due TEXT, last_activity_at TEXT,"
            " archived_at TEXT);"
            "INSERT INTO companies VALUES (1,'Acme');"
            "INSERT INTO jobs VALUES (1,1,'R');"
            "INSERT INTO applications VALUES (1,1,'applied','x','2026-12-07',NULL,NULL);")
        items = approvals.due_items(con, today=date(2026, 12, 6))
        self.assertEqual(len(items), 1)


if __name__ == "__main__":
    unittest.main()
