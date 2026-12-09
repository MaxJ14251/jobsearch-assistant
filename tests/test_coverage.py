"""Requirement coverage (plan 2026-12-08-requirement-coverage, council 2026-12-09).

Which requirement sentences of a posting name a term the profile claims.
Display only: no score, no model call. Fiction only (the Riverton example)."""

import re
import time
import unittest

from jsa import listing
from jsa.tailor import profile_terms
from tests.test_web_documents import Sandbox, make_client

POSTING = """About Riverton Grid
Riverton Grid builds microgrid software for utilities.

The role
You will answer technical questions from utilities during outages.

What you'll bring
- Experience with Python and SQL. A degree is a plus.
- Clear writing for customers, e.g. in runbooks. Calm on a call.
- Some JavaScript and NoSQL work.
- Used GraphQL daily.
"""

PROFILE = {
    "ats_keywords": {"have": ["Python", "SQL (reporting)", "Machine learning"],
                     "aspirational_do_not_claim": ["GraphQL", "Kubernetes / Helm"]},
    "skills": {"technical": ["Java", "CI/CD", "C++"], "ai_tools": ["Excel"],
               "unverified_candidates": ["Rust"]},
    "projects": [{"stack": ["Node.js", "graphql", "C#"]}],
}


def run(posting=POSTING, profile=PROFILE):
    claimed, blocking = profile_terms(profile)
    return listing.coverage(posting, claimed, blocking)


class TestProfileTerms(unittest.TestCase):
    def test_claimed_and_blocking_are_kept_apart(self):
        claimed, blocking = profile_terms(PROFILE)
        low = {c.lower() for c in claimed}
        self.assertTrue({"python", "sql", "machine learning", "java", "ci/cd", "c++",
                         "excel", "node.js", "c#"} <= low)
        self.assertNotIn("rust", low)            # unverified
        self.assertNotIn("graphql", low)         # on both lists: blocking only
        self.assertIn("kubernetes", {b.lower() for b in blocking})
        self.assertIn("helm", {b.lower() for b in blocking})
        self.assertIn("rust", {b.lower() for b in blocking})

    def test_bad_types_never_raise(self):
        for bad in ({}, {"skills": None}, {"skills": {"technical": "Python"}},
                    {"skills": {"technical": [None, 3, "", "  ", "()"]}},
                    {"ats_keywords": {"have": None, "aspirational_do_not_claim": "x"}},
                    {"projects": [None, {"stack": None}, {"stack": [None, 7]}]},
                    {"skills": {"unverified_candidates": "abc"}}):
            with self.subTest(bad=bad):
                claimed, blocking = profile_terms(bad)
                self.assertNotIn("", claimed)
                self.assertNotIn("", blocking)
        self.assertEqual(profile_terms(None), ([], []))

    def test_parentheses_stripped_and_only_slash_with_spaces_splits(self):
        claimed, _ = profile_terms({"ats_keywords": {"have": ["SQL (reporting)",
                                                              "FastAPI / Flask", "CI/CD"]}})
        self.assertEqual(sorted(claimed), ["CI/CD", "FastAPI", "Flask", "SQL"])

    def test_deduped_without_regard_to_case(self):
        claimed, _ = profile_terms({"ats_keywords": {"have": ["python"]},
                                    "skills": {"technical": ["Python"]}})
        self.assertEqual(len(claimed), 1)


