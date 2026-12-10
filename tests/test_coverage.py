"""Which sentences of a posting's requirements name a term from the profile
(plan requirement-coverage, 2026-12-09). Display only: no score, no model.
Fiction only (the Riverton example). Each rule of the council's matcher spec
has a test here."""

import time
import unittest

from jsa import listing
from jsa.tailor import profile_terms


def posting(*requirements: str) -> str:
    return ("About Riverton Grid\nRiverton Grid builds microgrid software.\n\n"
            "What you'll bring\n" + "\n".join(requirements) + "\n")


def run(text: str, claimed, blocking=()):
    return listing.coverage(posting(text), list(claimed), list(blocking))


def names(text: str, claimed, blocking=()) -> list[str]:
    """The terms the single sentence `text` names."""
    found = run(text, claimed, blocking)
    return [t for r in found for t in r.terms]


class TestCoverageBasics(unittest.TestCase):
    def test_each_entry_is_named_or_not_and_names_its_terms(self):
        found = run("Python and SQL for reporting. Clear writing for customers.",
                    ["Python", "SQL"])
        self.assertEqual(len(found), 2)
        self.assertEqual(found[0].terms, ("Python", "SQL"))
        self.assertTrue(found[0].named)
        self.assertFalse(found[1].named)

    def test_no_wants_section_is_an_empty_list(self):
        text = "About Riverton Grid\nWe build things.\n\nThe role\nYou will write Python.\n"
        self.assertEqual(listing.coverage(text, ["Python"]), [])
        self.assertEqual(listing.coverage("", ["Python"]), [])
        self.assertEqual(listing.coverage(None, ["Python"]), [])

    def test_nothing_claimed_is_an_empty_list(self):
        self.assertEqual(run("Python.", []), [])
        self.assertEqual(listing.coverage(posting("Python."), None), [])

    def test_parts_joined_are_the_original_text(self):
        for text in ("Python, SQL and Go.", "Fine–tuning with Python.", "No terms here."):
            for r in run(text, ["Python", "SQL", "Go", "fine-tuning"]):
                self.assertEqual("".join(p for p, _ in r.parts), r.text)

    def test_the_posting_s_own_dash_is_shown(self):
        found = run("Experience with fine–tuning models.", ["fine-tuning"])
        self.assertEqual(found[0].terms, ("fine-tuning",))
        self.assertIn("fine–tuning", [p for p, hit in found[0].parts if hit])

    def test_term_at_start_end_and_by_punctuation(self):
        self.assertEqual(names("Python, then SQL.", ["Python", "SQL"]), ["Python", "SQL"])
        self.assertEqual(names("(Python)", ["Python"]), ["Python"])
        self.assertEqual(names("We use Python.", ["Python"]), ["Python"])


class TestSentences(unittest.TestCase):
    def test_one_entry_per_sentence(self):
        found = run("Tools (e.g. Python, pandas). Strong writing.", ["Python"])
        self.assertEqual(len(found), 2)

    def test_abbreviation_does_not_split(self):
        # Known, accepted merge.
        self.assertEqual(len(run("Based in the U.S. Strong writing.", ["Python"])), 1)
        self.assertEqual(len(run("Python, SQL, etc. Strong writing.", ["Python"])), 1)

    def test_question_and_exclamation_split(self):
        self.assertEqual(len(run("Can you code? Great! Python.", ["Python"])), 3)

    def test_a_long_run_without_full_stops_is_cut_not_scanned_whole(self):
        found = run("word " * 500 + "Python", ["Python"])
        self.assertGreater(len(found), 1)
        self.assertTrue(all(len(r.text) <= listing._MAX_SENTENCE for r in found))


class TestBoundaries(unittest.TestCase):
    def test_longer_words_do_not_count(self):
        self.assertEqual(names("Java developer.", ["Java"]), ["Java"])
        self.assertEqual(names("JavaScript developer.", ["Java"]), [])
        self.assertEqual(names("NoSQL and PostgreSQL.", ["SQL"]), [])
        self.assertEqual(names("SQL-based tools.", ["SQL"]), ["SQL"])
        self.assertEqual(names("Python/Django.", ["Python"]), ["Python"])

    def test_symbol_terms(self):
        self.assertEqual(names("C++ and Java.", ["C++"]), ["C++"])
        self.assertEqual(names("C# or F#.", ["C#"]), ["C#"])
        self.assertEqual(names("Built on .NET and Node.js.", [".NET", "Node.js"]),
                         [".NET", "Node.js"])
        self.assertEqual(names("C/C++ experience.", ["C", "C++"]), ["C", "C++"])
        self.assertEqual(names("C++ experience.", ["C"]), [])

    def test_short_term_refuses_ampersand(self):
        self.assertEqual(names("R&D experience.", ["R"]), [])
        self.assertEqual(names("R and Python.", ["R"]), ["R"])

    def test_slash_term_only_as_written(self):
        self.assertEqual(names("CI/CD pipelines.", ["CI/CD"]), ["CI/CD"])
        self.assertEqual(names("CI / CD pipelines.", ["CI/CD"]), [])

    def test_space_and_hyphen_are_optional_inside_a_term(self):
        self.assertEqual(names("Experience with fine tuning.", ["fine-tuning"]), ["fine-tuning"])
        self.assertEqual(names("Experience with finetuning.", ["fine tuning"]), ["fine tuning"])
        self.assertEqual(names("Experience with fine-tuning.", ["fine tuning"]), ["fine tuning"])


