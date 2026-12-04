"""Follow-ups set from the Pipeline card (found 2026-10-27: 1 of 17
applications ever had a next action, because only `jsa next` set one).
Setting or clearing one is the person's act; the tool never does it."""

import re
import unittest
from datetime import date, timedelta
from pathlib import Path

from jsa import approvals, db
from tests.test_web_documents import Sandbox, make_client


class TestFollowUps(unittest.TestCase):
    def setUp(self):
        self.box = Sandbox()
        self.addCleanup(self.box.cleanup)
        con = self.box.connect()
        for job_id, title in ((3, "Data Analyst"), (4, "Solutions Engineer")):
            con.execute("INSERT INTO jobs (id,company_id,title,url) VALUES (?,1,?,?)",
                        (job_id, title, f"https://x/{job_id}"))
            con.execute("INSERT INTO applications (job_id,status) VALUES (?, 'ready')",
                        (job_id,))
        con.commit()
        con.close()
        self.client, self.app = make_client(self.box.db, self.box.out, profile={"x": 1})
        self.csrf = self.app.state.csrf_token

    def post(self, job_id, **data):
        return self.client.post(f"/job/{job_id}/next", data={"csrf": self.csrf, **data},
                                follow_redirects=False)

    def next_of(self, job_id):
        con = self.box.connect()
        try:
            return tuple(con.execute("SELECT next_action, next_action_due FROM applications "
                                     "WHERE job_id = ?", (job_id,)).fetchone())
        finally:
            con.close()

    def test_set_from_the_card_and_back_to_it(self):
        r = self.post(1, action="Email the recruiter", due="2026-11-03")
        self.assertEqual(r.status_code, 303)
        self.assertTrue(r.headers["location"].endswith("#app-1"))
        self.assertEqual(self.next_of(1), ("Email the recruiter", "2026-11-03"))
        page = self.client.get("/pipeline").text
        self.assertIn("Email the recruiter", page)
        self.assertIn('id="app-1"', page)
        self.assertIn('action="/job/1/next"', page)

    def test_clear_removes_both(self):
        self.post(1, action="Email the recruiter", due="2026-11-03")
        self.post(1, clear="1")
        self.assertEqual(self.next_of(1), (None, None))

    def test_empty_text_or_a_bad_date_writes_nothing(self):
        for data in ({"action": "  ", "due": "2026-11-03"},
                     {"action": "Call", "due": "2026-02-30"}):
            with self.subTest(data=data):
                r = self.post(1, **data)
                self.assertIn("bad=1", r.headers["location"])
                self.assertEqual(self.next_of(1), (None, None))

    def test_due_and_overdue_cards_lead_their_stage(self):
        today = date.today()
        self.post(4, action="Overdue thing", due=(today - timedelta(days=2)).isoformat())
        self.post(3, action="Soon thing", due=(today + timedelta(days=1)).isoformat())
        page = self.client.get("/pipeline").text
        order = [int(x) for x in re.findall(r'id="app-(\d+)"', page)]
        self.assertEqual(order[:3], [4, 3, 1])
        self.assertIn('id="first-due"', page)
        self.assertLess(page.index('id="first-due"'), page.index('id="app-3"'))

    def test_it_needs_the_token(self):
        r = self.client.post("/job/1/next", data={"action": "x"})
        self.assertEqual(r.status_code, 403)
        self.assertEqual(self.next_of(1), (None, None))

    def test_clear_next_action_on_its_own(self):
        con = self.box.connect()
        self.addCleanup(con.close)
        approvals.set_next_action(con, 1, "call", due="2026-11-01")
        approvals.clear_next_action(con, 1)
        self.assertEqual(tuple(con.execute(
            "SELECT next_action, next_action_due FROM applications WHERE job_id = 1"
        ).fetchone()), (None, None))


def forms_in(html, start_marker):
    """Each <form> inside the block that opens at `start_marker`, as
    (action, {hidden name: value}, button text)."""
    block = html[html.index(start_marker):]
    block = block[:block.index("</div>")]
    found = []
    for form in re.findall(r"<form\b.*?</form>", block, re.S):
        action = re.search(r'action="([^"]+)"', form).group(1)
        fields = dict(re.findall(r'<input type="hidden" name="([^"]+)" value="([^"]*)"', form))
        button = re.sub(r"\s+", " ", re.search(r"<button[^>]*>(.*?)</button>", form, re.S)
                        .group(1)).strip()
        found.append((action, fields, button))
    return found


