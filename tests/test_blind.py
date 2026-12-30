"""Blind tasting (jsa/blind.py): what a face-down card may show, how pairs are
dealt, and what the choices in the address turn into."""

from __future__ import annotations

import json
import re
import tempfile
import unittest
from html import unescape
from pathlib import Path

from jsa import blind, db, demo

POSTING = """Plumwick makes booking software.

What you'll do
{}

What you'll bring
- Write clean SQL every day of the week
"""


def job(*lines, title="Records Coordinator", company="Plumwick Software", location="Dover, DE"):
    return {"title": title, "company": company, "location": location,
            "description": POSTING.format("\n".join("- " + x for x in lines))}


GOOD = ("Answer 30 calls a day from clinics", "Check each invoice against the order", "Walk new staff through the calendar")


def plain(html):
    """A page with its escapes undone, so "not in it" means not in it."""
    return re.sub(r"\\u00(26|27|3c|3e)", lambda m: chr(int(m[1], 16)), unescape(html))


class DutyTests(unittest.TestCase):
    def test_words_are_the_postings_own(self):
        self.assertEqual(blind.duties(job(*GOOD)), list(GOOD))

    def test_only_what_stands_in_front_is_taken_off(self):
        for raw, kept in {
            "You'll answer 30 calls a day from clinics.": "Answer 30 calls a day from clinics",
            "You will also check each invoice by hand": "Check each invoice by hand",
            "Front desk: Greet people and find their file": "Greet people and find their file",
            "Safe Sites:Check every ladder before the shift": "Check every ladder before the shift",
            "Send each account its report by 9 a.m.": "Send each account its report by 9 a.m.",
            "Plan upgrades around peak season. Never during it.": "Plan upgrades around peak season",
        }.items():
            self.assertEqual(blind._duty(raw), kept)

    def test_what_isnt_a_duty(self):
        for raw in ("Clear, calm communicator who can lead a live incident", "Write SQL with 3+ years of experience in it",
                    "Strong attention to detail and a good memory", "Answer phones", "Perform other duties as assigned by managers",
                    "Manage a budget of $40,000 for the year", "Manage a budget of €40 for the week", "Work with a familiarity with spreadsheets", "Une expérience en paiements"):
            self.assertEqual(blind._duty(raw), "", raw)

    def test_a_line_that_gives_the_job_away_is_left_out(self):
        for tell in ("Train clinics on Plumwick's booking screens", "Write to customers of Plumwick Software each week",
                     "Coordinate the records for four clinics",
                     "Visit the Dover office on the first Monday"):
            self.assertEqual(blind.duties(job(*GOOD[:2], tell)), [], tell)
        self.assertEqual(blind.duties(job(*GOOD[:2], "Coordinate rides for four clinics")),
                         [*GOOD[:2], "Coordinate rides for four clinics"])   # one shared word is just the work

    def test_requirements_dont_count_as_work(self):
        self.assertEqual(blind.duties(job(*GOOD[:2])), [])

    def test_the_plainest_three_in_the_postings_order(self):
        vague = "Drive strategic alignment with key stakeholders across initiatives"
        self.assertEqual(blind.duties(job(vague, *GOOD)), list(GOOD))


class DemoTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from fastapi.testclient import TestClient
        from jsa.web import create_app
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        demo.make_home(Path(cls.tmp.name))
        cls.path = Path(cls.tmp.name) / "jobsearch.db"
        cls.client = TestClient(create_app(db_path=cls.path), base_url="http://127.0.0.1")
        cls.con = db.connect(cls.path)
        cls.addClassCleanup(cls.con.close)
        cls.cards = blind.pool(cls.con)

    def address(self, seed=5, picks="aaaaa", labels="ababa"):
        pairs = blind.deal(self.cards, seed)
        return pairs, "_".join(f"{a.id}-{b.id}.{p}{blind.mark({'a': a, 'b': b}[p].lines[0])}.{x}" for (a, b), p, x in zip(pairs, picks, labels))

    def test_a_deal(self):
        for seed in range(20):
            pairs = blind.deal(self.cards, seed)
            self.assertEqual(len(pairs), blind.PAIRS)
            self.assertEqual(len({c.id for p in pairs for c in p}), 10)
            self.assertEqual(len({c.company for p in pairs for c in p}), 10)
            for a, b in pairs:
                self.assertFalse(blind._role(a.title) & _role(b.title), (a.title, b.title))
        self.assertEqual(blind.deal(self.cards, 3), blind.deal(self.cards, 3))
        self.assertEqual(blind.deal([], 1), [])
        self.assertEqual(blind.deal(self.cards[:1], 1), [])

    def test_the_covered_half_holds_no_label_even_in_its_source(self):
        html = plain(self.client.get("/blind-tasting/play?seed=4").text)
        data = json.loads(re.search(r"const data = (\{.*?\}), \$ =", html).group(1))
        by_id = {c.id: c for c in self.cards}
        self.assertEqual(len(data["rounds"]), 5)
        for r in data["rounds"]:
            for side in (r["a"], r["b"]):
                self.assertEqual(set(side), {"id", "lines", "marks"})
                card = by_id[side["id"]]
                self.assertNotIn(card.title, html)
                self.assertNotIn(card.company, html)
                if card.pay_label:
                    self.assertNotIn(card.pay_label, html)

    def test_the_label_half_holds_none_of_the_work(self):
        pairs, r = self.address()
        html = plain(self.client.get("/blind-tasting/labels?r=" + r).text)
        self.assertIn(pairs[0][0].company, html)
        for a, b in pairs:
            for line in a.lines + b.lines:
                self.assertNotIn(line, html)

    def test_the_result_counts_what_changed(self):
        pairs, r = self.address()
        result = blind.Result(tuple(blind.read(self.con, r)))
        self.assertEqual((len(result.changed), len(result.kept)), (2, 3))
        html = self.client.get("/blind-tasting/result?r=" + r).text
        self.assertIn("you chose differently twice out of 5.", html)
        self.assertEqual(html.count("<article"), 4)
        for labels, said in (("aaaaa", "you chose the same jobs"), ("bbbbb", "every time"), ("baaaa", "once out of 5"),
                             ("nnnnn", "Nothing to compare"), ("bnnna", "once out of 2")):
            with self.subTest(labels):
                self.assertIn(said, self.client.get("/blind-tasting/result?r=" + self.address(labels=labels)[1]).text)

    def test_the_pair_shown_twice(self):
        pairs, r = self.address()
        a, b = pairs[0]
        rounds = blind.read(self.con, r)
        self.assertEqual(blind.read_again(f"{a.id}.{a.id}", rounds), (rounds[0], False))
        self.assertEqual(blind.read_again(f"{a.id}.{b.id}", rounds), (rounds[0], True))
        for junk in ("", "x", f"{b.id}.{a.id}", f"{a.id}.999999"):
            self.assertEqual(blind.read_again(junk, rounds), (None, False))
        close = blind.Result(tuple(rounds), rounds[0], True)      # neither changed nor kept
        self.assertEqual((close.close, len(close.compared)), (rounds[0], 4))
        self.assertIsNone(blind.Result(tuple(rounds), rounds[0], False).close)
        self.assertIn("Too close to call", self.client.get(f"/blind-tasting/result?r={r}&again={a.id}.{b.id}").text)

    def test_junk_and_gone_postings_are_left_out(self):
        pairs, r = self.address()
        for bad in ("", "x", "1-1.a00ff", "999999-999998.a00ff.b", r.split("_")[0] + "zz", "<script>", "9" * 5000):
            self.assertEqual(blind.read(self.con, bad), [], bad[:30])
            for page in ("labels", "result"):
                got = self.client.get(f"/blind-tasting/{page}", params={"r": bad}, follow_redirects=False)
                self.assertEqual((got.status_code, got.headers["location"]), (303, "/blind-tasting"))
        self.assertEqual(len(blind.read(self.con, "999999-999998.a00ff.b_" + r)), 5)
        self.assertEqual(self.client.get("/blind-tasting/play?seed=-1").status_code, 200)
        # A line that isn't in the posting any more is a pair left out, and said so.
        a, b = pairs[0]
        gone = r.replace(blind.mark(a.lines[0]), "0000", 1)
        self.assertEqual(len(blind.read(self.con, gone)), 4)
        self.assertIn("1 pair left out", self.client.get("/blind-tasting/result?r=" + gone).text)

    def test_a_refresh_deals_the_same(self):
        got = self.client.get("/blind-tasting/play", follow_redirects=False)
        self.assertRegex(got.headers["location"], r"^/blind-tasting/play\?seed=\d+$")

    def test_nothing_is_written(self):
        before = "\n".join(self.con.iterdump())
        _, r = self.address()
        for url in ("", "/play", "/labels?r=" + r, "/result?r=" + r):
            self.assertEqual(self.client.get("/blind-tasting" + url).status_code, 200)
        self.assertEqual(before, "\n".join(self.con.iterdump()))
        for route in self.client.app.routes:
            if str(getattr(route, "path", "")).startswith("/blind-tasting"):
                self.assertEqual(route.methods, {"GET"})


