"""`jsa export` (plan 2026-12-14-export-applications): the applications as a
CSV a spreadsheet opens. It only reads the tracker. Fictional data only."""

import csv
import hashlib
import io
import tempfile
import unittest
from argparse import Namespace
from contextlib import redirect_stdout
from datetime import date
from pathlib import Path
from unittest import mock

from jsa import db, export

# Marker strings seeded where the export must never look. None may appear.
SECRETS = ("NOTE-MARKER-7731", "CONTACT-MARKER-5512", "DRAFT-MARKER-9043",
           "INBOX-MARKER-2268", "NEXT-MARKER-6107", "fictional.person@example.test",
           "555-0142", "FLOOR-MARKER-88000")

HEADER = ["application id", "job id", "company", "title", "country", "location",
          "stage", "saved", "applied", "last activity", "next action due",
          "applied via", "reached", "closed", "quiet", "archived", "posting URL"]


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class Tracker(unittest.TestCase):
    """A fictional tracker, built the way tests/test_outcomes.py builds one."""

    def setUp(self):
        self.folder = Path(tempfile.mkdtemp())
        self.path = self.folder / "t.db"
        db.init_db(self.path)
        con = db.connect(self.path)
        con.execute("INSERT INTO companies (id,name,slug) VALUES (1,'Acme','acme')")
        con.execute("INSERT INTO companies (id,name,slug) VALUES (2,'Société Générale Test',"
                    "'sgt')")
        con.execute("INSERT INTO companies (id,name,slug) VALUES (3,'=Formula Co','fco')")
        con.execute("INSERT INTO sources (id,name,kind,url) "
                    "VALUES (1,'acme-gh','greenhouse','https://x.test/gh')")
        jobs = [(1, 1, "Support Engineer", "US", "Austin, TX"),
                (2, 2, "Analyste données", "CA", "Montréal, QC"),
                (3, 1, "Solutions Engineer", None, None),        # no country recorded
                (4, 3, "Data Analyst", "", "Remote")]
        for jid, cid, title, country, loc in jobs:
            con.execute(
                "INSERT INTO jobs (id,company_id,source_id,external_id,title,url,country,"
                "location,discovered_at,description) VALUES (?,?,1,?,?,?,?,?,?,?)",
                (jid, cid, f"x{jid}", title, f"https://acme.test/jobs/{jid}", country, loc,
                 "2026-10-01T12:00:00Z", f"Posting text {SECRETS[2]}"))
        con.execute("INSERT INTO contacts (id,name,email,notes) VALUES (1,?,?,?)",
                    (SECRETS[1], SECRETS[5], SECRETS[6]))
        con.execute("INSERT INTO outreach (contact_id,job_id,channel,purpose,draft_body) "
                    "VALUES (1,1,'email','referral_ask',?)", (SECRETS[2],))
        con.execute(
            "INSERT INTO applications (id,job_id,status,saved_at,applied_at,applied_via,"
            "last_activity_at,next_action,next_action_due,referral_contact_id,notes) "
            "VALUES (1,1,'phone_screen','2026-10-01T12:00:00Z','2026-10-03T12:00:00Z',"
            "'employer','2026-10-10T12:00:00Z',?, '2026-10-20',1,?)",
            (SECRETS[4], SECRETS[0]))
        con.execute("INSERT INTO applications (id,job_id,status,saved_at,notes) "
                    "VALUES (2,2,'saved','2026-10-02T12:00:00Z',?)", (SECRETS[0],))
        con.execute("INSERT INTO applications (id,job_id,status,saved_at,archived_at) "
                    "VALUES (3,3,'rejected','2026-10-02T12:00:00Z','2026-10-12T12:00:00Z')")
        con.execute("INSERT INTO applications (id,job_id,status,saved_at,applied_at) "
                    "VALUES (4,4,'applied','2026-09-01T12:00:00Z','2026-09-02T12:00:00Z')")
        for app_id, frm, to, when in ((1, "saved", "applied", "2026-10-03T12:00:00Z"),
                                      (1, "applied", "phone_screen", "2026-10-10T12:00:00Z"),
                                      (3, "saved", "applied", "2026-10-04T12:00:00Z"),
                                      (3, "applied", "rejected", "2026-10-11T12:00:00Z"),
                                      (4, "saved", "applied", "2026-09-02T12:00:00Z")):
            con.execute("INSERT INTO application_events (application_id,from_status,"
                        "to_status,occurred_at,actor,note) VALUES (?,?,?,?, 'human', ?)",
                        (app_id, frm, to, when, SECRETS[0]))
        con.execute("INSERT INTO documents (id,job_id,kind,path,version,note) "
                    "VALUES (1,1,'resume','x.docx',1,?)", (SECRETS[2],))
        con.execute("INSERT INTO inbox_replies (message_id,application_id,subject,kind) "
                    "VALUES ('<m1>',1,?, 'interview')", (SECRETS[3],))
        con.commit()
        con.close()

    def read_only(self):
        con = export.connect_read_only(self.path)
        self.addCleanup(con.close)
        return con

    def csv_rows(self, text: str) -> list[list[str]]:
        return list(csv.reader(io.StringIO(text)))