class TestCase(unittest.TestCase):
    def test_everyday_terms_ignore_case(self):
        self.assertEqual(names("python/django.", ["Python"]), ["Python"])
        self.assertEqual(names("sql skills.", ["SQL"]), ["SQL"])
        self.assertEqual(names("Uses .net.", [".NET"]), [".NET"])

    def test_short_terms_match_the_profile_s_case(self):
        self.assertEqual(names("Go to market.", ["Go"]), ["Go"])
        self.assertEqual(names("We go to market.", ["Go"]), [])
        self.assertEqual(names("AI products.", ["AI"]), ["AI"])
        self.assertEqual(names("ai products.", ["AI"]), [])

    def test_ambiguous_words_match_the_profile_s_case(self):
        self.assertEqual(names("Skilled in Excel.", ["Excel"]), ["Excel"])
        self.assertEqual(names("You excel at teamwork.", ["Excel"]), [])
        # A known miss: at the start of a sentence the word reads the same.
        self.assertEqual(names("Excel at teamwork.", ["Excel"]), ["Excel"])

    def test_blocking_terms_ignore_case(self):
        found = run("Docker and Python.", ["Python"], ["docker"])
        self.assertEqual(found[0].terms, ("Python",))
        self.assertEqual(names("Only docker here.", ["Python"], ["Docker"]), [])


class TestPlurals(unittest.TestCase):
    def test_plural_either_way(self):
        self.assertEqual(names("Built APIs.", ["API"]), ["API"])
        self.assertEqual(names("Built LLM API.", ["LLM APIs"]), ["LLM APIs"])
        self.assertEqual(names("Built LLM APIs.", ["LLM APIs"]), ["LLM APIs"])
        self.assertEqual(names("Wrote queries and reports.", ["report"]), ["report"])
        self.assertEqual(names("Used boxes.", ["box"]), ["box"])

    def test_no_suffix_on_symbols_or_short_terms(self):
        self.assertEqual(names("Node.jss.", ["Node.js"]), [])
        self.assertEqual(names("Goes there.", ["Go"]), [])
        self.assertEqual(names("Uses SQLs.", ["SQL"]), ["SQL"])   # three letters: allowed
        self.assertEqual(names("Used class.", ["clas"]), [])

    def test_known_misses(self):
        self.assertEqual(names("Wrote libraries.", ["library"]), [])
        self.assertEqual(names("Ran analyses.", ["analysis"]), [])
        self.assertEqual(names("Used A.I. tools.", ["AI"]), [])


class TestOverlap(unittest.TestCase):
    def test_longest_claimed_term_wins(self):
        found = run("API integration experience.", ["API", "API Integration"])
        self.assertEqual(found[0].terms, ("API Integration",))

    def test_blocking_beats_claimed_and_over_blocks(self):
        # A blocking phrase takes its words with it: intended.
        self.assertEqual(names("REST API integration.", ["API Integration"], ["REST APIs"]), [])
        self.assertEqual(names("API integration.", ["API Integration"], ["API"]), [])

    def test_adjacent_spans_do_not_drop_each_other(self):
        self.assertEqual(names("Python SQL.", ["Python", "SQL"]), ["Python", "SQL"])
        self.assertEqual(names("Docker Python.", ["Python"], ["Docker"]), ["Python"])

    def test_blocking_only_sentence_is_unnamed(self):
        found = run("Docker only.", ["Python"], ["Docker"])
        self.assertFalse(found[0].named)

    def test_short_blocking_terms_do_not_touch_longer_words(self):
        found = run("Google and Python and Rest.", ["Python"], ["go", "r"])
        self.assertEqual(found[0].terms, ("Python",))

    def test_label_order_is_order_of_appearance(self):
        found = run("SQL first, then Python.", ["Python", "SQL"])
        self.assertEqual(found[0].terms, ("SQL", "Python"))


class TestUnclaimedNeverCounts(unittest.TestCase):
    def test_term_on_both_sides_is_blocking_only(self):
        claimed, blocking = profile_terms({
            "projects": [{"stack": ["Python", "pandas"]}],
            "skills": {"unverified_candidates": ["pandas"]}})
        self.assertEqual(claimed, ["Python"])
        self.assertIn("pandas", blocking)
        found = run("pandas and numpy.", claimed, blocking)
        self.assertFalse(found[0].named)
        self.assertTrue(all(not hit for _, hit in found[0].parts))

    def test_longer_unclaimed_phrase_containing_a_claimed_word(self):
        found = run("Experience with Python Django.", ["Python"], ["Python Django"])
        self.assertFalse(found[0].named)

    def test_case_variant_duplicates(self):
        claimed, blocking = profile_terms({
            "ats_keywords": {"have": ["Kubernetes"],
                             "aspirational_do_not_claim": ["kubernetes"]}})
        self.assertEqual(claimed, [])
        self.assertEqual(blocking, ["kubernetes"])


