"""Reading replies from the mailbox (ADR 0021): read-only, local, suggest-only.

No network: FakeIMAP stands in for the server and records every command, so
the read-only promise is checked against what was actually sent, as well as
against the source.
"""

import ast
import re
import shutil
import sqlite3
import tempfile
import unittest
from email.utils import format_datetime
from datetime import datetime, timezone
from pathlib import Path

from jsa import approvals, db, inbox
from jsa.config import ROOT

SRC = (ROOT / "jsa" / "inbox.py").read_text(encoding="utf-8")


def imports_of(path: Path) -> set[str]:
    found = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            found.update(a.name for a in node.names)
        elif isinstance(node, ast.ImportFrom):
            if node.module:
                found.add(node.module)
            if node.level:
                found.update(a.name for a in node.names)
    return found


class TestReadOnly(unittest.TestCase):
    """Structural, like TestCannotSend for outreach."""

    def test_nothing_that_can_send(self):
        for name in imports_of(ROOT / "jsa" / "inbox.py"):
            self.assertFalse(name.startswith(("smtplib", "email.mime", "httpx", "requests")),
                             f"inbox.py imports {name}")
        self.assertNotIn("smtplib", SRC)

    def test_the_only_mailbox_calls_are_read_ones(self):
        """Every method called on the connection, and every UID command."""
        calls = set(re.findall(r"\bimap(?:lib\.IMAP4_SSL\(|)\.(\w+)\(", SRC))
        self.assertLessEqual(calls, {"login", "select", "uid", "logout"}, calls)
        commands = set(re.findall(r"\.uid\(\s*\"(\w+)\"", SRC))
        self.assertEqual(commands, {"SEARCH", "FETCH"})

    def test_every_select_is_read_only(self):
        lines = [l for l in SRC.splitlines() if ".select(" in l]
        self.assertTrue(lines)
        for line in lines:
            self.assertIn("readonly=True", line)

    def test_every_fetch_is_a_peek(self):
        self.assertIn("BODY.PEEK[", inbox.HEADER_SPEC)
        self.assertIn("BODY.PEEK[", inbox.TEXT_SPEC)
        self.assertEqual(SRC.count('uid("FETCH"'), 1, "one fetch site, in _fetch_part")
        for spec in re.findall(r"_fetch_part\([^)]*,\s*(\w+)\)", SRC):
            self.assertIn(spec, ("HEADER_SPEC", "TEXT_SPEC"))

    def test_it_never_reaches_a_model(self):
        self.assertFalse({"llm", "jsa.llm", ".llm"} & imports_of(ROOT / "jsa" / "inbox.py"))

    def test_only_this_module_imports_imaplib_and_none_imports_smtplib(self):
        for path in sorted((ROOT / "jsa").rglob("*.py")):
            names = imports_of(path)
            self.assertNotIn("smtplib", names, path.name)
            if path.name != "inbox.py":
                self.assertNotIn("imaplib", names, path.name)


def message(*, sender, subject, body, mid, when="2026-10-03T15:00:00+00:00"):
    head = (f"From: {sender}\r\nSubject: {subject}\r\n"
            f"Date: {format_datetime(datetime.fromisoformat(when))}\r\n"
            f"Message-ID: <{mid}@example.test>\r\n"
            "Content-Type: text/plain; charset=utf-8\r\n\r\n").encode()
    return head, body.encode()


class FakeIMAP:
    """Answers SEARCH and FETCH from a dict; records every command."""

    capabilities = ("IMAP4REV1", "X-GM-EXT-1")

    def __init__(self, messages):
        self.messages = {str(i).encode(): m for i, m in enumerate(messages, 1)}
        self.commands = []
        self.logged_out = False

    def uid(self, command, *args):
        self.commands.append((command, args))
        if command == "SEARCH":
            return "OK", [b" ".join(self.messages)]
        if command == "FETCH":
            uid, spec = args
            head, body = self.messages[uid]
            return "OK", [(b"1 (UID " + uid + b")", head if "HEADER" in spec else body), b")"]
        raise AssertionError(f"unexpected command {command}")

    def logout(self):
        self.logged_out = True


class InboxCase(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.dir, True)
        db.init_db(self.dir / "t.db")
        self.con = db.connect(self.dir / "t.db")
        self.addCleanup(self.con.close)
        self.apps = {}
        for job_id, company, title in ((1, "Acme Robotics", "Software Engineer"),
                                       (2, "Globex", "Support Engineer"),
                                       (3, "Globex", "Data Analyst")):
            self.con.execute("INSERT OR IGNORE INTO companies (name, slug) VALUES (?, ?)",
                             (company, company.lower().replace(" ", "-")))
            cid = self.con.execute("SELECT id FROM companies WHERE name = ?", (company,)).fetchone()[0]
            self.con.execute("INSERT INTO jobs (id, company_id, title, url) VALUES (?,?,?,?)",
                             (job_id, cid, title, f"https://x/{job_id}"))
            cur = self.con.execute(
                "INSERT INTO applications (job_id, status, applied_at) "
                "VALUES (?, 'applied', '2026-10-01T12:00:00Z')", (job_id,))
            self.apps[job_id] = cur.lastrowid
        self.con.commit()

    def run_fetch(self, messages):
        self.imap = FakeIMAP(messages)
        return inbox.fetch(self.con, imap=self.imap)

    def replies(self):
        return self.con.execute("SELECT * FROM inbox_replies ORDER BY id").fetchall()


