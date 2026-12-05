"""Plan warm-paths, phase 3 (2026-12-04): a refused outreach draft leaves a
trace. 59 outreach model calls between 2026-10-11 and 2026-10-26 left no
row at all: a refusal raised before the insert. Now the contact's
`refused_drafts` goes up by one; the refused text is never stored and no
`outreach` row is made. The model is mocked: no call is made here."""

import shutil
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from jsa import db, outreach
from jsa.tailor import FabricationError
from tests.test_web_documents import Sandbox, make_client, tailor_profile

REFUSED_BODY = "Hi Dana, I diagnosed escalations at a rocket factory."


def refusing_attempts(*args, **kwargs):
    """What outreach.attempts returns when the check keeps refusing."""
    return REFUSED_BODY, ["diagnosed", "escalations"], [], [REFUSED_BODY]


class TestARefusalIsCounted(unittest.TestCase):
    def setUp(self):
        self.box = Sandbox()
        self.addCleanup(self.box.cleanup)
        con = self.box.connect()
        con.execute("INSERT INTO contacts (id, company_id, name, relationship) "
                    "VALUES (1, 1, 'Dana Reyes', 'warm')")
        con.commit()
        con.close()
        self.client, self.app = make_client(self.box.db, self.box.out,
                                            profile=tailor_profile())
        self.csrf = self.app.state.csrf_token

    def one(self, sql):
        con = self.box.connect()
        try:
            return con.execute(sql).fetchone()[0]
        finally:
            con.close()

    def draft(self):
        with mock.patch("jsa.outreach.attempts", side_effect=refusing_attempts), \
             mock.patch("jsa.llm.complete") as model:
            r = self.client.post("/job/1/outreach", data={
                "csrf": self.csrf, "contact_id": 1, "channel": "linkedin_connect",
                "purpose": "referral_ask"}, follow_redirects=False)
        model.assert_not_called()
        return r

    def test_a_mocked_refusal_counts_one_and_makes_no_outreach_row(self):
        self.assertEqual(self.one("SELECT refused_drafts FROM contacts WHERE id = 1"), 0)
        r = self.draft()
        self.assertIn("bad=1", r.headers["location"])
        self.assertEqual(self.one("SELECT refused_drafts FROM contacts WHERE id = 1"), 1)
        self.assertEqual(self.one("SELECT COUNT(*) FROM outreach"), 0)
        self.assertEqual(self.one("SELECT COUNT(*) FROM approvals"), 0)
        self.draft()
        self.assertEqual(self.one("SELECT refused_drafts FROM contacts WHERE id = 1"), 2)

    def test_the_refused_text_is_stored_nowhere(self):
        self.draft()
        con = sqlite3.connect(self.box.db)
        try:
            for (table,) in con.execute(
                    "SELECT name FROM sqlite_master WHERE type = 'table'").fetchall():
                for row in con.execute(f"SELECT * FROM {table}").fetchall():
                    self.assertFalse(any("rocket factory" in str(v) for v in row), table)
        finally:
            con.close()

    def draft_form(self):
        page = self.client.get("/job/1").text
        start = page.index('name="contact_id" value="1"')
        return page[start:page.index("</form>", start)]

    def test_the_job_page_shows_the_count_beside_the_draft_button(self):
        self.assertNotIn("refused", self.draft_form())
        self.draft()
        self.assertIn("1 draft refused", self.draft_form())
        self.draft()
        self.assertIn("2 drafts refused", self.draft_form())

    def test_a_draft_that_passes_counts_nothing(self):
        passing = ("Hi Dana, hello.", [], [], ["Hi Dana, hello."])
        con = self.box.connect()
        try:
            with mock.patch("jsa.outreach.attempts", return_value=passing), \
                 mock.patch("jsa.outreach.verify_message"):
                outreach.draft(con, tailor_profile(), contact_id=1, job_id=1)
            self.assertEqual(con.execute("SELECT refused_drafts FROM contacts "
                                         "WHERE id = 1").fetchone()[0], 0)
            self.assertEqual(con.execute("SELECT COUNT(*) FROM outreach").fetchone()[0], 1)
        finally:
            con.close()

    def test_draft_counts_it_itself_for_the_command_line_too(self):
        con = self.box.connect()
        try:
            with mock.patch("jsa.outreach.attempts", side_effect=refusing_attempts), \
                 self.assertRaises(FabricationError):
                outreach.draft(con, tailor_profile(), contact_id=1, job_id=1)
            self.assertEqual(con.execute("SELECT refused_drafts FROM contacts "
                                         "WHERE id = 1").fetchone()[0], 1)
        finally:
            con.close()


class TestAnOlderTracker(unittest.TestCase):
    def test_migrate_adds_the_column_at_zero(self):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, True)
        path = tmp / "old.db"
        db.init_db(path)
        con = sqlite3.connect(path)
        try:
            con.execute("INSERT INTO contacts (id, name) VALUES (1, 'Dana Reyes')")
            con.execute("ALTER TABLE contacts DROP COLUMN refused_drafts")
            con.commit()
        finally:
            con.close()
        changed = db.upgrade(path)
        self.assertIn("contacts.refused_drafts", changed)
        con = sqlite3.connect(path)
        try:
            self.assertEqual(con.execute("SELECT refused_drafts FROM contacts").fetchone(),
                             (0,))
        finally:
            con.close()


if __name__ == "__main__":
    unittest.main()