class TestRows(Tracker):
    def test_one_row_per_application_archived_included(self):
        got = export.rows(self.read_only())
        con = db.connect(self.path)
        self.addCleanup(con.close)
        self.assertEqual(len(got), con.execute("SELECT COUNT(*) FROM applications")
                         .fetchone()[0])
        by_id = {r["application id"]: r for r in got}
        self.assertEqual(by_id[3]["archived"], "yes")
        self.assertEqual(by_id[1]["archived"], "no")

    def test_the_header_is_fixed(self):
        self.assertEqual(list(export.COLUMNS), HEADER)
        for r in export.rows(self.read_only()):
            self.assertEqual(list(r), HEADER)

    def test_values(self):
        r = {x["application id"]: x for x in export.rows(self.read_only())}[1]
        self.assertEqual(r["company"], "Acme")
        self.assertEqual(r["country"], "US")
        self.assertEqual(r["location"], "Austin, TX")
        self.assertEqual(r["stage"], "phone screen")
        self.assertEqual(r["saved"], db.local_date("2026-10-01T12:00:00Z").isoformat())
        self.assertEqual(r["applied"], db.local_date("2026-10-03T12:00:00Z").isoformat())
        self.assertEqual(r["next action due"], "2026-10-20")
        self.assertEqual(r["applied via"], "the employer's site")
        self.assertEqual(r["reached"], "interview")
        self.assertEqual(r["closed"], "no")
        self.assertEqual(r["posting URL"], "https://acme.test/jobs/1")

    def test_reached_closed_and_quiet_come_from_outcomes(self):
        by_id = {x["application id"]: x for x in export.rows(self.read_only())}
        self.assertEqual(by_id[2]["reached"], "")          # never went out
        self.assertEqual(by_id[2]["closed"], "")
        self.assertEqual(by_id[3]["reached"], "heard back")  # rejected after applying
        self.assertEqual(by_id[3]["closed"], "yes")
        self.assertEqual(by_id[4]["quiet"], "yes")           # applied long ago, nothing since

    def test_an_empty_country_stays_empty(self):
        by_id = {x["application id"]: x for x in export.rows(self.read_only())}
        self.assertEqual(by_id[3]["country"], "")
        self.assertEqual(by_id[4]["country"], "")
        self.assertEqual(by_id[3]["location"], "")
        self.assertEqual(by_id[3]["applied via"], "")
        self.assertEqual(by_id[2]["applied"], "")

    def test_a_cell_that_would_be_a_formula_is_kept_as_text(self):
        by_id = {x["application id"]: x for x in export.rows(self.read_only())}
        self.assertEqual(by_id[4]["company"], "'=Formula Co")


class TestFile(Tracker):
    def written(self) -> tuple[Path, int]:
        out = self.folder / "output" / "applications.csv"
        n = export.write(self.read_only(), out)
        return out, n

    def test_utf8_with_a_bom_one_header_iso_dates(self):
        out, n = self.written()
        raw = out.read_bytes()
        self.assertTrue(raw.startswith(b"\xef\xbb\xbf"))
        text = raw.decode("utf-8-sig")
        rows = self.csv_rows(text)
        self.assertEqual(rows[0], HEADER)
        self.assertEqual(sum(1 for r in rows if r == HEADER), 1)
        self.assertEqual(len(rows) - 1, n)
        self.assertIn("Société Générale Test", text)
        self.assertIn("Analyste données", text)
        for r in rows[1:]:
            for col in ("saved", "applied", "last activity", "next action due"):
                value = r[HEADER.index(col)]
                if value:
                    self.assertEqual(date.fromisoformat(value).isoformat(), value)

    def test_nothing_private_in_the_file(self):
        out, _ = self.written()
        text = out.read_text(encoding="utf-8-sig")
        for marker in SECRETS:
            self.assertNotIn(marker, text)

    def test_the_tracker_is_unchanged(self):
        before = digest(self.path)
        self.written()
        export.csv_text(self.read_only())
        self.assertEqual(digest(self.path), before)

    def test_the_connection_cannot_write(self):
        import sqlite3
        con = self.read_only()
        with self.assertRaises(sqlite3.OperationalError):
            con.execute("UPDATE applications SET notes = 'x'")

    def test_the_text_and_the_file_match(self):
        out, _ = self.written()
        self.assertEqual(out.read_bytes().decode("utf-8-sig"),
                         export.csv_text(self.read_only()))


