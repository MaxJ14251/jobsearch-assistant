"""The US / Canada switch on the dashboard and the counts that stay US
(country switch plan, steps 6-9). Fictional board (tests/country_fixture.py),
no network."""

import copy
import io
import re
import unittest
from argparse import Namespace
from contextlib import redirect_stdout
from unittest import mock

from jsa import cli, countries, daily, db

from tests import country_fixture as fx
from tests.test_web_documents import make_client


def opted_in():
    profile = copy.deepcopy(fx.PROFILE)
    profile["job_search_preferences"]["also_countries"] = ["CA"]
    return profile


CARD = re.compile(r'<div class="card" data-key="[^"]*" data-status="new" id="job-(\d+)"')


class Case(unittest.TestCase):
    profile = None

    def setUp(self):
        self.addCleanup(countries.activate, countries.DEFAULT)
        self.dir, clean = fx.scratch()
        self.addCleanup(clean)
        self.db = self.dir / "t.db"
        self.out = self.dir / "output"
        self.out.mkdir()

    def client(self, profile):
        client, _ = make_client(self.db, self.out, profile=profile)
        self.addCleanup(client.close)
        return client

    def cards(self, profile, url="/"):
        page = self.client(profile).get(url)
        self.assertEqual(page.status_code, 200)
        return page.text, set(map(int, CARD.findall(page.text)))

    def ids(self, sql, *args):
        con = db.connect(self.db)
        try:
            return {r[0] for r in con.execute(sql, args)}
        finally:
            con.close()

    def run_sql(self, sql, *args):
        con = db.connect(self.db)
        try:
            con.execute(sql, args)
            con.commit()
        finally:
            con.close()


class TestNoOptIn(Case):
    def setUp(self):
        super().setUp()
        fx.run_discover(self.db, fx.PROFILE)

    def test_no_switch_and_the_country_parameter_does_nothing(self):
        text, cards = self.cards(fx.PROFILE)
        self.assertNotIn("country-switch", text)
        self.assertTrue(cards)
        text_ca, cards_ca = self.cards(fx.PROFILE, "/?country=CA&anywhere=1")
        _, cards_any = self.cards(fx.PROFILE, "/?anywhere=1")
        self.assertEqual(cards_ca, cards_any)
        self.assertNotIn("country-switch", text_ca)

    def test_the_opt_in_keeps_the_same_us_cards_on_a_tracker_from_before(self):
        _, before = self.cards(fx.PROFILE)
        _, after = self.cards(opted_in())
        _, after_us = self.cards(opted_in(), "/?country=US")
        _, before_us = self.cards(fx.PROFILE, "/?country=US")
        self.assertEqual(after, before)
        self.assertEqual(after_us, before_us)


class TestOptedIn(Case):
    def setUp(self):
        super().setUp()
        fx.run_discover(self.db, opted_in())
        self.canada = self.ids("SELECT id FROM jobs WHERE country = 'CA'")
        # In both countries: in both views (owner's decision 4).
        self.in_canada = self.ids("SELECT id FROM jobs WHERE country LIKE '%CA%'")
        self.assertTrue(self.canada)
        self.assertLess(self.canada, self.in_canada)

    def test_canada_lists_only_canadian_cards(self):
        text, cards = self.cards(opted_in(), "/?country=CA")
        self.assertTrue(cards)
        self.assertLessEqual(cards, self.in_canada)
        self.assertTrue(cards & self.canada)
        self.assertTrue(cards - self.canada)            # the posting in both
        self.assertIn("country-switch", text)
        self.assertIn('id="country-note"', text)
        self.assertNotIn('id="f-radius"', text)             # no radius: no home there
        self.assertIn('name="country" value="CA"', text)
        self.assertNotIn(" away", text)
        self.assertNotIn("you can work in Canada.", text.replace("does not say you can work in Canada.", ""))

    def test_the_us_view_has_no_canada_only_cards(self):
        for url in ("/", "/?country=US", "/?anywhere=1"):
            _, cards = self.cards(opted_in(), url)
            self.assertTrue(cards, url)
            self.assertFalse(cards & self.canada, url)

    def test_the_switch_marks_the_current_view_and_counts_cards(self):
        text, _ = self.cards(opted_in(), "/?country=CA&q=support")
        switch = text.split('id="country-switch"', 1)[1].split("</nav>", 1)[0]
        self.assertIn('href="?q=support" style', switch)
        self.assertIn('href="?q=support&amp;country=CA" aria-current="page"', switch)
        self.assertRegex(switch, r"United States <span[^>]*>\d+</span>")
        self.assertRegex(switch, r"Canada <span[^>]*>\d+</span>")

    def test_save_and_not_for_me_come_back_to_canada(self):
        text, _ = self.cards(opted_in(), "/?country=CA")
        self.assertIn('name="back" value="country=CA"', text)

    def test_turbo_follows_the_switch(self):
        page = self.client(opted_in()).get("/turbo?country=CA")
        self.assertEqual(page.status_code, 200)
        dealt = set(map(int, re.findall(r'/job/(\d+)', page.text)))
        self.assertTrue(dealt)
        self.assertLessEqual(dealt, self.in_canada)
        us = self.client(opted_in()).get("/turbo?anywhere=1")
        self.assertFalse(set(map(int, re.findall(r'/job/(\d+)', us.text))) & self.canada)


