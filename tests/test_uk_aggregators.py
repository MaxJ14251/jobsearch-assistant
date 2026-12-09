"""Adzuna and Reed, the UK's job aggregators (ADR 0041). No network: the
responses are fictional, in the shapes each API documents
(developer.adzuna.com, reed.co.uk/developers/jobseeker, read 2026-12-08).
Every name, figure, id and key here is made up."""

from __future__ import annotations

import copy
import os
import re
import unittest
from unittest import mock

from jsa import countries, db, discover, sources

from tests import country_fixture as fx

FAKE_ID, FAKE_KEY, FAKE_REED = "app-id-fictional-123", "app-key-fictional-456", "reed-fictional-789"


def adzuna_item(ident="4100000001", title="Backend Engineer", employer="Brightfield Bank Ltd",
                area=("UK", "London"), predicted="0", low=70000, high=90000):
    return {"id": ident, "title": title, "description": "Build payment APIs in Python.",
            "created": "2026-12-01T09:00:00Z",
            "redirect_url": f"https://www.adzuna.co.uk/jobs/land/ad/{ident}",
            "company": {"display_name": employer},
            "location": {"display_name": ", ".join(reversed(area)), "area": list(area)},
            "salary_min": low, "salary_max": high, "salary_is_predicted": predicted,
            "contract_time": "full_time", "category": {"label": "IT Jobs", "tag": "it-jobs"}}


def reed_item(ident=5500001, title="Support Engineer", employer="Example Widgets Ltd",
              town="Manchester", low=32000.0, high=38000.0):
    return {"jobId": ident, "employerId": 1, "employerName": employer, "jobTitle": title,
            "locationName": town, "minimumSalary": low, "maximumSalary": high,
            "currency": "GBP", "expirationDate": "20/01/2027", "date": "08/12/2026",
            "jobDescription": "Help customers with SQL.", "applications": 3,
            "jobUrl": f"https://www.reed.co.uk/jobs/support-engineer/{ident}"}


class FakeResponse:
    def __init__(self, status=200, data=None):
        self.status_code, self._data = status, data or {}

    def json(self):
        return self._data


class FakeClient:
    """Records each request; answers from `answers` in order."""

    def __init__(self, answers):
        self.answers, self.calls = list(answers), []

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def get(self, url, params=None, auth=None):
        self.calls.append({"url": url, "params": dict(params or {}), "auth": auth})
        answer = self.answers.pop(0) if self.answers else FakeResponse(200, {"results": []})
        if isinstance(answer, Exception):
            raise answer
        return answer


def entry(kind, **extra):
    base = {"company": kind.title(), "slug": kind, "kind": kind, "verified": True,
            "locations": ["London", "Remote (UK)"], "titles": ["Backend Engineer"],
            "radius_miles": 30}
    return {**base, **extra}


class Case(unittest.TestCase):
    def setUp(self):
        self.addCleanup(countries.activate, countries.DEFAULT)
        countries.activate("GB")
        patcher = mock.patch("jsa.sources.time.sleep")
        patcher.start()
        self.addCleanup(patcher.stop)

    def run_with(self, fetch, item, answers):
        client = FakeClient(answers)
        with mock.patch("jsa.sources._client", return_value=client):
            return fetch(item), client


class TestNoKey(Case):
    def test_skipped_without_a_key_and_nothing_is_asked(self):
        for fetch, kind, keys in ((sources.fetch_adzuna, "adzuna", {}),
                                  (sources.fetch_adzuna, "adzuna",
                                   {"app_id": FAKE_ID, "app_key": ""}),
                                  (sources.fetch_reed, "reed", {"api_key": "   "})):
            with self.subTest(kind=kind, keys=keys):
                result, client = self.run_with(fetch, entry(kind, **keys), [])
                self.assertTrue(result.ok)
                self.assertEqual(result.jobs, [])
                self.assertTrue(result.status.startswith("skipped (no "), result.status)
                self.assertEqual(client.calls, [])

    def test_discovery_reads_exactly_these_env_names(self):
        prefs = mock.Mock(locations=["London"], target_titles=["Backend Engineer"],
                          radius_miles=30.0)
        env = {"ADZUNA_APP_ID": FAKE_ID, "ADZUNA_APP_KEY": FAKE_KEY, "REED_API_KEY": FAKE_REED}
        with mock.patch.dict(os.environ, env):
            az = discover._with_context({"kind": "adzuna"}, prefs)
            rd = discover._with_context({"kind": "reed"}, prefs)
        self.assertEqual((az["app_id"], az["app_key"]), (FAKE_ID, FAKE_KEY))
        self.assertEqual(rd["api_key"], FAKE_REED)
        self.assertEqual((az["titles"], az["radius_miles"]), (["Backend Engineer"], 30.0))
        with mock.patch.dict(os.environ, {"ADZUNA_APP_ID": "", "ADZUNA_APP_KEY": "",
                                          "REED_API_KEY": ""}):
            self.assertEqual(discover._with_context({"kind": "reed"}, prefs)["api_key"], "")


