"""Setup's "Countries to follow" tick boxes (plan setup-countries-to-follow,
2026-12-14): they write `also_countries` into the draft, never the live
profile. Scratch folder and fictional values only."""

import re
import unittest
from unittest import mock

import yaml
from fastapi.testclient import TestClient

from jsa import countries, setup, web
from tests.test_setup import GOOD, Folder


def also(path):
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    return data["job_search_preferences"].get("also_countries")


class TestValidate(Folder):
    def setUp(self):
        super().setUp()
        # The home country is the working one: US, whatever ran before.
        patch = mock.patch("jsa.countries._active", "US")
        patch.start()
        self.addCleanup(patch.stop)

    def test_known_codes_kept_in_pack_order(self):
        prefs, errors = setup.validate({**GOOD, "also_countries": ["GB", "CA"]})
        self.assertEqual(errors, {})
        self.assertEqual(prefs["also_countries"], ["CA", "GB"])

    def test_one_tick_arrives_as_a_plain_string(self):
        prefs, errors = setup.validate({**GOOD, "also_countries": "IE"})
        self.assertEqual(errors, {})
        self.assertEqual(prefs["also_countries"], ["IE"])

    def test_no_ticks_is_an_empty_list(self):
        prefs, errors = setup.validate(GOOD)
        self.assertEqual(errors, {})
        self.assertEqual(prefs["also_countries"], [])

    def test_the_home_country_is_dropped(self):
        prefs, errors = setup.validate({**GOOD, "also_countries": ["US", "DE"]})
        self.assertEqual(errors, {})
        self.assertEqual(prefs["also_countries"], ["DE"])

    def test_an_unknown_code_is_a_field_error(self):
        _, errors = setup.validate({**GOOD, "also_countries": ["CA", "ZZ"]})
        self.assertIn("also_countries", errors)
        self.assertIn("ZZ", errors["also_countries"])

    def test_the_home_country_can_be_given(self):
        prefs, errors = setup.validate({**GOOD, "also_countries": ["US", "CA"]}, home_country="CA")
        self.assertEqual(errors, {})
        self.assertEqual(prefs["also_countries"], ["US"])


class TestThePage(Folder):
    def setUp(self):
        super().setUp()
        # The home country is the working one: US, whatever ran before.
        patch = mock.patch("jsa.countries._active", "US")
        patch.start()
        self.addCleanup(patch.stop)
        app = web.create_app(db_path=self.dbfile, profile_loader=lambda: None)
        self.c = TestClient(app, base_url="http://127.0.0.1:8765")
        self.addCleanup(self.c.close)
        self.token = app.state.csrf_token
        self.c.post("/setup/start", data={"csrf": self.token})

    def boxes(self, html):
        return re.findall(r'<input type="checkbox" name="also_countries"[^>]*>', html)

    def test_one_box_per_pack_but_home_labelled_by_name(self):
        html = self.c.get("/setup").text
        self.assertIn("Countries to follow (besides your home country)", html)
        values = [re.search(r'value="([A-Z]+)"', b).group(1) for b in self.boxes(html)]
        others = [c for c in countries.codes() if c != "US"]
        self.assertEqual(values, sorted(others, key=lambda c: countries.get(c).NAME))
        for code in values:
            self.assertIn(countries.get(code).NAME, html)
        self.assertFalse(any("checked" in b for b in self.boxes(html)))

    def test_ticks_round_trip_and_only_the_block_changes(self):
        before = setup.draft_path().read_text(encoding="utf-8")
        head = before[:before.index("job_search_preferences:")]
        self.c.post("/setup/preferences",
                    data={"csrf": self.token, **GOOD, "also_countries": ["GB", "CA"]})
        self.assertEqual(also(setup.draft_path()), ["CA", "GB"])
        after = setup.draft_path().read_text(encoding="utf-8")
        self.assertEqual(after[:after.index("job_search_preferences:")], head)
        ticked = [b for b in self.boxes(self.c.get("/setup").text) if "checked" in b]
        self.assertEqual(len(ticked), 2)
        self.assertTrue(all(re.search(r'value="(CA|GB)"', b) for b in ticked))
        # Unticking them all saves an empty list.
        self.c.post("/setup/preferences", data={"csrf": self.token, **GOOD})
        self.assertEqual(also(setup.draft_path()), [])

    def test_a_forged_code_saves_nothing(self):
        draft = setup.draft_path().read_bytes()
        r = self.c.post("/setup/preferences",
                        data={"csrf": self.token, **GOOD,
                              "also_countries": ["CA", "<b>XX</b>"]})
        self.assertIn("Nothing was saved", r.text)
        self.assertNotIn("<B>XX</B>", r.text.upper())  # autoescaped, never raw
        self.assertIn("&LT;B&GT;XX&LT;/B&GT;", r.text.upper())
        self.assertEqual(setup.draft_path().read_bytes(), draft)

    def test_the_live_profile_is_untouched(self):
        self.live.write_text("mine\n", encoding="utf-8")
        self.c.post("/setup/preferences",
                    data={"csrf": self.token, **GOOD, "also_countries": ["AU"]})
        self.assertEqual(self.live.read_text(encoding="utf-8"), "mine\n")
        self.assertEqual(also(setup.draft_path()), ["AU"])


if __name__ == "__main__":
    unittest.main()
