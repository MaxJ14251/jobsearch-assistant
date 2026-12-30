"""Tests for the discovery filter.

Run: python -m unittest discover -s tests
"""

import csv
import re
import tempfile
import tomllib
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

from jsa import countries, places, scoring
from jsa.config import Preferences
from jsa.scoring import (
    PART_NAMES,
    dedup_key,
    is_non_us,
    required_years,
    score_job,
    score_parts,
    stated_years,
    years_label,
    title_score,
)

PREFS = Preferences(
    target_titles=[
        "AI Engineer",
        "Forward Deployed Engineer",
        "Solutions Architect",
        "Technical Account Manager",
        "Support Engineer",
        "Software Engineer",
    ],
    locations=["Remote (US)", "Los Angeles, CA", "Sacramento, CA"],
    exclude_keywords=["Senior", "Staff", "Principal", "Engineering Manager"],
    have_keywords=["Python", "LLM", "Claude", "Prompt Engineering", "Automation"],
)


def job(**kw):
    base = {
        "title": "AI Engineer",
        "location": "Remote - US",
        "remote": "remote",
        "description": "",
    }
    base.update(kw)
    return base


class TestNonUS(unittest.TestCase):
    def test_flags_foreign_locations(self):
        for loc in ["Korea", "Dubai", "Stockholm", "Remote - Singapore",
                    "London, UK", "Toronto, Canada", "Europe", "Bengaluru, India"]:
            self.assertTrue(is_non_us(loc), loc)

    def test_allows_us_locations(self):
        for loc in ["San Francisco, CA", "Remote - US", "New York, NY",
                    "Sacramento, California", "United States", ""]:
            self.assertFalse(is_non_us(loc), loc)

    def test_two_letter_country_code_is_not_a_state(self):
        # 'Berlin, DE' must not read as Delaware.
        self.assertTrue(is_non_us("Berlin, DE"))

    def test_explicit_us_wins_over_region_word(self):
        self.assertFalse(is_non_us("United States (Remote) - Europe team"))


class TestTitles(unittest.TestCase):
    def test_exact_match(self):
        score, match = title_score("Forward Deployed Engineer", PREFS.target_titles)
        self.assertEqual(score, 1.0)
        self.assertEqual(match, "Forward Deployed Engineer")

    def test_senior_titles_rejected(self):
        for t in ["Senior AI Engineer", "Staff Software Engineer",
                  "Principal Solutions Architect", "Sr. Support Engineer",
                  "Engineering Lead", "Software Engineer III"]:
            score, reasons = score_job(job(title=t), PREFS)
            self.assertEqual(score, 0.0, f"{t} -> {reasons}")

    def test_target_titles_containing_manager_survive(self):
        # 'Technical Account Manager' is a target; a blanket 'manager' reject
        # would have thrown it away.
        score, reasons = score_job(job(title="Technical Account Manager"), PREFS)
        self.assertGreater(score, 0.5, reasons)

    def test_solutions_architect_survives(self):
        score, _ = score_job(job(title="Solutions Architect"), PREFS)
        self.assertGreater(score, 0.5)

    def test_junior_variant_of_senior_word_survives(self):
        score, _ = score_job(job(title="Associate Solutions Architect"), PREFS)
        self.assertGreater(score, 0.5)


class TestYears(unittest.TestCase):
    def test_extracts_max(self):
        self.assertEqual(required_years("2+ years required, 5 years preferred"), 5)

    def test_none_when_absent(self):
        self.assertIsNone(required_years("We want someone great."))

    def test_an_age_is_not_experience(self):
        for text in ("Must be 21 years of age or older", "Must be 18 years or older",
                     "at least 18 years old", "18 years or over"):
            self.assertIsNone(required_years(text), text)
        self.assertEqual(required_years("Must be 18 years or older. 3 years of "
                                        "retail experience."), 3)
        self.assertEqual(required_years("2 years or more of experience"), 2)

    def test_rejects_too_senior(self):
        score, reasons = score_job(
            job(description="Requires 8+ years of experience."), PREFS
        )
        self.assertEqual(score, 0.0)
        self.assertIn("8", reasons[0])

    def test_accepts_within_range(self):
        score, _ = score_job(job(description="2 years of experience."), PREFS)
        self.assertGreater(score, 0.5)


class TestDedup(unittest.TestCase):
    def test_regional_variants_collapse(self):
        titles = [
            "Forward Deployed Engineer, Agentic Platform (Korea)",
            "Forward Deployed Engineer, Agentic Platform (West Coast)",
            "Forward Deployed Engineer, Agentic Platform",
        ]
        keys = {dedup_key(7, t) for t in titles}
        self.assertEqual(len(keys), 1, keys)

    def test_different_companies_do_not_collapse(self):
        self.assertNotEqual(
            dedup_key(1, "AI Engineer"), dedup_key(2, "AI Engineer")
        )

    def test_genuinely_different_titles_stay_separate(self):
        self.assertNotEqual(
            dedup_key(1, "AI Engineer"), dedup_key(1, "Support Engineer")
        )


