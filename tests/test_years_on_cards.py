"""Years on every card (plan 2026-12-04): a posting with no enrichment figure
shows the one its text states, marked "(from the text)". Fictional postings."""

import re
import unittest
from pathlib import Path

from jsa import scoring
from tests.test_web_documents import Sandbox, make_client

TEXT_3 = "<p>You bring 3+ years of experience in support.</p>"
LABEL = "3+ yrs (from the text)"


class TestYearsOnCards(unittest.TestCase):
    def setUp(self):
        self.box = Sandbox()
        self.addCleanup(self.box.cleanup)
        con = self.box.connect()
        # Job 10: text only. Job 11: enrichment says 6, text says 3. Job 12:
        # neither figure. Job 13: a saved job with the text's 8 years.
        for job_id, text, years in ((10, TEXT_3, None), (11, TEXT_3, 6),
                                    (12, "<p>Help our customers.</p>", None),
                                    (13, "<p>8+ years of experience in support.</p>", None),
                                    (14, "<p>2+ years of experience in support.</p>", 5)):
            con.execute("INSERT INTO jobs (id,company_id,title,url,location,remote,match_score,"
                        "description,years_required) VALUES (?,1,?,?,'Remote','remote',0.9,?,?)",
                        (job_id, f"Engineer {job_id}", f"https://x/{job_id}", text, years))
        for job_id in (13, 14):
            con.execute("INSERT INTO applications (job_id, status) VALUES (?, 'saved')", (job_id,))
        con.commit()
        con.close()
        self.client, _ = make_client(self.box.db, self.box.out, profile={"x": 1})

    def card(self, page, job_id):
        start = page.index(f'id="job-{job_id}"')
        return page[start:page.index('class="card"', start + 10)
                    if 'class="card"' in page[start + 10:] else len(page)]

    def test_matches_card_marks_the_text_figure(self):
        page = self.client.get("/").text
        self.assertIn(LABEL, self.card(page, 10))

    def test_enrichment_figure_wins_and_is_unmarked(self):
        card = self.card(self.client.get("/").text, 11)
        self.assertIn("6+ yrs", card)
        self.assertNotIn("from the text", card)

    def test_no_figure_says_nothing_on_a_card(self):
        card = self.card(self.client.get("/").text, 12)
        self.assertNotRegex(card, r"\d\+ yrs")

    def test_job_page_marks_the_text_figure(self):
        self.assertIn(LABEL, self.client.get("/job/10").text)
        page = self.client.get("/job/11").text
        self.assertIn("6+ yrs", page)
        self.assertNotIn("from the text", page)

    def test_pipeline_saved_card_shows_text_figure(self):
        page = self.client.get("/pipeline").text
        self.assertIn("8+ yrs (from the text)", page)
        self.assertIn("5+ yrs", page)

    def test_years_not_stated_only_when_neither_figure_exists(self):
        con = self.box.connect()
        con.execute("INSERT INTO applications (job_id, status) VALUES (12, 'saved')")
        con.commit()
        con.close()
        page = self.client.get("/pipeline").text
        self.assertEqual(page.count("years not stated"), 1)

    def test_pipeline_sort_uses_the_shown_figure(self):
        # Job 14 shows 5 (enrichment), job 13 shows 8 (text).
        for sort, first in (("years_asc", "Engineer 14"), ("years_desc", "Engineer 13")):
            page = self.client.get(f"/pipeline?saved_sort={sort}").text
            other = "Engineer 13" if first == "Engineer 14" else "Engineer 14"
            self.assertLess(page.index(first), page.index(other), sort)

    def test_turbo_card_marks_the_text_figure(self):
        self.assertIn(LABEL, self.client.get("/turbo").text)


class TestTextYears(unittest.TestCase):
    def setUp(self):
        self.box = Sandbox()
        self.addCleanup(self.box.cleanup)
        self.con = self.box.connect()
        self.addCleanup(self.con.close)

    def add(self, job_id, text, years=None):
        self.con.execute("INSERT INTO jobs (id,company_id,title,url,description,years_required) "
                         "VALUES (?,1,'t',?,?,?)", (job_id, f"https://x/{job_id}", text, years))

    def test_empty_ids_make_no_query(self):
        self.assertEqual(scoring.text_years(self.con, []), {})
        self.assertEqual(scoring.text_years(self.con, None), {})

    def test_reads_only_unenriched_jobs_with_a_figure(self):
        self.add(20, "4+ years of experience in sales")
        self.add(21, "4+ years of experience in sales", years=9)
        self.add(22, "Nothing stated")
        self.assertEqual(scoring.text_years(self.con, [20, 21, 22, 999]), {20: 4})

    def test_chunks_many_ids(self):
        for i in range(30, 36):
            self.add(i, "2+ years of experience in sales")
        old = scoring.TEXT_YEARS_CHUNK
        scoring.TEXT_YEARS_CHUNK = 2
        try:
            self.assertEqual(scoring.text_years(self.con, list(range(30, 36)) + [30]),
                             {i: 2 for i in range(30, 36)})
        finally:
            scoring.TEXT_YEARS_CHUNK = old


class TestLabelIsPlainText(unittest.TestCase):
    def test_label_is_a_plain_str_never_markup(self):
        self.assertIs(type(scoring.years_label(None, 3)), str)
        for name in ("card", "job", "pipeline"):
            text = Path(f"jsa/web/templates/{name}.html").read_text(encoding="utf-8")
            for line in text.splitlines():
                if "years_label" in line or "ylabel" in line:
                    self.assertNotIn("|safe", line, name)


if __name__ == "__main__":
    unittest.main()