class TestAdzuna(Case):
    def keyed(self, **extra):
        return entry("adzuna", app_id=FAKE_ID, app_key=FAKE_KEY, **extra)

    def test_a_posting_in_the_documented_shape(self):
        result, client = self.run_with(sources.fetch_adzuna, self.keyed(), [
            FakeResponse(200, {"results": [adzuna_item(area=("UK", "London", "East London",
                                                             "Shoreditch"))]})])
        self.assertTrue(result.ok)
        (job,) = result.jobs
        self.assertEqual(job["employer"], "Brightfield Bank Ltd")
        self.assertEqual(job["location"], "Shoreditch, UK")
        self.assertEqual((job["pay"].minimum, job["pay"].maximum, job["pay"].currency,
                          job["pay"].period), (70000, 90000, "GBP", "year"))
        self.assertEqual(job["posted_at"], "2026-12-01T09:00:00Z")
        # One search: London only ("Remote (UK)" names no town), the app's
        # key in the query as Adzuna asks, the radius in kilometres.
        (call,) = client.calls
        self.assertEqual(call["url"], sources.ADZUNA_BASE)
        self.assertEqual((call["params"]["where"], call["params"]["what"]),
                         ("London", "Backend Engineer"))
        self.assertEqual(call["params"]["distance"], 48)
        self.assertEqual((call["params"]["app_id"], call["params"]["app_key"]),
                         (FAKE_ID, FAKE_KEY))

    def test_the_app_id_is_taken_out_of_the_stored_link(self):
        # Measured live 2026-12-08: Adzuna's redirect_url carries the app id
        # as a tracking parameter; the link is stored and shown, so it goes.
        item = adzuna_item()
        item["redirect_url"] += f"?se=abc&utm_medium=api&utm_source={FAKE_ID}&v=1"
        result, _ = self.run_with(sources.fetch_adzuna, self.keyed(), [
            FakeResponse(200, {"results": [item]})])
        url = result.jobs[0]["url"]
        self.assertNotIn(FAKE_ID, url)
        self.assertEqual(url, "https://www.adzuna.co.uk/jobs/land/ad/4100000001"
                              "?se=abc&utm_medium=api&v=1")

    def test_a_predicted_salary_is_not_pay(self):
        result, _ = self.run_with(sources.fetch_adzuna, self.keyed(), [
            FakeResponse(200, {"results": [adzuna_item(predicted="1")]})])
        self.assertIsNone(result.jobs[0]["pay"])

    def test_the_key_never_reaches_a_status(self):
        url_with_key = (f"https://api.adzuna.com/v1/api/jobs/gb/search/1?"
                        f"app_id={FAKE_ID}&app_key={FAKE_KEY}")
        for answers in ([RuntimeError(f"boom at {url_with_key}")],
                        [FakeResponse(401)], [FakeResponse(500)]):
            with self.subTest(answers=answers):
                result, _ = self.run_with(sources.fetch_adzuna, self.keyed(), answers)
                self.assertFalse(result.ok)
                self.assertNotIn(FAKE_KEY, result.status)
                self.assertNotIn(FAKE_ID, result.status)

    def test_a_429_stops_the_run(self):
        result, client = self.run_with(
            sources.fetch_adzuna,
            self.keyed(locations=["London", "Leeds"], titles=["A", "B"]),
            [FakeResponse(200, {"results": [adzuna_item()]}), FakeResponse(429)])
        self.assertEqual(len(client.calls), 2)
        self.assertTrue(result.ok and result.partial)
        self.assertIn("rate limited by Adzuna", result.status)
        self.assertEqual(len(result.jobs), 1)            # what came before is kept
        # A 429 at the first request: nothing came, a failure for the streak.
        result, _ = self.run_with(sources.fetch_adzuna, self.keyed(), [FakeResponse(429)])
        self.assertFalse(result.ok)
        self.assertEqual(result.status, "rate limited by Adzuna (429)")

    def test_requests_are_capped_per_run(self):
        towns = [f"Town {n}" for n in range(5)]
        result, client = self.run_with(
            sources.fetch_adzuna, self.keyed(locations=towns, titles=["A", "B", "C"]), [])
        self.assertTrue(result.ok)
        self.assertEqual(len(client.calls), sources.AGGREGATOR_MAX_REQUESTS)


