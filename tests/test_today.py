"""Today, the redesign's home page (2026-10-27): one next step chosen in the
order a search moves, what is waiting on you, three numbers and the newest
strong matches. It reads only."""

import re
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

    def test_quiet_applications_count_apart_from_dated_follow_ups(self):
        """2026-12-03: Today said 8 follow-ups due while Pipeline flagged 22;
        the 14 gone quiet with no date were not counted. The owner chose to
        see them as their own number (2026-12-04)."""
        from datetime import date, timedelta
        today = date.today()
        long_ago = (today - timedelta(days=40)).isoformat() + "T15:00:00Z"
        con = self.box.connect()
        for job_id in (40, 41, 42):
            con.execute("INSERT INTO jobs (id,company_id,title,url) VALUES (?,1,'Analyst',?)",
                        (job_id, f"https://x/{job_id}"))
            con.execute("INSERT INTO applications (job_id,status,applied_at,last_activity_at) "
                        "VALUES (?, 'applied', ?, ?)", (job_id, long_ago, long_ago))
        # 40 has an overdue date; 41 and 42 have none and went quiet.
        con.execute("UPDATE applications SET next_action = 'call', next_action_due = ? "
                    "WHERE job_id = 40", ((today - timedelta(days=3)).isoformat(),))
        # Quiet too, but never sent: a saved and a ready job are not waiting
        # on a reply (review 2026-12-04: 40 saved and 7 ready made it read 61).
        for job_id, stage in ((43, "saved"), (44, "ready")):
            con.execute("INSERT INTO jobs (id,company_id,title,url) VALUES (?,1,'Analyst',?)",
                        (job_id, f"https://x/{job_id}"))
            con.execute("INSERT INTO applications (job_id,status,last_activity_at) "
                        "VALUES (?, ?, ?)", (job_id, stage, long_ago))
        con.commit()
        con.close()
        page = self.client.get("/today").text
        number = lambda label: re.search(  # noqa: E731
            re.escape(label) + r'</span><span class="n[^"]*">(\d+)<', page).group(1)
        self.assertEqual(number("Follow-ups due"), "1")
        self.assertEqual(number("Gone quiet, no follow-up set"), "2")
        self.assertIn('href="/pipeline#first-quiet"', page)
        # The link lands on an applied card, the one with the answers.
        pipeline = self.client.get("/pipeline").text
        self.assertEqual(pipeline.count('id="first-quiet"'), 1)
        card = re.findall(r'id="app-(\d+)"', pipeline[:pipeline.index('id="first-quiet"')])[-1]
        self.assertIn(card, ("41", "42"))
        self.assertIn(f'id="answer-{card}"', pipeline)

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
        for bad in ("31", "-1", "five", "", "+5", "1_0", "²"):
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


def days_ago(n, hour=12):
    from datetime import date, timedelta
    return stamp(date.today() - timedelta(days=n), hour)


