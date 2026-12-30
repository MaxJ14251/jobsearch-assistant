"""Points per reason on the match card (plan competitor-gaps D1, 2026-12-13).

Scoring says what each of its five weighted parts added, the parts are
stored beside the reasons, and the card shows them so they sum to the shown
score. Fictional postings and profiles only.
"""

import io
import json
import random
import re
import shutil
import tempfile
import unittest
from argparse import Namespace
from contextlib import redirect_stdout
from dataclasses import replace
from pathlib import Path
from unittest import mock

from jsa import cli, db
from jsa.config import Preferences
from jsa.scoring import PART_NAMES, score_job, score_parts, shown_parts

PREFS = Preferences(
    target_titles=["Support Engineer", "AI Engineer"],
    locations=["Remote (US)", "Austin, TX"],
    exclude_keywords=["Senior"],
    have_keywords=["Python", "SQL", "LLM", "Automation", "APIs", "Linux", "Docker"],
)
SALES = Preferences(
    target_titles=["Support Engineer"],
    fallback_titles=["Account Executive"], fallback_weight=0.7,
    locations=["Remote (US)"], have_keywords=["Python"],
)

JOBS = [
    {"title": "Support Engineer", "location": "Austin, TX", "remote": "onsite",
     "description": "Python and SQL. 2 years of experience. Linux.",
     "salary_min": 90000, "salary_max": 120000, "salary_period": "year", "salary_source": "field"},
    {"title": "AI Engineer", "location": "Remote - US", "remote": "remote",
     "description": "LLM automation with Python, Docker and APIs."},
    {"title": "Junior Support Engineer", "location": "Denver, CO", "remote": "onsite",
     "description": "Help customers.", "salary_min": 30, "salary_max": 35,
     "salary_period": "hour", "salary_source": "field"},
    {"title": "Data Analyst", "location": "", "remote": "unknown", "description": ""},
    {"title": "Support Engineer", "location": "Austin, TX", "remote": "onsite",
     "description": "Requires 9 years of experience."},
]


class TestTheParts(unittest.TestCase):
    def test_score_job_is_unchanged(self):
        for job in JOBS:
            scored = score_parts(job, PREFS)
            self.assertEqual(score_job(job, PREFS), (scored.score, scored.reasons))

    def test_parts_line_up_with_the_reasons_and_sum_to_the_score(self):
        for job in JOBS[:4]:
            scored = score_parts(job, PREFS)
            self.assertGreater(scored.score, 0, job)
            self.assertEqual([p[0] for p in scored.parts], list(PART_NAMES))
            self.assertEqual(len(scored.parts), len(scored.reasons))
            self.assertAlmostEqual(sum(p[1] for p in scored.parts), scored.score, delta=0.0006)
            for name, points, most in scored.parts:
                self.assertGreaterEqual(points, 0)
                self.assertLessEqual(points, most + 1e-9, name)

    def test_the_ceilings_are_the_real_weights(self):
        most = {name: m for name, _, m in score_parts(JOBS[0], PREFS).parts}
        self.assertEqual(most, {"title": 0.405, "location": 0.225, "keywords": 0.18,
                                "seniority": 0.09, "pay": 0.1})
        self.assertAlmostEqual(sum(most.values()), 1.0)

    def test_a_rejected_posting_has_no_parts(self):
        scored = score_parts(JOBS[4], PREFS)
        self.assertEqual(scored.score, 0)
        self.assertEqual(scored.parts, [])

    def test_the_sales_discount_is_inside_the_parts(self):
        job = {"title": "Account Executive", "location": "Remote - US", "remote": "remote",
               "description": "Python."}
        scored = score_parts(job, SALES)
        self.assertAlmostEqual(sum(p[1] for p in scored.parts), scored.score, delta=0.0006)
        most = {name: m for name, _, m in scored.parts}
        self.assertAlmostEqual(most["title"], 0.405 * 0.7, places=4)
        self.assertEqual(most["pay"], 0.1)

    def test_another_followed_country_sums_too(self):
        from jsa import countries
        if "CA" not in countries.PACKS:
            self.skipTest("no Canada pack")
        job = {"title": "Support Engineer", "location": "Toronto, ON", "remote": "onsite",
               "description": "Python and SQL."}
        scored = score_parts(job, PREFS, country="CA")
        self.assertGreater(scored.score, 0)
        self.assertAlmostEqual(sum(p[1] for p in scored.parts), scored.score, delta=0.0006)