class TestReed(Case):
    def keyed(self, **extra):
        return entry("reed", api_key=FAKE_REED, **extra)

    def test_a_posting_in_the_documented_shape(self):
        result, client = self.run_with(sources.fetch_reed, self.keyed(), [
            FakeResponse(200, {"results": [reed_item()], "totalResults": 1})])
        (job,) = result.jobs
        self.assertEqual((job["employer"], job["location"]), ("Example Widgets Ltd",
                                                              "Manchester, UK"))
        self.assertEqual(job["posted_at"], "2026-12-08")
        self.assertEqual((job["pay"].minimum, job["pay"].period), (32000, "year"))
        (call,) = client.calls
        # The key is the basic-auth user name with an empty password, and
        # never in the query.
        self.assertEqual(call["auth"], (FAKE_REED, ""))
        self.assertNotIn(FAKE_REED, repr(call["params"]))
        self.assertEqual(call["params"]["postedByDirectEmployer"], "true")
        self.assertEqual(call["params"]["distanceFromLocation"], 30)

    def test_a_postcode_location_is_kept_as_its_district_and_placed(self):
        # Measured live on 2026-12-08: 90 of 100 Reed postings name the
        # employer's full postcode, and no town.
        from jsa import places
        result, _ = self.run_with(sources.fetch_reed, self.keyed(), [
            FakeResponse(200, {"results": [reed_item(town="SW1A1AA"),
                                           reed_item(ident=5500002, town="ec3a 7bx")]})])
        self.assertEqual([j["location"] for j in result.jobs], ["SW1A, UK", "EC3A, UK"])
        placed = places.parse("SW1A, UK").places
        self.assertEqual([str(p) for p in placed], ["SW1A"])
        self.assertAlmostEqual(placed[0].lat, 51.50, places=1)

    def test_a_district_is_placed_only_in_the_uk(self):
        from jsa import places
        with countries.using("CA"):
            self.assertEqual(places.parse("M5V").places, [])

    def test_pay_by_size(self):
        for low, high, want in ((14.0, 16.0, ("hour", 14)), (400.0, 500.0, None),
                                (0, 0, None)):
            with self.subTest(low=low):
                result, _ = self.run_with(sources.fetch_reed, self.keyed(), [
                    FakeResponse(200, {"results": [reed_item(low=low, high=high)]})])
                pay = result.jobs[0]["pay"]
                self.assertEqual((pay.period, pay.minimum) if pay else None, want)


class TestTheScanner(unittest.TestCase):
    def test_a_key_with_a_value_is_caught_anywhere_but_dotenv(self):
        import sys
        from pathlib import Path
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
        import scan_secrets
        for name in ("ADZUNA_APP_ID", "ADZUNA_APP_KEY", "REED_API_KEY"):
            with self.subTest(name):
                self.assertTrue([n for n, p in scan_secrets.KEY_PATTERNS
                                 if p.search(name + "=abc123")])
                self.assertFalse([n for n, p in scan_secrets.KEY_PATTERNS
                                  if p.search(name + "=")])


class TestOnlyInTheUK(unittest.TestCase):
    def test_another_country_skips_them(self):
        self.addCleanup(countries.activate, countries.DEFAULT)
        countries.activate("US")
        self.assertTrue(countries.source_is_elsewhere("adzuna"))
        self.assertTrue(countries.source_is_elsewhere("reed"))
        countries.activate("GB")
        self.assertFalse(countries.source_is_elsewhere("adzuna"))


PROFILE = {"job_search_preferences": {"country": "GB",
                                      "target_titles": ["Backend Engineer"],
                                      "locations": ["London", "Remote (UK)"]},
           "ats_keywords": {"have": ["Python", "APIs"]}}
BOARD = {"company": "Brightfield", "slug": "brightfield", "kind": "greenhouse",
         "board": "brightfield", "verified": True}
ADZUNA = {"company": "Adzuna", "slug": "adzuna", "kind": "adzuna", "verified": True,
          "careers_url": "https://www.adzuna.co.uk"}
BOARD_JOB = {"external_id": "b1", "title": "Backend Engineer",
             "location": "London, United Kingdom - Brightfield", "remote": "onsite",
             "url": "https://boards.example.test/b1",
             "description": "Build payment APIs in Python. Salary: £70,000 - £90,000 per annum."}