class PayTests(unittest.TestCase):
    def card(self, n, pay):
        from jsa.salary import Salary
        return blind.Card(n, f"Job {n}", f"Co {n}", "", "", "", str(n), ("x", "y", "z"),
                          Salary(*pay) if pay else None, "")

    def said(self, *moves):
        rounds = [blind.Round(a := self.card(2 * i, x), b := self.card(2 * i + 1, y), a, "x", b) for i, (x, y) in enumerate(moves)]
        return blind.Result(tuple(rounds)).pay_sentence

    def test_only_where_both_state_it(self):
        low, high = (40000, 50000, "year", ""), (60000, 70000, "year", "")
        self.assertEqual(self.said((low, None), (None, high)), "")
        self.assertEqual(self.said((low, low)), "")
        self.assertEqual(self.said((low, high)), "Both state pay, and the one you'd open pays more.")
        self.assertEqual(self.said((high, low), (None, low)), "In the one pair where both state pay, the one you'd open pays less.")
        self.assertNotIn("never", self.said((high, low), (high, low)))
        self.assertIn("(3 of them), you'd open the one with the higher top figure twice and the lower top figure once",
                      self.said((low, high), (low, high), (high, low)))
        self.assertIn("pays more", self.said(((20, 21, "hour", ""), high)))   # by the year


class EmptyTests(unittest.TestCase):
    def test_too_few_postings(self):
        from fastapi.testclient import TestClient
        from jsa.web import create_app
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "t.db"
            db.init_db(path)
            client = TestClient(create_app(db_path=path), base_url="http://127.0.0.1")
            self.assertIn("Not enough open matches yet", client.get("/blind-tasting").text)
            self.assertEqual(client.get("/blind-tasting/play", follow_redirects=False).status_code, 303)

    def test_passed_applied_and_closed_jobs_are_never_dealt(self):
        with tempfile.TemporaryDirectory() as tmp:
            demo.make_home(Path(tmp))
            con = db.connect(Path(tmp) / "jobsearch.db")
            a, b, c = (x.id for x in blind.pool(con)[:3])
            con.execute("UPDATE jobs SET passed_at = 'x' WHERE id = ?", (a,))
            con.execute("UPDATE jobs SET closed_at = 'x' WHERE id = ?", (b,))
            con.execute("UPDATE jobs SET match_score = 0 WHERE id = ?", (c,))
            self.assertFalse({a, b, c} & {x.id for x in blind.pool(con)})
            con.close()


_role = blind._role

if __name__ == "__main__":
    unittest.main()