class TestScoring(unittest.TestCase):
    def test_score_is_bounded(self):
        score, _ = score_job(
            job(description="Python LLM Claude Prompt Engineering Automation"), PREFS
        )
        self.assertLessEqual(score, 1.0)
        self.assertGreater(score, 0.0)

    def test_every_score_has_reasons(self):
        score, reasons = score_job(job(), PREFS)
        self.assertTrue(reasons)

    def test_foreign_location_rejected_outright(self):
        score, reasons = score_job(job(location="Seoul, Korea"), PREFS)
        self.assertEqual(score, 0.0)
        self.assertIn("outside the US", reasons[0])



class TestGenericWordFalsePositives(unittest.TestCase):
    """One shared generic word must not count as a title match."""

    def test_single_generic_word_is_not_a_match(self):
        score, match = title_score(
            "Manager, Globalization Production", PREFS.target_titles
        )
        self.assertEqual(score, 0.0, f"matched {match!r}")

    def test_producer_is_not_an_engineer_role(self):
        score, _ = title_score("Technical Producer II", PREFS.target_titles)
        self.assertEqual(score, 0.0)

    def test_two_shared_words_still_match(self):
        score, match = title_score("Software Engineer, Payments", PREFS.target_titles)
        self.assertEqual(score, 1.0)
        self.assertEqual(match, "Software Engineer")




class TestSourceNormalization(unittest.TestCase):
    """Adapter-level normalization, so a new board can't break an insert."""

    def test_employment_types_map_to_schema_enum(self):
        from jsa.sources import norm_employment
        allowed = {"full-time", "part-time", "contract", "internship", "unknown"}
        cases = {
            "FullTime": "full-time",      # Ashby
            "Full-time": "full-time",     # Lever / Workable
            "FULL_TIME": "full-time",     # Rivian
            "Regular": "full-time",       # Snap
            "PartTime": "part-time",
            "Contractor": "contract",
            "Internship": "internship",
            "Seasonal Whatever": "unknown",
            None: "unknown",
        }
        for raw, expected in cases.items():
            got = norm_employment(raw)
            self.assertEqual(got, expected, f"{raw!r} -> {got!r}")
            self.assertIn(got, allowed)

    def test_strip_html_produces_readable_text(self):
        from jsa.sources import strip_html
        out = strip_html("<p>Build <strong>LLM</strong> tools</p><li>Python</li>")
        self.assertIn("LLM", out)
        self.assertNotIn("<", out)

    def test_missing_config_fields_fail_loudly(self):
        from jsa.sources import fetch
        r = fetch({"kind": "workday", "tenant": "acme"})   # no `site`
        self.assertFalse(r.ok)
        self.assertIn("site", r.status)

    def test_unknown_custom_handler_fails_loudly(self):
        from jsa.sources import fetch
        r = fetch({"kind": "custom", "handler": "nope"})
        self.assertFalse(r.ok)
        self.assertIn("nope", r.status)



class TestPeopleManagerRoles(unittest.TestCase):
    """'Manager' as head noun = people management; trailing = IC role."""

    def test_head_noun_manager_rejected(self):
        for t in ["Manager, Software Engineering", "Manager of Support Engineering",
                  "Senior Manager, Data"]:
            score, reasons = score_job(job(title=t), PREFS)
            self.assertEqual(score, 0.0, f"{t} -> {reasons}")

    def test_trailing_manager_survives(self):
        for t in ["Technical Account Manager", "Enterprise Support Engineer"]:
            score, _ = score_job(job(title=t), PREFS)
            self.assertGreater(score, 0.5, t)

    def test_clearance_roles_excluded(self):
        prefs = Preferences(
            target_titles=["Software Engineer"],
            locations=["Remote (US)"],
            exclude_keywords=["Clearance", "Top Secret"],
            have_keywords=["Python"],
        )
        score, reasons = score_job(
            job(title="Software Engineer, HITL - Top Secret Clearance"), prefs
        )
        self.assertEqual(score, 0.0, reasons)



class TestCityMatching(unittest.TestCase):
    """City matching must not fire on substrings of other cities."""

    def setUp(self):
        self.prefs = Preferences(
            target_titles=["Software Engineer"],
            locations=["York, NE", "Baltimore, MD", "San Diego, CA",
                       "Los Angeles, CA", "Remote (US)"],
            have_keywords=["Python"],
        )

    def test_york_does_not_match_new_york(self):
        from jsa.scoring import location_score
        score, reason = location_score("New York, NY", "onsite", self.prefs)
        self.assertNotIn("York, NE", reason)

    def test_york_matches_actual_york(self):
        from jsa.scoring import location_score
        score, reason = location_score("York, NE", "onsite", self.prefs)
        self.assertEqual(score, 1.0)
        self.assertIn("York, NE", reason)

    def test_full_state_name_also_matches(self):
        from jsa.scoring import location_score
        score, _ = location_score("San Diego, California", "onsite", self.prefs)
        self.assertEqual(score, 1.0)

    def test_multi_location_string_picks_a_real_city(self):
        from jsa.scoring import location_score
        score, reason = location_score(
            "New York, NY; Baltimore, MD", "onsite", self.prefs
        )
        self.assertEqual(score, 1.0)
        self.assertIn("Baltimore, MD", reason)



