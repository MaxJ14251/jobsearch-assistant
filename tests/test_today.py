"""Today, the redesign's home page (2026-10-27): one next step chosen in the
order a search moves, what is waiting on you, three numbers and the newest
strong matches. It reads only."""

import unittest

from jsa.web.routes_today import next_step
from tests.test_web_documents import Sandbox, make_client


def counts(**kw):
    base = {"replies": 0, "drafts": 0, "ready": 0, "due": 0, "outreach": 0,
            "undrafted": 0, "strong": 0, "applied": 0}
    return {**base, **kw}


class TestTheNextStep(unittest.TestCase):
    def test_the_order_a_search_moves(self):
        self.assertIn("Confirm 2 email replies", next_step(counts(replies=2, drafts=40))["text"])
        self.assertIn("Approve 40 drafts", next_step(counts(drafts=40, ready=3))["text"])
        self.assertIn("Apply to 3 ready jobs", next_step(counts(ready=3, due=1))["text"])
        self.assertIn("1 follow-up due", next_step(counts(due=1, undrafted=5))["text"])
        self.assertIn("Draft 5 saved jobs", next_step(counts(undrafted=5, strong=9))["text"])
        self.assertIn("9 strong new matches", next_step(counts(strong=9))["text"])
        self.assertEqual(next_step(counts())["text"], "You're caught up")

    def test_each_step_links_to_where_it_is_done(self):
        for kw, href in (({"replies": 1}, "/replies"), ({"drafts": 1}, "/review"),
                         ({"ready": 1}, "/pipeline"), ({"due": 1}, "/pipeline#first-due"),
                         ({"outreach": 1}, "/review"), ({"undrafted": 1}, "/pipeline"),
                         ({"strong": 1}, "/?anywhere=1"), ({}, "/")):
            with self.subTest(kw=kw):
                self.assertEqual(next_step(counts(**kw))["href"], href)

    def test_waiting_outreach_is_never_hidden(self):
        """Arena R2: with only outreach waiting, Today said "caught up"."""
        self.assertIn("Approve 2 outreach messages", next_step(counts(outreach=2))["text"])
        self.assertIn("Approve 1 draft", next_step(counts(drafts=1, outreach=2))["text"])