class TestNoLockWhileReadingMail(InboxCase):
    """Review R-03: nothing is written until the mailbox has been read, so the
    dashboard and Turbo's drafter can write while a fetch runs."""

    def test_another_connection_can_write_during_every_fetch(self):
        path, blocked = self.dir / "t.db", []

        class Watching(FakeIMAP):
            def uid(self, command, *args):
                other = sqlite3.connect(path, timeout=0.1)
                try:
                    other.execute("UPDATE companies SET updated_at = updated_at")
                    other.commit()
                except sqlite3.OperationalError as exc:
                    blocked.append(str(exc))
                finally:
                    other.close()
                return super().uid(command, *args)

        self.imap = Watching([
            message(sender="Acme Robotics <no-reply@acmerobotics.com>",
                    subject="Your application to Acme Robotics",
                    body="Unfortunately we will not be moving forward.", mid=f"m{i}")
            for i in range(3)])
        report = inbox.fetch(self.con, imap=self.imap)
        self.assertEqual(report.stored, 3)
        self.assertEqual(blocked, [])


class TestClassification(unittest.TestCase):
    def test_rules_in_order(self):
        cases = {
            ("Your application", "Thank you for applying. We have decided to move "
             "forward with other candidates."): "rejection",
            ("Next steps", "We'd like to schedule a call. Please share your availability."): "interview",
            ("Offer", "We are pleased to offer you the role."): "offer",
            ("Thanks", "We received your application and will review it."): "received",
            ("Newsletter", "Read our latest blog post."): "other",
        }
        for (subject, text), kind in cases.items():
            with self.subTest(kind=kind):
                self.assertEqual(inbox.classify(subject, text)[0], kind)

    def test_a_receipt_that_mentions_interviews_is_not_an_invitation(self):
        self.assertEqual(inbox.classify(
            "Application received", "Thank you for applying. If selected for an "
            "interview, a recruiter will contact you.")[0], "received")

    def test_a_receipt_subject_wins_over_talk_of_what_comes_next(self):
        """Found 2026-10-23: a "Thank you for applying to ..." receipt read as
        an interview from its body's account of the process."""
        subject = "Thank you for applying to Forward Deployed Engineer at Northwind"
        for body in ("If your background is a fit, we'll reach out to schedule a call.",
                     "Here are the next steps in our hiring process.",
                     "Our team may ask for your availability for a phone screen."):
            with self.subTest(body=body):
                self.assertEqual(inbox.classify(subject, body), ("received", "receipt-subject"))
        # A real invitation, a rejection or an offer still wins.
        self.assertEqual(inbox.classify(subject, "Book a time: https://calendly.com/x")[0],
                         "interview")
        self.assertEqual(inbox.classify(subject, "We'd like to invite you to an interview.")[0],
                         "interview")
        self.assertEqual(inbox.classify(subject, "We have decided not to move forward.")[0],
                         "rejection")
        # Without a receipt subject, the softer phrases are still an interview.
        self.assertEqual(inbox.classify("Next steps", "Can we schedule a call?")[0], "interview")

    def test_a_conditional_not_selected_is_not_a_rejection(self):
        """Found on the first real fetch: a receipt that says what happens IF."""
        self.assertEqual(inbox.classify(
            "Thank you for your application", "We received your application and will "
            "be in touch. If you are not selected for this position, keep an eye on "
            "our jobs page.")[0], "received")
        self.assertEqual(inbox.classify(
            "Your application", "Unfortunately you were not selected for this role.")[0],
            "rejection")

    # One fictional phrase for each alternative of every rule in RULES that
    # has a space in it, with the (kind, rule) it reads as unwrapped.
    WRAPPED = {
        ("rejection", "not-moving-forward"): (
            "not moving forward", "not be moving forward",
            "move forward with other candidates", "moving forward with other candidates",
            "decided not to proceed", "decided not to move", "regret to inform",
            "position has been filled", "position has now been filled",
            "will not be proceeding", "have not been selected", "were not selected",
            "pursue other candidates", "unable to offer you"),
        ("offer", "offer"): ("pleased to offer", "offer letter", "extend you an offer",
                             "extend an offer"),
        ("interview", "invitation-link"): ("invite you to an interview", "invite you to a call",
                                           "invite you to chat", "invite you to a conversation",
                                           "invite you to conversation", "invite you to interview"),
        ("interview", "invitation"): (
            "your availability", "phone screen",
            "next step in the interview process", "next steps in our hiring process",
            *(f"schedule {det} {what}" for det in ("a", "an", "your", "some")
              for what in ("time", "call", "chat", "interview", "conversation"))),
        ("received", "receipt"): ("received your application", "thank you for applying",
                                  "thanks for applying", "application has been received",
                                  "application received"),
    }

    def test_a_phrase_broken_across_lines_reads_the_same(self):
        """Found 2026-12-14 (plan inbox-wrapped-and-assessment): plain-text
        mail breaks lines mid-phrase, and the rules use literal spaces, so a
        wrapped rejection read as 'other'. Every break point, every break."""
        for expected, phrases in self.WRAPPED.items():
            for phrase in phrases:
                words = phrase.split(" ")
                self.assertEqual(inbox.classify("Update", f"Hello,\nWe {phrase}.\nBest"),
                                 expected, phrase)
                for at in range(1, len(words)):
                    for brk in ("\n", "\r\n", "  ", " \r\n  "):
                        wrapped = " ".join(words[:at]) + brk + " ".join(words[at:])
                        with self.subTest(phrase=phrase, at=at, brk=repr(brk)):
                            self.assertEqual(
                                inbox.classify("Update", f"Hello,\nWe {wrapped}.\nBest"),
                                expected)

    def test_a_receipt_subject_with_extra_spaces_reads_the_same(self):
        for subject in ("Thank you  for applying to Northwind",
                        "Thanks for\tapplying", "Application  received"):
            with self.subTest(subject=subject):
                self.assertEqual(inbox.classify(subject, "We'll schedule a call if it fits."),
                                 ("received", "receipt-subject"))

    NOT_ASSESSMENTS = ("Complete the challenge to earn your builder badge.",
                       "See how much of your take-home pay you could save.",
                       "Complete your exercise to unlock the next lesson.",
                       "Complete your test drive booking today.")

    RECEIPTS_THAT_DESCRIBE_THE_PROCESS = (
        "We received your application. Shortlisted candidates may be asked to "
        "complete an online assessment.",
        "Thank you for applying. You may be asked to complete a coding assessment.",
        "We received your application. If selected, you will be invited to "
        "complete a technical challenge.",
        # Round four of review, 2026-12-14.
        "We received your application. You will complete a coding test if selected "
        "for the next stage.",
        "Thank you for applying. The next step is to complete an online assessment, "
        "if you are selected.",
        "Thank you for applying. Our process includes a take-home project if you are "
        "shortlisted.",
        "Thank you for applying. Our process may include a take-home assignment.",
        "Thank you for applying. Candidates who move forward complete a technical test.",
        # Round five: a request word elsewhere in the sentence is not a request
        # for the assessment.
        "Thank you for applying. Please note our process may include a take-home "
        "assignment.",
        "Thank you for applying. Please be aware that shortlisted candidates complete an "
        "online assessment.",
        "Thank you for applying. Please allow up to two weeks; if selected, you will "
        "complete a technical test.",
        "Thank you for applying. If selected, you will be asked to complete a coding test "
        "within 5 days.",
        "Thank you for applying. We aim to respond within 10 days; shortlisted candidates "
        "then take a technical test.")

    def test_an_assessment_invitation_reads_as_assessment(self):
        """Plan inbox-wrapped-and-assessment, decision 1(a): kind 'other',
        rule 'assessment', and no stage suggested."""
        for subject, body in (
                ("Next step", "Please complete the coding assessment within 5 days."),
                ("Next step", "Please complete our technical challenge by Friday."),
                ("Northwind: your take-home", "Here is the take-home exercise for the role."),
                ("Online assessment", "You are invited to an online assessment on our platform."),
                ("Next step", "As a next step, please complete a coding test."),
                ("Next step", "Please complete the\r\nonline   assessment this week."),
                ("Next step", "Please complete the HackerRank assessment within 5 days."),
                ("Your CodeSignal test", "Your CodeSignal test link is below."),
                ("Next step", "We'd like you to take a technical test."),
                ("Next step", "The take-home project is attached.")):
            with self.subTest(body=body):
                self.assertEqual(inbox.classify(subject, body), ("other", "assessment"))
        self.assertIsNone(inbox.suggest("other", "applied"))

    def test_what_is_not_an_assessment(self):
        # A receipt asking to finish applying.
        self.assertEqual(inbox.classify("Thanks for applying to Northwind",
                                        "Please complete your application profile.")[0],
                         "received")
        self.assertEqual(inbox.classify("Update", "We received your application. Please "
                                        "complete your application profile.")[0], "received")
        # A rejection that mentions the assessment already taken.
        self.assertEqual(inbox.classify("Your application", "After reviewing your assessment, "
                                        "we have decided not to move forward.")[0], "rejection")
        # An interview invitation that mentions an assessment later.
        self.assertEqual(inbox.classify("Next steps", "We'd like to invite you to an interview. "
                                        "Later you will complete a technical assessment.")[0],
                         "interview")
        self.assertEqual(inbox.classify("Next steps", "Please share your availability; then "
                                        "complete the coding assessment.")[0], "interview")
        # A receipt that describes the process, or what may come later, stays a
        # receipt.
        for body in self.RECEIPTS_THAT_DESCRIBE_THE_PROCESS:
            with self.subTest(body=body):
                self.assertEqual(inbox.classify("Acme Careers", body), ("received", "receipt"))
        # A receipt whose assessment sentence asks for it now ("please", a
        # deadline, "below") is an assessment.
        for body in ("Thank you for applying. Congratulations, you have been shortlisted! "
                     "Please complete the HackerRank assessment within 5 days.",
                     "Thank you for applying. Please complete the online assessment by "
                     "Friday. Successful candidates will be invited to an interview.",
                     # A conditional AFTER the request does not make it a receipt.
                     "Thank you for applying to Acme. Please complete the HackerRank assessment "
                     "within 5 days, and if successful you will be invited to a technical "
                     "interview.",
                     "Thank you for applying. Please complete the coding assessment by Friday; "
                     "if you are successful, we will reach out.",
                     "Thank you for applying. Please complete the coding assessment within 5 "
                     "days, after which you will be contacted by our team.",
                     "Thanks for applying! We would like you to complete the online assessment "
                     "below; you will be asked to share your screen.",
                     "Thank you for applying. You're invited to complete the HackerRank "
                     "assessment.",
                     "Thank you for applying. The link to your CodeSignal test is below.",
                     "Thank you for applying. Your take-home assignment is attached."):
            with self.subTest(body=body):
                self.assertEqual(inbox.classify("Acme Careers", body), ("other", "assessment"))
        # Newsletter and product wording (review, 2026-12-14).
        for body in self.NOT_ASSESSMENTS:
            with self.subTest(body=body):
                self.assertNotEqual(inbox.classify("News from Acme", body)[1], "assessment")
        # "Assessment" alone is not enough.
        self.assertEqual(inbox.classify("Update", "Our annual self-assessment report is out."),
                         ("other", ""))

    def test_suggested_stages(self):
        self.assertEqual(inbox.suggest("rejection", "phone_screen"), "rejected")
        self.assertEqual(inbox.suggest("interview", "applied"), "phone_screen")
        self.assertEqual(inbox.suggest("interview", "phone_screen"), "technical")
        self.assertIsNone(inbox.suggest("received", "applied"))

    def test_an_aggregator_job_is_matched_by_the_employer_in_its_title(self):
        self.assertEqual(inbox.employer_name(
            "(aggregator) Hacker News jobs",
            "Kyber (YC W23) Is Hiring a Forward Deployed Engineer"), "Kyber")