class TestTrackPriority(unittest.TestCase):
    """Sales roles are in scope but must never outrank engineering."""

    def setUp(self):
        self.prefs = Preferences(
            target_titles=["Software Engineer", "AI Engineer",
                           "Technical Account Manager"],
            locations=["San Diego, CA", "Remote (US)"],
            have_keywords=["Python", "LLM"],
            fallback_titles=["Account Executive", "Account Manager"],
            fallback_weight=0.7,
        )

    def test_account_executive_is_now_in_scope(self):
        score, _ = score_job(
            job(title="Account Executive", location="San Diego, CA",
                remote="onsite"), self.prefs
        )
        self.assertGreater(score, 0.0, "AE roles should no longer be invisible")

    def test_engineering_outranks_equivalent_sales_role(self):
        common = dict(location="San Diego, CA", remote="onsite",
                      description="Python and LLM work")
        eng, _ = score_job(job(title="Software Engineer", **common), self.prefs)
        sales, _ = score_job(job(title="Account Executive", **common), self.prefs)
        self.assertGreater(eng, sales)

    def test_sales_match_is_labelled(self):
        _, reasons = score_job(
            job(title="Account Executive", location="San Diego, CA",
                remote="onsite"), self.prefs
        )
        self.assertTrue(any("sales track" in r for r in reasons), reasons)

    def test_technical_account_manager_stays_tier_one(self):
        from jsa.scoring import job_track
        # It sits in target_titles, so it must not be demoted to the sales tier
        # just because 'Account Manager' also appears in the fallback list.
        self.assertEqual(
            job_track("Technical Account Manager", self.prefs), "engineering"
        )

    def test_track_is_reported(self):
        from jsa.scoring import job_track
        self.assertEqual(job_track("Account Executive", self.prefs), "sales")
        self.assertEqual(job_track("Software Engineer", self.prefs), "engineering")



class TestNoPersonalDataCommitted(unittest.TestCase):
    """This project is published. Nothing personal may live in tracked files.

    Delegates to tools/scan_secrets.py rather than keeping a second list of
    forbidden strings. The duplicate list drifted once already: the scanner
    learned that a repo URL is not a profile link, and this test did not.
    """

    def test_scanner_reports_the_working_tree_clean(self):
        import subprocess
        import sys
        from jsa.config import ROOT

        result = subprocess.run(
            [sys.executable, str(ROOT / "tools" / "scan_secrets.py")],
            cwd=ROOT, capture_output=True, text=True,
            encoding="utf-8", errors="replace",
        )
        self.assertEqual(
            result.returncode, 0,
            (result.stdout or "") + "\n" + (result.stderr or ""))

    def test_real_profile_is_gitignored(self):
        from jsa.config import ROOT
        ignored = (ROOT / ".gitignore").read_text(encoding="utf-8")
        self.assertIn("profile/master_profile.yaml", ignored)

    def test_example_profile_exists_and_is_loadable(self):
        import yaml
        from jsa.config import ROOT
        p = ROOT / "jsa" / "resources" / "master_profile.example.yaml"
        self.assertTrue(p.exists(), "example profile must be committed")
        data = yaml.safe_load(p.read_text(encoding="utf-8"))
        self.assertIn("job_search_preferences", data)
        # Assert the property, not the literal: embedding the placeholder here
        # made tools/scan_secrets.py flag this file under a fresh clone, where
        # the example IS the active profile.
        email = data["identity"]["email"]
        self.assertTrue(email.endswith("@example.com"),
                        f"example profile must use a reserved domain, got {email!r}")
        self.assertNotIn("@gmail", email)