class TestShownParts(unittest.TestCase):
    def test_shown_parts_sum_to_the_shown_score(self):
        rng = random.Random(7)
        for _ in range(3000):
            raw = [rng.uniform(0, m) for m in (0.405, 0.225, 0.18, 0.09, 0.1)]
            score = round(sum(raw), 3)
            parts = [[n, round(p, 4), m] for n, p, m in
                     zip(PART_NAMES, raw, (0.405, 0.225, 0.18, 0.09, 0.1))]
            shown = shown_parts(score, parts, ["r"] * 5)
            cents = sum(round(float(s["points"]) * 100) for s in shown)
            self.assertEqual(cents, round(float("%.2f" % score) * 100), (score, parts))

    def test_every_real_score_adds_up_on_screen(self):
        for prefs in (PREFS, SALES):
            for job in JOBS[:4]:
                scored = score_parts(job, prefs)
                if not scored.parts:
                    continue
                shown = shown_parts(scored.score, scored.parts, scored.reasons)
                total = sum(float(s["points"]) for s in shown)
                self.assertAlmostEqual(total, float("%.2f" % scored.score), places=6)

    def test_old_rows_and_bad_data_show_nothing(self):
        self.assertIsNone(shown_parts(0.7, None, ["a", "b"]))
        self.assertIsNone(shown_parts(0.7, [], ["a"]))
        self.assertIsNone(shown_parts(0.7, "not a list", ["a"]))
        self.assertIsNone(shown_parts(0.7, [["title", 0.3, 0.405]], ["a", "b"]))
        self.assertIsNone(shown_parts(0.7, [["title", "x", 0.4]], ["a"]))
        self.assertIsNone(shown_parts(None, [["title", 0.3, 0.405]], ["a"]))

    def test_a_trailing_language_note_has_no_part(self):
        # "Written in German" is said, never scored (ADR 0044): the five
        # parts still line up with the five scored reasons before it.
        parts = [["title", 0.3, 0.405], ["location", 0.1, 0.2], ["keywords", 0.1, 0.18],
                 ["seniority", 0.05, 0.115], ["pay", 0.05, 0.1]]
        shown = shown_parts(0.6, parts, ["a", "b", "c", "d", "e", "Written in German"])
        self.assertEqual([p["name"] for p in shown],
                         ["title", "location", "keywords", "seniority", "pay"])
        self.assertIsNone(shown_parts(0.6, parts, ["a", "b", "c", "d", "Written in German"]))

    def test_the_words(self):
        shown = shown_parts(0.5, [["title", 0.3, 0.405], ["pay", 0.2, 0.25]], ["a", "b"])
        self.assertEqual(shown[0], {"points": "+0.30", "most": "0.41", "name": "title"})

    def test_a_full_part_does_not_read_past_its_ceiling(self):
        parts = [["title", 0.405, 0.405], ["location", 0.225, 0.225], ["keywords", 0.06, 0.18],
                 ["seniority", 0.045, 0.09], ["pay", 0.05, 0.1]]
        shown = shown_parts(0.785, parts, ["r"] * 5)
        for s in shown:
            self.assertLessEqual(float(s["points"]), float(s["most"]), s)
        self.assertEqual(round(sum(float(s["points"]) for s in shown), 2), float("%.2f" % 0.785))