class TestCoverage(unittest.TestCase):
    def named(self, **kw):
        return {c.text: c.terms for c in run(**kw) if c.terms}

    def test_one_entry_per_sentence_of_the_wants_section(self):
        got = run()
        texts = [c.text for c in got]
        self.assertIn("Experience with Python and SQL.", texts)
        self.assertIn("A degree is a plus.", texts)
        self.assertNotIn("You will answer technical questions from utilities during outages.",
                         texts)               # a role line, not a requirement
        # "e.g." does not end a sentence
        self.assertIn("Clear writing for customers, e.g. in runbooks.", texts)

    def test_a_sentence_naming_a_claimed_term_is_named(self):
        got = self.named()
        self.assertEqual(got["Experience with Python and SQL."], ("Python", "SQL"))

    def test_no_wants_section_gives_nothing(self):
        self.assertEqual(run("Just one paragraph about the job and Python."), [])
        self.assertEqual(run(None), [])
        self.assertEqual(run(""), [])

    def test_longer_words_do_not_count(self):
        # Java in JavaScript, SQL in NoSQL
        self.assertNotIn("Some JavaScript and NoSQL work.", self.named())

    def test_unclaimed_terms_are_never_counted(self):
        self.assertNotIn("Used GraphQL daily.", self.named())
        post = "What you'll bring\n- Rust and Python together.\n- Rust only.\nThe role\nx\n"
        got = self.named(posting=post)
        self.assertEqual(got, {"Rust and Python together.": ("Python",)})

    def test_blocking_phrase_swallows_a_claimed_word_inside_it(self):
        profile = {"ats_keywords": {"have": ["learning"],
                                    "aspirational_do_not_claim": ["Deep learning"]}}
        post = "What you'll bring\n- Deep learning in production.\n- Learning fast.\nThe role\nx\n"
        self.assertEqual(self.named(posting=post, profile=profile),
                         {"Learning fast.": ("learning",)})

    def test_adjacent_is_not_overlapping(self):
        profile = {"ats_keywords": {"have": ["SQL"], "aspirational_do_not_claim": ["Python"]}}
        post = "What you'll bring\n- Python SQL.\nThe role\nx\n"
        self.assertEqual(self.named(posting=post, profile=profile), {"Python SQL.": ("SQL",)})

    def test_case_rules(self):
        # A capitalized sentence start can't be told from the name: a known miss.
        post = ("What you'll bring\n- We use python daily.\n- We go to market.\n"
                "- Written in Go.\n- We excel at teamwork.\n- Uses Excel.\nThe role\nx\n")
        profile = {"ats_keywords": {"have": ["Python", "Go", "Excel"]}}
        self.assertEqual(self.named(posting=post, profile=profile), {
            "We use python daily.": ("Python",),
            "Written in Go.": ("Go",),
            "Uses Excel.": ("Excel",),
        })

    def test_boundaries_and_symbols(self):
        profile = {"skills": {"technical": ["C++", "C#", ".NET", "Node.js", "R", "SQL",
                                            "CI/CD", "Java"]}}
        for text, hit in (("Strong C++ and Java.", True), ("Know C# well.", True),
                          ("Build on .NET.", True), ("Use Node.js.", True),
                          ("Knows R.", True), ("Worked in R&D.", False),
                          ("PostgreSQL admin.", False), ("A CI/CD pipeline.", True),
                          ("CI and CD tools.", False), ("JavaScript only.", False)):
            with self.subTest(text=text):
                post = f"What you'll bring\n- {text}\nThe role\nx\n"
                self.assertEqual(bool(self.named(posting=post, profile=profile)), hit)

    def test_plurals_on_long_words_only(self):
        profile = {"ats_keywords": {"have": ["API", "Dashboard", "R"]}}
        post = ("What you'll bring\n- Built APIs.\n- Wrote dashboards.\n"
                "- Ran Rs.\nThe role\nx\n")
        self.assertEqual(sorted(self.named(posting=post, profile=profile)),
                         ["Built APIs.", "Wrote dashboards."])

    def test_unicode_dashes_match_but_text_is_unchanged(self):
        profile = {"skills": {"technical": ["full-stack"]}}
        post = "What you'll bring\n- A full‑stack role.\nThe role\nx\n"
        got = run(post, profile)
        self.assertEqual(got[0].text, "A full‑stack role.")
        self.assertEqual(got[0].terms, ("full-stack",))

    def test_spans_point_at_the_matched_words(self):
        c = next(c for c in run() if c.terms)
        self.assertEqual([c.text[a:b] for a, b in c.spans], ["Python", "SQL"])

    def test_html_in_the_posting_stays_text(self):
        post = ("What you'll bring\n- <script>alert(1)</script> Python <img onerror=x>.\n"
                "The role\nx\n")
        c = run(post)[0]
        self.assertIn("<script>", c.text)         # kept as text; the template escapes it

    def test_a_long_sentence_is_capped(self):
        post = "What you'll bring\n- " + "word " * 400 + "Python.\nThe role\nx\n"
        c = run(post)[0]
        self.assertLessEqual(len(c.text), listing.COVERAGE_SENTENCE_CHARS + 1)

    def test_five_hundred_terms_against_a_big_posting_is_fast(self):
        terms = [f"term{i}x" for i in range(500)]
        body = "\n".join(f"- Requirement number {i} wants Python and some term{i % 700}x."
                         for i in range(3000))
        post = "What you'll bring\n" + body + "\nThe role\nx\n"
        self.assertGreater(len(post), 150_000)
        start = time.monotonic()
        got = listing.coverage(post, ["Python"] + terms, [])
        self.assertLess(time.monotonic() - start, 10)
        self.assertTrue(got)

    def test_empty_and_odd_terms_never_make_an_empty_pattern(self):
        self.assertEqual(listing.coverage(POSTING, ["", "   ", None, 3], ["", None]).__class__,
                         list)
        self.assertTrue(all(not c.terms for c in listing.coverage(POSTING, ["", " "], [""])))


