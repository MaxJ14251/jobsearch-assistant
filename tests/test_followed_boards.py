"""The followed country's employer boards (country switch plan, phase 2):
discovery reads Canada's list as well only with the opt-in, never doubles a
board, never edits the US list; `jsa verify --country CA` probes only that
list and touches no tracker. Fictional boards, no network."""

import copy
import io
import shutil
import tempfile
import unittest
from argparse import Namespace
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

import yaml

from jsa import cli, config, countries, sources
from jsa.countries import ca

from tests import country_fixture as fx

CA_ENTRIES = yaml.safe_load(ca.SEED_COMPANIES.read_text(encoding="utf-8"))["sources"]


class TestTheList(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.dir, True)

    def test_a_clone_reads_the_packs_own_list(self):
        with mock.patch.object(config, "COMPANIES_PATH", config.SEED_COMPANIES):
            self.assertEqual(config.followed_companies_path("CA"), ca.SEED_COMPANIES)

    def test_an_installed_copy_gets_its_own_copy_once(self):
        home_list = self.dir / "config" / "companies.yaml"
        with mock.patch.object(config, "COMPANIES_PATH", home_list):
            path = config.followed_companies_path("CA")
            self.assertEqual(path, self.dir / "config" / "companies_ca.yaml")
            self.assertEqual(path.read_bytes(), ca.SEED_COMPANIES.read_bytes())
            path.write_text("sources: []\n", encoding="utf-8")
            config.followed_companies_path("CA")
            self.assertEqual(path.read_text(encoding="utf-8"), "sources: []\n")
        self.assertFalse(home_list.exists())          # the home list is not touched

    def test_all_22_and_no_board_twice(self):
        got = config.load_followed_sources(["CA"], [])
        self.assertEqual(len(got), 22)
        present = [dict(CA_ENTRIES[0], company="Same board, other name")]
        got = config.load_followed_sources(["CA"], present)
        self.assertEqual(len(got), 21)
        self.assertNotIn(CA_ENTRIES[0]["company"], [e["company"] for e in got])

    def test_nothing_when_nothing_is_followed(self):
        self.assertEqual(config.load_followed_sources([], []), [])

    def test_the_us_list_is_never_written(self):
        before = config.SEED_COMPANIES.read_bytes()
        config.load_followed_sources(["CA"], [])
        self.assertEqual(config.SEED_COMPANIES.read_bytes(), before)


class TestDiscoveryReadsIt(unittest.TestCase):
    def setUp(self):
        self.addCleanup(countries.activate, countries.DEFAULT)
        self.dir, clean = fx.scratch()
        self.addCleanup(clean)

    def asked(self, profile):
        """The boards one discovery asks, with the real followed lists."""
        from jsa import db, discover
        path = self.dir / f"t{len(list(self.dir.iterdir()))}.db"
        db.init_db(path)
        real = db.connect
        seen = []

        def fetch(entry):
            seen.append(entry["company"])
            return sources.FetchResult(True, [], "ok")

        with mock.patch("jsa.discover.load_profile", return_value=profile), \
             mock.patch("jsa.discover.load_sources", return_value=[dict(fx.ENTRY)]), \
             mock.patch.object(config, "COMPANIES_PATH", config.SEED_COMPANIES), \
             mock.patch("jsa.db.upgrade", return_value=[]), \
             mock.patch("jsa.db.connect", side_effect=lambda *a, **k: real(path)), \
             mock.patch("jsa.sources.fetch", side_effect=fetch):
            discover.discover()
        return seen

    def test_no_opt_in_reads_exactly_todays_list(self):
        self.assertEqual(self.asked(fx.PROFILE), [fx.ENTRY["company"]])

    def test_the_opt_in_adds_canadas_22(self):
        profile = copy.deepcopy(fx.PROFILE)
        profile["job_search_preferences"]["also_countries"] = ["CA"]
        seen = self.asked(profile)
        self.assertEqual(seen[0], fx.ENTRY["company"])
        self.assertEqual(sorted(seen[1:]), sorted(e["company"] for e in CA_ENTRIES))


class TestVerifyCountry(unittest.TestCase):
    def run_verify(self, **args):
        out = io.StringIO()
        asked = []

        def fetch(entry):
            asked.append(entry["company"])
            return sources.FetchResult(True, [{"external_id": "1"}], "ok")

        with mock.patch("jsa.sources.fetch", side_effect=fetch), \
             mock.patch.object(config, "COMPANIES_PATH", config.SEED_COMPANIES), \
             mock.patch("jsa.db.connect", side_effect=AssertionError("no tracker")), \
             mock.patch("jsa.db.upgrade", side_effect=AssertionError("no tracker")), \
             redirect_stdout(out):
            code = cli.cmd_verify(Namespace(write=False, **args))
        return code, out.getvalue(), asked

    def test_lists_canadas_22_and_touches_no_tracker(self):
        code, text, asked = self.run_verify(country="CA")
        self.assertEqual(code, 0)
        self.assertEqual(sorted(asked), sorted(e["company"] for e in CA_ENTRIES))
        self.assertEqual(sum(1 for line in text.splitlines() if " jobs  " in line), 22)
        self.assertIn("22/22 feeds returned listings.", text)
        self.assertIn("companies_ca.yaml", text)

    def test_the_home_country_is_the_same_as_no_flag(self):
        # Review of 2026-12-06: `--country US` on an installed copy made a
        # companies_us.yaml. The home code is the home list, as with no flag.
        folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, folder, True)
        home = folder / "companies.yaml"
        home.write_text(yaml.safe_dump({"sources": [dict(fx.ENTRY)]}), encoding="utf-8")
        out, asked = io.StringIO(), []

        def fetch(entry):
            asked.append(entry["company"])
            return sources.FetchResult(True, [{"external_id": "1"}], "ok")

        with mock.patch("jsa.sources.fetch", side_effect=fetch), \
             mock.patch.object(config, "COMPANIES_PATH", home), \
             mock.patch("jsa.db.connect", side_effect=AssertionError("no tracker")), \
             redirect_stdout(out):
            code = cli.cmd_verify(Namespace(write=False, country="us"))
        self.assertEqual(code, 0)
        self.assertEqual(asked, [fx.ENTRY["company"]])
        self.assertIn("companies.yaml", out.getvalue())
        self.assertEqual(sorted(p.name for p in folder.iterdir()), ["companies.yaml"])

    def test_an_unknown_country_is_refused(self):
        err = io.StringIO()
        with mock.patch("sys.stderr", err):
            code, _, asked = self.run_verify(country="ZZ")
        self.assertEqual((code, asked), (1, []))


if __name__ == "__main__":
    unittest.main()
