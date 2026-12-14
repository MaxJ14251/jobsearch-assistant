"""German pay (ADR 0043): the European number format, a symbol after the
figure, and a month's pay read as a year's. Fictional texts in the shapes
measured on German postings (Germany plan, Done-when 5)."""

import unittest

from jsa import countries, salary


class InGermany(unittest.TestCase):
    def setUp(self):
        self.addCleanup(countries.activate, countries.DEFAULT)
        countries.activate("DE")


class TestTheMeasuredShapes(InGermany):
    def test_a_year(self):
        for text, want in [
                ("60.000 € - 75.000 € brutto pro Jahr", (60000, 75000)),
                ("Gehalt: 60.000 - 75.000 € brutto", (60000, 75000)),
                ("Salary: €60,000 - €75,000", (60000, 75000)),
                ("Salary: €60.000 - €75.000", (60000, 75000)),
                ("Gehalt: €60.000", (60000, 60000)),
                ("Jahresgehalt 65.000 EUR", (65000, 65000))]:
            with self.subTest(text):
                pay = salary.extract(text)
                if want is None:
                    continue
                self.assertIsNotNone(pay)
                self.assertEqual((pay.minimum, pay.maximum, pay.period, pay.currency),
                                 (*want, "year", "EUR"))

    def test_a_dot_is_never_a_decimal_before_three_digits(self):
        pay = salary.extract("Gehalt: €60.000")
        self.assertEqual(pay.period, "year")
        self.assertEqual(pay.minimum, 60000)

    def test_a_month(self):
        for text, want in [("4.500 € brutto pro Monat", (54000, 54000)),
                           ("Gehalt: 4.000 - 5.000 € monatlich", (48000, 60000)),
                           ("Salary: €4,500 per month", (54000, 54000)),
                           # measured: the month said before the figure
                           ("Ein faires monatliches Fix-Gehalt von 3.500,00 €.", (42000, 42000)),
                           ("Gehalt: Verdiene monatlich rund 4.300 € brutto", (51600, 51600))]:
            with self.subTest(text):
                pay = salary.extract(text)
                self.assertIsNotNone(pay)
                self.assertEqual((pay.minimum, pay.maximum, pay.period), (*want, "year"))
                self.assertIn("a month's pay × 12", pay.text)

    def test_a_year_word_beside_a_month_word_is_a_year(self):
        # Red-team, 2026-12-13: these were read as twelve times the year.
        for text, want in [("Gehalt: 28.000 € jährlich, monatlich ausgezahlt", 28000),
                           ("Jahresgehalt 25.000 €, zahlbar monatlich", 25000)]:
            with self.subTest(text):
                pay = salary.extract(text)
                self.assertEqual((pay.minimum, pay.period), (want, "year"))
                self.assertNotIn("month", pay.text)

    def test_a_bonus_after_the_base_does_not_veto_it(self):
        pay = salary.extract("Gehalt: 60.000 - 75.000 € + Bonus")
        self.assertEqual((pay.minimum, pay.maximum), (60000, 75000))
        self.assertIsNone(salary.extract("Gehalt sowie virtuelle Anteile im Wert von 20.000 €"))
        self.assertIsNone(salary.extract("Every engineer has €20,000 per year to spend on tools"))

    def test_a_veto_in_the_sentence_before_does_not_count(self):
        pay = salary.extract("Wir haben 50 Mio. Nutzer. Gehalt: 70.000 €")
        self.assertEqual((pay.minimum, pay.period), (70000, "year"))
        pay = salary.extract("Monatsgehalt: 5.000 €")
        self.assertEqual((pay.minimum, pay.period), (60000, "year"))

    def test_an_english_cue_with_the_symbol_after(self):
        pay = salary.extract("Salary range 50.000€-60.000€")
        self.assertEqual((pay.minimum, pay.maximum), (50000, 60000))

    def test_an_hour(self):
        pay = salary.extract("18,50 € pro Stunde")
        self.assertEqual((pay.minimum, pay.period, pay.currency), (18, "hour", "EUR"))
        pay = salary.extract("Stundenlohn: 18,50 - 22,00 €")
        self.assertEqual((pay.minimum, pay.maximum, pay.period), (18, 22, "hour"))

    def test_not_pay(self):
        for text in ("Series B: 30 Mio. €", "Wir haben 30 Mio. € Finanzierung erhalten.",
                     "Entgeltgruppe E13 TV-L", "Bonus: 5.000 € pro Jahr",
                     "Ein Budget von 1.000 € pro Jahr für Weiterbildung",
                     "Umsatz 2025: 12.000.000 €"):
            with self.subTest(text):
                self.assertIsNone(salary.extract(text))

    def test_dollars_stay_dollars(self):
        pay = salary.extract("Salary: $150,000 USD")
        self.assertTrue(pay is None or pay.currency == "USD")


class TestOtherCountriesReadAsBefore(unittest.TestCase):
    """Every new reading is behind a pack setting only Germany sets."""

    def test_english_shapes_elsewhere(self):
        cases = {
            "US": [("Pay range: $60,000 - $75,000", (60000, 75000, "year")),
                   ("Salary: $60.000", None), ("$4,500 per month", None),
                   ("Salary: $18.50 per hour", (18, 18, "hour"))],
            "GB": [("Salary: £55,000 - £65,000 per annum", (55000, 65000, "year")),
                   ("Salary: £4,500 per month", None)],
            "IE": [("Salary: €55,000 - €65,000 per annum", (55000, 65000, "year")),
                   ("60.000 € - 75.000 € brutto pro Jahr", None),
                   ("Salary: €4,500 per month", None)],
        }
        for code, rows in cases.items():
            for text, want in rows:
                with self.subTest(code=code, text=text), countries.using(code):
                    pay = salary.extract(text)
                    got = None if pay is None else (pay.minimum, pay.maximum, pay.period)
                    if want is None:
                        self.assertTrue(got is None or got[0] != 60, got)
                        if "month" in text:
                            self.assertIsNone(got)
                    else:
                        self.assertEqual(got, want)


if __name__ == "__main__":
    unittest.main()