class TestPhaseThree(Case):
    """Canada's map, Today's line and Pipeline's tag (plan phase 3)."""

    def setUp(self):
        super().setUp()
        fx.run_discover(self.db, opted_in())
        self.run_sql("UPDATE jobs SET match_score = 0.9")

    def test_the_canada_view_draws_canadas_map(self):
        text, _ = self.cards(opted_in(), "/?country=CA")
        self.assertIn('id="map-figure"', text)
        note = re.search(r'<figcaption id="map-note">([^<]*)', text).group(1)
        self.assertIn("across Canada", note)
        self.assertIn(" km</text>", text)                   # its own unit
        us, _ = self.cards(opted_in(), "/?anywhere=1")
        self.assertNotIn("across Canada", us)
        self.assertNotIn(" km<", us)
        self.assertIs(countries.active(), countries.get("US"))

    def test_the_canada_view_script_skips_the_absent_slider(self):
        # Review of 2026-12-06: the script wired the radius slider and the
        # "anywhere" box, which the Canada view has not, and stopped with a
        # TypeError. Without a live map it must return before touching them.
        text, _ = self.cards(opted_in(), "/?country=CA")
        self.assertNotIn('id="f-radius"', text)
        self.assertNotIn('id="f-anywhere"', text)
        self.assertNotIn('id="map-data"', text)
        script = text[text.index("if (!dataEl) {"):]
        guard = script.index("if (!slider || !anywhere) { return; }")
        self.assertLess(guard, script.index("slider.addEventListener"))
        self.assertLess(guard, script.index("paint();"))

    def test_today_has_one_canada_line_only_with_the_opt_in(self):
        text = self.client(opted_in()).get("/today").text
        line = re.search(r'<p class="sub" id="elsewhere-CA"><a class="plain" '
                         r'href="/\?country=CA">Canada: (\d+) strong match', text)
        self.assertIsNotNone(line)
        self.assertEqual(int(line.group(1)), len(self.ids(
            "SELECT job_id FROM v_new_matches WHERE country LIKE '%CA%'")))
        self.assertNotIn("elsewhere-CA", self.client(fx.PROFILE).get("/today").text)

    def test_pipeline_tags_a_saved_canadian_job(self):
        from jsa import approvals
        con = db.connect(self.db)
        try:
            canadian = con.execute("SELECT id FROM jobs WHERE country = 'CA' "
                                   "ORDER BY id LIMIT 1").fetchone()[0]
            approvals.save_application(con, canadian)
            con.commit()
        finally:
            con.close()
        tag = '<span class="flag" title="Located in Canada only">Canada</span>'
        self.assertIn(tag, self.client(opted_in()).get("/pipeline").text)
        self.assertNotIn(tag, self.client(fx.PROFILE).get("/pipeline").text)


class TestCountsStayHome(Case):
    def setUp(self):
        super().setUp()
        fx.run_discover(self.db, opted_in())
        self.run_sql("UPDATE jobs SET match_score = 0.9")
        self.home_cards = len(self.ids(
            "SELECT job_id FROM v_new_matches WHERE COALESCE(country, '') != 'CA'"))
        self.all_cards = len(self.ids("SELECT job_id FROM v_new_matches"))
        self.assertLess(self.home_cards, self.all_cards)

    def strong_on_today(self, profile):
        text = self.client(profile).get("/today").text
        return int(re.search(r"<strong>(\d+)</strong><span>strong new", text).group(1))

    def test_today(self):
        self.assertEqual(self.strong_on_today(opted_in()), self.home_cards)
        self.assertEqual(self.strong_on_today(fx.PROFILE), self.all_cards)

    def test_pipeline(self):
        def strong(profile):
            text = self.client(profile).get("/pipeline").text
            found = re.search(r"(\d+) unreviewed match", text)
            return int(found.group(1)) if found else 0
        self.assertEqual(strong(opted_in()), self.home_cards)
        self.assertEqual(strong(fx.PROFILE), self.all_cards)

    def test_the_morning_summary(self):
        con = db.connect(self.db)
        try:
            home = daily.summarize(con, "2000-01-01T00:00:00Z", profile=opted_in())
            every = daily.summarize(con, "2000-01-01T00:00:00Z", profile=fx.PROFILE)
        finally:
            con.close()
        self.assertEqual(home["new_matches"], self.home_cards)
        self.assertEqual(every["new_matches"], self.all_cards)

    def test_jsa_matches(self):
        real = db.connect

        def listed(profile):
            out = io.StringIO()
            args = Namespace(near=None, remote=False, track=None, limit=50,
                             per_company=50, search="")
            with mock.patch("jsa.db.connect", side_effect=lambda *a, **k: real(self.db)), \
                 mock.patch("jsa.cli._profile_or_none", return_value=profile), \
                 redirect_stdout(out):
                cli.cmd_matches(args)
            return set(map(int, re.findall(r"#(\d+) ", out.getvalue())))

        self.assertEqual(len(listed(opted_in())), self.home_cards)
        self.assertEqual(len(listed(fx.PROFILE)), self.all_cards)


if __name__ == "__main__":
    unittest.main()