class TestConfigurability(unittest.TestCase):
    """Nothing candidate-specific may be hardcoded in the package."""

    def test_user_agent_has_no_baked_in_contact(self):
        """The operator's own details, read from their profile rather than
        written here: a name in a test file is the leak it is testing for."""
        import inspect
        from jsa import config
        src = inspect.getsource(config).lower()
        try:
            identity = (config.load_profile().get("identity") or {})
        except Exception:                      # noqa: BLE001 - fresh clone
            self.skipTest("no profile to compare against")
        from tools.scan_secrets import looks_like_a_placeholder
        for value in (identity.get("full_name"), identity.get("email"),
                      identity.get("phone")):
            # On a fresh clone the profile IS the example, whose "Your Full
            # Name" and you@example.com are words this source legitimately
            # contains.
            if looks_like_a_placeholder(str(value or "")):
                continue
            for part in re.split(r"[^A-Za-z0-9]+", str(value or "")):
                if len(part) >= 4 and not looks_like_a_placeholder(part):
                    self.assertNotIn(part.lower(), src)

    def test_user_agent_uses_env_override(self):
        import os
        from jsa.config import user_agent
        os.environ["JSA_CONTACT_EMAIL"] = "someone@example.org"
        try:
            self.assertIn("someone@example.org", user_agent())
        finally:
            os.environ.pop("JSA_CONTACT_EMAIL", None)

    def test_user_agent_never_carries_the_profile_email(self):
        """Owner's decision, 2026-10-23: no contact unless JSA_CONTACT_EMAIL."""
        import os
        from unittest import mock
        from jsa import config
        from jsa.config import PROJECT_URL, user_agent
        os.environ.pop("JSA_CONTACT_EMAIL", None)
        profile = {"identity": {"email": "robin.example@example.com"}}
        with mock.patch.object(config, "load_profile", return_value=profile):
            agent = user_agent()
        self.assertNotIn("robin.example@example.com", agent)
        self.assertNotIn("contact", agent)
        self.assertIn(PROJECT_URL, agent)

    def test_requests_to_boards_send_that_agent(self):
        import os
        from unittest import mock
        from jsa import config, sources
        os.environ.pop("JSA_CONTACT_EMAIL", None)
        profile = {"identity": {"email": "robin.example@example.com"}}
        with mock.patch.object(config, "load_profile", return_value=profile):
            with sources._client() as client:
                self.assertNotIn("robin.example", client.headers["User-Agent"])

    def test_years_filter_reject_rank_off(self):
        """The operator's choice: drop, keep lower, or ignore."""
        j = job(title="Engineer", description="Requires 6 years of experience.")
        fits = job(title="Engineer", description="Requires 2 years of experience.")
        def prefs(mode):
            return Preferences(target_titles=["Engineer"], locations=["Remote (US)"],
                               max_years_experience=3, years_filter=mode)
        self.assertEqual(score_job(j, prefs("reject"))[0], 0.0)

        ranked, reasons = score_job(j, prefs("rank"))
        self.assertGreater(ranked, 0.0, "rank must keep it")
        self.assertLess(ranked, score_job(fits, prefs("rank"))[0],
                        "and rank it below one that fits")
        self.assertTrue(any("ranked lower" in r for r in reasons))

        ignored, reasons = score_job(j, prefs("off"))
        self.assertGreater(ignored, ranked, "off scores it as if years were unstated")
        self.assertTrue(any("ignored" in r for r in reasons))

    def test_years_filter_unset_is_what_it_always_was(self):
        from jsa.config import Preferences as P
        prefs = P.from_profile({"job_search_preferences": {
            "target_titles": ["Engineer"], "locations": ["Remote (US)"]}})
        self.assertEqual(prefs.years_filter, "reject")

    def test_years_filter_typo_is_refused_not_guessed(self):
        from jsa.config import ConfigError, Preferences as P
        with self.assertRaises(ConfigError) as ctx:
            P.from_profile({"job_search_preferences": {
                "target_titles": ["Engineer"], "locations": ["Remote (US)"],
                "years_filter": "loose"}})
        self.assertIn("rank", str(ctx.exception))

    def test_a_degree_requirement_never_moves_a_score(self):
        """Shown, never filtered. The operator would rather be told no."""
        base = job(title="Engineer", description="Build tools in Python. " * 5)
        asks = job(title="Engineer", description="Build tools in Python. " * 5
                   + "Bachelor's degree in Computer Science required.")
        p = Preferences(target_titles=["Engineer"], locations=["Remote (US)"])
        self.assertEqual(score_job(base, p)[0], score_job(asks, p)[0])

    def test_years_ceiling_comes_from_prefs(self):
        strict = Preferences(target_titles=["Engineer"], locations=["Remote (US)"],
                             max_years_experience=2)
        loose = Preferences(target_titles=["Engineer"], locations=["Remote (US)"],
                            max_years_experience=10)
        j = job(title="Engineer", description="Requires 6 years of experience.")
        self.assertEqual(score_job(j, strict)[0], 0.0)
        self.assertGreater(score_job(j, loose)[0], 0.0)

    def test_regions_come_from_the_profile(self):
        import inspect
        from jsa import cli
        src = inspect.getsource(cli)
        # The old hardcoded REGIONS dict must be gone: no town from the
        # operator's own profile may appear in the code.
        from tests.test_anywhere import operator_places
        towns, _ = operator_places()
        for town in towns:
            self.assertNotIn(town, src)

    def test_region_clause_escapes_quotes(self):
        from jsa.cli import region_clause
        clause = region_clause({"x": ["O'Fallon"]}, "x")
        self.assertIn("O''Fallon", clause)

    def test_unknown_region_does_not_filter_everything_out(self):
        from jsa.cli import region_clause
        self.assertEqual(region_clause({}, "nope"), "1=1")


