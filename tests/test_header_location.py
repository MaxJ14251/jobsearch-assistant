"""`identity.location.show_as`: the place documents print, when it differs
from the one address application forms are filled from."""

import copy
import unittest

from jsa import letter, render
from jsa.web import routes_ext

PROFILE = {
    "identity": {
        "full_name": "Sam Example", "email": "sam@example.com",
        "phone": "+1 (555) 010-0000",
        "location": {"city": "Springfield", "state": "IL", "country": "USA"},
    },
}
BOTH = "Springfield, IL / Dover, DE"


def with_show_as(value):
    p = copy.deepcopy(PROFILE)
    p["identity"]["location"]["show_as"] = value
    return p


class HeaderLocation(unittest.TestCase):
    def test_documents_print_show_as(self):
        line = render.contact_line(with_show_as(BOTH))
        self.assertTrue(line.startswith(BOTH + "  |  "), line)

    def test_unset_or_blank_prints_city_and_state(self):
        for p in (PROFILE, with_show_as(None), with_show_as("  ")):
            self.assertTrue(render.contact_line(p).startswith("Springfield, IL  |  "))

    def test_application_forms_still_get_the_real_city_and_state(self):
        self.assertEqual(routes_ext.identity(with_show_as(BOTH)),
                         routes_ext.identity(PROFILE))

    def test_the_letter_check_knows_the_header_is_the_writers_own(self):
        body = "I am applying for the role."
        whole = render.contact_line(with_show_as(BOTH)) + "\n" + body
        self.assertNotIn("dover", letter.unsupported_words(
            whole, with_show_as(BOTH), {"title": "Clerk", "company": "Acme"}))


if __name__ == "__main__":
    unittest.main()
