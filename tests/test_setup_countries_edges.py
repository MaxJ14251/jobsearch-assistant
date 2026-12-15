"""Edge cases for setup's "Countries to follow" boxes (QA pass, plan
setup-countries-to-follow). Scratch folder, fictional values only."""

import re
import unittest
from unittest import mock

import yaml
from fastapi.testclient import TestClient

from jsa import setup, web
from tests.test_setup import GOOD, Folder

ALSO_LINE = "  # also_countries: [CA, GB]"
COUNTRY_LINE = "  # country: US"


class TestEdges(Folder):
    def setUp(self):
        super().setUp()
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

    def ticked(self, html):
        return sorted(re.search(r'value="([A-Z]+)"', b).group(1)
                      for b in self.boxes(html) if "checked" in b)

    def edit_draft(self, **swaps):
        path = setup.draft_path()
        text = path.read_text(encoding="utf-8")
        for old, new in swaps.items():
            old = {"also": ALSO_LINE, "country": COUNTRY_LINE}[old]
            self.assertIn(old, text)
            text = text.replace(old, new)
        path.write_text(text, encoding="utf-8")

    def test_an_error_elsewhere_keeps_the_ticks_and_saves_nothing(self):
        draft = setup.draft_path().read_bytes()
        r = self.c.post("/setup/preferences",
                        data={"csrf": self.token, **GOOD, "radius": "not a number",
                              "also_countries": ["CA", "AU"]})
        self.assertIn("Nothing was saved", r.text)
        self.assertEqual(self.ticked(r.text), ["AU", "CA"])
        self.assertEqual(setup.draft_path().read_bytes(), draft)

    def test_hand_typed_alias_and_lower_case_show_ticked(self):
        self.edit_draft(also="  also_countries: [uk, ca]")
        self.assertEqual(self.ticked(self.c.get("/setup").text), ["CA", "GB"])

    def test_a_bare_string_in_the_draft_shows_ticked(self):
        self.edit_draft(also="  also_countries: ie")
        self.assertEqual(self.ticked(self.c.get("/setup").text), ["IE"])

    def test_no_ticks_writes_an_empty_list_and_leaves_the_rest_alone(self):
        self.edit_draft(also="  also_countries: [CA]")
        before = setup.draft_path().read_text(encoding="utf-8")
        self.c.post("/setup/preferences", data={"csrf": self.token, **GOOD})
        after = setup.draft_path().read_text(encoding="utf-8")
        data = yaml.safe_load(after)
        self.assertEqual(data["job_search_preferences"]["also_countries"], [])
        # Outside the preferences block nothing moved.
        mark = "job_search_preferences:"
        self.assertEqual(before[:before.index(mark)], after[:after.index(mark)])

    def test_a_draft_home_other_than_the_working_country(self):
        self.edit_draft(country="  country: CA")
        html = self.c.get("/setup").text
        values = [re.search(r'value="([A-Z]+)"', b).group(1) for b in self.boxes(html)]
        self.assertIn("US", values)
        self.assertNotIn("CA", values)
        self.c.post("/setup/preferences",
                    data={"csrf": self.token, **GOOD, "also_countries": ["US", "CA", "GB"]})
        data = yaml.safe_load(setup.draft_path().read_text(encoding="utf-8"))
        self.assertEqual(data["job_search_preferences"]["also_countries"], ["GB", "US"])

    def test_an_unparsable_draft_country_falls_back_to_the_working_one(self):
        self.edit_draft(country="  country: Narnia")
        values = [re.search(r'value="([A-Z]+)"', b).group(1)
                  for b in self.boxes(self.c.get("/setup").text)]
        self.assertNotIn("US", values)

    def test_a_post_without_the_csrf_token_is_refused(self):
        draft = setup.draft_path().read_bytes()
        r = self.c.post("/setup/preferences", data={**GOOD, "also_countries": ["CA"]})
        self.assertGreaterEqual(r.status_code, 400)
        self.assertEqual(setup.draft_path().read_bytes(), draft)

    def test_a_lower_case_code_in_the_post_is_accepted_as_its_pack(self):
        self.c.post("/setup/preferences",
                    data={"csrf": self.token, **GOOD, "also_countries": ["ca", "uk"]})
        data = yaml.safe_load(setup.draft_path().read_text(encoding="utf-8"))
        self.assertEqual(data["job_search_preferences"]["also_countries"], ["CA", "GB"])


if __name__ == "__main__":
    unittest.main()