class TestFetch(InboxCase):
    def test_suggests_and_never_moves_an_application(self):
        report = self.run_fetch([message(
            sender="Acme Robotics <no-reply@acmerobotics.com>",
            subject="Your application to Acme Robotics",
            body="Unfortunately we will not be moving forward.", mid="a1")])
        (row,) = self.replies()
        self.assertEqual((row["kind"], row["suggested_stage"], row["state"]),
                         ("rejection", "rejected", "pending"))
        self.assertEqual(row["application_id"], self.apps[1])
        self.assertEqual(self.con.execute(
            "SELECT status FROM applications WHERE job_id = 1").fetchone()[0], "applied")
        self.assertEqual(self.con.execute("SELECT COUNT(*) FROM application_events").fetchone()[0], 0)
        self.assertEqual(report.stored, 1)
        self.assertTrue(self.imap.logged_out)

    def test_every_command_sent_was_a_search_or_a_peek(self):
        self.run_fetch([message(sender="no-reply@greenhouse.io", subject="Thanks",
                                body="Acme Robotics received your application.", mid="a2")])
        for command, args in self.imap.commands:
            self.assertIn(command, ("SEARCH", "FETCH"))
            if command == "FETCH":
                self.assertIn("BODY.PEEK[", args[1])

    def test_the_gmail_search_names_the_hiring_systems_and_the_employers(self):
        self.run_fetch([])
        (command, args), = self.imap.commands
        self.assertEqual(args[0], "X-GM-RAW")
        self.assertIn("from:greenhouse.io", args[1])
        self.assertIn('\\"Acme Robotics\\"', args[1])
        self.assertIn("after:2026/09/30", args[1])

    def test_a_hiring_system_mail_names_the_employer_in_its_body(self):
        self.run_fetch([message(sender="Hiring <no-reply@ashbyhq.com>", subject="Update",
                                body="Acme Robotics would like to schedule a call with you.",
                                mid="a3")])
        (row,) = self.replies()
        self.assertEqual((row["kind"], row["suggested_stage"]), ("interview", "phone_screen"))

    def test_a_word_in_some_other_mails_body_is_not_a_match(self):
        self.run_fetch([message(sender="news@example.org", subject="Weekly digest",
                                body="Globex shares rose today.", mid="a4")])
        self.assertEqual(self.replies(), [])

    def test_a_digest_from_the_employers_mail_domain_is_not_stored(self):
        """Found 2026-11-16: redditmail.com's daily digests were matched to
        the Reddit applications by their domain, 21 of them."""
        report = self.run_fetch([message(
            sender="Acme Robotics <noreply@acmeroboticsmail.com>",
            subject='"LAX is shut down - Nationwide ground stop"',
            body="Top posts in your communities today.", mid="n1")])
        self.assertEqual(self.replies(), [])
        self.assertEqual((report.skipped, report.matched), (1, 0))

    def test_a_digest_post_that_says_interview_is_not_stored(self):
        self.run_fetch([message(
            sender="Acme Robotics <noreply@acmeroboticsmail.com>",
            subject='"The United States Is About to Be Blindsided."',
            body="In an interview, the senator said...", mid="n4")])
        self.assertEqual(self.replies(), [])

    def test_an_interview_named_in_the_subject_is_kept(self):
        self.run_fetch([message(sender="Acme Robotics <no-reply@acmerobotics.com>",
                                subject="Your interview confirmation",
                                body="See you Tuesday at 10.", mid="n5")])
        self.assertEqual(len(self.replies()), 1)

    def test_product_news_from_the_employer_is_not_stored(self):
        self.run_fetch([message(sender="Acme Robotics <no-reply@email.acmerobotics.com>",
                                subject="4 new image styles to try",
                                body="Try them today in the app.", mid="n2")])
        self.assertEqual(self.replies(), [])

    NEWSLETTERS = (
        "Join this week's HackerRank challenge and climb the leaderboard!",
        "Try the CodeSignal assessment builder free for 14 days.",
        "New: take the online challenge and win a hoodie.",
        "Complete the online test to earn your certificate.",
        "Complete the programming exercise in module 3.",
        "You're invited to the coding challenge livestream on Friday.",
        "Our 18 karat test kit is back in stock.")

    def test_newsletter_challenges_and_take_home_pay_are_not_stored(self):
        """Review, 2026-12-14: an employer's own newsletter must say it is
        about an application to be kept, assessment wording or not."""
        bodies = TestClassification.NOT_ASSESSMENTS + self.NEWSLETTERS
        for i, body in enumerate(bodies):
            with self.subTest(body=body):
                report = self.run_fetch([message(sender="Acme Robotics <news@acmerobotics.test>",
                                                 subject="This week at Acme Robotics", body=body,
                                                 mid=f"nl{i}")])
                self.assertEqual(self.replies(), [])
                self.assertEqual(report.skipped, 1)    # matched, then skipped

    def test_a_platform_assessment_is_stored_as_assessment(self):
        self.run_fetch([message(sender="Acme Robotics <no-reply@acmerobotics.com>",
                                subject="Acme Robotics: next step",
                                body="Thank you for your application. Please complete the "
                                     "HackerRank assessment within 5 days.",
                                mid="hr1")])
        (row,) = self.replies()
        self.assertEqual((row["kind"], row["rule"], row["suggested_stage"]),
                         ("other", "assessment", None))

    def test_an_assessment_from_a_hiring_system_is_stored(self):
        self.run_fetch([message(sender="Acme Robotics <no-reply@greenhouse-mail.io>",
                                subject="Acme Robotics coding challenge",
                                body="Please complete the coding challenge within a week.",
                                mid="gh1")])
        (row,) = self.replies()
        self.assertEqual((row["kind"], row["rule"]), ("other", "assessment"))

    def test_the_same_assessment_from_the_employers_domain_must_say_why(self):
        self.run_fetch([message(sender="Acme Robotics <no-reply@acmerobotics.com>",
                                subject="Acme Robotics coding challenge",
                                body="Please complete the coding challenge within a week.",
                                mid="gh2")])
        self.assertEqual(self.replies(), [])

    def test_an_unclassified_reply_about_the_application_is_kept(self):
        self.run_fetch([message(sender="Acme Robotics <no-reply@acmerobotics.com>",
                                subject="Security code for your application to Acme Robotics",
                                body="Your code is 123456.", mid="n3")])
        (row,) = self.replies()
        self.assertEqual((row["kind"], row["application_id"]), ("other", self.apps[1]))

    def test_an_assessment_about_the_application_is_stored(self):
        self.run_fetch([message(sender="Acme Robotics <no-reply@acmerobotics.com>",
                                subject="Acme Robotics coding challenge",
                                body="As a candidate for the role, please complete the "
                                     "coding challenge within a week.",
                                mid="as1")])
        (row,) = self.replies()
        self.assertEqual((row["kind"], row["rule"], row["application_id"],
                          row["suggested_stage"]), ("other", "assessment", self.apps[1], None))
        self.assertEqual(self.con.execute("SELECT status FROM applications WHERE id = ?",
                                          (self.apps[1],)).fetchone()[0], "applied")

    def test_two_applications_at_one_employer_choose_by_title(self):
        self.run_fetch([message(sender="Globex Careers <no-reply@globex.com>",
                                subject="Your Support Engineer application",
                                body="We regret to inform you.", mid="a5")])
        (row,) = self.replies()
        self.assertEqual(row["application_id"], self.apps[2])

    def test_still_ambiguous_is_stored_without_an_application(self):
        self.run_fetch([message(sender="Globex Careers <no-reply@globex.com>",
                                subject="Your application", body="Thank you for applying.",
                                mid="a6")])
        (row,) = self.replies()
        self.assertIsNone(row["application_id"])
        self.assertEqual(sorted(eval(row["candidates"])), sorted([self.apps[2], self.apps[3]]))
        with self.assertRaises(inbox.InboxError):
            inbox.confirm(self.con, row["id"])

    def add_other_role(self):
        cid = self.con.execute("SELECT company_id FROM jobs WHERE id = 1").fetchone()[0]
        self.con.execute("INSERT INTO jobs (id, company_id, title, url) VALUES "
                         "(9, ?, 'Data Platform Engineer, Learning (R5856)', 'https://x/9')", (cid,))
        self.con.commit()

    def test_a_reply_naming_another_role_at_the_employer_is_unclear(self):
        """Found on the first real fetch: one application at an employer, and a
        receipt for a different role there was matched to it."""
        self.add_other_role()
        self.run_fetch([message(
            sender="Acme Robotics <no-reply@acmerobotics.com>",
            subject="Thank you for your application to Acme Robotics",
            body="We received your application for Data Platform Engineer, Learning.",
            mid="c1")])
        (row,) = self.replies()
        self.assertIsNone(row["application_id"])
        self.assertEqual(eval(row["candidates"]), [self.apps[1]])

    def test_a_reply_naming_its_own_role_still_matches(self):
        self.add_other_role()
        self.run_fetch([message(
            sender="Acme Robotics <no-reply@acmerobotics.com>",
            subject="Acme Robotics: Software Engineer application",
            body="We received your application for Software Engineer.", mid="c2")])
        self.assertEqual(self.replies()[0]["application_id"], self.apps[1])

    def test_a_reply_naming_no_role_still_matches(self):
        self.add_other_role()
        self.run_fetch([message(
            sender="Acme Robotics <no-reply@acmerobotics.com>",
            subject="Thank you for applying to Acme Robotics",
            body="We received your application.", mid="c3")])
        self.assertEqual(self.replies()[0]["application_id"], self.apps[1])

    def test_mail_from_before_the_application_is_ignored(self):
        self.run_fetch([message(sender="Acme Robotics <no-reply@acmerobotics.com>",
                                subject="Acme Robotics newsletter", body="Hello.",
                                mid="a7", when="2026-09-01T10:00:00+00:00")])
        self.assertEqual(self.replies(), [])

    def test_a_second_run_does_not_duplicate_or_refetch(self):
        mail = [message(sender="Acme Robotics <no-reply@acmerobotics.com>",
                        subject="Acme Robotics: application received",
                        body="Thank you for applying.", mid="a8")]
        self.run_fetch(mail)
        report = self.run_fetch(mail)
        self.assertEqual(len(self.replies()), 1)
        self.assertEqual(report.already, 1)
        fetched = [a[1] for c, a in self.imap.commands if c == "FETCH"]
        self.assertTrue(all("HEADER" in spec for spec in fetched),
                        "a known message's text was fetched again")

    def test_no_body_is_stored(self):
        self.run_fetch([message(sender="Acme Robotics <no-reply@acmerobotics.com>",
                                subject="Acme Robotics", body="SECRET-BODY-TEXT regret to inform",
                                mid="a9")])
        cols = {r[1] for r in self.con.execute("PRAGMA table_info(inbox_replies)")}
        self.assertNotIn("body", cols)
        dump = "\n".join(self.con.iterdump())
        self.assertNotIn("SECRET-BODY-TEXT", dump)