class TestThePage(unittest.TestCase):
    def setUp(self):
        self.box = Sandbox()
        self.addCleanup(self.box.cleanup)
        con = self.box.connect()
        con.execute("INSERT INTO jobs (id,company_id,title,url,location,remote,match_score) "
                    "VALUES (30,1,'Data Engineer','https://x/30','Remote','remote',0.92)")
        con.commit()
        con.close()
        self.client, _ = make_client(self.box.db, self.box.out, profile={"x": 1})

    def test_it_renders_what_is_waiting_and_the_newest_strong_match(self):
        page = self.client.get("/today").text
        self.assertIn("Your next step", page)
        self.assertIn("Waiting on you", page)
        self.assertIn('href="/job/30"', page)
        self.assertIn('href="/today" class="on" aria-current="page"', page)
        self.assertEqual(page.count('aria-current="page"'), 1)
        self.assertNotIn('id="daily-banner"', page)          # live counts only (arena M1)

    def test_it_writes_nothing(self):
        tables = ("applications", "application_events", "approvals", "documents",
                  "draft_queue", "daily_runs", "jobs")
        def snapshot():
            con = self.box.connect()
            try:
                return [[tuple(r) for r in con.execute(f"SELECT * FROM {t} ORDER BY rowid")]
                        for t in tables]
            finally:
                con.close()
        before = snapshot()
        self.client.get("/today")
        self.assertEqual(snapshot(), before)

    def test_pending_outreach_shows_as_waiting(self):
        con = self.box.connect()
        con.execute("INSERT INTO contacts (id, company_id, name) VALUES (1, 1, 'Dana')")
        con.execute("INSERT INTO outreach (id, contact_id, job_id, channel, purpose, draft_body) "
                    "VALUES (1, 1, 1, 'email', 'referral_ask', 'x')")
        con.execute("INSERT INTO approvals (subject_type, subject_id, summary) "
                    "VALUES ('outreach', 1, 'Send referral ask to Dana')")
        con.commit()
        con.close()
        page = self.client.get("/today").text
        self.assertIn("Outreach messages to approve", page)

    def test_a_job_you_have_marks_pipeline_and_one_you_dont_marks_matches(self):
        self.assertIn('href="/pipeline" class="on"', self.client.get("/job/1").text)   # saved
        self.assertIn('href="/" class="on"', self.client.get("/job/30").text)          # not yet

    def test_saved_and_ready_cards_say_where_their_drafts_are(self):
        page = self.client.get("/pipeline").text
        self.assertIn("no drafts yet", page)                 # job 1 is ready, no documents
        con = self.box.connect()
        doc = con.execute("INSERT INTO documents (job_id, kind, path, version) "
                          "VALUES (1, 'resume', 'x.docx', 1)").lastrowid
        con.execute("INSERT INTO approvals (subject_type, subject_id, summary, decision, "
                    "decided_by, decided_at, feedback) VALUES ('document', ?, 'resume v1', "
                    "'rejected', 'human', '2026-10-27T00:00:00Z', 'not this one')", (doc,))
        con.commit()
        con.close()
        page = self.client.get("/pipeline").text
        self.assertIn("1 draft, no resume approved", page)   # rejected is not "no drafts"
        self.assertNotIn("no drafts yet", page)

    def test_the_theme_can_be_chosen_and_auto_follows_the_computer(self):
        page = self.client.get("/today").text
        self.assertIn('aria-label="Theme"', page)
        for mode in ("auto", "light", "dark"):
            self.assertIn(f'data-mode="{mode}"', page)
        self.assertIn(':root[data-theme="dark"]{', page)     # one set of dark tokens
        self.assertIn("prefers-color-scheme: dark", page)    # what "auto" reads
        self.assertLess(page.index("jsaTheme"), page.index("<style>"))   # set before paint

    def test_every_page_has_the_sidebar(self):
        for url in ("/", "/today", "/pipeline", "/review", "/replies", "/add", "/companies", "/turbo"):
            with self.subTest(url=url):
                self.assertIn('<nav class="side" aria-label="Main">', self.client.get(url).text)


def stamp(day, hour=17):
    """A UTC stamp for `hour` o'clock local time on `day`, so the test reads
    the same week in any timezone."""
    from datetime import datetime, timezone
    local = datetime(day.year, day.month, day.day, hour).astimezone()
    return local.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class TestThisWeek(unittest.TestCase):
    """Phase 1 of the weekly apply plan (2026-12-04): applications sent this
    local week (Monday start, the owner's choice), days since the last one,
    and the owner's own weekly target, shown only when set."""

    def setUp(self):
        self.box = Sandbox()
        self.addCleanup(self.box.cleanup)
        self.con = self.box.connect()
        self.addCleanup(self.con.close)
        for jid in (11, 12, 13, 14):
            self.con.execute("INSERT INTO jobs (id,company_id,title,url) "
                             "VALUES (?,1,'Analyst',?)", (jid, f"https://x/{jid}"))

    def applied(self, app_id, day, hour=17):
        self.con.execute("INSERT INTO applications (id,job_id,status,applied_at) "
                         "VALUES (?,?,'applied',?)", (app_id, app_id, stamp(day, hour)))

    def test_counts_this_local_week_from_monday(self):
        from datetime import date
        from jsa.web.routes_today import this_week
        thursday = date(2026, 12, 3)
        self.applied(11, date(2026, 11, 30), hour=0)     # Monday, just after midnight
        self.applied(12, date(2026, 12, 2))              # Wednesday
        self.applied(13, date(2026, 11, 29), hour=23)    # the Sunday before: last week
        week = this_week(self.con, thursday)
        self.assertEqual(week["sent"], 2)
        self.assertEqual(week["days_since"], 1)
        self.assertIsNone(week["target"])

    def test_a_monday_starts_a_new_week(self):
        from datetime import date
        from jsa.web.routes_today import this_week
        self.applied(11, date(2026, 11, 29))             # Sunday
        week = this_week(self.con, date(2026, 11, 30))   # Monday
        self.assertEqual(week["sent"], 0)
        self.assertEqual(week["days_since"], 1)

    def test_nothing_applied_yet(self):
        from datetime import date
        from jsa.web.routes_today import this_week
        week = this_week(self.con, date(2026, 12, 3))
        self.assertEqual((week["sent"], week["days_since"]), (0, None))

    def test_the_target_is_the_owners_setting_and_zero_hides_it(self):
        from datetime import date
        from jsa.web.routes_today import this_week
        self.con.execute("INSERT INTO settings (key, value) VALUES ('weekly_target', '5')")
        self.assertEqual(this_week(self.con, date(2026, 12, 3))["target"], 5)
        self.con.execute("UPDATE settings SET value = '0' WHERE key = 'weekly_target'")
        self.assertIsNone(this_week(self.con, date(2026, 12, 3))["target"])
        self.con.execute("UPDATE settings SET value = 'lots' WHERE key = 'weekly_target'")
        self.assertIsNone(this_week(self.con, date(2026, 12, 3))["target"])


