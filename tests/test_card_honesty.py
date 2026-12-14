"""Card honesty fixes (plan 2026-12-14): no field name as a stack tag, the
thin-posting flag and the taken-down flag on Matches and Turbo cards.
Fictional postings."""

import json
import unittest

from jsa import enrich
from jsa.web import attach_posting_state
from tests.test_web_documents import Sandbox, make_client

LONG = "<p>" + " ".join(["Help customers solve hard support problems every day."] * 12) + "</p>"
SHORT = "<p>Apply now.</p>"
THIN = "short posting: the score has little to go on"


class TestStackTags(unittest.TestCase):
    def test_field_names_are_dropped(self):
        self.assertEqual(enrich.stack_tags(["Python", "years_required", "Seniority",
                                            "tech stack", "Years-Required", "Go"]), ["Python", "Go"])

    def test_odd_input_gives_nothing(self):
        self.assertEqual(enrich.stack_tags(None), [])
        self.assertEqual(enrich.stack_tags("Python"), [])
        self.assertEqual(enrich.stack_tags([3, None, "Rust"]), ["Rust"])

    def test_validate_never_stores_a_field_name(self):
        e = enrich.validate({"tech_stack": ["Kubernetes", "years_required", "note"]})
        self.assertEqual(e.tech_stack, ["Kubernetes"])

    def test_every_result_field_is_covered(self):
        self.assertIn("years_required", enrich.FIELD_NAMES)
        self.assertIn("tech_stack", enrich.FIELD_NAMES)


class CardCase(unittest.TestCase):
    def setUp(self):
        self.box = Sandbox()
        self.addCleanup(self.box.cleanup)
        con = self.box.connect()
        con.execute("INSERT INTO sources (id,name,kind,url,last_polled_at) "
                    "VALUES (1,'acme-board','greenhouse','https://x/board','2026-12-01T00:00:00Z')")
        con.execute("INSERT INTO sources (id,name,kind,url,last_polled_at) "
                    "VALUES (2,'a-feed','rss','https://x/feed','2026-12-01T00:00:00Z')")
        # 10: long, with a stray field name stored in its stack. 11: thin.
        # 12: saved, taken down from a board. 13: saved, gone from a feed.
        # 14: saved, open.
        for job_id, text, stack, source, closed in (
                (10, LONG, ["Python", "years_required"], 1, None),
                (11, SHORT, None, 1, None),
                (12, LONG, None, 1, "2026-12-10T12:00:00Z"),
                (13, LONG, None, 2, "2026-12-10T12:00:00Z"),
                (14, LONG, None, 1, None)):
            con.execute("INSERT INTO jobs (id,company_id,title,url,location,remote,match_score,"
                        "description,tech_stack,source_id,closed_at) "
                        "VALUES (?,1,?,?,'Remote','remote',0.9,?,?,?,?)",
                        (job_id, f"Engineer {job_id}", f"https://x/{job_id}", text,
                         json.dumps(stack) if stack else None, source, closed))
        for job_id in (12, 13, 14):
            con.execute("INSERT INTO applications (job_id, status) VALUES (?, 'saved')", (job_id,))
        con.commit()
        con.close()
        self.client, _ = make_client(self.box.db, self.box.out, profile={"x": 1})

    def card(self, page, job_id):
        start = page.index(f'id="job-{job_id}"')
        end = page.find('class="card"', start + 10)
        return page[start:end if end != -1 else len(page)]


class TestStackOnCards(CardCase):
    def test_matches_card_hides_the_field_name(self):
        card = self.card(self.client.get("/").text, 10)
        self.assertIn(">Python<", card)
        self.assertNotIn("years_required", card)

    def test_job_page_hides_the_field_name(self):
        page = self.client.get("/job/10").text
        self.assertIn("Python", page)
        self.assertNotIn(">years_required<", page)


class TestThinOnCards(CardCase):
    def test_matches_flags_a_thin_posting_only(self):
        page = self.client.get("/").text
        self.assertIn(THIN, self.card(page, 11))
        self.assertNotIn(THIN, self.card(page, 10))

    def test_turbo_flags_a_thin_posting_only(self):
        page = self.client.get("/turbo").text
        self.assertIn(THIN, page[page.index('data-job="11"'):])
        start = page.index('data-job="10"')
        self.assertNotIn(THIN, page[start:page.index("</article>", start)])


class TestTakenDownOnCards(CardCase):
    def test_saved_card_on_matches_says_taken_down(self):
        page = self.client.get("/").text
        self.assertIn("posting taken down", self.card(page, 12))
        self.assertIn("dropped off the feed", self.card(page, 13))
        for job_id in (10, 11, 14):
            card = self.card(page, job_id)
            self.assertNotIn("taken down", card)
            self.assertNotIn("dropped off", card)
            self.assertNotIn("not checked automatically", card)

    def test_state_read_from_the_same_data_as_pipeline(self):
        con = self.box.connect()
        try:
            rows = [{"job_id": 12}, {"job_id": 11}, {"id": 14}, {"job_id": 999}]
            attach_posting_state(con, rows)
        finally:
            con.close()
        self.assertEqual((rows[0]["closed_at"], rows[0]["source_kind"], rows[0]["thin"]),
                         ("2026-12-10T12:00:00Z", "greenhouse", False))
        self.assertTrue(rows[1]["thin"])
        self.assertIsNone(rows[2]["closed_at"])
        self.assertEqual((rows[3]["thin"], rows[3]["closed_at"]), (False, None))


if __name__ == "__main__":
    unittest.main()