class TestRepeatsAgainstEmployerBoards(unittest.TestCase):
    """The same job from Adzuna and from the employer's own board is stored
    once, as the board's; another job from Adzuna is stored and credited."""

    def setUp(self):
        self.addCleanup(countries.activate, countries.DEFAULT)
        countries.activate("GB")
        self.dir, clean = fx.scratch()
        self.addCleanup(clean)
        self.db = self.dir / "t.db"
        db.init_db(self.db)
        repeat = sources._adzuna_job(adzuna_item(ident="4100000001"))
        other = sources._adzuna_job(adzuna_item(ident="4100000002", title="Backend Engineer",
                                                employer="Other Example Co",
                                                area=("UK", "Leeds")))

        def fetch(item):
            if item["kind"] == "greenhouse":
                return sources.FetchResult(True, [dict(BOARD_JOB)], "ok")
            return sources.FetchResult(True, [copy.deepcopy(repeat), copy.deepcopy(other)],
                                       "ok")

        real = db.connect
        with mock.patch("jsa.discover.load_profile", return_value=PROFILE), \
             mock.patch("jsa.discover.load_sources", return_value=[dict(BOARD), dict(ADZUNA)]), \
             mock.patch("jsa.db.upgrade", return_value=[]), \
             mock.patch("jsa.db.connect", side_effect=lambda *a, **k: real(self.db)), \
             mock.patch("jsa.sources.fetch", side_effect=fetch):
            discover.discover(min_score=0)

    def rows(self):
        con = db.connect(self.db)
        try:
            return [dict(r) for r in con.execute(
                "SELECT j.id, j.title, j.location, j.url, c.slug, s.kind FROM jobs j "
                "JOIN companies c ON c.id = j.company_id JOIN sources s ON s.id = j.source_id "
                "ORDER BY j.id")]
        finally:
            con.close()

    def test_the_repeat_is_not_stored_twice(self):
        rows = self.rows()
        self.assertEqual([(r["slug"], r["kind"]) for r in rows],
                         [("brightfield", "greenhouse"), ("other-example-co", "adzuna")])
        self.assertEqual(rows[0]["url"], "https://boards.example.test/b1")

    def test_a_different_town_is_a_different_job(self):
        con = db.connect(self.db)
        try:
            company = con.execute("SELECT id FROM companies WHERE slug = 'brightfield'"
                                  ).fetchone()[0]
            job = {"company_id": company, "source_id": -1, "title": "Backend Engineer",
                   "location": "Leeds, UK", "dedup_in": "GB"}
            self.assertIsNone(db.find_duplicate(con, job))
            self.assertIsNotNone(db.find_duplicate(con, {**job, "location": "London, UK"}))
            # Reed names a postcode district: one in central London is London.
            self.assertIsNotNone(db.find_duplicate(con, {**job, "location": "EC2A, UK"}))
            self.assertIsNone(db.find_duplicate(con, {**job, "location": "LS1, UK"}))
        finally:
            con.close()

    def test_an_adzuna_listing_is_credited_wherever_it_shows(self):
        from tests.test_web_documents import make_client
        out = self.dir / "output"
        out.mkdir()
        client, _ = make_client(self.db, out, profile=PROFILE)
        self.addCleanup(client.close)
        adzuna_id = self.rows()[1]["id"]
        credit = re.compile(r'<a class="plain credit" href="https://www.adzuna.co.uk"[^>]*'
                            r'min-width:116px;min-height:23px[^>]*>Adzuna</a>')
        matches = client.get("/?anywhere=1").text
        self.assertEqual(len(credit.findall(matches)), 1)      # the board's card has none
        self.assertRegex(client.get(f"/job/{adzuna_id}").text, credit)
        board_page = client.get(f"/job/{self.rows()[0]['id']}").text
        self.assertNotIn("adzuna.co.uk", board_page)


if __name__ == "__main__":
    unittest.main()


