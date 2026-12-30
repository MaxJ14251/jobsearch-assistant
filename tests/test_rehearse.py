"""Best Take: which questions there are, and that no sound can be sent. The
audio itself is tested in Node (tests/js/besttake.test.mjs), run here too
where Node is installed. Everyone here is fictional."""

import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import yaml

from jsa import db, demo, rehearse
from jsa import experience as xp

ROOT = Path(__file__).resolve().parents[1]
BASE = "http://127.0.0.1:8765"
PROFILE = {
    "experience": [{"id": "e", "company": "Northwind", "title": "Clerk", "start": "2020-01", "end": "2022-03",
                    "bullets": [{"id": "b1", "strength": 1, "text": "Cut lost orders from 9 to 1.", "tags": ["x"]},
                                {"id": "b2", "strength": 2, "text": "Trained the new clerks.", "tags": ["x"]},
                                {"id": "b3", "strength": 1, "text": "Goal: halve the queue.", "tags": ["x"]}]}],
    "education": [{"institution": "Example College", "field": "Art",
                   "credential": "Coursework completed (degree not conferred)"}],
}


class TestQuestions(unittest.TestCase):
    def test_the_hard_ones_come_from_the_profile_word_for_word(self):
        from jsa import facts
        items = rehearse.questions(None, PROFILE)
        by = {i.question: i for i in items}
        gap = next(i for q, i in by.items() if "gap since" in q)
        self.assertEqual(" ".join(b.cue for b in gap.beats), " ".join(facts.gap_answer(PROFILE).split()))
        school = by["Tell me about your educational background."]
        self.assertEqual(" ".join(b.cue for b in school.beats), " ".join(facts.degree_answer(PROFILE).split()))
        self.assertLessEqual(len(school.beats), 3)

    def test_a_line_with_no_figure_is_asked_how_they_knew(self):
        last = {i.question: i.beats[-1].ask for i in rehearse.questions(None, PROFILE)}
        self.assertEqual(next(a for q, a in last.items() if "Cut lost orders" in q), "What changed?")
        self.assertEqual(next(a for q, a in last.items() if "Trained the new" in q), "How did you know it worked?")
        self.assertFalse(any("Goal:" in q for q in last), "an aim hasn't happened")

    def test_the_same_question_keeps_its_id_and_ids_are_safe_in_a_url(self):
        a, b = rehearse.questions(None, PROFILE), rehearse.questions(None, PROFILE)
        self.assertEqual([i.id for i in a], [i.id for i in b])
        self.assertEqual(len({i.id for i in a}), len(a))
        for i in a:
            self.assertRegex(i.id, r"^[0-9a-f]{16}$")

    def test_a_broken_profile_still_has_the_first_question(self):
        for bad in (None, {}, "x", {"experience": "x", "education": "BS"}, {"education": [None]},
                    {"experience": [None], "projects": 3}):
            self.assertGreaterEqual(len(rehearse.questions(None, bad)), 1, bad)

    def test_a_degree_is_never_put_in_their_mouth(self):
        from jsa import prep
        for i in rehearse.questions(None, PROFILE):
            self.assertEqual(prep.degree_claims(" ".join(b.cue for b in i.beats)), [], i.question)


class TestPages(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from fastapi.testclient import TestClient
        from jsa import web
        cls.tmp = tempfile.TemporaryDirectory()
        cls.home = Path(cls.tmp.name)
        demo.make_home(cls.home)
        cls.profile = yaml.safe_load((cls.home / "profile" / "master_profile.yaml").read_text("utf-8"))
        cls.app = web.create_app(db_path=cls.home / "jobsearch.db", output_dir=cls.home / "output",
                                 profile_loader=lambda: cls.profile)
        cls.client = TestClient(cls.app, base_url=BASE)

    @classmethod
    def tearDownClass(cls):
        cls.client.close()
        cls.tmp.cleanup()

    def test_there_is_nowhere_to_send_a_recording(self):
        for r in self.app.routes:
            if str(getattr(r, "path", "")).startswith("/best-take"):
                self.assertLessEqual(r.methods, {"GET", "HEAD"}, r.path)
        source = (ROOT / "jsa" / "web" / "templates" / "take.html").read_text(encoding="utf-8")
        for word in ("sendBeacon", "XMLHttpRequest", "WebSocket", "method: 'POST'", "RTCPeerConnection"):
            self.assertNotIn(word, source)
        self.assertEqual(re.findall(r"fetch\(.(/[^']+)", source), ["/best-take/file/sample/"])

    def test_every_question_opens(self):
        html = self.client.get("/best-take").text
        links = re.findall(r'href="(/best-take/[0-9a-f]{16})"', html)
        self.assertGreater(len(links), 4)
        for link in links + ["/best-take/example"]:
            self.assertEqual(self.client.get(link).status_code, 200, link)

    def test_a_remembered_story_becomes_a_question(self):
        con = db.connect(self.home / "jobsearch.db")
        self.addCleanup(con.close)
        name = next(iter(xp.bank()))
        xp.record(con, name, "yes")
        xp.keep_story(con, name, "I moved 3 </script> desks.", "")
        con.commit()
        html = self.client.get("/best-take").text
        self.assertIn("Things you remembered", html)
        self.assertIn("I moved 3 &lt;/script&gt; desks.", html)
        link = re.search(r"Things you remembered.*?href=\"(/best-take/\w+)", html, re.S).group(1)
        self.assertNotIn("3 </script>", self.client.get(link).text)

    def test_for_a_job_it_asks_about_that_job(self):
        html = self.client.get("/best-take?job=1").text
        for words in ("Tell me about yourself.", "Why do you want this job at", "What this job asks for",
                      "They wrote:", "Tell me about a mistake you made."):
            self.assertIn(words, html)
        for link in re.findall(r'href="(/best-take/[0-9a-f]{16}\?job=1)"', html):
            self.assertEqual(self.client.get(link).status_code, 200, link)
        for junk in ("x", "999999", "9" * 40, "-1"):
            self.assertIn("Tell me about yourself", self.client.get(f"/best-take?job={junk}").text)

    def test_only_its_own_files_are_served(self):
        self.assertEqual(self.client.get("/best-take/file/besttake.js").status_code, 200)
        self.assertEqual(self.client.get("/best-take/file/sample/1a.mp3").headers["content-type"], "audio/mpeg")
        for bad in ("../routes_rehearse.py", "%2e%2e/context.py", "sample/", "sample/9z.mp3", "x"):
            self.assertEqual(self.client.get(f"/best-take/file/{bad}").status_code, 404, bad)
        self.assertEqual(self.client.get("/best-take/0000000000000000").status_code, 404)


class TestTheAudio(unittest.TestCase):
    @unittest.skipUnless(shutil.which("node"), "Node isn't installed")
    def test_the_engine(self):
        r = subprocess.run(["node", "--test", str(ROOT / "tests" / "js" / "besttake.test.mjs")],
                           capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stdout[-3000:])


if __name__ == "__main__":
    unittest.main()
