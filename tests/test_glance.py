"""Seven Seconds: the page, matching what was said, the store and the routes.
Every person and resume here is fictional."""

import json
import re
import tempfile
import unittest
from pathlib import Path

import yaml

from jsa import db, demo, glance
from tools import recall_report

BASE = "http://127.0.0.1:8765"


def page(*bullets, wants=()):
    lines = [glance.Line(0, "name", "Pat Example"), glance.Line(1, "contact", "Dayton, OH | pat@example.com"),
             glance.Line(2, "heading", "EXPERIENCE"), glance.Line(3, "entry", "Clerk | Northwind | 2020 - 2022")]
    lines += [glance.Line(4 + i, "bullet", b) for i, b in enumerate(bullets)]
    return glance.Page(lines, "Coordinator", "", list(wants), {}, [x.n for x in lines])


class TestFinding(unittest.TestCase):
    P = page("Installed HVAC units in 40 buildings", "Trained 14 new clerks", "Ran the forklift on nights",
             "Kept the books in QuickBooks", "Answered the phones")

    def test_exact_synonym_number_typo_and_split_words(self):
        for said, line in (("hvac", 4), ("heating stuff", 4), ("about 40 buildings", 4), ("taught people", 5),
                           ("fourteen", 5), ("fork lift", 6), ("quickboks", 7), ("Northwnd", 3)):
            self.assertEqual(sorted(glance.find(said, self.P)), [line], said)

    def test_what_the_page_does_not_say_goes_nowhere(self):
        for said in ("juggling", "looked neat", "", "the", "99", "Dayton"):
            self.assertEqual(glance.guess(said, self.P), ({}, True), said)

    def test_part_of_a_memory_is_a_question_not_an_answer(self):
        lines, sure = glance.guess("forklift racing championship", self.P)
        self.assertEqual((sorted(lines), sure), ([6], False))
        self.assertEqual(glance.find("forklift racing championship", self.P), {})

    def test_spans_are_the_remembered_words(self):
        got = glance.find("hvac", self.P)[4]
        self.assertEqual([self.P.lines[4].text[s:e] for s, e in got], ["HVAC"])

    def test_initials(self):
        p = page("Certified Nursing Assistant at a care home", "Filed forms")
        self.assertEqual(sorted(glance.find("CNA", p)), [4])

    def test_splitting(self):
        self.assertEqual(glance.split_said("- python\n\n * hotels.\npython"), ["python", "hotels"])
        self.assertEqual(glance.split_said("python, hotels and phones"), ["python", "hotels", "phones"])
        self.assertEqual(len(glance.split_said("\n".join(map(str, range(50))))), glance.MAX_SAID)
        self.assertEqual(glance.split_said("x" * 900), ["x" * glance.MAX_CHARS])

    def test_written_recalls_stay_as_well_placed_as_measured(self):
        """The held set was written without seeing the matcher (2026-12-30)."""
        n = recall_report.report("held")
        self.assertEqual(n["wrong"], 0)
        self.assertGreaterEqual(n["right"], 56)
        self.assertGreaterEqual(n["right"] + n["asked, rightly"], 78)
        self.assertLessEqual(n["invented"] + n["asked, wrongly"], 8)

    def test_a_long_page_and_a_long_answer_are_quick(self):
        import time
        p = page(*[f"Word{i} thing number {i} " * 12 for i in range(60)])
        start = time.perf_counter()
        glance.guess("some words " * 18, p)
        self.assertLess(time.perf_counter() - start, 3)


class TestMoving(unittest.TestCase):
    def test_a_line_moves_only_to_the_top_of_its_own_job(self):
        p = page("a", "b", "c")
        p.lines += [glance.Line(7, "entry", "Cook | Globex"), glance.Line(8, "bullet", "d"), glance.Line(9, "bullet", "e")]
        p.order = [x.n for x in p.lines]
        self.assertFalse(glance.can_move(p, 8))
        self.assertFalse(glance.can_move(p, 3))
        self.assertFalse(glance.can_move(p, 99))
        glance.move_up(p, 9)
        self.assertEqual(p.order, [0, 1, 2, 3, 4, 5, 6, 7, 9, 8])


