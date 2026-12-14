"""Dutch pay (ADR 0045): the European number format, the whole amount
"4.000,-", the code before the figure, and a month's pay read as a year's.
Fictional texts in the shapes measured on Dutch postings (Netherlands plan,
Done-when 5)."""

import unittest

from jsa import countries, salary


class InTheNetherlands(unittest.TestCase):
    def setUp(self):
        self.addCleanup(countries.activate, countries.DEFAULT)
        countries.activate("NL")

    def read(self, text):
        pay = salary.extract(text)
        return None if pay is None else (pay.minimum, pay.maximum, pay.period, pay.currency)


class TestThePlansShapes(InTheNetherlands):
    def test_a_month_is_a_year_and_says_so(self):
        for text, want in [("€ 4.000 - € 5.500 bruto per maand", (48000, 66000)),
                           ("€4.000,- per maand", (48000, 48000)),
                           ("Salaris: €3.500 tot €4.500 per maand", (42000, 54000)),
                           ("Salaris €4.000,- bruto per maand + 8% vakantiegeld",
                            (48000, 48000))]:
            with self.subTest(text):
                self.assertEqual(self.read(text), (*want, "year", "EUR"))
                self.assertIn("a month's pay × 12", salary.extract(text).text)

    def test_a_year(self):
        for text, want in [("€60.000 - €75.000 per jaar", (60000, 75000)),
                           ("Salary: €60,000 - €75,000", (60000, 75000)),
                           ("Salaris tussen €38.000 en €45.000 bruto per jaar", (38000, 45000)),
                           # measured: the code before the figure
                           ("Salary range: Between EUR 84.000 and 99.000 gross per year "
                            "incl 8% holiday allowance", (84000, 99000)),
                           ("Base Salary Range (Annual) EUR 60,000 - EUR 70,000",
                            (60000, 70000)),
                           ("pay range EUR 70,000 to 90,000", (70000, 90000))]:
            with self.subTest(text):
                self.assertEqual(self.read(text), (*want, "year", "EUR"))
        self.assertNotIn("month", salary.extract("€60.000 - €75.000 per jaar").text)

    def test_a_range_needs_a_cue(self):
        # As in every pack: two figures alone are not read as pay.
        self.assertIsNone(salary.extract("€60,000 - €75,000"))

    def test_an_hour(self):
        self.assertEqual(self.read("€ 18,50 per uur"), (18, 18, "hour", "EUR"))
        self.assertEqual(self.read("Met een uurloon van €15,89 per uur"),
                         (16, 16, "hour", "EUR"))

    def test_not_pay(self):
        for text in ("8% vakantiegeld", "€ 500 reiskostenvergoeding",
                     "Je krijgt € 500 reiskostenvergoeding per maand",
                     "€50 Alleo-budget per maand", "Reiskostenvergoeding van €0,23 per km",
                     "backed by €43M in total funding", "Over €1,000 per year to use however",
                     "€550 monthly internship allowance"):
            with self.subTest(text):
                self.assertIsNone(salary.extract(text))


class TestGermanyReadsAsBefore(unittest.TestCase):
    """Germany's measured cases still read as before; the code before the
    figure is read in Germany too (both set MIXED_DECIMALS)."""

    def test_german_cases(self):
        with countries.using("DE"):
            for text, want in [("60.000 € - 75.000 € brutto pro Jahr", (60000, 75000, "year")),
                               ("4.500 € brutto pro Monat", (54000, 54000, "year")),
                               ("Jahresgehalt 25.000 €, zahlbar monatlich",
                                (25000, 25000, "year")),
                               ("Gehalt: 60.000 - 75.000 € + Bonus", (60000, 75000, "year")),
                               ("Salary: EUR 60.000 - 70.000", (60000, 70000, "year")),
                               # newly read in Germany too (ADR 0045): the code
                               # before a single figure, "bis" between two, and
                               # an hour or month word after a single figure
                               ("Gehalt: EUR 65.000", (65000, 65000, "year")),
                               ("Gehalt € 4000 bis € 5000 monatlich", (48000, 60000, "year")),
                               ("Gehalt: €4.500 pro Monat", (54000, 54000, "year")),
                               ("Stundenlohn €18,50 pro Stunde", (18, 18, "hour")),
                               ("pay range EUR 70,000 to 90,000", (70000, 90000, "year")),
                               ("€4.000,- per maand", None)]:
                with self.subTest(text):
                    pay = salary.extract(text)
                    got = None if pay is None else (pay.minimum, pay.maximum, pay.period)
                    self.assertEqual(got, want)

    def test_english_packs_do_not_read_the_dutch_shapes(self):
        for code in ("US", "CA", "GB", "IE"):
            for text in ("€4.000,- per maand", "Salaris tussen €38.000 en €45.000 bruto per jaar",
                         "Salary: EUR 60.000 - 70.000"):
                with self.subTest(code=code, text=text), countries.using(code):
                    pay = salary.extract(text)
                    self.assertTrue(pay is None or "month" not in pay.text, pay)
                    self.assertTrue(pay is None or pay.minimum != 4, pay)


if __name__ == "__main__":
    unittest.main()