class FollowUpCase(unittest.TestCase):
    """A tracker with job 1 (ready) and jobs 3 and 4, for the offers below."""

    def setUp(self):
        self.box = Sandbox()
        self.addCleanup(self.box.cleanup)
        con = self.box.connect()
        for job_id, title in ((3, "Data Analyst"), (4, "Solutions Engineer")):
            con.execute("INSERT INTO jobs (id,company_id,title,url) VALUES (?,1,?,?)",
                        (job_id, title, f"https://x/{job_id}"))
            con.execute("INSERT INTO applications (job_id,status) VALUES (?, 'ready')",
                        (job_id,))
        con.commit()
        con.close()
        self.client, self.app = make_client(self.box.db, self.box.out, profile={"x": 1})
        self.csrf = self.app.state.csrf_token

    def sql(self, query, *args):
        con = self.box.connect()
        try:
            out = con.execute(query, args).fetchall()
            con.commit()
            return out
        finally:
            con.close()

    def apply(self, job_id, applied_at="2026-11-01T15:00:00Z", last_activity_at=None):
        """At applied, as the person's own "I applied" records it, then dated."""
        con = self.box.connect()
        try:
            approvals.set_stage(con, job_id, "applied")
            con.execute("UPDATE applications SET applied_at = ?, last_activity_at = ? "
                        "WHERE job_id = ?",
                        (applied_at, last_activity_at or applied_at, job_id))
            con.commit()
        finally:
            con.close()

    def next_of(self, job_id):
        return tuple(self.sql("SELECT next_action, next_action_due FROM applications "
                              "WHERE job_id = ?", job_id)[0])

    def events(self):
        return self.sql("SELECT COUNT(*) FROM application_events")[0][0]

    def press(self, action, fields):
        return self.client.post(action, data={**fields, "csrf": self.csrf},
                                follow_redirects=False)


class TestTheOfferOnTheJobPage(FollowUpCase):
    """After "I applied", the job page offers a follow-up already filled in,
    7 days after applying; nothing is set until the person presses it."""

    def test_offered_at_applied_with_no_next_action(self):
        self.apply(1)
        page = self.client.get("/job/1").text
        self.assertIn('id="follow-up-offer"', page)
        due = (db.local_date("2026-11-01T15:00:00Z")
               + timedelta(days=approvals.FOLLOW_UP_DAYS)).isoformat()
        (action, fields, button), = forms_in(page, 'id="follow-up-offer"')
        self.assertEqual(action, "/job/1/next")
        self.assertEqual(fields["action"], "follow up if no reply")
        self.assertEqual(fields["due"], due)
        self.assertEqual(fields["csrf"], self.csrf)
        self.assertIn(due, button)

    def test_not_offered_with_a_next_action_or_before_applied(self):
        self.assertNotIn('id="follow-up-offer"', self.client.get("/job/1").text)  # ready
        self.apply(1)
        con = self.box.connect()
        approvals.set_next_action(con, 1, "Email the recruiter")
        con.commit()
        con.close()
        self.assertNotIn('id="follow-up-offer"', self.client.get("/job/1").text)
        con = self.box.connect()
        approvals.set_stage(con, 1, "phone_screen")
        approvals.clear_next_action(con, 1)
        con.commit()
        con.close()
        self.assertNotIn('id="follow-up-offer"', self.client.get("/job/1").text)

    def test_i_applied_sets_nothing_until_the_offer_is_pressed(self):
        r = self.client.post("/job/1/applied", data={"csrf": self.csrf, "via": "employer",
                                                     "confirm": "1"},
                             follow_redirects=False)
        self.assertEqual(r.status_code, 303)
        self.assertEqual(self.next_of(1), (None, None))
        page = self.client.get(r.headers["location"]).text
        self.assertEqual(self.next_of(1), (None, None))      # looking writes nothing
        (action, fields, _), = forms_in(page, 'id="follow-up-offer"')
        before = self.events()
        r = self.press(action, fields)
        self.assertTrue(r.headers["location"].endswith("#app-1"))
        self.assertEqual(self.next_of(1), ("follow up if no reply", fields["due"]))
        self.assertEqual(self.events(), before)
        self.assertNotIn('id="follow-up-offer"', self.client.get("/job/1").text)


