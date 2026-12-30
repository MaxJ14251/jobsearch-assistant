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
        self.assertLessEqual(n["invented"], 2)
        self.assertLessEqual(n["asked, wrongly"], 9)

    def test_a_long_page_and_a_long_answer_are_quick(self):
        import time
        p = page(*[f"Word{i} thing number {i} " * 12 for i in range(60)])
        start = time.perf_counter()
        glance.guess("some words " * 18, p)
        self.assertLess(time.perf_counter() - start, 3)


    def test_one_memory_lights_two_lines_at_most(self):
        p = page("Ran a hotel desk", "Cleaned the hotel", "Booked hotel rooms", "Hotel night audit")
        self.assertEqual(len(glance.find("hotel", p)), glance.MOST)

    def test_reviewers_phrases(self):
        w, c = glance.stranger_page("warehouse_lead"), glance.stranger_page("cook_to_analyst")
        self.assertEqual(list(glance.find("over 10 years", w)), [3])
        self.assertEqual(list(glance.find("some really high on-time number like 98", w)), [7])
        self.assertTrue(all(c.lines[n].kind == "entry" for n in glance.find("used to be a chef", c)))

    def test_accents_and_other_alphabets(self):
        p = page("Vertriebsleiter bei Müller GmbH", "Wrote my résumé", "Lernte 日本語 in Kyoto")
        self.assertEqual((list(glance.find("Muller", p)), list(glance.find("résumé", p)),
                          list(glance.find("日本語", p))), ([4], [5], [6]))
        self.assertEqual([p.lines[5].text[s:e] for s, e in glance.find("résumé", p)[5]], ["résumé"])

    def test_spans_count_letters_as_a_browser_does(self):
        self.assertEqual(glance.in_browser("🚀🚀 telescope", [(3, 12)]), [[5, 14]])


class TestTheAddressStaysCovered(unittest.TestCase):
    def kinds(self, *texts):
        run = lambda t: {"runs": [{"text": t, "bold": False, "italic": False, "size": 10}] if t else [],  # noqa: E731
                         "bullet": False, "align": "left", "before": 0, "after": 0, "empty": not t}
        p = glance.from_layout({"paragraphs": [run(t) for t in texts], "font": "x", "size": 10}, "Clerk")
        return [x.kind for x in p.lines]

    def test_by_place_whatever_shape_it_has(self):
        for address in ("Columbus, OH", "Leeds  |  +44 20 7946 0958", "München", "555 0100 200"):
            self.assertEqual(self.kinds("Pat Example", address, "SUMMARY", "Hi")[:2], ["name", "contact"], address)
            self.assertEqual(self.kinds("", address, "SUMMARY", "Hi")[1], "contact", address)
        for address in ("Columbus, OH", "Leeds  |  +44 20 7946 0958", "+44 20 7946 0958"):
            self.assertEqual(self.kinds(address, "EXPERIENCE", "Hi")[0], "contact", address)

    def test_leading_space_does_not_shift_the_light(self):
        p = glance.from_layout({"paragraphs": [{"runs": [{"text": "   ", "bold": 0, "italic": 0, "size": 9},
                                                         {"text": "  Telephone rota", "bold": 0, "italic": 0, "size": 9}],
                                                "bullet": True}] * 4, "font": "x", "size": 10}, "Clerk")
        line = p.lines[3]
        self.assertEqual("".join(r["text"] for r in line.look["runs"]), line.text)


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
        r = self.post("/resume/1", said="hotel front desk\njuggled in a circus", role="hotel person", keep="yes", seconds="7")
        self.assertEqual(r.status_code, 303)
        html = self.client.get(r.headers["location"]).text
        self.assertIn("juggled in a circus", html)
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
        r = self.get("/stranger/warehouse_lead?up=10").text
        self.assertLess(r.index('data-n="10"'), r.index('data-n="6"'))
        p = page("a", "b", "Built the schedule", wants=[("schedule", [6], None)])
        look = {"unseen": set(), "lines": [], "memories": [], "moved": None}
        hit = {**look, "moved": 6, "memories": [{"lines": {6: []}, "by_hand": True}]}
        self.assertEqual(glance.summary(p, [look, hit])["landed"][0]["trials"],
                         {"up": 1, "up_caught": 1, "still": 1, "still_caught": 0})

    def test_a_stranger_is_never_tallied(self):
        """One person looks at a stranger again and again, told the answer."""
        self.post("/stranger/warehouse_lead", said="forklift")
        self.post("/stranger/warehouse_lead", said="staffing schedule", up="10")
        for query in ("", "?everyone=1"):
            html = self.get("/stranger/warehouse_lead/seen" + query).text
            for words in ("Moved up", "Reader 2", "Try it higher up", "2 readers"):
                self.assertNotIn(words, html)
            self.assertIn("look 2", html)

    def test_everyone_side_by_side_and_each_reader_alone(self):
        for role, said in (("hotel manager", "python"), ("hotel clerk", "hotel"), ("admin person", "python")):
            self.post("/resume/1", said=said, role=role)
        html = self.get("/resume/1/seen?everyone=1").text
        for role in ("hotel manager", "hotel clerk", "admin person", "3 readers."):
            self.assertIn(role, html)
        first = self.sql("SELECT MIN(id) FROM glances")[0][0]
        one = self.get(f"/resume/1/seen?look={first}").text
        self.assertIn("hotel manager", one)
        self.assertNotIn("admin person", one)

    def test_a_line_that_never_reached_the_screen_is_not_missed(self):
        self.post("/stranger/warehouse_lead", said="forklift", unseen="18,20,21,22,x,99999999,1")
        html = self.get("/stranger/warehouse_lead/seen").text
        below = html.split("never got far enough down")[1]
        self.assertIn("dealing with freight carriers", below)
        self.assertNotIn("dealing with freight carriers", html.split("never got far enough down")[0].split('class="told"')[1])

    def test_a_look_can_only_be_changed_from_its_own_resume(self):
        self.post("/resume/1", said="juggling")
        look = self.sql("SELECT id FROM glances")[0][0]
        self.post("/stranger/warehouse_lead/forget", look=look)
        self.post("/stranger/warehouse_lead/place", look=look, memory=0, line="8")
        self.assertEqual(self.sql("SELECT placed, archived_at FROM glances"), [(None, None)])
        for junk in ("9" * 25, "", "x", "-1"):
            self.assertEqual(self.post("/resume/1/forget", look=junk).status_code, 303)
            self.assertEqual(self.post("/resume/1/place", look=look, memory=junk, line="--5").status_code, 303)

    def test_remembering_one_skill_is_not_remembering_its_neighbour(self):
        p = page("Tools: Excel, Python, pandas", wants=[("Excel", [4], {4: (7, 12)})])
        look = {"memories": [{"lines": glance.find("python", p), "by_hand": False}], "lines": [4], "moved": None, "unseen": set()}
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