class TestStatedYears(unittest.TestCase):
    """The figure shown on a card: the first requirement the text states,
    not the loosest figure anywhere (required_years, which scoring and the
    years filter keep using). All postings here are fictional."""

    def read(self, html, country=None):
        from jsa.sources import strip_html
        return stated_years(strip_html(html), country)

    def test_plain_requirement(self):
        self.assertEqual(self.read("<p>We need 3+ years of experience in support.</p>"), 3)

    def test_nothing_stated(self):
        self.assertIsNone(self.read("<p>We want someone great.</p>"))
        self.assertIsNone(stated_years(None))
        self.assertIsNone(stated_years(""))

    def test_first_figure_not_the_largest(self):
        self.assertEqual(self.read("2+ years required. 5 years of cloud work helps."), 2)

    def test_in_lieu_alternative_is_not_shown(self):
        text = "Bachelor's degree, or 5+ years of experience in lieu of a degree."
        self.assertIsNone(self.read(text))
        for phrase in ("instead of", "in place of"):
            self.assertIsNone(self.read(f"Or 6 years of work {phrase} a bachelor's degree."))

    def test_in_lieu_alternative_keeps_the_degree_path_figure(self):
        text = ("<li>Bachelor's degree and 3+ years of experience.</li>"
                "<li>Or 7 years of experience in lieu of a degree.</li>")
        self.assertEqual(self.read(text), 3)
        # The alternative may come first in the list.
        text = ("<p>7 years of experience in lieu of a bachelor's degree.</p>"
                "<p>Degree holders: 3 years of experience.</p>")
        self.assertEqual(self.read(text), 3)

    def test_preferred_line_is_ignored(self):
        text = "<p>Preferred qualifications: 8+ years of experience.</p>"
        self.assertIsNone(self.read(text))
        text = "<ul><li>Nice to have: 5 years of Python</li><li>Bonus - 6 years of Go</li></ul>"
        self.assertIsNone(self.read(text))
        text = "<p>Preferred: 6 years in sales.</p><p>Required: 2 years in sales.</p>"
        self.assertEqual(self.read(text), 2)

    def test_the_word_plus_does_not_hide_a_requirement(self):
        self.assertEqual(self.read("Plus, you bring 4 years of experience."), 4)
        self.assertEqual(self.read("3+ years of support experience, a plus."), 3)

    def test_level_ladder_shows_the_lowest_level(self):
        text = ("<li>Engineer I: 1+ years of experience</li>"
                "<li>Engineer II: 3+ years of experience</li>"
                "<li>Engineer III: 6+ years of experience</li>")
        self.assertEqual(self.read(text), 1)

    def test_company_age_and_ages_are_not_requirements(self):
        for text in ("Founded in 2010, we have 15 years of history.",
                     "We have been in business for 20 years in business.",
                     "Our first office opened 12 years ago.",
                     "Founded 9 years in the making by two friends.",
                     "Our 30 year old firm. Must be 21 years of age.",
                     "A company with 8 years old roots"):
            self.assertIsNone(self.read(text), text)
        self.assertEqual(self.read("Founded 12 years ago. You have 2 years of experience."), 2)

    def test_out_of_range_figures_are_ignored(self):
        self.assertIsNone(self.read("0 years of experience needed"))
        self.assertIsNone(self.read("Since 1995 we have 100 years of combined service."))
        self.assertEqual(self.read("100 years of service. 4 years of experience."), 4)

    def test_decimal_is_not_cut_into_a_whole_figure(self):
        self.assertIsNone(self.read("Over 1.5 years of growth."))

    def test_range_reads_the_low_end(self):
        self.assertEqual(self.read("3-5 years of experience"), 3)

    def test_french_years_use_the_postings_country(self):
        text = "Vous avez 5 ans d'expérience en soutien technique."
        self.assertEqual(self.read(text, "CA"), 5)
        self.assertEqual(self.read(text, "CA US"), None)   # both: the active pack (US)
        self.assertIsNone(self.read(text, "US"))
        self.assertIsNone(self.read(text, "XX"))           # unknown code: active pack

    # Found on the first 30-posting count (2026-12-07), then fixed.
    def test_preferred_heading_section_is_ignored(self):
        text = ("<p>NICE TO HAVES:</p><ul><li>10+ years of experience</li>"
                "<li>Love of spreadsheets</li></ul>")
        self.assertIsNone(self.read(text))
        text = ("<p>Preferred Qualifications</p><ul><li>8 years of Go</li></ul>"
                "<p>Requirements</p><ul><li>3 years of support</li></ul>")
        self.assertEqual(self.read(text), 3)
        text = ("<p>Bonus points:</p><p>6 years of sales experience</p>"
                "<p>BASIC QUALIFICATIONS:</p><p>2 years of sales experience</p>")
        self.assertEqual(self.read(text), 2)

    def test_a_long_line_starting_with_the_keyword_is_a_line_not_a_heading(self):
        text = ("<p>Preferred candidates have a degree and plenty of drive for this role, "
                "so please apply.</p><p>You have 4 years of experience.</p>")
        self.assertEqual(self.read(text), 4)

    def test_required_heading_after_preferred_section_is_read(self):
        text = ("<p>Preferred skills and experience:</p><p>9 years of Rust</p>"
                "<p>Minimum qualifications:</p><p>1 year of Rust</p>")
        self.assertEqual(self.read(text), 1)

    def test_range_reads_its_low_end_whatever_the_dash(self):
        for text in ("7–10+ years of enterprise sales experience",
                     "7 - 10+ years of enterprise sales experience",
                     "7 to 10 years of enterprise sales experience",
                     "7-10 years of enterprise sales experience"):
            self.assertEqual(self.read(text), 7, text)
        self.assertEqual(self.read("5 - 10+ years of cloud software sales"), 5)

    def test_a_time_frame_is_not_a_requirement(self):
        for text in ("Grow to the next level in 2-3 years.",
                     "Expect a promotion within 3 years.",
                     "For 10 years, we have built tools that help.",
                     "Our goal over the next 5 years is growth."):
            self.assertIsNone(self.read(text), text)
        self.assertEqual(self.read("Grow in 2-3 years. 4 years of experience required."), 4)

    # Found on the second 30-posting count (sample B, 2026-12-07), then fixed.
    def test_or_years_path_next_to_a_degree_is_not_shown(self):
        for text in ("<p>Bachelor's degree; OR 2+ years of professional experience in support</p>",
                     "<p>Bachelor's degree or 4 years of experience in support</p>",
                     "<p>Bachelor's degree in a related field, OR a high school diploma "
                     "and 6+ years of experience in support</p>",
                     "<p>Bachelor's degree in business</p><p>OR 5 years of experience in sales</p>"):
            self.assertIsNone(self.read(text), text)

    def test_or_path_keeps_the_figure_that_is_not_the_alternative(self):
        text = "<p>Bachelor's degree; OR 6 years of support work.</p><p>2+ years of support experience</p>"
        self.assertEqual(self.read(text), 2)
        # "or" inside a degree phrase is not an alternative to the years.
        text = "<p>Bachelor's degree in CS or a related field, and 3 years of experience.</p>"
        self.assertEqual(self.read(text), 3)
        # No degree named: an "or" before a figure is not an alternative to one.
        self.assertEqual(self.read("<p>Sales or support, 4 years of experience.</p>"), 4)

    def test_duties_list_figure_is_skipped_for_the_requirements_list(self):
        text = ("<p>In this role, you will:</p><ul><li>7+ years of experience as an engineer</li>"
                "<li>Build tools</li></ul>"
                "<p>You might thrive in this role if you have:</p>"
                "<ul><li>4+ years of experience as an engineer</li></ul>")
        self.assertEqual(self.read(text), 4)
        text = ("<p>Responsibilities</p><ul><li>Lead teams with 8 years of history in the field</li>"
                "<li>Mentor people with 9 years of tenure</li></ul>")
        self.assertIsNone(self.read(text))

    def test_requirements_heading_after_duties_reads_normally(self):
        text = ("<p>What you will do:</p><p>Run onboarding.</p>"
                "<p>Qualifications:</p><p>3 years of onboarding experience</p>")
        self.assertEqual(self.read(text), 3)

    # Found on the third 30-posting count (sample C, 2026-12-07), then fixed.
    def test_a_history_figure_at_an_employer_is_not_a_requirement(self):
        text = ("<p>Our founder spent 12 years at Northwind Traders before starting "
                "this company.</p><p>You have 4 years of experience.</p>")
        self.assertEqual(self.read(text), 4)
        self.assertIsNone(self.read("<p>Ada Example brings 15 years at Contoso Labs.</p>"))
        # A requirement can still mention a kind of employer.
        self.assertEqual(self.read("<p>3 years at a software company</p>"), 3)

    def test_figure_the_line_calls_preferred_is_not_shown(self):
        for text in ("<p>5+ years of experience in sales is preferred</p>",
                     "<p>8 years of cloud experience (preferred)</p>",
                     "<p>6+ years of leading teams, preferred.</p>"):
            self.assertIsNone(self.read(text), text)
        self.assertEqual(self.read("<p>5+ years of sales experience preferred</p>"
                                   "<p>2 years of support experience</p>"), 2)

    def test_preferred_or_bonus_elsewhere_in_the_line_still_shows_the_figure(self):
        for text in ("<p>3+ years of experience; preferred locations include Austin</p>",
                     "<p>3+ years of experience, and you are eligible for a bonus</p>",
                     "<p>3+ years of experience. Preferred start date is June</p>"):
            self.assertEqual(self.read(text), 3, text)

    def test_stated_years_leaves_required_years_alone(self):
        text = "2+ years required, 5 years preferred"
        self.assertEqual(required_years(text), 5)
        self.assertEqual(stated_years(text), 2)