class TestConfirmAndDismiss(InboxCase):
    def setUp(self):
        super().setUp()
        self.run_fetch([message(sender="Acme Robotics <no-reply@acmerobotics.com>",
                                subject="Acme Robotics: next steps",
                                body="Please share your availability.", mid="b1")])
        self.reply = self.replies()[0]["id"]

    def test_confirming_moves_the_stage_as_the_human_with_the_email_named(self):
        done = inbox.confirm(self.con, self.reply)
        self.assertEqual((done.job_id, done.previous, done.stage, done.kind),
                         (1, "applied", "phone_screen", "interview"))
        event = self.con.execute("SELECT actor, to_status, note FROM application_events "
                                 "ORDER BY id DESC").fetchone()
        self.assertEqual((event["actor"], event["to_status"]), ("human", "phone_screen"))
        self.assertIn("from an email of 2026-10-03", event["note"])
        self.assertEqual(self.replies()[0]["state"], "confirmed")
        with self.assertRaises(inbox.InboxError):
            inbox.confirm(self.con, self.reply)

    def test_the_owner_can_choose_another_stage(self):
        inbox.confirm(self.con, self.reply, stage="technical")
        self.assertEqual(self.con.execute(
            "SELECT status FROM applications WHERE job_id = 1").fetchone()[0], "technical")

    def test_dismissing_changes_nothing_else(self):
        inbox.dismiss(self.con, self.reply)
        self.assertEqual(self.replies()[0]["state"], "dismissed")
        self.assertEqual(self.con.execute(
            "SELECT status FROM applications WHERE job_id = 1").fetchone()[0], "applied")

    def dismiss_from_the_command_line(self, *ids):
        import argparse
        import contextlib
        import io
        from unittest import mock

        from jsa import cli
        args = argparse.Namespace(action="dismiss", reply_id=list(ids), no_fetch=True)
        path, real = self.dir / "t.db", db.connect
        with mock.patch.object(cli.db, "upgrade", return_value=[]), \
             mock.patch.object(cli.db, "connect", side_effect=lambda *a, **k: real(path)), \
             contextlib.redirect_stdout(io.StringIO()), \
             contextlib.redirect_stderr(io.StringIO()):
            return cli.cmd_inbox(args)

    def test_several_replies_are_dismissed_at_once(self):
        self.run_fetch([message(sender="Acme Robotics <no-reply@acmerobotics.com>",
                                subject="Acme Robotics: your availability",
                                body="Another note.", mid="b2")])
        ids = [r["id"] for r in self.replies()]
        self.assertEqual(self.dismiss_from_the_command_line(*ids), 0)
        self.assertEqual({r["state"] for r in self.replies()}, {"dismissed"})

    def test_a_wrong_number_dismisses_none(self):
        self.assertEqual(self.dismiss_from_the_command_line(self.reply, 999), 1)
        self.assertEqual(self.replies()[0]["state"], "pending")


