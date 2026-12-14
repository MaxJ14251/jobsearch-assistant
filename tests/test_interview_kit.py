"""Interview day sheet and the self-check on a practice answer (plan
competitor-gaps D2 and D3, 2026-12-13). No model call, nothing stored.
Fictional profile, posting and tracker only."""

import copy
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from jsa import db, interview, prep

PROFILE = {
    "education": [{"institution": "Riverton Community College", "field": "Information Systems",
                   "start": 2015, "end": 2017,
                   "credential": "Two years of coursework; degree not completed"}],
    "experience": [
        {"id": "e1", "company": "Northwind Traders", "title": "Support Specialist",
         "start": "2019-01", "end": "2023-06",
         "bullets": [
             {"id": "b1", "text": "Resolved 40 customer tickets a day using SQL and Python scripts."},
             {"id": "b2", "text": "Wrote the team's onboarding guide for new hires."},
             {"id": "b3", "text": "Graduated from the internal mentoring program with honors."},
         ]},
    ],
    "projects": [{"name": "Grid Monitor", "stack": ["Python", "Docker"],
                  "bullets": [{"id": "p1", "text": "Built a Docker dashboard that tracks outages."}]}],
    "certifications": [{"name": "Cloud Support Basics", "issued": "2024-03"},
                       {"name": "Data Course Two"}],
    "skills": {"technical": ["SQL", "Python", "Docker"],
               "unverified_candidates": ["Kubernetes"]},
    "ats_keywords": {"have": ["SQL", "Python"], "aspirational_do_not_claim": ["Terraform"]},
}

POSTING = ("About Riverton Grid\nWe keep microgrids running.\n\n"
           "What you'll bring\n- 2+ years supporting customers.\n- SQL for reports.\n"
           "- A bachelor's degree or equivalent experience.\n\n"
           "Benefits\nHealth cover.\n")