class TestYearsLabel(unittest.TestCase):
    def test_enrichment_figure_is_unmarked(self):
        self.assertEqual(years_label(3, 7), "3+ yrs")
        self.assertEqual(years_label(0, 7), "0+ yrs")

    def test_text_figure_is_marked(self):
        self.assertEqual(years_label(None, 3), "3+ yrs (from the text)")

    def test_neither_figure_is_none(self):
        self.assertIsNone(years_label(None, None))

    def test_label_is_a_plain_string(self):
        self.assertIs(type(years_label(None, 3)), str)


class TestPayDisclosureData(unittest.TestCase):
    """The places whose law asks for pay in a posting (plan
    pay-missing-where-required): sourced rows only, and they ship."""

    ROWS = {
        "US": [("CA", "", "", "15"), ("WA", "", "2023-01-01", "15"),
               ("NY", "", "2023-09-17", "4"), ("NY", "New York City", "2022-11-01", ""),
               ("MA", "", "2025-10-29", "25")],
        "CA": [("BC", "", "2023-11-01", "")],
    }

    def rows(self, code):
        path = countries.get(code).DATA / f"{code.lower()}_pay_disclosure.csv"
        with path.open(encoding="utf-8", newline="") as fh:
            return list(csv.DictReader(fh))

    def test_exactly_the_sourced_rows(self):
        for code, expected in self.ROWS.items():
            rows = self.rows(code)
            self.assertEqual([(r["region"], r["city"], r["from_date"], r["min_employees"])
                              for r in rows], expected)
            for row in rows:
                self.assertEqual(row["country"], code)
                for url in row["source_url"].split():
                    self.assertRegex(url, r"^https://[a-z.]+\.(gov|ca)/")
                self.assertTrue(row["source_url"], row)
                date.fromisoformat(row["read_date"])

    def test_regions_are_the_parsers_own_codes(self):
        for code in self.ROWS:
            for row in self.rows(code):
                self.assertIn(row["region"], countries.get(code).SUBDIVISIONS)

    def test_the_files_ship_with_an_installed_copy(self):
        root = Path(__file__).resolve().parent.parent
        with (root / "pyproject.toml").open("rb") as fh:
            globs = tomllib.load(fh)["tool"]["setuptools"]["package-data"]["jsa"]
        shipped = {p for g in globs for p in (root / "jsa").glob(g)}
        for code in self.ROWS:
            self.assertIn(countries.get(code).DATA / f"{code.lower()}_pay_disclosure.csv", shipped)


