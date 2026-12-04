"""The daily model-call cap, checked before every call (2026-12-03).

Three bugs found on 2026-11-17, when 22 calls landed on one UTC day:
1. the day must be the owner's local calendar day, as `jsa usage` shows it;
2. the cap must be checked before each HTTP attempt, so a multi-call
   operation (a cover letter is about 3) can't run past it;
3. the fallback model's replies were cut off at 1,200 tokens, and a cut-off
   reply must fail clearly, counted, never become a draft.

HTTP is faked with httpx.MockTransport and every row goes to a temporary
tracker. Nothing here reaches a model or the real tracker; the data is
fictional.
"""

import json
import shutil
import tempfile
import threading
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

import httpx

from jsa import approvals, db, ledger, llm
from tests.test_tailor_cmd import PROFILE, fake_completion, some_bullet_ids

REAL_CONNECT = db.connect
REAL_CLIENT = httpx.Client
PST = timezone(timedelta(hours=-8))


def reply(text="ok", usage=None, finish="stop"):
    return httpx.Response(200, json={
        "choices": [{"message": {"content": text}, "finish_reason": finish}],
        **({"usage": usage} if usage else {})})


def pacific_date(stamp):
    """db.local_date on a machine set to California in November."""
    when = db._parse(stamp or "")
    return when.astimezone(PST).date() if when else None