class TestJobPage(unittest.TestCase):
    def setUp(self):
        self.box = Sandbox()
        self.addCleanup(self.box.cleanup)
        con = self.box.connect()
        con.execute("UPDATE jobs SET description = ? WHERE id = 1", (POSTING,))
        con.execute("UPDATE jobs SET description = 'Help customers with Python.' WHERE id = 2")
        con.commit()
        con.close()
        self.client, _ = make_client(self.box.db, self.box.out, profile=PROFILE)

    def test_the_block_shows_named_sentences_and_collapses_the_rest(self):
        page = self.client.get("/job/1").text
        self.assertIn("From the posting's qualifications section", page)
        self.assertIn("1 requirement below names a term from your profile", page)
        self.assertIn('<span class="named">Python</span>', page)
        self.assertIn("names from your profile: Python, SQL", page)
        self.assertRegex(page, r"\d+ other requirements not matched to your profile")
        # GraphQL is claimed nowhere: never highlighted
        self.assertNotIn('<span class="named">GraphQL', page)

    def test_no_wants_section_no_block(self):
        page = self.client.get("/job/2").text
        self.assertNotIn("qualifications section", page)
        self.assertNotIn("not matched to your profile", page)

    def test_no_profile_no_block(self):
        client, _ = make_client(self.box.db, self.box.out, profile=None)
        self.assertNotIn("qualifications section", client.get("/job/1").text)

    def test_posting_text_is_escaped_in_the_block(self):
        con = self.box.connect()
        con.execute("UPDATE jobs SET description = ? WHERE id = 1",
                    ("What you'll bring\n- <script>alert(1)</script> Python "
                     "<img src=x onerror=alert(2)>.\nThe role\nx\n",))
        con.commit()
        con.close()
        page = self.client.get("/job/1").text
        block = page[page.index("qualifications section"):page.index('<div class="jd">')]
        self.assertNotIn("<script>", block)
        self.assertNotIn("<img", block)
        self.assertIn("&lt;script&gt;", block)

    def test_no_fixture_page_gains_the_block(self):
        from tests import golden_pages
        import tempfile, shutil
        from pathlib import Path
        root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, root, True)
        for f in golden_pages.render_all(root):
            self.assertNotIn("qualifications section", f.read_text(encoding="utf-8"), f.name)


if __name__ == "__main__":
    unittest.main()