class Tracker(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.path = self.dir / "t.db"
        db.init_db(self.path)
        self.con = db.connect(self.path)
        self.addCleanup(self.con.close)
        self.cid = db.upsert_company(self.con, name="Riverton Grid", slug="riverton")

    def parts(self, jid):
        raw = self.con.execute("SELECT match_parts FROM jobs WHERE id = ?", (jid,)).fetchone()[0]
        return json.loads(raw) if raw else None


class TestStored(Tracker):
    def test_upsert_stores_them(self):
        scored = score_parts(JOBS[0], PREFS)
        jid, _ = db.upsert_job(self.con, {
            **JOBS[0], "company_id": self.cid, "url": "https://x.test/1",
            "match_score": scored.score, "match_reasons": scored.reasons,
            "match_parts": scored.parts})
        self.assertEqual(self.parts(jid), scored.parts)

    def test_rescore_fills_old_rows_and_moves_no_score(self):
        from jsa import discover
        ids = []
        for n, job in enumerate(JOBS):
            scored = score_parts(job, PREFS)
            jid, _ = db.upsert_job(self.con, {
                **job, "company_id": self.cid, "url": f"https://x.test/{n}",
                "external_id": f"e{n}", "match_score": scored.score,
                "match_reasons": scored.reasons})
            ids.append(jid)
        self.con.execute("UPDATE jobs SET match_parts = NULL")
        report = discover.rescore(self.con, PREFS)
        self.assertEqual(report.changed, 0)
        for jid in ids:
            row = self.con.execute("SELECT match_score, match_reasons FROM jobs WHERE id = ?",
                                   (jid,)).fetchone()
            parts = self.parts(jid)
            if row["match_score"] == 0:
                self.assertEqual(parts, [])
                continue
            self.assertEqual(len(parts), len(json.loads(row["match_reasons"])))
            self.assertAlmostEqual(sum(p[1] for p in parts), row["match_score"], delta=0.0006)

    def test_an_old_tracker_gets_the_column(self):
        self.con.execute("DROP VIEW v_new_matches")
        self.con.execute("ALTER TABLE jobs DROP COLUMN match_parts")
        self.con.commit()
        self.con.close()
        applied = db.upgrade(self.path)
        self.assertIn("jobs.match_parts", applied)
        self.con = db.connect(self.path)
        self.addCleanup(self.con.close)
        cols = {r["name"] for r in self.con.execute("PRAGMA table_info(v_new_matches)")}
        self.assertIn("match_parts", cols)


class TestTheCard(Tracker):
    def setUp(self):
        super().setUp()
        from fastapi.testclient import TestClient
        from jsa import web
        self.client = TestClient(web.create_app(db_path=self.path, output_dir=self.dir,
                                                profile_loader=lambda: {}),
                                 base_url="http://127.0.0.1:8765")

    def add(self, n, parts):
        scored = score_parts(JOBS[0], PREFS)
        self.con.execute(
            "INSERT INTO jobs (id, company_id, title, location, remote, match_score, "
            "match_reasons, match_parts, url, discovered_at, dedup_key) VALUES "
            "(?, ?, 'Support Engineer', 'Austin, TX', 'onsite', ?, ?, ?, ?, "
            "'2026-12-01T10:00:00Z', ?)",
            (n, self.cid, scored.score, json.dumps(scored.reasons), parts,
             f"https://x.test/{n}", f"k{n}"))
        self.con.commit()
        return scored

    def test_a_scored_card_shows_points_that_add_up(self):
        scored = self.add(1, json.dumps(score_parts(JOBS[0], PREFS).parts))
        page = self.client.get("/?anywhere=1").text
        shown = shown_parts(scored.score, scored.parts, scored.reasons)
        for part in shown:
            self.assertIn(f'{part["points"]} of {part["most"]}', page)
        self.assertIn("%.2f" % scored.score, page)

    def test_an_old_row_shows_its_reasons_only(self):
        scored = self.add(2, None)
        page = self.client.get("/?anywhere=1").text
        self.assertIn(scored.reasons[2], page)
        self.assertNotIn('class="pts"', page)

    def test_broken_parts_do_not_break_the_page(self):
        scored = self.add(3, "{not json")
        response = self.client.get("/?anywhere=1")
        self.assertEqual(response.status_code, 200)
        self.assertIn(scored.reasons[2], response.text)
        self.assertNotIn('class="pts"', response.text)

    def test_unstated_pay_where_the_law_asks_for_it(self):
        """The added words sit on the pay line, with its points, on the card
        and in `jsa matches` (plan pay-missing-where-required)."""
        words = "pay not stated (scored neutral); postings here usually must state it"
        job = {**JOBS[1], "location": "Seattle, WA", "remote": "onsite",
               "description": JOBS[1]["description"] + " and keep the records in order" * 10}
        prefs = replace(PREFS, locations=["Seattle, WA"])
        scored = score_parts(job, prefs)
        db.upsert_job(self.con, {
            **job, "company_id": self.cid, "url": "https://x.test/9", "external_id": "e9",
            "track": "engineering", "match_score": scored.score,
            "match_reasons": scored.reasons, "match_parts": scored.parts})
        self.con.commit()
        self.assertRegex(self.client.get("/?anywhere=1").text,
                         f'<li>{re.escape(words)} <span class="pts"[^>]*>pay ')
        connect, out = db.connect, io.StringIO()
        args = Namespace(near=None, remote=False, track=None, limit=20, per_company=3)
        with mock.patch("jsa.db.connect", side_effect=lambda *a, **k: connect(self.path)), \
                redirect_stdout(out):
            self.assertEqual(cli.cmd_matches(args), 0)
        self.assertIn(f"· {words}\n", out.getvalue())


if __name__ == "__main__":
    unittest.main()


class TestALongerReasonList(unittest.TestCase):
    """Found on a tracker copy, 2026-12-13: the swipe-learned nudge (plan 19)
    adds a reason after the card is decoded, so a card can hold one more
    reason than parts. The extra reason shows with no points, and the page
    renders."""

    def test_an_added_reason_has_no_points(self):
        from jsa import web
        scored = score_parts(JOBS[0], PREFS)
        row = {"job_id": 1, "key": "k1", "status": "new", "title": "Support Engineer",
               "company": "Riverton Grid", "match_score": scored.score, "remote": "onsite",
               "reasons": scored.reasons + ["learned from your saves"],
               "parts": shown_parts(scored.score, scored.parts, scored.reasons),
               "stack": [], "miles": None, "location": "Austin, TX"}
        macro = web.env.from_string('{% from "card" import match_card %}{{ match_card(r) }}')
        html = macro.render(r=row)
        self.assertIn("learned from your saves</li>", html)
        self.assertEqual(html.count('class="pts"'), 5)