class TestCommand(Tracker):
    def run_cli(self, **kw) -> str:
        from jsa import cli
        said = io.StringIO()
        with mock.patch("jsa.config.DB_PATH", self.path), \
             mock.patch("jsa.config.OUTPUT_DIR", self.folder / "output"), \
             redirect_stdout(said):
            self.assertEqual(cli.cmd_export(Namespace(to=kw.get("to"))), 0)
        return said.getvalue()

    def test_writes_to_output_and_says_where_and_how_many(self):
        before = digest(self.path)
        said = self.run_cli()
        target = self.folder / "output" / f"applications-{date.today().isoformat()}.csv"
        self.assertTrue(target.exists())
        self.assertIn(str(target), said)
        self.assertIn("4 applications", said)
        self.assertIn("Nothing here changed anything.", said)
        self.assertEqual(digest(self.path), before)
        self.assertEqual(len(self.csv_rows(target.read_text(encoding="utf-8-sig"))) - 1, 4)

    def test_to_a_path(self):
        target = self.folder / "elsewhere" / "mine.csv"
        self.run_cli(to=str(target))
        self.assertTrue(target.exists())

    def refused(self, to) -> str:
        from jsa import cli
        said = io.StringIO()
        with mock.patch("jsa.config.DB_PATH", self.path), \
             mock.patch("jsa.config.OUTPUT_DIR", self.folder / "output"), \
             redirect_stdout(said):
            self.assertEqual(cli.cmd_export(Namespace(to=str(to))), 1)
        self.assertIn("Not written", said.getvalue())
        return said.getvalue()

    def test_the_tracker_is_never_a_target(self):
        # Review, 2026-12-14: --to the tracker used to empty it.
        before = digest(self.path)
        self.refused(self.path)
        self.refused(self.folder / "." / "t.db")
        self.refused(str(self.path).upper())
        self.assertEqual(digest(self.path), before)
        for side in ("-wal", "-shm", "-journal"):
            self.refused(str(self.path) + side)
            self.assertFalse(Path(str(self.path) + side).exists())
        self.assertEqual(digest(self.path), before)

    def test_a_database_file_elsewhere_is_refused(self):
        for name in ("other.db", "other.sqlite", "other.SQLITE3"):
            target = self.folder / "elsewhere" / name
            self.refused(target)
            self.assertFalse(target.exists())
        existing = self.folder / "keep.db"
        existing.write_bytes(b"not mine to touch")
        self.refused(existing)
        self.assertEqual(existing.read_bytes(), b"not mine to touch")

    def test_nothing_is_written_when_reading_fails(self):
        import sqlite3
        target = self.folder / "out.csv"
        target.write_text("earlier", encoding="utf-8")
        with mock.patch("jsa.export.rows", side_effect=sqlite3.OperationalError("x")):
            with self.assertRaises(sqlite3.OperationalError):
                export.write(self.read_only(), target)
        self.assertEqual(target.read_text(encoding="utf-8"), "earlier")

    def test_a_missing_tracker_is_said_plainly(self):
        from jsa import cli
        said = io.StringIO()
        with mock.patch("jsa.config.DB_PATH", self.folder / "none.db"), \
             mock.patch("jsa.config.OUTPUT_DIR", self.folder / "output"), \
             redirect_stdout(said):
            self.assertEqual(cli.cmd_export(Namespace(to=None)), 1)
        self.assertFalse((self.folder / "none.db").exists())
        self.assertFalse((self.folder / "output").exists())

    def test_the_command_line_offers_export(self):
        from jsa import cli
        with mock.patch("jsa.cli.cmd_export", return_value=0) as called:
            self.assertEqual(cli.main(["export", "--to", "x.csv"]), 0)
        self.assertEqual(called.call_args.args[0].to, "x.csv")


class TestPipelineDownload(Tracker):
    def client(self):
        from fastapi.testclient import TestClient
        from jsa import web
        out = self.folder / "web-output"
        # A profile with identity and a pay floor, so the page has them to leak.
        prof = {"identity": {"full_name": "Fictional Person", "email": SECRETS[5],
                             "phone": SECRETS[6]},
                "job_search_preferences": {"compensation_floor": 88000,
                                           "note": SECRETS[7]}}
        app = web.create_app(db_path=self.path, output_dir=out, profile_loader=lambda: prof)
        return TestClient(app, base_url="http://127.0.0.1:8765"), out

    def test_the_link_is_on_pipeline_and_serves_the_same_csv(self):
        before = digest(self.path)
        client, out = self.client()
        with client as c:
            self.assertIn('href="/pipeline/export.csv"', c.get("/pipeline").text)
            r = c.get("/pipeline/export.csv")
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.headers["content-type"].startswith("text/csv"))
        self.assertIn("attachment", r.headers["content-disposition"])
        self.assertIn("applications-", r.headers["content-disposition"])
        self.assertTrue(r.content.startswith(b"\xef\xbb\xbf"))
        self.assertEqual(r.content.decode("utf-8-sig"), export.csv_text(self.read_only()))
        for marker in SECRETS:
            self.assertNotIn(marker, r.text)
        # Served from memory: no file on disk, and the tracker is as it was.
        self.assertFalse(out.exists() and any(out.iterdir()))
        self.assertEqual(digest(self.path), before)

    def test_post_is_not_allowed(self):
        client, _ = self.client()
        token = client.app.state.csrf_token
        with client as c:
            # Even with the page token: GET only.
            self.assertEqual(c.post("/pipeline/export.csv", data={"csrf": token})
                             .status_code, 405)


if __name__ == "__main__":
    unittest.main()