class Tracker(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.path = self.dir / "t.db"
        db.init_db(self.path)
        self.con = db.connect(self.path)
        self.addCleanup(self.con.close)
        cid = db.upsert_company(self.con, name="Riverton Grid", slug="riverton")
        self.con.execute(
            "INSERT INTO jobs (id, company_id, title, location, url, description, "
            "salary_min, salary_max, salary_period) VALUES (1, ?, 'Support Engineer', "
            "'Austin, TX', 'https://x.test/1', ?, 70000, 90000, 'year')", (cid, POSTING))
        self.con.execute("INSERT INTO applications (id, job_id, status) VALUES (5, 1, 'phone_screen')")
        for frm, to, when in ((None, "saved", "2026-11-01T10:00:00Z"),
                              ("saved", "applied", "2026-11-03T10:00:00Z"),
                              ("applied", "phone_screen", "2026-11-20T10:00:00Z")):
            self.con.execute("INSERT INTO application_events (application_id, from_status, "
                             "to_status, occurred_at, actor) VALUES (5, ?, ?, ?, 'human')",
                             (frm, to, when))
        self.con.commit()
        self.profile = copy.deepcopy(PROFILE)


class TestDaySheet(Tracker):
    def sheet(self):
        return interview.day_sheet(self.con, 1, self.profile)

    def test_it_holds_every_part(self):
        sheet = self.sheet()
        self.assertTrue(sheet.at_interview)
        self.assertEqual(sheet.stage, "phone_screen")
        self.assertIn("SQL for reports.", " ".join(sheet.summary))
        self.assertEqual(sheet.summary_from, "qualifications")
        texts = [b["text"] for b in sheet.bullets]
        self.assertTrue(any("SQL" in t for t in texts))
        self.assertTrue(all(b["terms"] for b in sheet.bullets))
        self.assertIn("whole profile", sheet.drilled_from)
        self.assertTrue(any("educational background" in q.question for q in sheet.drills))
        self.assertEqual(len(sheet.questions), len(interview.QUESTIONS_TO_ASK))
        self.assertEqual([h["to"] for h in sheet.history], ["saved", "applied", "phone_screen"])

    def test_a_bullet_that_reads_as_a_degree_claim_is_left_off(self):
        self.profile["experience"][0]["bullets"][2]["text"] = (
            "Graduated from the SQL mentoring program with honors.")
        sheet = self.sheet()
        self.assertFalse(any("Graduated" in b["text"] for b in sheet.bullets))
        self.assertEqual(sheet.held_back, 1)

    def test_a_degree_holder_keeps_them(self):
        self.profile["education"][0]["credential"] = "BS Information Systems, 2017"
        self.profile["experience"][0]["bullets"][2]["text"] = (
            "Graduated from the SQL mentoring program with honors.")
        self.assertEqual(self.sheet().held_back, 0)

    def test_nothing_on_the_sheet_says_a_degree_was_conferred(self):
        sheet = self.sheet()
        spoken = [b["text"] for b in sheet.bullets] + [q.answer_notes for q in sheet.drills] \
            + list(sheet.questions)
        for text in spoken:
            self.assertEqual(prep.degree_claims(text), [], text)

    def test_a_course_not_recorded_as_issued_is_never_called_completed(self):
        self.profile["experience"][0]["end"] = "2020-01"       # a gap, so the gap drill runs
        sheet = self.sheet()
        everything = json.dumps([q.__dict__ for q in sheet.drills])
        self.assertIn("Cloud Support Basics", everything)
        self.assertNotIn("Data Course Two", everything)

    def test_the_questions_to_ask_keep_the_rules(self):
        for q in interview.QUESTIONS_TO_ASK:
            self.assertEqual(prep.degree_claims(q), [], q)
            for word in ("salary", "pay", "compensation", "benefit"):
                self.assertNotIn(word, q.lower())

    def test_before_an_interview_stage_it_says_so(self):
        self.con.execute("UPDATE applications SET status = 'applied' WHERE id = 5")
        sheet = self.sheet()
        self.assertFalse(sheet.at_interview)

    def test_no_application_no_sheet(self):
        self.con.execute("DELETE FROM applications")
        self.assertIsNone(self.sheet())

    def test_no_model_call_and_no_write(self):
        before = self.con.total_changes
        with mock.patch("jsa.llm.complete_json", side_effect=AssertionError("model called")):
            self.sheet()
        self.assertEqual(self.con.total_changes, before)

    def test_a_posting_with_no_qualifications_section_shows_its_start(self):
        self.con.execute("UPDATE jobs SET description = 'We keep microgrids running. "
                         "You will answer customers.'")
        sheet = self.sheet()
        self.assertEqual(sheet.summary_from, "start")
        self.assertIn("microgrids", " ".join(sheet.summary))


class TestSelfCheck(unittest.TestCase):
    def check(self, answer, profile=PROFILE):
        return interview.self_check(answer, profile)

    def test_degree_phrasing_is_flagged(self):
        found = self.check("After I graduated with a degree in IT, I joined Northwind Traders.")
        self.assertTrue(found["degree"])

    def test_an_honest_denial_is_not(self):
        found = self.check("I did not finish the degree; I studied Information Systems.")
        self.assertEqual(found["degree"], [])

    def test_a_degree_holder_is_only_held_to_a_higher_degree(self):
        holder = copy.deepcopy(PROFILE)
        holder["education"][0]["credential"] = "BS Information Systems, 2017"
        self.assertEqual(self.check("I graduated in 2017.", holder)["degree"], [])
        self.assertTrue(self.check("My PhD research was on grids.", holder)["degree"])

    def test_the_bullets_it_relies_on(self):
        found = self.check("At Northwind I resolved 40 customer tickets a day using SQL "
                           "and Python scripts. It taught me patience.")
        self.assertEqual([b["id"] for b in found["bullets"]], ["b1"])

    def test_claims_no_profile_fact_supports(self):
        found = self.check("I resolved 90 tickets a day. I led a Kubernetes migration. "
                           "I also used Terraform.")
        unsupported = " ".join(found["unsupported"])
        self.assertIn("90", unsupported)
        self.assertIn("kubernetes", unsupported.lower())
        self.assertTrue(any("Terraform" in m for m in found["not_to_claim"]))
        self.assertTrue(any("Kubernetes" in m for m in found["not_to_claim"]))

    def test_completion_of_something_not_recorded_as_issued(self):
        found = self.check("I completed Data Course Two last spring.")
        self.assertTrue(found["completion"])
        self.assertEqual(self.check("I completed Cloud Support Basics.")["completion"], [])

    def test_length(self):
        found = self.check("word " * 330)
        self.assertEqual(found["length"]["words"], 330)
        self.assertTrue(found["length"]["long"])
        self.assertFalse(self.check("A short answer.")["length"]["long"])

    def test_empty_answer(self):
        found = self.check("   ")
        self.assertEqual(found["length"]["words"], 0)
        self.assertEqual(found["bullets"], [])

    def test_it_never_suggests_wording(self):
        found = self.check("After I graduated I resolved 90 tickets using Terraform. " * 3)
        said = json.dumps(found).lower()
        for word in ("instead", "try saying", "rewrite", "replace with", "you could say",
                     "consider saying"):
            self.assertNotIn(word, said)


class TestPages(Tracker):
    def setUp(self):
        super().setUp()
        from fastapi.testclient import TestClient
        from jsa import web
        self.client = TestClient(web.create_app(db_path=self.path, output_dir=self.dir,
                                                profile_loader=lambda: self.profile),
                                 base_url="http://127.0.0.1:8765")
        self.csrf = self.client.app.state.csrf_token

    def test_the_day_sheet_page(self):
        page = self.client.get("/job/1/day-sheet").text
        for part in ("Interview day sheet", "Your bullets that match", "Standard drills",
                     "Questions to ask", "Stage history", "SQL for reports.",
                     "@media print"):
            self.assertIn(part, page)

    def test_the_job_page_links_it_at_an_interview_stage(self):
        self.assertIn("/job/1/day-sheet", self.client.get("/job/1").text)
        self.con.execute("UPDATE applications SET status = 'applied' WHERE id = 5")
        self.con.commit()
        self.assertNotIn("/job/1/day-sheet", self.client.get("/job/1").text)
        self.assertIn("for interview stages", self.client.get("/job/1/day-sheet").text)

    def test_the_self_check_page_stores_nothing(self):
        self.assertIn("Check my answer", self.client.get("/self-check?job=1").text)
        before = self.con.execute("SELECT total_changes()").fetchone()[0]
        secret = "I resolved 90 tickets a day after I graduated."
        page = self.client.post("/self-check", data={"csrf": self.csrf, "answer": secret,
                                                     "job": "1"}).text
        self.assertIn("Degree phrasing", page)
        self.assertIn("90", page)
        # Nothing in the tracker holds the answer.
        dump = "\n".join(self.con.iterdump())
        self.assertNotIn("90 tickets a day after", dump)

    def test_the_self_check_needs_the_token(self):
        response = self.client.post("/self-check", data={"answer": "hello"})
        self.assertNotEqual(response.status_code, 200)

    def test_answer_text_is_escaped(self):
        page = self.client.post("/self-check", data={
            "csrf": self.csrf, "answer": "<script>alert(1)</script> I graduated."}).text
        self.assertNotIn("<script>alert(1)", page)


if __name__ == "__main__":
    unittest.main()


class TestReviewFindings(unittest.TestCase):
    """Red-team and QA findings, 2026-12-13."""

    def test_an_unissued_course_beside_an_issued_one_is_flagged(self):
        found = interview.self_check(
            "I completed Cloud Support Basics and Data Course Two.", PROFILE)
        self.assertTrue(found["completion"])