class TestPayUsuallyStated(unittest.TestCase):
    """No pay stated, in a place whose law asks for it: the reason says so
    and the score does not move (plan pay-missing-where-required)."""

    PLAIN = "pay not stated (scored neutral)"
    USUAL = "pay not stated (scored neutral); postings here usually must state it"

    def setUp(self):
        self.addCleanup(countries.activate, countries.active().CODE)
        self.addCleanup(scoring._pay_law_regions.cache_clear)
        countries.activate("US")
        scoring._pay_law_regions.cache_clear()

    LONG = "You will answer questions and keep the records in order. " * 6

    def reason(self, location, remote="onsite", country=None, **kw):
        kw.setdefault("description", self.LONG)
        found = score_parts(job(location=location, remote=remote, **kw), PREFS, country)
        self.assertGreater(found.score, 0, found.reasons)
        return found.reasons[PART_NAMES.index("pay")]

    def test_a_covered_place(self):
        for where in ("Sacramento, CA", "Seattle, WA", "New York City", "Boston, MA (Hybrid)",
                      "Los Angeles, CA; Seattle, WA", "Ontario, CA"):
            self.assertEqual(self.reason(where), self.USUAL, where)
        self.assertEqual(self.reason("Sacramento, CA", "hybrid"), self.USUAL)

    def test_a_posting_with_little_or_no_text(self):
        """The pay may be on the real page: with only a stub stored, the
        tool can't say the employer left it out."""
        need = scoring.PAY_RULE_MIN_TEXT
        for text in ("", None, "   \n" * need, "x" * (need - 1)):
            self.assertEqual(self.reason("Sacramento, CA", description=text), self.PLAIN)
        self.assertEqual(self.reason("Sacramento, CA", description="x" * need), self.USUAL)

    def test_an_uncovered_or_mixed_place(self):
        for where in ("Austin, TX", "Washington, DC", "Sacramento, CA; Austin, TX",
                      "Sacramento, CA or Austin, TX", "Sacramento, CA; Nowhere at all"):
            self.assertEqual(self.reason(where), self.PLAIN, where)

    def test_a_list_the_parser_keeps_only_part_of(self):
        """places.parse keeps the first town of a comma-only list and drops
        a note in brackets, so what it kept can't speak for the rest."""
        for where in ("San Francisco, New York City, Austin", "San Francisco, Oakland, Austin",
                      "New York, NY, Chicago",
                      "San Francisco, CA (or Austin, TX)", "San Francisco, CA (Austin, TX)"):
            self.assertEqual(self.reason(where), self.PLAIN, where)
        # A note that names no other region changes nothing.
        self.assertEqual(self.reason("San Francisco, CA (HQ)"), self.USUAL)
        self.assertEqual(self.reason("San Francisco, California, United States"), self.USUAL)

    def test_remote_and_vague_places(self):
        for where, remote in (("Remote, US", "remote"), ("Sacramento, CA", "remote"),
                              ("Sacramento, CA (Remote)", "onsite"), ("Remote (WA)", "unknown"),
                              ("United States", "onsite"), ("", "unknown"), (None, "unknown")):
            self.assertEqual(self.reason(where, remote), self.PLAIN, where)
            self.assertFalse(scoring.pay_rule_applies(where, remote), where)

    def test_no_places_is_not_every_place(self):
        with mock.patch.object(places, "parse", return_value=places.Placement()):
            self.assertFalse(scoring.pay_rule_applies("Sacramento, CA", "onsite"))

    def test_stated_pay_keeps_its_own_words(self):
        pay = {"salary_min": 90000, "salary_max": 120000, "salary_period": "year"}
        self.assertTrue(self.reason("Sacramento, CA", **pay).startswith("pays $90,000"))
        # Stated in another currency is unknown to the ranking, not unstated.
        self.assertEqual(self.reason("Sacramento, CA", salary_currency="CAD", **pay), self.PLAIN)

    def test_another_countrys_posting(self):
        self.assertEqual(self.reason("Vancouver, BC", country="CA"), self.PLAIN)
        self.assertFalse(scoring.pay_rule_applies("Vancouver, BC", "onsite"))

    def test_each_country_reads_its_own_list(self):
        """CA is California in one pack and nothing in the other; the cached
        list follows the working country."""
        self.assertTrue(scoring.pay_rule_applies("Sacramento, CA", "onsite"))
        with countries.using("CA"):
            self.assertTrue(scoring.pay_rule_applies("Vancouver, BC", "onsite"))
            for where in ("Sacramento, CA", "Toronto, ON", "Vancouver, BC, Toronto, ON",
                          "Vancouver, BC, Nowhereville, ON"):
                self.assertFalse(scoring.pay_rule_applies(where, "onsite"), where)
        self.assertTrue(scoring.pay_rule_applies("Sacramento, CA", "onsite"))
        with countries.using("GB"):           # no file for this country
            self.assertFalse(scoring.pay_rule_applies("London", "onsite"))

    def test_a_missing_or_odd_file_never_raises(self):
        head = "country,region,city,from_date,min_employees,source_url,read_date\n"
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "us_pay_disclosure.csv"
            cases = [(None, False), (b"\xef\xbb\xbf" + (head + "US,CA,,,,x,y\n").encode(), True),
                     (b"\xef\xbb\xbf" + b"region,city\nCA,\n", True),
                     (b"", False), (b"\xff\xfe\x00bad", False), (b"region\nCA\n", False),
                     ((head + "US,CA,Los Angeles,,,x,y\n").encode(), False)]
            with mock.patch.object(countries.get("US"), "DATA", Path(tmp)):
                for content, expected in cases:
                    if content is not None:
                        path.write_bytes(content)
                    scoring._pay_law_regions.cache_clear()
                    self.assertIs(scoring.pay_rule_applies("Sacramento, CA", "onsite"),
                                  expected, content)

    def test_only_the_words_change(self):
        """The same postings with the helper off and on: every score, every
        part and the number of reasons are exactly equal."""
        spread = [job(title=title, location=where, remote=remote, description=self.LONG, **pay)
                  for title in ("AI Engineer", "Support Engineer", "Data Analyst", "Senior AI Engineer")
                  for where in ("Sacramento, CA", "Austin, TX", "Boston, MA", "Remote - US", "",
                                "San Francisco, New York City, Austin")
                  for remote in ("onsite", "hybrid", "remote", "unknown")
                  for pay in ({}, {"salary_min": 90000, "salary_max": 120000,
                                   "salary_period": "year"})]
        after = [score_parts(j, PREFS) for j in spread]
        with mock.patch.object(scoring, "pay_rule_applies", return_value=False):
            before = [score_parts(j, PREFS) for j in spread]
        self.assertEqual([(s.score, s.parts, len(s.reasons)) for s in before],
                         [(s.score, s.parts, len(s.reasons)) for s in after])
        changed = [(b, a) for old, new in zip(before, after)
                   for b, a in zip(old.reasons, new.reasons) if b != a]
        self.assertTrue(changed)
        self.assertEqual(set(changed), {(self.PLAIN, self.USUAL)})


if __name__ == "__main__":
    unittest.main()
