"""`countries.using()` is per thread (country switch plan, step 1).

The web app serves sync routes on a thread pool and the setup page runs
discovery in a thread of its own, so a `using("CA")` in one request must not
flip units, labels or the map in another. `activate()` stays process-wide:
it is what loading the live profile does.
"""

import threading
import unittest

from jsa import countries
from jsa.countries import ca, us


class TestUsingPerThread(unittest.TestCase):
    def setUp(self):
        self.addCleanup(countries.activate, countries.DEFAULT)

    def test_another_thread_keeps_the_working_country(self):
        inside = threading.Event()
        read = threading.Event()
        seen = {}

        def other():
            with countries.using("CA"):
                seen["inside"] = countries.active().CODE
                inside.set()
                read.wait(5)

        worker = threading.Thread(target=other)
        worker.start()
        try:
            self.assertTrue(inside.wait(5))
            seen["main"] = countries.active().CODE
        finally:
            read.set()
            worker.join(5)
        self.assertEqual(seen, {"inside": "CA", "main": "US"})
        self.assertIs(countries.active(), us)

    def test_using_nests_and_puts_back(self):
        with countries.using("CA") as pack:
            self.assertIs(pack, ca)
            with countries.using("US"):
                self.assertIs(countries.active(), us)
            self.assertIs(countries.active(), ca)
        self.assertIs(countries.active(), us)

    def test_activate_stays_process_wide(self):
        countries.activate("CA")
        seen = {}
        worker = threading.Thread(target=lambda: seen.update(code=countries.active().CODE))
        worker.start()
        worker.join(5)
        self.assertEqual(seen, {"code": "CA"})

    def test_using_puts_back_after_an_error(self):
        with self.assertRaises(ValueError):
            with countries.using("CA"):
                raise ValueError
        self.assertIs(countries.active(), us)

    def test_an_unknown_code_raises_before_anything_changes(self):
        with self.assertRaises(KeyError):
            with countries.using("GB"):
                pass
        self.assertIs(countries.active(), us)


if __name__ == "__main__":
    unittest.main()