class TestThisWeekOnThePage(unittest.TestCase):
    def setUp(self):
        self.box = Sandbox()
        self.addCleanup(self.box.cleanup)
        self.client, self.app = make_client(self.box.db, self.box.out, profile={"x": 1})
        self.csrf = self.app.state.csrf_token

    def set_target(self, value):
        return self.client.post("/settings/weekly-target",
                                data={"csrf": self.csrf, "target": value},
                                follow_redirects=False)

    def test_no_target_until_the_owner_sets_one(self):
        page = self.client.get("/today").text
        self.assertIn('aria-labelledby="this-week"', page)
        self.assertIn("sent this week", page)
        self.assertNotIn("weekly target of", page)
        self.assertIn('name="target"', page)                 # the form, empty
        self.assertNotIn('name="target" value=', page)       # no default offered

    def test_a_target_is_shown_once_set_and_zero_hides_it(self):
        r = self.set_target("4")
        self.assertEqual(r.status_code, 303)
        self.assertTrue(r.headers["location"].startswith("/today"))
        page = self.client.get("/today").text
        self.assertIn("0 of 4", page)
        self.set_target("0")
        self.assertNotIn(" of 4", self.client.get("/today").text)

    def test_saving_the_target_writes_only_the_settings_row(self):
        tables = ("applications", "application_events", "approvals", "documents",
                  "jobs", "daily_runs")
        def snapshot():
            con = self.box.connect()
            try:
                return [[tuple(r) for r in con.execute(f"SELECT * FROM {t} ORDER BY rowid")]
                        for t in tables]
            finally:
                con.close()
        before = snapshot()
        self.set_target("5")
        self.assertEqual(snapshot(), before)
        con = self.box.connect()
        try:
            rows = [tuple(r) for r in con.execute("SELECT key, value FROM settings")]
        finally:
            con.close()
        self.assertEqual(rows, [("weekly_target", "5")])

    def test_a_target_out_of_range_is_refused(self):
        for bad in ("31", "-1", "five", ""):
            with self.subTest(value=bad):
                r = self.set_target(bad)
                self.assertEqual(r.status_code, 303)
                self.assertIn("bad=1", r.headers["location"])
        con = self.box.connect()
        try:
            self.assertEqual(con.execute("SELECT COUNT(*) FROM settings").fetchone()[0], 0)
        finally:
            con.close()

    def test_the_form_needs_the_page_token(self):
        r = self.client.post("/settings/weekly-target", data={"target": "5"},
                             follow_redirects=False)
        self.assertEqual(r.status_code, 403)


if __name__ == "__main__":
    unittest.main()
