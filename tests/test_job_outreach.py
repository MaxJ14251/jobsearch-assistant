"""Outreach from the job page (found 2026-10-27: 0 contacts and 0 outreach
ever; drafting existed only as `jsa outreach-draft`). Add a contact at the
company, draft a message on request (one paid call), and it waits in
Review. Nothing is sent: the dashboard has no route that could."""

import re
import unittest
from pathlib import Path
from unittest import mock

from jsa import outreach
from jsa.llm import LLMError
from jsa.tailor import FabricationError
from tests.test_web_documents import Sandbox, make_client


class TestOutreachOnTheJobPage(unittest.TestCase):
    def setUp(self):
        self.box = Sandbox()
        self.addCleanup(self.box.cleanup)
        self.client, self.app = make_client(self.box.db, self.box.out, profile={"x": 1})
        self.csrf = self.app.state.csrf_token

    def post(self, url, **data):
        return self.client.post(url, data={"csrf": self.csrf, **data},
                                follow_redirects=False)

    def rows(self, sql):
        con = self.box.connect()
        try:
            return [tuple(r) for r in con.execute(sql)]
        finally:
            con.close()

    def add_dana(self):
        return self.post("/job/1/contact", name="Dana Reyes", title="Support Lead",
                         relationship="warm")

    def test_add_a_contact_at_this_jobs_company(self):
        r = self.add_dana()
        self.assertEqual(r.status_code, 303)
        self.assertTrue(r.headers["location"].startswith("/job/1?"))
        self.assertEqual(self.rows("SELECT name, title, company_id, relationship FROM contacts"),
                         [("Dana Reyes", "Support Lead", 1, "warm")])
        page = self.client.get("/job/1").text
        self.assertIn("Dana Reyes", page)
        self.assertIn('action="/job/1/outreach"', page)

    def test_a_contact_needs_a_name_and_a_known_relationship(self):
        for data in ({"name": "  "}, {"name": "Dana", "relationship": "boss"}):
            with self.subTest(data=data):
                r = self.post("/job/1/contact", **data)
                self.assertIn("bad=1", r.headers["location"])
        self.assertEqual(self.rows("SELECT COUNT(*) FROM contacts"), [(0,)])

    def test_drafting_queues_it_for_review_and_sends_nothing(self):
        self.add_dana()
        contact = self.rows("SELECT id FROM contacts")[0][0]

        def fake_draft(con, profile, *, contact_id, channel, purpose, job_id):
            con.execute("INSERT INTO outreach (contact_id, job_id, channel, purpose, "
                        "draft_body) VALUES (?,?,?,?,?)",
                        (contact_id, job_id, channel, purpose, "Hi Dana, ..."))
            return outreach.Draft(contact_id, job_id, channel, purpose, "Hi Dana, ...")

        with mock.patch("jsa.outreach.draft", side_effect=fake_draft) as called, \
             mock.patch("jsa.outreach.mark_sent") as sent:
            r = self.post("/job/1/outreach", contact_id=contact,
                          channel="linkedin_connect", purpose="referral_ask")
        self.assertEqual(called.call_args.kwargs["job_id"], 1)
        sent.assert_not_called()
        self.assertIn("Review", r.headers["location"].replace("+", " "))
        self.assertIn("Nothing+is+sent", r.headers["location"])
        page = self.client.get("/job/1").text
        self.assertIn("linkedin connect", page)
        self.assertIn("drafted", page)

    def test_a_refusal_or_a_model_failure_is_a_message(self):
        self.add_dana()
        contact = self.rows("SELECT id FROM contacts")[0][0]
        for exc in (FabricationError("Your profile does not have the material"),
                    LLMError("rate limited"), outreach.OutreachError("no contact")):
            with self.subTest(exc=type(exc).__name__):
                with mock.patch("jsa.outreach.draft", side_effect=exc):
                    r = self.post("/job/1/outreach", contact_id=contact,
                                  channel="linkedin_connect", purpose="referral_ask")
                self.assertEqual(r.status_code, 303)
                self.assertIn("bad=1", r.headers["location"])
        self.assertEqual(self.rows("SELECT COUNT(*) FROM outreach"), [(0,)])

    def test_an_unknown_channel_or_purpose_never_reaches_the_model(self):
        self.add_dana()
        contact = self.rows("SELECT id FROM contacts")[0][0]
        with mock.patch("jsa.outreach.draft") as called:
            for data in ({"channel": "sms", "purpose": "referral_ask"},
                         {"channel": "email", "purpose": "sell"}):
                r = self.post("/job/1/outreach", contact_id=contact, **data)
                self.assertIn("bad=1", r.headers["location"])
        called.assert_not_called()

    def test_the_page_says_what_drafting_costs_and_how_often_it_passes(self):
        self.add_dana()
        page = self.client.get("/job/1").text
        self.assertIn("one paid model call", page)
        self.assertIn("2 of 9", page)

    def test_both_routes_need_the_token(self):
        for url in ("/job/1/contact", "/job/1/outreach"):
            with self.subTest(url=url):
                r = self.client.post(url, data={"name": "x", "contact_id": 1})
                self.assertEqual(r.status_code, 403)