class TestPages(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from fastapi.testclient import TestClient
        from jsa import web
        cls.tmp = tempfile.TemporaryDirectory()
        cls.home = Path(cls.tmp.name)
        demo.make_home(cls.home)
        cls.db = cls.home / "jobsearch.db"
        cls.profile = yaml.safe_load((cls.home / "profile" / "master_profile.yaml").read_text("utf-8"))
        cls.app = web.create_app(db_path=cls.db, output_dir=cls.home / "output",
                                 profile_loader=lambda: cls.profile)
        cls.client = TestClient(cls.app, base_url=BASE)

    @classmethod
    def tearDownClass(cls):
        cls.client.close()
        cls.tmp.cleanup()

    def setUp(self):
        self.sql("DELETE FROM glances")

    def sql(self, text, *args):
        con = db.connect(self.db)
        try:
            rows = [tuple(r) for r in con.execute(text, args)]
            con.commit()
            return rows
        finally:
            con.close()

    def post(self, path, **form):
        return self.client.post("/seven-seconds" + path, data={"csrf": self.app.state.csrf_token, **form},
                                follow_redirects=False)

    def get(self, path):
        return self.client.get("/seven-seconds" + path)

    def test_the_demo_resume_waits_for_a_person(self):
        self.assertEqual(self.sql("SELECT decision FROM approvals"), [("pending",)])
        self.assertIn("/seven-seconds/resume/1", self.get("").text)

    def test_the_address_is_covered_everywhere(self):
        self.post("/resume/1", said="hotel")
        for path in ("/resume/1", "/resume/1/seen"):
            html = self.get(path).text
            self.assertIn("Robin Example", html)
            for secret in ("robin@example.com", "555-5555"):
                self.assertNotIn(secret, html)

    def test_a_look_is_kept_and_changes_nothing_else(self):
        def rest():
            return [self.sql(f"SELECT * FROM {t}") for t in ("documents", "approvals", "applications", "jobs")]
        before, file = rest(), (self.home / "output" / "demo-resume-v1.docx").read_bytes()
        r = self.post("/resume/1", said="hotel front desk\nran a circus", role="hotel person", keep="yes", seconds="7")
        self.assertEqual(r.status_code, 303)
        html = self.client.get(r.headers["location"]).text
        self.assertIn("ran a circus", html)
        self.assertIn("not on the page", html)
        self.assertEqual(rest(), before)
        self.assertEqual((self.home / "output" / "demo-resume-v1.docx").read_bytes(), file)

    def test_what_was_typed_is_shown_as_text(self):
        self.post("/stranger/warehouse_lead", said="<script>alert(1)</script> forklift", role="</script><b>x")
        html = self.get("/stranger/warehouse_lead/seen").text
        self.assertNotIn("<script>alert", html)
        self.assertNotIn("<b>x", html)

    def test_place_by_hand_take_back_and_forget(self):
        self.post("/stranger/warehouse_lead", said="juggling")
        look = self.sql("SELECT id FROM glances")[0][0]
        self.post("/stranger/warehouse_lead/place", look=look, memory=0, line="8")
        self.assertIn("placed by hand", self.get("/stranger/warehouse_lead/seen").text)
        for line in ("1", "2", "999", "x"):                # the address, a heading, nowhere, junk
            self.post("/stranger/warehouse_lead/place", look=look, memory=0, line=line)
        self.post("/stranger/warehouse_lead/place", look=look, memory=9, line="8")
        self.post("/stranger/warehouse_lead/forget", look=look)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM glances WHERE archived_at IS NULL"), [(0,)])
        self.assertEqual(self.sql("SELECT COUNT(*) FROM glances"), [(1,)])

    def test_moved_up_is_compared_with_where_it_was(self):
        self.post("/stranger/warehouse_lead", said="forklift")
        r = self.get("/stranger/warehouse_lead?up=10").text
        self.assertLess(r.index('data-n="10"'), r.index('data-n="6"'))
        self.post("/stranger/warehouse_lead", said="staffing schedule", up="10")
        html = self.get("/stranger/warehouse_lead/seen").text
        self.assertIn("Where it is: 0 of 1 caught it. Moved up: 1 of 1.", html)

    def test_remembering_one_skill_is_not_remembering_its_neighbour(self):
        p = page("Tools: Excel, Python, pandas", wants=[("Excel", [4], {4: (7, 12)})])
        look = {"memories": [{"lines": glance.find("python", p), "by_hand": False}], "lines": [4], "moved": None}
        self.assertEqual([w["text"] for w in glance.summary(p, [look])["missed"]], ["Excel"])

    def test_refusals(self):
        for path in ("/resume/999", "/resume/x", "/stranger/nobody", "/other/1", "/resume/999/seen"):
            self.assertEqual(self.get(path).status_code, 404, path)
        self.assertEqual(self.client.post("/seven-seconds/resume/1", data={"said": "x"}).status_code, 403)
        self.assertEqual(self.client.get("/seven-seconds/resume/1/seen", follow_redirects=False).status_code, 303)

    def test_nothing_typed_is_a_result(self):
        self.post("/stranger/warehouse_lead", said="")
        self.assertIn("typed nothing", self.get("/stranger/warehouse_lead/seen").text)


class TestStrangers(unittest.TestCase):
    def test_whole_and_fictional(self):
        rows = glance.strangers()
        self.assertEqual(len(rows), 4)
        for s in rows:
            p = glance.stranger_page(s["id"])
            self.assertEqual([x.kind for x in p.lines[:2]], ["name", "contact"])
            self.assertRegex(p.lines[1].text, r"@example\.com")
            for _text, on, _words in p.wants:
                self.assertIn(on[0], {x.n for x in p.content})
            self.assertNotIn("@", json.dumps([x.text for x in p.lines[2:]]))
            self.assertIsNone(re.search(r"\d{3}-\d{4}", " ".join(x.text for x in p.lines)))


if __name__ == "__main__":
    unittest.main()
