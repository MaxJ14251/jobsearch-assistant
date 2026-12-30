"""`identity.location.show_as`: the place documents print, when it differs
from the one address application forms are filled from."""

import copy
import unittest

from jsa import letter, render, resume_import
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

    def test_a_value_that_is_not_text_is_ignored(self):
        for bad in (["A", "B"], {"a": "b"}, 5):
            self.assertTrue(render.contact_line(with_show_as(bad)).startswith(
                "Springfield, IL  |  "))


class ReimportingAResumeWithTwoTowns(unittest.TestCase):
    """The importer's prompt is built from these lines, so neither town may
    be left in the contact block (review, 2026-12-30)."""

    BODY = ["EXPERIENCE", "Clerk, Acme", "Dover, DE"]

    def redact(self, header, places=None):
        return resume_import.split_identity(
            ["Sam Example", header, *self.BODY], known_places=places)

    def test_both_towns_leave_the_header(self):
        ident, lines = self.redact(render.contact_line(with_show_as(BOTH)))
        self.assertNotIn("Springfield", lines[1])
        self.assertNotIn("Dover", lines[1])
        self.assertEqual((ident.city, ident.state), ("Springfield", "IL"))

    def test_a_job_in_the_second_town_keeps_its_location(self):
        _, lines = self.redact(render.contact_line(with_show_as(BOTH)),
                               resume_import.header_places(with_show_as(BOTH)))
        self.assertEqual(lines[2:], self.BODY)

    def test_spelled_out_towns_are_known_from_the_live_profile(self):
        text = "Springfield, Illinois / Dover, Delaware"
        places = resume_import.header_places(with_show_as(text))
        for header in (text, "Dover, Delaware | sam@example.com"):
            _, lines = self.redact(header, places)
            self.assertNotIn("Dover", lines[1])
            self.assertNotIn("Springfield", lines[1])

    def test_no_show_as_means_no_known_places(self):
        for p in (None, PROFILE, with_show_as(["A"])):
            self.assertEqual(resume_import.header_places(p), [])


if __name__ == "__main__":
    unittest.main()