class TestNoSilentMoveBack(InboxCase):
    """Found on 2026-10-13: confirming two "thank you for applying" emails
    moved applied applications back to saved (the form's stage picker
    defaulted to an earlier stage). A reply may move an application forward,
    or close it; it never takes it back before applied without asking."""

    def setUp(self):
        super().setUp()
        self.run_fetch([message(sender="Acme Robotics <no-reply@acmerobotics.com>",
                                subject="Thank you for applying to Acme Robotics",
                                body="We received your application.", mid="r1")])
        self.reply = self.replies()[0]["id"]

    def status(self):
        return self.con.execute(
            "SELECT status FROM applications WHERE job_id = 1").fetchone()[0]

    def test_a_reply_never_moves_an_applied_application_back_unasked(self):
        for stage in ("saved", "drafting", "ready"):
            with self.subTest(stage=stage):
                with self.assertRaises(inbox.InboxError):
                    inbox.confirm(self.con, self.reply, stage=stage)
                self.assertEqual(self.status(), "applied")
                self.assertEqual(self.replies()[0]["state"], "pending")

    def test_saying_so_twice_moves_it_back(self):
        done = inbox.confirm(self.con, self.reply, stage="saved", back=True)
        self.assertEqual((done.previous, self.status()), ("applied", "saved"))
        actor = self.con.execute(
            "SELECT actor FROM application_events ORDER BY id DESC").fetchone()[0]
        self.assertEqual(actor, "human")

    def test_the_cli_refuses_without_back_and_moves_with_it(self):
        import io
        from contextlib import redirect_stderr, redirect_stdout
        from unittest import mock

        from jsa import cli
        path, real_connect = self.dir / "t.db", db.connect
        self.con.commit()
        # Patch connect itself: its default path is bound at import, so
        # patching DB_PATH alone would reach the real tracker.
        with mock.patch("jsa.db.connect", side_effect=lambda *a, **k: real_connect(path)),              mock.patch("jsa.db.upgrade"):
            err = io.StringIO()
            with redirect_stderr(err), redirect_stdout(io.StringIO()):
                self.assertEqual(cli.main(["inbox", "confirm", str(self.reply),
                                           "--stage", "saved"]), 1)
            self.assertIn("--back", err.getvalue())
            self.assertEqual(self.status(), "applied")
            with redirect_stdout(io.StringIO()):
                self.assertEqual(cli.main(["inbox", "confirm", str(self.reply),
                                           "--stage", "saved", "--back"]), 0)
        self.assertEqual(self.status(), "saved")

    def test_a_reply_for_the_stage_it_is_already_in_is_noted_not_repeated(self):
        self.con.execute("UPDATE applications SET status = 'rejected' WHERE job_id = 1")
        events = self.con.execute("SELECT COUNT(*) FROM application_events").fetchone()[0]
        done = inbox.confirm(self.con, self.reply, stage="rejected")
        self.assertEqual((done.previous, done.stage), ("rejected", "rejected"))
        self.assertEqual(self.replies()[0]["state"], "confirmed")
        self.assertEqual(self.con.execute(
            "SELECT COUNT(*) FROM application_events").fetchone()[0], events)

    def test_forward_and_closing_moves_still_need_no_extra_step(self):
        inbox.confirm(self.con, self.reply, stage="rejected")
        self.assertEqual(self.status(), "rejected")


