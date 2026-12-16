"""`also_countries`, the opt-in to follow another country's postings
(country switch plan, step 4). Fictional profiles."""

import unittest

from jsa.config import ConfigError, Preferences


def prefs(**extra):
    return Preferences.from_profile({"job_search_preferences": {
        "target_titles": ["Support Engineer"], "locations": ["Austin, TX"], **extra}})


class TestTheOptIn(unittest.TestCase):
    def test_unset_is_empty(self):
        self.assertEqual(prefs().also_countries, [])
        self.assertEqual(prefs(also_countries=None).also_countries, [])
        self.assertEqual(prefs(also_countries=[]).also_countries, [])

    def test_codes_in_any_case_and_a_single_value(self):
        self.assertEqual(prefs(also_countries=["ca"]).also_countries, ["CA"])
        self.assertEqual(prefs(also_countries="CA").also_countries, ["CA"])

    def test_the_home_country_is_ignored(self):
        self.assertEqual(prefs(also_countries=["US", "CA", "ca"]).also_countries, ["CA"])
        self.assertEqual(prefs(country="CA", also_countries=["CA"]).also_countries, [])

    def test_an_unknown_code_is_a_plain_message(self):
        with self.assertRaises(ConfigError) as caught:
            prefs(also_countries=["Narnia"])
        self.assertIn("also_countries", str(caught.exception))

    def test_the_example_profile_leaves_it_commented(self):
        from jsa.config import EXAMPLE_PROFILE
        text = EXAMPLE_PROFILE.read_text(encoding="utf-8")
        self.assertIn("# also_countries: [CA, GB]", text)


if __name__ == "__main__":
    unittest.main()