class CapCase(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.path = self.dir / "t.db"
        db.init_db(self.path)
        previous = ledger.install(self.path)
        self.addCleanup(setattr, llm, "recorder", previous)
        self.sent = []
        for patch in (mock.patch("jsa.llm.api_key", return_value="test-key"),
                      mock.patch("jsa.llm.time.sleep"),
                      mock.patch.dict("os.environ", {ledger.CAP_ENV: ""})):
            patch.start()
            self.addCleanup(patch.stop)

    def fake(self, *responses):
        queue = list(responses)

        def handler(request):
            self.sent.append(json.loads(request.content))
            item = queue.pop(0)
            if callable(item):
                item = item()
            if isinstance(item, Exception):
                raise item
            return item
        patch = mock.patch("jsa.llm.httpx.Client",
                           side_effect=lambda **kw: REAL_CLIENT(
                               transport=httpx.MockTransport(handler), **kw))
        patch.start()
        self.addCleanup(patch.stop)

    def spend(self, count, at=None):
        for _ in range(count):
            ledger.record({"purpose": "tailor", "model": "m/one", "attempt": 1, "ok": True,
                           **({"at": at} if at else {})}, self.path)

    def rows(self):
        con = REAL_CONNECT(self.path)
        try:
            return [dict(r) for r in con.execute("SELECT * FROM model_calls ORDER BY id")]
        finally:
            con.close()


class TestTheLocalDay(CapCase):
    """Bug 1: counted by the owner's calendar day, not by UTC."""

    def at(self, stamp):
        now = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
        return (mock.patch("jsa.db.local_date", side_effect=pacific_date),
                mock.patch("jsa.ledger._now", return_value=now))

    def test_last_evenings_calls_do_not_count_this_morning(self):
        # 20 calls at 19:00 Pacific on the 16th: the same UTC day as 09:30 on the 17th.
        self.spend(20, at="2026-11-17T03:00:00Z")
        self.fake(reply("fine"))
        clock, tz = self.at("2026-11-17T17:30:00Z")
        with clock, tz:
            self.assertEqual(llm.complete("p", models=["m/one"], purpose="tailor").text, "fine")

    def test_this_evenings_call_counts_against_this_morning(self):
        # 20 calls at 01:00 Pacific on the 17th; 21:00 Pacific is the next UTC day.
        self.spend(20, at="2026-11-17T09:00:00Z")
        self.fake(reply("never sent"))
        clock, tz = self.at("2026-11-18T05:00:00Z")
        with clock, tz, self.assertRaises(llm.CallCapReached) as ctx:
            llm.complete("p", models=["m/one"], purpose="tailor")
        self.assertEqual(self.sent, [])
        self.assertIn("2026-11-17", str(ctx.exception))
        self.assertIn("20 of 20", str(ctx.exception))


class TestBeforeEveryCall(CapCase):
    """Bug 2: each HTTP attempt is checked, retries and fallbacks included."""

    def test_the_retry_that_would_go_over_is_refused(self):
        self.spend(19)
        self.fake(httpx.Response(503, text="busy"), reply("never sent"))
        with self.assertRaises(llm.CallCapReached):
            llm.complete("p", models=["m/one", "m/two"], purpose="tailor")
        self.assertEqual(len(self.sent), 1)
        self.assertEqual(len(self.rows()), 20)          # the refused one isn't a call

    def test_under_the_cap_nothing_changes(self):
        self.spend(18)
        self.fake(httpx.Response(503, text="busy"), reply("fine"))
        self.assertEqual(llm.complete("p", models=["m/one"], purpose="tailor").text, "fine")
        self.assertEqual(len(self.rows()), 20)

    def test_a_call_still_running_holds_its_place(self):
        # Two threads at 19 used: the second must not go while the first is out.
        self.spend(19)
        inside, release = threading.Event(), threading.Event()

        def slow():
            inside.set()
            release.wait(5)
            return reply("first")
        self.fake(slow, reply("second"))
        results = {}
        first = threading.Thread(target=lambda: results.update(
            a=llm.complete("p", models=["m/one"], purpose="enrich").text))
        first.start()
        self.assertTrue(inside.wait(5))
        with self.assertRaises(llm.CallCapReached):
            llm.complete("p", models=["m/one"], purpose="enrich")
        release.set()
        first.join(5)
        self.assertEqual(results, {"a": "first"})
        self.assertEqual(len(self.sent), 1)

    def test_the_cap_can_be_set_in_env(self):
        self.spend(20)
        self.fake(reply("fine"))
        with mock.patch.dict("os.environ", {ledger.CAP_ENV: "21"}):
            self.assertEqual(llm.complete("p", models=["m/one"], purpose="x").text, "fine")

    def test_jsa_usage_says_how_many_are_left_today(self):
        import io
        from contextlib import redirect_stdout

        from jsa import cli
        self.spend(7)
        out = io.StringIO()
        with mock.patch("jsa.cli.DB_PATH", self.path), \
             mock.patch("jsa.db.connect", side_effect=lambda *a, **k: REAL_CONNECT(self.path)), \
             redirect_stdout(out):
            cli.main(["usage", "--days", "1"])
        self.assertIn("7 of 20", out.getvalue())


class DraftCase(CapCase):
    def setUp(self):
        super().setUp()
        con = REAL_CONNECT(self.path)
        con.execute("INSERT INTO companies (id,name,slug) VALUES (1,'Acme','acme')")
        con.execute("INSERT INTO jobs (id,company_id,title,url,description,track) "
                    "VALUES (1,1,'Support Engineer','https://acme.test/1',?,'engineering')",
                    ("We want Python and customer-facing skills.",))
        approvals.save_application(con, 1)
        con.commit()
        con.close()
        patch = mock.patch("jsa.render.OUTPUT_DIR", self.dir / "output")
        patch.start()
        self.addCleanup(patch.stop)

    def draft(self, kind):
        from jsa.drafting import draft_document
        con = REAL_CONNECT(self.path)
        try:
            return draft_document(con, 1, kind, force=False, profile=PROFILE)
        finally:
            con.close()

    def documents(self):
        con = REAL_CONNECT(self.path)
        try:
            return (con.execute("SELECT COUNT(*) FROM documents").fetchone()[0],
                    con.execute("SELECT COUNT(*) FROM approvals").fetchone()[0])
        finally:
            con.close()

    def tailored(self, **kw):
        return reply(json.dumps(fake_completion(some_bullet_ids(PROFILE))[0]), **kw)


class TestALetterStopsAtTheCap(DraftCase):
    def test_the_letter_call_that_would_go_over_leaves_no_draft(self):
        # 19 used: the resume half (call 20) goes; the letter's call (21) is
        # refused, so no composed stand-in is recorded as a finished letter.
        self.spend(19)
        self.fake(self.tailored(), reply("never sent"))
        with self.assertRaises(llm.CallCapReached):
            self.draft("cover_letter")
        self.assertEqual(len(self.sent), 1)
        self.assertEqual(self.documents(), (0, 0))
        self.assertFalse(list((self.dir / "output").rglob("*.docx")))

    def test_a_resume_already_done_stays_done(self):
        self.spend(19)
        self.fake(self.tailored())
        self.assertEqual(self.draft("resume").version, 1)
        with self.assertRaises(llm.CallCapReached):
            from jsa.drafting import draft_document
            con = REAL_CONNECT(self.path)
            try:
                draft_document(con, 1, "cover_letter", force=False, profile=PROFILE)
            finally:
                con.close()
        self.assertEqual(self.documents(), (1, 1))


class TestTheFallbackModel(CapCase):
    """Bug 3: room for the fallback's reply, and a cut-off reply fails."""

    def test_the_fallback_gets_room_for_its_reply(self):
        self.fake(httpx.Response(404, text="gone"), reply('{"a": 1}'))
        llm.complete_json("p", models=["m/one", "m/two"], max_tokens=1200,
                          purpose="tailor", attempts=1)
        self.assertEqual(self.sent[0]["max_tokens"], 1200)
        self.assertGreaterEqual(self.sent[1]["max_tokens"], llm.FALLBACK_MIN_TOKENS)
        self.assertGreaterEqual(llm.FALLBACK_MIN_TOKENS, 3 * 1200)

    def test_a_reply_stopped_for_length_is_a_counted_failure(self):
        self.fake(reply('{"summary": "x", "bullets": [{"id": "b1", "text": "y"}, {"id"',
                        finish="length"))
        with self.assertRaises(llm.ResponseTruncated) as ctx:
            llm.complete_json("p", models=["m/one"], purpose="tailor", attempts=2)
        self.assertIn("cut off", str(ctx.exception))
        self.assertEqual(len(self.sent), 1)            # not re-rolled
        self.assertEqual([(r["ok"], r["error_kind"]) for r in self.rows()],
                         [(0, "truncated")])

    def test_a_reply_that_used_every_token_is_cut_off_too(self):
        # 2026-11-17: both fallback replies reported exactly 1,200 of 1,200.
        self.fake(reply('{"bullets": [{"id": "b1", "text": "y"}',
                        usage={"prompt_tokens": 5, "completion_tokens": 1200,
                               "total_tokens": 1205}, finish=None))
        with self.assertRaises(llm.ResponseTruncated):
            llm.complete("p", models=["m/one"], max_tokens=1200, purpose="tailor")
        self.assertEqual(self.rows()[0]["completion_tokens"], 1200)


class TestACutOffResumeIsNotADraft(DraftCase):
    def test_a_reply_without_its_bullets_drafts_nothing(self):
        # A reply that parses but holds no bullet list (cut off with no stop
        # reason, or an echoed fragment) used to become a draft of every source
        # bullet unchanged: a silent bad draft.
        self.fake(reply('{"summary": "A summary."}', finish=None))
        with self.assertRaises(llm.LLMError) as ctx:
            self.draft("resume")
        self.assertIn("bullet", str(ctx.exception))
        self.assertEqual(self.documents(), (0, 0))
        self.assertEqual(len(self.rows()), 1)


if __name__ == "__main__":
    unittest.main()