class TestTheDashboard(unittest.TestCase):
    """The Replies page: confirm, note and dismiss, token-guarded."""

    def setUp(self):
        from tests.test_web_documents import Sandbox, make_client
        self.box = Sandbox()
        self.addCleanup(self.box.cleanup)
        con = self.box.connect()
        con.execute("UPDATE applications SET status = 'applied', "
                    "applied_at = '2026-10-01T12:00:00Z' WHERE id = 1")
        con.execute("INSERT INTO inbox_replies (id, message_id, application_id, "
                    "received_at, sender_domain, subject, kind, suggested_stage, rule) "
                    "VALUES (7, '<m@x>', 1, '2026-10-03T15:00:00Z', 'acme.test', "
                    "'Acme: next steps', 'interview', 'phone_screen', 'invitation')")
        con.commit()
        con.close()
        self.client, self.app = make_client(self.box.db, self.box.out, profile={})
        self.csrf = self.app.state.csrf_token

    def status(self):
        con = self.box.connect()
        try:
            return con.execute("SELECT status FROM applications WHERE id = 1").fetchone()[0]
        finally:
            con.close()

    def test_the_pending_reply_is_shown_with_its_suggestion(self):
        page = self.client.get("/replies").text
        self.assertIn("Replies to your applications", page)
        self.assertIn("Acme: next steps", page)
        self.assertIn('action="/inbox/7/confirm"', page)
        self.assertRegex(page, r'<option value="phone_screen"\s+selected')

    def test_confirm_moves_the_stage_as_the_human(self):
        r = self.client.post("/inbox/7/confirm", data={"csrf": self.csrf, "stage": "phone_screen"},
                             follow_redirects=False)
        self.assertEqual(r.status_code, 303)
        self.assertEqual(self.status(), "phone_screen")
        con = self.box.connect()
        actor = con.execute("SELECT actor FROM application_events ORDER BY id DESC").fetchone()[0]
        con.close()
        self.assertEqual(actor, "human")
        self.assertNotIn('action="/inbox/7/confirm"', self.client.get("/replies").text)

    def test_dismiss_changes_nothing_else(self):
        self.client.post("/inbox/7/dismiss", data={"csrf": self.csrf}, follow_redirects=False)
        self.assertEqual(self.status(), "applied")
        self.assertIn("No replies waiting on you", self.client.get("/replies").text)

    def test_every_inbox_route_needs_the_token(self):
        for url in ("/inbox/fetch", "/inbox/7/confirm", "/inbox/7/dismiss",
                    "/inbox/7/acknowledge", "/inbox/receipts/acknowledge"):
            with self.subTest(url=url):
                self.assertEqual(self.client.post(url, data={"stage": "rejected"}).status_code, 403)
        self.assertEqual(self.status(), "applied")

    def add_receipt(self, reply_id, application_id=1):
        con = self.box.connect()
        con.execute("INSERT INTO inbox_replies (id, message_id, application_id, received_at, "
                    "sender_domain, subject, kind, rule) VALUES (?, ?, ?, "
                    "'2026-10-02T15:00:00Z', 'acme.test', 'Thank you for applying', "
                    "'received', 'receipt')", (reply_id, f"<r{reply_id}@x>", application_id))
        con.commit()
        con.close()

    def state(self, reply_id):
        con = self.box.connect()
        try:
            return con.execute("SELECT state FROM inbox_replies WHERE id = ?",
                               (reply_id,)).fetchone()[0]
        finally:
            con.close()

    def test_an_assessment_is_labelled_and_a_plain_other_is_not(self):
        con = self.box.connect()
        for rid, subject, rule in ((9, "Acme: coding challenge", "assessment"),
                                   (10, "Acme: security code", "")):
            con.execute("INSERT INTO inbox_replies (id, message_id, application_id, "
                        "received_at, sender_domain, subject, kind, rule) VALUES "
                        "(?, ?, 1, '2026-10-04T15:00:00Z', 'acme.test', ?, 'other', ?)",
                        (rid, f"<o{rid}@x>", subject, rule))
        con.commit()
        con.close()
        page = self.client.get("/replies").text
        cards = {rid: next(c for c in page.split('<div class="card">') if s in c)
                 for rid, s in ((9, "Acme: coding challenge"), (10, "Acme: security code"))}
        self.assertRegex(cards[9], r">assessment</span>")
        self.assertNotRegex(cards[9], r">other</span>")
        self.assertRegex(cards[10], r">other</span>")
        self.assertEqual(self.status(), "applied")

    def test_a_receipt_offers_got_it_and_moves_nothing(self):
        self.add_receipt(8)
        page = self.client.get("/replies").text
        self.assertIn('action="/inbox/8/acknowledge"', page)
        self.assertIn("Got it, the receipt", page)
        r = self.client.post("/inbox/8/acknowledge", data={"csrf": self.csrf},
                             follow_redirects=False)
        self.assertEqual(r.status_code, 303)
        self.assertEqual(self.state(8), "confirmed")
        self.assertEqual(self.status(), "applied")
        self.assertEqual(self.state(7), "pending")      # the interview reply waits

    def test_all_receipts_at_once_leave_the_rest(self):
        self.add_receipt(8)
        self.add_receipt(9)
        self.add_receipt(10, application_id=None)      # unclear which: left for you
        self.client.post("/inbox/receipts/acknowledge", data={"csrf": self.csrf},
                         follow_redirects=False)
        self.assertEqual([self.state(i) for i in (7, 8, 9, 10)],
                         ["pending", "confirmed", "confirmed", "pending"])
        self.assertEqual(self.status(), "applied")

    def test_move_its_stage_instead_never_takes_applied_back_silently(self):
        """The 2026-10-13 shape: a receipt, "Move its stage instead", saved."""
        self.add_receipt(8)
        r = self.client.post("/inbox/8/confirm", data={"csrf": self.csrf, "stage": "saved"},
                             follow_redirects=False)
        self.assertEqual(r.status_code, 303)
        self.assertEqual(self.status(), "applied")
        self.assertEqual(self.state(8), "pending")
        page = self.client.get(r.headers["location"]).text
        self.assertIn("back to saved, as if you had not applied", page)
        self.assertIn('name="back" value="1"', page)
        self.client.post("/inbox/8/confirm",
                         data={"csrf": self.csrf, "stage": "saved", "back": "1"},
                         follow_redirects=False)
        self.assertEqual(self.status(), "saved")
        self.assertEqual(self.state(8), "confirmed")

    def test_only_a_move_back_is_ever_asked_about(self):
        page = self.client.get("/replies?ask=7&to=rejected").text
        self.assertNotIn('name="back"', page)

    def test_the_tab_and_the_pipeline_pointer(self):
        self.assertIn('href="/replies"', self.client.get("/").text)
        pipeline = self.client.get("/pipeline").text
        self.assertNotIn("Check email", pipeline)
        self.assertIn("1 email reply waiting on you", pipeline)

    def test_check_email_without_settings_says_how_to_set_up(self):
        from unittest import mock
        with mock.patch.object(inbox, "settings", return_value=None):
            r = self.client.post("/inbox/fetch", data={"csrf": self.csrf}, follow_redirects=False)
            page = self.client.get(r.headers["location"]).text
        self.assertIn("app password", page)


