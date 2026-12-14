"""QA for the Ireland pack (ADR 0043): the resume import's privacy guard on
Irish phone numbers. Every value here is fictional (555 numbers)."""

from __future__ import annotations

import unittest

from jsa import countries
from jsa.resume_import import split_identity


class TestIrishPhonesNeverReachThePrompt(unittest.TestCase):
    def _redacted(self, line: str) -> str:
        with countries.using("IE"):
            _, lines = split_identity(["Aoife Example", line, "Experience"])
        return lines[1]

    def test_shapes_an_irish_contact_line_takes(self):
        for line in ("Phone: +353 87 555 0142",
                     "Phone: +353 87 555 0142.",     # a sentence's full stop
                     "Tel: 01 555 0142.",
                     "+353-87-555-0142",             # hyphens after the code
                     "+353-1-555-0142"):
            with self.subTest(line):
                out = self._redacted(line)
                self.assertNotIn("555", out, out)

    def test_a_date_span_is_still_kept(self):
        self.assertIn("01.02.2023", self._redacted("Analyst 01.02.2023-03.04.2024"))


if __name__ == "__main__":
    unittest.main()