class TestReferredBy(unittest.TestCase):
    """Plan warm-paths, phase 1: who referred you, chosen on the job page.
    It writes applications.referral_contact_id and nothing else."""

    def setUp(self):
        self.box = Sandbox()
        self.addCleanup(self.box.cleanup)
        con = self.box.connect()
        con.execute("INSERT INTO companies (id,name,slug) VALUES (2,'Initech','initech')")
        con.execute("INSERT INTO contacts (id, company_id, name, relationship) "
                    "VALUES (1, 1, 'Dana Reyes', 'warm')")
        con.execute("INSERT INTO contacts (id, company_id, name, relationship, archived_at) "
                    "VALUES (2, 1, 'Sam Ortiz', 'friend', '2026-11-01T00:00:00Z')")
        con.execute("INSERT INTO contacts (id, company_id, name, relationship) "
                    "VALUES (3, 2, 'Lee Park', 'alum')")
        con.commit()
        con.close()
        self.client, self.app = make_client(self.box.db, self.box.out, profile={"x": 1})
        self.csrf = self.app.state.csrf_token

    def post(self, url, **data):
        return self.client.post(url, data={"csrf": self.csrf, **data},
                                follow_redirects=False)

    def referral(self):
        con = self.box.connect()
        try:
            return con.execute("SELECT referral_contact_id FROM applications "
                               "WHERE job_id = 1").fetchone()[0]
        finally:
            con.close()

    def everything_else(self):
        """The application row bar the referral, and the rows a stage
        change or an approval would touch."""
        con = self.box.connect()
        try:
            app = dict(con.execute("SELECT * FROM applications WHERE job_id = 1").fetchone())
            app.pop("referral_contact_id")
            return (app,
                    con.execute("SELECT COUNT(*) FROM approvals").fetchone()[0],
                    con.execute("SELECT COUNT(*) FROM application_events").fetchone()[0])
        finally:
            con.close()

    def test_choosing_a_contact_sets_only_the_referral(self):
        before = self.everything_else()
        r = self.post("/job/1/referral", contact_id="1")
        self.assertEqual(r.status_code, 303)
        self.assertIn("bad=0", r.headers["location"])
        self.assertEqual(self.referral(), 1)
        self.assertEqual(self.everything_else(), before)

    def test_an_empty_choice_clears_it(self):
        self.post("/job/1/referral", contact_id="1")
        before = self.everything_else()
        r = self.post("/job/1/referral", contact_id="")
        self.assertIn("bad=0", r.headers["location"])
        self.assertIsNone(self.referral())
        self.assertEqual(self.everything_else(), before)

    def test_another_companys_or_an_archived_contact_is_refused(self):
        # "²": isdigit() but not int() (review, 2026-12-04).
        for contact in ("3", "2", "999", "x", "²"):
            with self.subTest(contact=contact):
                r = self.post("/job/1/referral", contact_id=contact)
                self.assertIn("bad=1", r.headers["location"])
                self.assertIsNone(self.referral())

    def test_a_job_with_no_application_is_refused_with_a_message(self):
        r = self.post("/job/2/referral", contact_id="1")
        self.assertIn("bad=1", r.headers["location"])
        self.assertIn("Save", r.headers["location"])
        con = self.box.connect()
        try:
            self.assertEqual(con.execute("SELECT COUNT(*) FROM applications "
                                         "WHERE job_id = 2").fetchone()[0], 0)
        finally:
            con.close()

    def test_the_job_page_offers_this_companys_contacts(self):
        page = self.client.get("/job/1").text
        start = page.index('action="/job/1/referral"')
        form = page[start:page.index("</form>", start)]
        self.assertIn("Referred by", form)
        self.assertIn('<option value="">no one</option>', form)
        self.assertIn('value="1"', form)
        self.assertNotIn("Sam Ortiz", form)
        self.assertNotIn("Lee Park", form)
        self.post("/job/1/referral", contact_id="1")
        page = self.client.get("/job/1").text
        self.assertIn('<option value="1" selected>', page)

    def test_a_job_not_saved_has_no_choice(self):
        self.assertNotIn('action="/job/2/referral"', self.client.get("/job/2").text)

    def test_the_route_needs_the_token(self):
        r = self.client.post("/job/1/referral", data={"contact_id": "1"})
        self.assertEqual(r.status_code, 403)
        self.assertIsNone(self.referral())