class TestTheStaleQueue(unittest.TestCase):
    """Phase 2 of the weekly apply plan (2026-12-04): saved and ready jobs on
    open postings, quiet for approvals.QUIET_DAYS, listed on Today with
    three buttons the owner presses. Measured that day: 6 stale ready and
    20 stale saved on open postings, none of them visible on Today."""

    def setUp(self):
        self.box = Sandbox()
        self.addCleanup(self.box.cleanup)
        con = self.box.connect()
        rows = (   # job, status, quiet days, posting closed, snoozed
            (21, "ready", 30, False, None),
            (22, "saved", 25, False, None),
            (23, "saved", 5, False, None),             # fresh
            (24, "saved", 40, True, None),             # posting closed
            (25, "ready", 40, False, "2999-01-01"),    # kept
            (26, "applied", 60, False, None),          # not saved or ready
        )
        for job, status, quiet, closed, snoozed in rows:
            con.execute("INSERT INTO jobs (id,company_id,title,url,closed_at) VALUES "
                        "(?,1,?,?,?)", (job, f"Role {job}", f"https://x/{job}",
                                        days_ago(1) if closed else None))
            con.execute("INSERT INTO applications (job_id,status,saved_at,last_activity_at,"
                        "snoozed_until) VALUES (?,?,?,?,?)",
                        (job, status, days_ago(quiet + 10), days_ago(quiet), snoozed))
        con.commit()
        con.close()
        self.client, self.app = make_client(self.box.db, self.box.out, profile={"x": 1})
        self.csrf = self.app.state.csrf_token

    def post(self, url, **data):
        return self.client.post(url, data={"csrf": self.csrf, **data},
                                follow_redirects=False)

    def row(self, job):
        con = self.box.connect()
        try:
            return dict(con.execute("SELECT * FROM applications WHERE job_id = ?",
                                    (job,)).fetchone())
        finally:
            con.close()

    def test_only_quiet_saved_and_ready_on_open_postings_are_listed(self):
        from jsa.web.routes_today import stale_queue
        con = self.box.connect()
        try:
            stale = stale_queue(con)
        finally:
            con.close()
        self.assertEqual([i["job_id"] for i in stale["items"]], [21, 22])
        self.assertEqual(stale["closed"], 1)
        self.assertEqual(stale["more"], 0)

    def test_saved_at_counts_when_nothing_has_happened_since(self):
        from jsa.web.routes_today import stale_queue
        con = self.box.connect()
        con.execute("UPDATE applications SET last_activity_at = NULL, saved_at = ? "
                    "WHERE job_id = 23", (days_ago(22),))
        try:
            self.assertIn(23, [i["job_id"] for i in stale_queue(con)["items"]])
        finally:
            con.close()

    def test_the_page_shows_three_buttons_for_each_and_none_for_the_rest(self):
        page = self.client.get("/today").text
        self.assertIn('aria-labelledby="stale"', page)
        for job in (21, 22):
            with self.subTest(job=job):
                self.assertIn(f'action="/job/{job}/keep"', page)
                self.assertIn(f'action="/job/{job}/stage"', page)
                self.assertIn(f'data-apply="{job}"', page)
        for job in (23, 24, 25, 26):
            with self.subTest(job=job):
                self.assertNotIn(f'action="/job/{job}/keep"', page)
                self.assertNotIn(f'data-apply="{job}"', page)
        self.assertIn('name="stage" value="withdrawn"', page)
        self.assertIn('name="back" value="today"', page)
        self.assertIn("1 more on postings that have closed", page)

    def test_capped_at_five_with_the_rest_on_pipeline(self):
        from jsa.web.routes_today import STALE_SHOWN, stale_queue
        con = self.box.connect()
        for job in range(40, 46):
            con.execute("INSERT INTO jobs (id,company_id,title,url) VALUES (?,1,'R',?)",
                        (job, f"https://x/{job}"))
            con.execute("INSERT INTO applications (job_id,status,last_activity_at) "
                        "VALUES (?,'saved',?)", (job, days_ago(50)))
        con.commit()
        try:
            stale = stale_queue(con)
        finally:
            con.close()
        self.assertEqual(STALE_SHOWN, 5)
        self.assertEqual(len(stale["items"]), 5)
        self.assertEqual(stale["more"], 3)
        self.assertIn("3 more", self.client.get("/today").text)

    def test_keep_writes_only_the_date_and_hides_the_job_for_a_week(self):
        from datetime import date, timedelta
        before = self.row(21)
        con = self.box.connect()
        events = con.execute("SELECT COUNT(*) FROM application_events").fetchone()[0]
        con.close()
        r = self.post("/job/21/keep")
        self.assertEqual(r.status_code, 303)
        self.assertTrue(r.headers["location"].startswith("/today"))
        after = self.row(21)
        self.assertEqual(after["snoozed_until"],
                         (date.today() + timedelta(days=7)).isoformat())
        self.assertEqual({k: v for k, v in after.items() if k != "snoozed_until"},
                         {k: v for k, v in before.items() if k != "snoozed_until"})
        con = self.box.connect()
        self.assertEqual(con.execute("SELECT COUNT(*) FROM application_events")
                         .fetchone()[0], events)
        con.close()
        self.assertNotIn('action="/job/21/keep"', self.client.get("/today").text)

    def test_keep_needs_a_saved_or_ready_job(self):
        for job in (26, 9999):
            with self.subTest(job=job):
                r = self.post(f"/job/{job}/keep")
                self.assertIn("bad=1", r.headers["location"])
        self.assertIsNone(self.row(26)["snoozed_until"])

    def test_keep_needs_the_page_token(self):
        r = self.client.post("/job/21/keep", follow_redirects=False)
        self.assertEqual(r.status_code, 403)
        self.assertIsNone(self.row(21)["snoozed_until"])

    def test_withdraw_uses_the_stage_form_and_comes_back_to_today(self):
        r = self.post("/job/22/stage", stage="withdrawn", back="today")
        self.assertEqual(r.status_code, 303)
        self.assertTrue(r.headers["location"].startswith("/today"))
        self.assertEqual(self.row(22)["status"], "withdrawn")
        self.assertNotIn('action="/job/22/keep"', self.client.get("/today").text)

    def test_apply_now_is_a_link_to_the_form(self):
        page = self.client.get("/today").text
        self.assertIn('href="https://x/21"', page)       # no board known: the listing


if __name__ == "__main__":
    unittest.main()