class TestARunThatStopsShort(unittest.TestCase):
    """What discovery keeps when an aggregator is cut short or skipped."""

    def setUp(self):
        self.addCleanup(countries.activate, countries.DEFAULT)
        countries.activate("GB")
        self.dir, clean = fx.scratch()
        self.addCleanup(clean)
        self.db = self.dir / "t.db"
        db.init_db(self.db)

    def run_once(self, result):
        real = db.connect
        with mock.patch("jsa.discover.load_profile", return_value=PROFILE), \
             mock.patch("jsa.discover.load_sources", return_value=[dict(ADZUNA)]), \
             mock.patch("jsa.db.upgrade", return_value=[]), \
             mock.patch("jsa.db.connect", side_effect=lambda *a, **k: real(self.db)), \
             mock.patch("jsa.sources.fetch", return_value=result):
            (report,) = discover.discover(min_score=0)
        return report

    def open_jobs(self):
        con = db.connect(self.db)
        try:
            return con.execute("SELECT COUNT(*) FROM jobs WHERE closed_at IS NULL").fetchone()[0]
        finally:
            con.close()

    def test_a_429_partway_keeps_what_came_and_counts_as_a_limit(self):
        job = sources._adzuna_job(adzuna_item())
        report = self.run_once(sources.FetchResult(
            True, [job], "ok, stopped after 1 of 4 searches (rate limited by Adzuna, 429)",
            partial=True))
        self.assertEqual(report.kept, 1)
        self.assertTrue(report.limited)
        self.assertTrue(discover.rate_limited(report.status))
        self.assertEqual(self.open_jobs(), 1)

    def test_nothing_is_closed_when_a_search_no_longer_lists_it(self):
        self.run_once(sources.FetchResult(True, [sources._adzuna_job(adzuna_item())], "ok"))
        # The key removed, then a run whose newest 50 no longer hold it.
        self.run_once(sources.FetchResult(True, [], "skipped (no ADZUNA_APP_ID / ...)"))
        self.run_once(sources.FetchResult(True, [], "ok"))
        self.assertEqual(self.open_jobs(), 1)

    def test_only_remote_locations_is_a_skip_not_a_failure(self):
        result = sources.fetch_adzuna(entry("adzuna", app_id=FAKE_ID, app_key=FAKE_KEY,
                                            locations=["Remote (UK)"]))
        self.assertTrue(result.ok)
        self.assertTrue(result.status.startswith("skipped (no towns"))


class TestCreditedEverywhere(TestRepeatsAgainstEmployerBoards):
    """Every other place an Adzuna listing shows: kept and in Pipeline,
    on Today, in the daily summary and in `jsa matches`."""

    CREDIT = re.compile(r'<a class="plain credit" href="https://www.adzuna.co.uk"[^>]*'
                        r'min-width:116px;min-height:23px[^>]*>Adzuna</a>')

    def setUp(self):
        super().setUp()
        self.adzuna_id = self.rows()[1]["id"]

    def client(self):
        from tests.test_web_documents import make_client
        out = self.dir / "output"
        out.mkdir(exist_ok=True)
        client, _ = make_client(self.db, out, profile=PROFILE)
        self.addCleanup(client.close)
        return client

    def keep(self, status):
        con = db.connect(self.db)
        try:
            con.execute("INSERT INTO applications (job_id, status) VALUES (?, ?)",
                        (self.adzuna_id, status))
            con.commit()
        finally:
            con.close()

    def test_kept_on_matches_and_pipeline(self):
        self.keep("saved")
        client = self.client()
        self.assertEqual(len(self.CREDIT.findall(client.get("/?anywhere=1").text)), 1)
        self.assertRegex(client.get("/pipeline").text, self.CREDIT)

    def test_closed_on_pipeline(self):
        self.keep("rejected")
        self.assertRegex(self.client().get("/pipeline").text, self.CREDIT)

    def test_today_newest(self):
        con = db.connect(self.db)
        try:                                  # a strong match, to be among the newest
            con.execute("UPDATE jobs SET match_score = 0.9 WHERE id = ?", (self.adzuna_id,))
            con.commit()
        finally:
            con.close()
        self.assertRegex(self.client().get("/today").text, self.CREDIT)

    def test_the_daily_summary_and_matches_command(self):
        import io
        from argparse import Namespace
        from contextlib import redirect_stdout
        from jsa import cli, daily
        con = db.connect(self.db)
        try:
            top = daily.summarize(con, "2000-01-01 00:00:00", profile=PROFILE)["top"]
        finally:
            con.close()
        credited = [t for t in top if t.get("credit")]
        self.assertEqual([t["job_id"] for t in credited], [self.adzuna_id])
        self.assertEqual(tuple(credited[0]["credit"]), ("Adzuna", "https://www.adzuna.co.uk"))
        real = db.connect
        out = io.StringIO()
        with mock.patch("jsa.db.connect", side_effect=lambda *a, **k: real(self.db)), \
             mock.patch("jsa.cli._profile_or_none", return_value=PROFILE), \
             redirect_stdout(out):
            cli.cmd_matches(Namespace(near=None, remote=False, track=None, search=None,
                                      per_company=3, limit=20, anywhere=True))
        self.assertIn("listing from Adzuna, https://www.adzuna.co.uk", out.getvalue())
        self.assertEqual(out.getvalue().count("listing from Adzuna"), 1)