class TestNotConfigured(InboxCase):
    def test_without_settings_it_says_how_to_set_up(self):
        from unittest import mock
        with mock.patch.object(inbox, "settings", return_value=None):
            with self.assertRaises(inbox.InboxError) as caught:
                inbox.fetch(self.con)
        self.assertIn("app password", str(caught.exception))

    def test_the_address_is_masked(self):
        self.assertEqual(inbox.mask("someone@example.com"), "s…@example.com")


class TestMigration(unittest.TestCase):
    def test_an_older_tracker_gets_the_table(self):
        import sqlite3
        path = Path(tempfile.mkdtemp()) / "old.db"
        self.addCleanup(shutil.rmtree, path.parent, True)
        schema = db.SCHEMA_PATH.read_text(encoding="utf-8")
        start = schema.index("CREATE TABLE IF NOT EXISTS inbox_replies")
        old = schema[:start] + schema[schema.index(");", start) + 2:]
        con = sqlite3.connect(path)
        con.executescript(old)
        con.close()
        db.init_db(path)
        con = db.connect(path)
        self.addCleanup(con.close)
        self.assertTrue(con.execute(
            "SELECT 1 FROM sqlite_master WHERE name = 'inbox_replies'").fetchone())


if __name__ == "__main__":
    unittest.main()