class TestOutreachOnPipelineCards(unittest.TestCase):
    def setUp(self):
        self.box = Sandbox()
        self.addCleanup(self.box.cleanup)
        con = self.box.connect()
        con.execute("INSERT INTO contacts (id, company_id, name) VALUES (1, 1, 'Dana Reyes')")
        for status in ("drafted", "drafted", "sent", "discarded"):
            con.execute("INSERT INTO outreach (contact_id, job_id, channel, purpose, "
                        "draft_body, status) VALUES (1, 1, 'email', 'referral_ask', 'x', ?)",
                        (status,))
        con.commit()
        con.close()
        self.client, _ = make_client(self.box.db, self.box.out, profile={"x": 1})

    def card(self):
        page = self.client.get("/pipeline").text
        start = page.index('id="app-1"')
        return page[start:page.index("</form>", start)]

    def test_the_card_says_what_was_drafted_and_sent(self):
        card = self.card()
        self.assertIn("2 messages drafted", card)
        self.assertIn("1 sent", card)
        self.assertNotIn("discarded", card)
        self.assertIn('href="/job/1#outreach"', card)

    def test_a_card_with_no_outreach_says_nothing_about_it(self):
        con = self.box.connect()
        con.execute("DELETE FROM outreach")
        con.commit()
        con.close()
        self.assertNotIn("#outreach", self.card())


class TestReferredOnPipelineCards(unittest.TestCase):
    """Plan warm-paths, phase 1: a referred application says so on its card."""

    def setUp(self):
        self.box = Sandbox()
        self.addCleanup(self.box.cleanup)
        con = self.box.connect()
        con.execute("INSERT INTO contacts (id, company_id, name) VALUES (1, 1, 'Dana Reyes')")
        con.execute("INSERT INTO applications (id, job_id, status) VALUES (2, 2, 'ready')")
        con.execute("UPDATE applications SET referral_contact_id = 1 WHERE id = 1")
        con.commit()
        con.close()
        self.client, _ = make_client(self.box.db, self.box.out, profile={"x": 1})

    def card(self, page, job_id):
        start = page.index(f'id="app-{job_id}"')
        return page[start:page.index("</form>", start)]

    def test_the_referred_card_says_referred_and_the_cold_one_does_not(self):
        page = self.client.get("/pipeline").text
        self.assertIn(">referred<", self.card(page, 1))
        self.assertNotIn("referred", self.card(page, 2))


class TestNoRouteSends(unittest.TestCase):
    def test_the_dashboard_never_records_or_sends_outreach(self):
        web = Path(__file__).resolve().parent.parent / "jsa" / "web"
        for path in web.rglob("*.py"):
            text = path.read_text(encoding="utf-8")
            self.assertIsNone(re.search(r"\bmark_sent\(|smtplib|send_message", text),
                              path.name)


if __name__ == "__main__":
    unittest.main()