class TestProfileTerms(unittest.TestCase):
    PROFILE = {
        "ats_keywords": {"have": ["Python", "CI/CD", "Sales (B2B)"],
                         "aspirational_do_not_claim": ["Rust"]},
        "skills": {"technical": ["SQL", "FastAPI / Flask"], "applied_focus": ["python"],
                   "unverified_candidates": ["Terraform", "AWS / GCP (which one?)"]},
        "projects": [{"stack": ["Go", "Docker"], "bullets": [{"text": "Used Kafka."}]}],
        "experience": [{"bullets": [{"text": "Wrote Haskell."}]}],
    }

    def test_claimed_and_blocking(self):
        claimed, blocking = profile_terms(self.PROFILE)
        self.assertEqual(claimed, ["Python", "CI/CD", "Sales", "SQL", "FastAPI", "Flask",
                                   "Go", "Docker"])
        for term in ("Rust", "Terraform", "AWS", "GCP"):
            self.assertIn(term, blocking)
        for term in ("Kafka", "Haskell"):
            self.assertNotIn(term, claimed)

    def test_deduped_case_insensitively_keeping_first_spelling(self):
        claimed, _ = profile_terms(self.PROFILE)
        self.assertEqual([t for t in claimed if t.lower() == "python"], ["Python"])

    def test_bad_inputs_give_less_never_an_error(self):
        for bad in (None, {}, [], "x", 3, {"skills": "x", "ats_keywords": []},
                    {"skills": {"technical": "SQL"}}, {"projects": "x"},
                    {"projects": [None, 3, {"stack": "Go"}]}):
            claimed, blocking = profile_terms(bad)
            self.assertEqual((claimed, blocking), ([], []), bad)

    def test_bad_items_are_dropped_and_never_make_an_empty_pattern(self):
        claimed, blocking = profile_terms({
            "ats_keywords": {"have": [None, 3, "", "  ", "()", "(x)", " / ", "Python",
                                      "Foo (bar", "A (b (c)) d"],
                             "aspirational_do_not_claim": [None, "", "()"]}})
        self.assertEqual(claimed, ["Python", "Foo (bar", "A d"])
        self.assertEqual(blocking, [])
        self.assertTrue(run("Python.", claimed, blocking)[0].named)

    def test_empty_terms_handed_straight_to_coverage(self):
        found = run("Python.", ["", "  ", None, 3, "Python"], ["", None])
        self.assertEqual(found[0].terms, ("Python",))

    def test_bad_posting_input_never_raises(self):
        self.assertEqual(listing.coverage(5, ["Python"]), [])
        self.assertEqual(listing.coverage(posting("Python."), "Python"), [])


class TestSafety(unittest.TestCase):
    def test_terms_are_escaped(self):
        # A term full of regex syntax matches only itself.
        self.assertEqual(names("Uses aab here.", ["(a+b)*"]), [])
        self.assertEqual(names("Uses (a+b)* here.", ["(a+b)*"]), ["(a+b)*"])
        self.assertEqual(names("Uses C++ here.", ["C+"]), [])

    def test_five_hundred_terms_against_a_big_posting(self):
        # Every term's first word is in the posting, so none is skipped before
        # its pattern runs over the whole section.
        terms = [f"word tool{i}" for i in range(500)] + ["Python"]
        wants = "word " * 40000      # 200 KB, no sentence breaks
        text = posting(wants + "Python") + "\n"
        started = time.perf_counter()
        found = listing.coverage(text, terms, terms[:50])
        self.assertLess(time.perf_counter() - started, 10)
        self.assertTrue(any(r.named for r in found))

    def test_a_plural_term_still_matches_its_singular(self):
        self.assertEqual(names("Built an API.", ["APIs"]), ["APIs"])

    def test_a_plural_blocking_term_still_blocks_its_singular(self):
        self.assertEqual(names("Dashboard design.", ["Dashboard design"],
                               ["Dashboards"]), [])

    def test_same_input_same_output(self):
        a = run("Python and SQL. Go.", ["Python", "SQL", "Go"])
        b = run("Python and SQL. Go.", ["Python", "SQL", "Go"])
        self.assertEqual(a, b)

    def test_lines_is_unchanged_in_what_it_returns(self):
        # Suggest relies on lines(): coverage reads it and changes nothing.
        text = posting("Python and SQL. Strong writing.")
        before = listing.lines(text)
        listing.coverage(text, ["Python"])
        self.assertEqual(listing.lines(text), before)
        self.assertEqual([l.text for l in before if l.section == "wants"],
                         ["Python and SQL. Strong writing."])


if __name__ == "__main__":
    unittest.main()