class TestAnswersOnPipelineCards(FollowUpCase):
    """An applied card that is overdue or quiet offers three answers; each is
    the person's press on an existing endpoint, writing only what it says."""

    def setUp(self):
        super().setUp()
        today = date.today()
        long_ago = (today - timedelta(days=40)).isoformat() + "T15:00:00Z"
        recent = (today - timedelta(days=2)).isoformat() + "T15:00:00Z"
        self.apply(3, applied_at=long_ago)                      # quiet, no date
        self.apply(4, applied_at=long_ago, last_activity_at=recent)
        con = self.box.connect()
        approvals.set_next_action(con, 4, "Email the recruiter",
                                  due=(today - timedelta(days=3)).isoformat())   # overdue
        con.execute("UPDATE applications SET last_activity_at = ? WHERE job_id = 1",
                    (long_ago,))                                 # ready, quiet
        con.commit()
        con.close()
        self.in_a_week = (today + timedelta(days=approvals.FOLLOW_UP_DAYS)).isoformat()

    def test_shown_on_overdue_and_quiet_applied_cards_only(self):
        page = self.client.get("/pipeline").text
        self.assertIn('id="answer-3"', page)                    # quiet
        self.assertIn('id="answer-4"', page)                    # overdue
        self.assertNotIn('id="answer-1"', page)                 # quiet, but not applied
        # Neither overdue nor quiet: a date still ahead.
        con = self.box.connect()
        approvals.set_next_action(con, 4, "Email the recruiter", due=self.in_a_week)
        con.commit()
        con.close()
        self.assertNotIn('id="answer-4"', self.client.get("/pipeline").text)

    def test_the_three_buttons_and_where_they_post(self):
        page = self.client.get("/pipeline").text
        forms = forms_in(page, 'id="answer-3"')
        self.assertEqual([b for _, _, b in forms],
                         ["I followed up: remind me in 7 days", "Keep waiting 7 days",
                          "Mark ghosted"])
        (a1, f1, _), (a2, f2, _), (a3, f3, _) = forms
        self.assertEqual((a1, f1["action"], f1["due"]),
                         ("/job/3/next", "follow up again if no reply", self.in_a_week))
        self.assertEqual((a2, f2["action"], f2["due"]),
                         ("/job/3/next", "check for a reply", self.in_a_week))
        self.assertEqual((a3, f3["stage"]), ("/job/3/stage", "ghosted"))
        self.assertNotIn("back", f3)                            # back to Pipeline
        # Outside the "Move stage" details, so one press, no unfolding.
        card = page[page.index('id="app-3"'):]
        self.assertLess(card.index('id="answer-3"'), card.index('<details class="manage"'))

    def test_the_date_buttons_write_only_the_follow_up(self):
        for i, (text, due) in enumerate((("follow up again if no reply", self.in_a_week),
                                         ("check for a reply", self.in_a_week))):
            with self.subTest(text=text):
                action, fields, _ = forms_in(self.client.get("/pipeline").text,
                                             'id="answer-4"')[i]
                before_row = self.sql("SELECT status, applied_at, last_activity_at, "
                                      "archived_at FROM applications WHERE job_id = 4")[0]
                before = self.events()
                r = self.press(action, fields)
                self.assertTrue(r.headers["location"].endswith("#app-4"))
                self.assertEqual(self.next_of(4), (text, due))
                self.assertEqual(self.events(), before)          # no application event
                self.assertEqual(tuple(self.sql(
                    "SELECT status, applied_at, last_activity_at, archived_at "
                    "FROM applications WHERE job_id = 4")[0]), tuple(before_row))
                # Set back to overdue for the next button.
                con = self.box.connect()
                approvals.set_next_action(con, 4, "x", due="2026-01-01")
                con.commit()
                con.close()

    def test_mark_ghosted_is_the_stage_form_move(self):
        action, fields, _ = forms_in(self.client.get("/pipeline").text, 'id="answer-3"')[2]
        before = self.events()
        r = self.press(action, fields)
        self.assertEqual(r.status_code, 303)
        self.assertIn("/pipeline", r.headers["location"])
        self.assertEqual(self.sql("SELECT status FROM applications WHERE job_id = 3")[0][0],
                         "ghosted")
        self.assertEqual(self.events(), before + 1)
        self.assertEqual(tuple(self.sql("SELECT from_status, to_status, actor FROM "
                                        "application_events ORDER BY id DESC LIMIT 1")[0]),
                         ("applied", "ghosted", "human"))
        self.assertEqual(self.next_of(3), (None, None))         # nothing else set

    def test_a_press_needs_the_token(self):
        for action, fields, _ in forms_in(self.client.get("/pipeline").text, 'id="answer-3"'):
            with self.subTest(action=action):
                fields = {k: v for k, v in fields.items() if k != "csrf"}
                r = self.client.post(action, data=fields, follow_redirects=False)
                self.assertEqual(r.status_code, 403)
        self.assertEqual(self.next_of(3), (None, None))
        self.assertEqual(self.sql("SELECT status FROM applications WHERE job_id = 3")[0][0],
                         "applied")


class TestOnlyThePersonSetsAFollowUp(unittest.TestCase):
    """Suggest, never decide: only the CLI's `jsa next` and the dashboard's
    follow-up form call these, never drafting, Turbo, the inbox or daily."""

    def test_the_only_callers(self):
        root = Path(__file__).resolve().parent.parent / "jsa"
        callers = set()
        for path in root.rglob("*.py"):
            text = path.read_text(encoding="utf-8")
            if re.search(r"\b(set|clear)_next_action\(", text) and path.name != "approvals.py":
                callers.add(path.relative_to(root).as_posix())
        self.assertEqual(callers, {"cli.py", "web/routes_pipeline.py"})


if __name__ == "__main__":
    unittest.main()
