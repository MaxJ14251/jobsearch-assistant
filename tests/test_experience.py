"""Twenty Questions: the bank, the windows, the choice of question, the pages
and `jsa demo`. Every posting and person here is fictional."""

import json
import re
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import yaml

from jsa import config, db, demo
from jsa import experience as xp

BASE = "http://127.0.0.1:8765"
PROFILE = {
    "experience": [{"id": "exp_a", "company": "Northwind", "title": "Clerk", "start": "2020-01",
                    "bullets": [{"id": "b_a", "text": "Filed forms.", "tags": ["forms"]}]}],
    "skills": {"tools": ["Excel"], "unverified_candidates": ["Jira"]},
    "ats_keywords": {"have": ["Excel"], "aspirational_do_not_claim": ["Zendesk"]},
    "education": [{"credential": "Coursework completed (degree not conferred)"}],
}


def entry(**kw):
    e = {"id": "exp_x", "ask": "done x", "short": "Did x", "prompts": ["Where?"], "tags": ["x"],
         "spark": 2, "any": [r"\bdo x\b"], "names": [], "not": []}
    e.update(kw)
    return e


def make_bank(*entries):
    return {e["id"]: xp.Experience(
        e["id"], e["ask"], e["short"], tuple(e["prompts"]), tuple(e["tags"]), e["spark"],
        tuple(e["names"]), tuple(re.compile(p, re.I) for p in e["any"]),
        tuple(re.compile(p, re.I) for p in e["not"]), (), e.get("like", "")) for e in entries}


def job(jid, *wants, company="Acme Test", score=0.8, title="Clerk"):
    return {"id": jid, "company": company, "title": title, "location": "Remote (US)",
            "score": score,
            "description": "We sell lamps.\n\nWhat you'll do\n- Help out\n\nRequirements\n"
                           + "\n".join("- " + w for w in wants)}


class WithBank(unittest.TestCase):
    ENTRIES = (entry(), entry(id="exp_y", ask="done y", short="Did y", tags=["y"], any=[r"\bdo y\b"]),
               entry(id="exp_ticket", ask="used Zendesk", short="Used Zendesk", names=["Zendesk"],
                     tags=["tool"], any=[r"\bzendesk\b"]),
               entry(id="exp_excel", ask="used Excel", short="Used Excel", names=["Excel"],
                     tags=["tool"], any=[r"\bexcel\b"]),
               entry(id="exp_jira", ask="used Jira", short="Used Jira", names=["Jira"],
                     tags=["tool"], any=[r"\bjira\b"]),
               entry(id="exp_macro", ask="written an Excel macro", short="Wrote a macro",
                     names=["Excel"], tags=["tool"], any=[r"\bmacros?\b"]),
               entry(id="exp_suite", ask="done accounts in SAP, Oracle or NetSuite", short="Did accounts",
                     names=["SAP", "Oracle", "NetSuite"], tags=["tool"], any=[r"\bnetsuite\b"]))

    def setUp(self):
        self.bank = make_bank(*self.ENTRIES)
        patch = mock.patch.object(xp, "bank", return_value=self.bank)
        patch.start()
        self.addCleanup(patch.stop)
        for cached in (xp._SENTENCES.clear, xp._filter.cache_clear, xp._known.cache_clear):
            cached()
            self.addCleanup(cached)

    def one(self, sentence, profile=PROFILE, **answers):
        city = xp.build([job(1, sentence)], profile)
        self.assertEqual(len(city.windows), 1, city.windows)
        return xp.light(city, 0, {f"exp_{k}": v for k, v in answers.items()})


class TestLight(WithBank):
    def test_a_yes_lights_a_plain_line(self):
        self.assertEqual(self.one("You can do x well"), xp.DARK)
        self.assertEqual(self.one("You can do x well", x="yes"), xp.LIT)
        self.assertEqual(self.one("You can do x well", x="no"), xp.DARK)

    def test_a_little_is_never_more_than_half(self):
        self.assertEqual(self.one("You can do x well", x="little"), xp.HALF)
        self.assertEqual(self.one("You can do x and do y", x="yes", y="little"), xp.HALF)

    def test_two_asks_need_two_answers(self):
        self.assertEqual(self.one("You can do x and do y", x="yes"), xp.HALF)
        self.assertEqual(self.one("You can do x and do y", x="yes", y="no"), xp.HALF)
        self.assertEqual(self.one("You can do x and do y", x="yes", y="yes"), xp.LIT)

    def test_years_degrees_licences_and_clearances_stay_half(self):
        for line in ("3+ years where you do x", "Two to four years of roles that do x",
                     "Bachelor's degree and able to do x", "A valid driver's license and can do x",
                     "Certified to do x", "Active security clearance, able to do x"):
            self.assertEqual(self.one(line, x="yes"), xp.HALF, line)

    def test_an_unanswered_product_keeps_a_line_half(self):
        self.assertEqual(self.one("Able to do x in Workfront", x="yes"), xp.HALF)
        self.assertEqual(self.one("Able to do x in tools such as Workfront", x="yes"), xp.LIT)
        self.assertEqual(self.one("Able to do x (Workfront, Asana or similar)", x="yes"), xp.LIT)

    def test_more_than_was_answered_stays_half(self):
        """Wordings the honesty and bug reviews found fully lit (2026-12-30)."""
        for line in (
                "A year or more where you do x", "You've spent at least a year in roles that do x",
                "Several years in roles that do x", "Two (2) years where you do x",
                "A minimum of eleven years: do x", "At least a decade where you do x",
                "College graduate who can do x", "Registered nurse who can do x", "BA and can do x",
                "Holds a permit and can do x", "Can do x for a team of 10", "Can do x at 60 words per minute",
                "Can do x with budgets of $900", "Can do x up to 50% of the time",
                "Expert who can do x", "Can do x, recruit and interview", "Recruit and do x",
                "Can do x in workday and marketo", "Must speak spanish and do x",
                "Marketo user who can do x"):
            self.assertEqual(self.one(line, x="yes"), xp.HALF, line)

    def test_what_is_not_a_condition(self):
        for line in ("Can do x with a high degree of accuracy", "Can do x at 7:45 am", "Can do x on Windows 11",
                     "Can do x 24/7", "Can do x on the clearance rack", "Able to do x comfortably and calmly"):
            self.assertFalse(xp.conditions(line), line)

    def test_not_required_asks_for_nothing(self):
        for line in ("Being able to do x is not required", "No need to do x: no experience necessary",
                     "We'll teach you to do x"):
            self.assertEqual(self.one(line, x="yes"), xp.DARK, line)

    def test_a_no_stands_whatever_the_profile_names(self):
        self.assertEqual(self.one("Has written Excel macros"), xp.HALF)
        self.assertEqual(self.one("Has written Excel macros", macro="no", excel="yes"), xp.HALF)

    def test_a_yes_to_one_of_several_products_vouches_for_none_of_them(self):
        self.assertEqual(self.one("Familiar with NetSuite", suite="yes"), xp.HALF)

    def test_every_half_lit_line_says_why(self):
        for line, answers in (("Can do x in Workfront", {"exp_x": "yes"}), ("do x and do y", {"exp_x": "yes"}),
                              ("do x", {"exp_x": "little"}), ("do x, recruit", {"exp_x": "yes"}),
                              ("3 years where you do x", {"exp_x": "yes"})):
            city = xp.build([job(1, line)], PROFILE)
            state, still = xp.reading(city, 0, answers)
            self.assertEqual(state, xp.HALF, line)
            self.assertTrue(still, line)

    def test_a_term_in_the_profile_lights_it_before_any_answer(self):
        self.assertEqual(self.one("Comfortable in Excel"), xp.HALF)
        self.assertEqual(self.one("Comfortable in Excel", excel="yes"), xp.LIT)
        self.assertEqual(self.one("5 years of Excel", excel="yes"), xp.HALF)

    def test_do_not_claim_terms_are_never_asked_about_or_fully_lit(self):
        city = xp.build([job(1, "Has used Zendesk", "Can do x in Zendesk", "Can do x")], PROFILE)
        self.assertIn("exp_ticket", city.barred)
        q = xp.next_question(city, {}, [])
        self.assertEqual((q["id"], q["quote"]), ("exp_x", "Can do x"))
        for value in ("Zendesk", ["Zendesk", None, {}]):
            odd = xp.build([job(1, "Has used Zendesk")], {"ats_keywords": {"aspirational_do_not_claim": value}})
            self.assertIsNone(xp.next_question(odd, {}, []), value)
        self.assertEqual(xp.light(city, 1, {"exp_x": "yes", "exp_ticket": "yes"}), xp.HALF)

    def test_an_unverified_skill_is_worth_asking_about(self):
        city = xp.build([job(1, "Has used Jira daily")], PROFILE)
        self.assertEqual(xp.next_question(city, {}, [])["id"], "exp_jira")

    def test_a_bullet_pasted_into_the_profile_is_held(self):
        prof = json.loads(json.dumps(PROFILE))
        prof["experience"][0]["bullets"].append({"id": xp.bullet_id("exp_x"), "text": "Ran it."})
        city = xp.build([job(1, "You can do x")], prof)
        self.assertEqual(xp.light(city, 0, {}), xp.LIT)
        self.assertIsNone(xp.next_question(city, {}, []))

    def test_no_profile_at_all_still_works(self):
        for prof in (None, {}, {"experience": "junk", "skills": ["junk"]},
                     {"ats_keywords": ["x"]}, {"ats_keywords": {"aspirational_do_not_claim": 5}}):
            city = xp.build([job(1, "You can do x")], prof)
            self.assertEqual(xp.lights(city, {"exp_x": "yes"}), [xp.LIT], prof)


class TestChoosing(WithBank):
    def test_the_question_that_would_light_the_most_comes_first(self):
        city = xp.build([job(1, "do x"), job(2, "do y"), job(3, "do y")], PROFILE)
        first = xp.next_question(city, {}, [])
        self.assertEqual((first["id"], first["jobs"]), ("exp_y", 2))
        self.assertEqual(xp.next_question(city, {"exp_y": "yes"}, ["exp_y"])["id"], "exp_x")

    def test_never_asked_twice_even_when_skipped(self):
        city = xp.build([job(1, "do x")], PROFILE)
        self.assertIsNone(xp.next_question(city, {}, ["exp_x"]))

    def test_two_of_a_kind_do_not_share_a_round_while_there_is_another(self):
        with mock.patch.object(xp, "bank", return_value=make_bank(
                entry(like="g"), entry(id="exp_y", any=[r"do y"], tags=["y"], like="g"),
                entry(id="exp_z", any=[r"do z"], tags=["z"]))):
            xp._filter.cache_clear()
            city = xp.build([job(1, "do x"), job(2, "do y"), job(3, "do y"), job(4, "do z")], PROFILE)
            self.assertEqual(xp.next_question(city, {"exp_x": "yes"}, ["exp_x"])["id"], "exp_z")

    def test_the_quote_is_a_real_line_and_prefers_a_plain_one(self):
        city = xp.build([job(1, "3 years where you do x and do y", score=0.9),
                         job(2, "Happy to do x when the lamp stock runs low", score=0.5)], PROFILE)
        q = xp.question(city, "exp_x")
        self.assertEqual(q["quote"], "Happy to do x when the lamp stock runs low")

    def test_one_employer_cannot_be_the_whole_city(self):
        con = db.connect(self.tracker(30))
        self.addCleanup(con.close)
        self.assertEqual(len(xp.open_jobs(con)), xp.PER_COMPANY)

    def tracker(self, n):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        path = Path(tmp.name) / "t.db"
        db.init_db(path)
        con = db.connect(path)
        con.execute("INSERT INTO companies (id,name,slug) VALUES (1,'Acme Test','acme')")
        for i in range(n):
            con.execute("INSERT INTO jobs (id,company_id,title,url,description,match_score,dedup_key) "
                        "VALUES (?,1,?,'https://x.example',?,0.7,?)",
                        (i + 1, f"Clerk {i}", job(1, "do x")["description"], f"k{i}"))
        con.commit()
        con.close()
        return path


class TestAnswers(WithBank):
    def setUp(self):
        super().setUp()
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        db.init_db(Path(tmp.name) / "t.db")
        self.con = db.connect(Path(tmp.name) / "t.db")
        self.addCleanup(self.con.close)

    def test_answer_change_undo_and_reset_keep_every_row(self):
        xp.record(self.con, "exp_x", "yes")
        xp.record(self.con, "exp_x", "no")
        xp.record(self.con, "exp_y", "skip")
        self.assertEqual(xp.as_map(xp.stored(self.con)), {"exp_x": "no"})
        self.assertEqual(xp.undo(self.con), "exp_y")
        xp.reset(self.con)
        self.assertEqual(xp.stored(self.con), [])
        self.assertIsNone(xp.undo(self.con))
        self.assertEqual(self.con.execute("SELECT COUNT(*) FROM experience_answers").fetchone()[0], 3)

    def test_a_sentence_survives_a_changed_answer_and_its_undo(self):
        xp.record(self.con, "exp_x", "yes")
        self.assertTrue(xp.keep_story(self.con, "exp_x", "I did it.", "exp_a"))
        xp.record(self.con, "exp_x", "yes")
        self.assertEqual(xp.stored(self.con)[0]["story"], "I did it.")
        xp.record(self.con, "exp_x", "no")
        xp.undo(self.con)
        got = xp.stored(self.con)
        self.assertEqual([(g["answer"], g["story"]) for g in got], [("yes", "I did it.")])
        xp.undo(self.con)
        self.assertFalse(xp.keep_story(self.con, "exp_x", "Lost?", ""))

    def test_bad_input_is_refused(self):
        for x, a in (("exp_nope", "yes"), ("exp_x", "maybe"), ("", "")):
            with self.assertRaises(ValueError):
                xp.record(self.con, x, a)

    def test_a_story_is_kept_only_for_something_remembered(self):
        xp.record(self.con, "exp_x", "no")
        xp.keep_story(self.con, "exp_x", "I did it.", "")
        self.assertIsNone(xp.stored(self.con)[0]["story"])
        xp.record(self.con, "exp_x", "yes")
        xp.keep_story(self.con, "exp_x", "  I did\n it. ", "exp_a")
        self.assertEqual(xp.stored(self.con)[0]["story"], "I did it.")

    def test_the_yaml_is_a_valid_bullet_with_their_words_untouched(self):
        story = 'I said: "no # really", then fixed 3 — all of them.'
        got = yaml.safe_load(xp.as_yaml("exp_x", story))
        self.assertEqual(got, [{"id": "b_x", "strength": 2, "text": story, "tags": ["x"]}])

    def test_a_story_that_claims_a_degree_or_a_barred_tool_is_flagged(self):
        claims, tips = xp.check_story("I have a bachelor's degree and used Zendesk daily.", PROFILE)
        self.assertIn("degree", " ".join(claims))
        self.assertIn("Zendesk", " ".join(claims))
        self.assertIn("no number", " ".join(tips))
        self.assertIn("Which part was yours", " ".join(xp.check_story("We moved 3 offices.", PROFILE)[1]))
        self.assertEqual(xp.check_story("I moved 3 offices over one weekend.", PROFILE), ([], []))
        for junk in (None, {"education": "BS"}, {"experience": "x"}):
            xp.check_story("I moved 3 offices.", junk)


class TestTheRealBank(unittest.TestCase):
    """The shipped questions. Each carries its own examples in the file."""

    @classmethod
    def setUpClass(cls):
        cls.raw = [e for name in xp.BANK_FILES for e in
                   yaml.safe_load((config.RESOURCES / name).read_text(encoding="utf-8"))]

    def test_every_entry_matches_what_it_says_it_does(self):
        bank = xp.bank()
        self.assertGreater(len(bank), 150)
        for e in self.raw:
            got = bank[e["id"]]
            for line in e["hits"]:
                self.assertTrue(got.asked_by(line), (e["id"], line))
            for line in e["misses"]:
                self.assertFalse(got.asked_by(line), (e["id"], line))

    def test_the_shortcut_finds_exactly_what_trying_every_pattern_finds(self):
        from jsa.listing import coverage
        lines = [r.text for p in demo.postings()[::4] for r in coverage(p["description"], ["\0"])]
        lines += [x for e in self.raw for x in e["hits"] + e["misses"]]
        xp._SENTENCES.clear()
        for line in lines:
            self.assertEqual(xp._asks(line), tuple(e.id for e in xp.bank().values()
                                                   if e.asked_by(line)), line)
        self.assertLess(len(xp._filter()[1]), 30)

    def test_a_yes_vouches_only_for_names_in_the_question(self):
        for e in xp.bank().values():
            for name in e.names:
                self.assertIn(name.lower(), e.ask.lower(), e.id)

    def test_shape_and_wording(self):
        for e in self.raw:
            self.assertRegex(e["id"], r"^exp_[a-z0-9_]+$")
            self.assertLessEqual(len(e["ask"].split()), 16, e["ask"])
            self.assertFalse(e["ask"].endswith(("?", ".")), e["ask"])
            self.assertIn(e["spark"], (1, 2, 3))
            self.assertTrue(e["prompts"] and e["tags"], e["id"])

    def test_nothing_asks_about_degrees_licences_or_protected_things(self):
        barred = re.compile(r"\b(degree|diploma|licen[cs]e|certif\w+|clearance|age|pregnan\w*|"
                            r"disab\w*|religio\w*|married|child(ren)? of your own|visa|citizen\w*)\b", re.I)
        for e in self.raw:
            if e["id"] != "exp_accessible_design":      # making a page usable, not about the person
                self.assertIsNone(barred.search(e["ask"]), e["ask"])

    def test_no_pattern_is_slow_on_a_long_line(self):
        import time
        text = ("experience with a and the of customers data tools " * 13)[:600]
        for e in xp.bank().values():
            start = time.perf_counter()
            e.asked_by(text)
            self.assertLess(time.perf_counter() - start, 0.25, e.id)

    def test_no_pattern_splits_a_word_two_ways(self):
        """A hyphen in both the word and the gap makes a row of dashes take
        for ever: "[\\w-]+\\W+" repeated. The gap must leave the hyphen out."""
        for e in xp.bank().values():
            for p in e.any + e.nots:
                self.assertNotRegex(p.pattern, r"\[\\w-\]\+\\W|\\W\+\[\\w-\]\+\)", e.id)

    def test_rows_of_punctuation_are_read_quickly(self):
        import time
        rows = ["-" * 60, "1-" * 120, " - " * 80, "a-" * 120, "/" * 60, "." * 60, "a/" * 120]
        for e, entry in zip(xp.bank().values(), self.raw):
            self.assertEqual(e.id, entry["id"])
            words = entry["hits"][0].split()
            for row in rows:
                for cut in (1, len(words)):
                    line = " ".join([*words[:cut], row, *words[cut:], "!"])
                    start = time.perf_counter()
                    e.asked_by(line)
                    self.assertLess(time.perf_counter() - start, 0.25, (e.id, row[:6]))


class TestPagesOnTheDemo(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from fastapi.testclient import TestClient
        from jsa import web
        cls.tmp = tempfile.TemporaryDirectory()
        home = Path(cls.tmp.name)
        cls.count = demo.make_home(home)
        cls.db = home / "jobsearch.db"
        cls.profile = yaml.safe_load((home / "profile" / "master_profile.yaml").read_text("utf-8"))
        cls.app = web.create_app(db_path=cls.db, output_dir=home / "output",
                                 profile_loader=lambda: cls.profile)
        cls.client = TestClient(cls.app, base_url=BASE)

    @classmethod
    def tearDownClass(cls):
        cls.client.close()
        cls.tmp.cleanup()

    def setUp(self):
        self.post("/questions/reset")

    def post(self, path, headers=None, **form):
        return self.client.post(path, data={"csrf": self.app.state.csrf_token, **form},
                                headers=headers or {}, follow_redirects=False)

    def data(self):
        html = self.client.get("/questions").text
        return json.loads(re.search(r'id="data">(.*?)</script>', html, re.S).group(1))

    def test_a_tracker_without_the_table_still_opens(self):
        con = sqlite3.connect(":memory:")
        self.addCleanup(con.close)
        self.assertEqual(xp.stored(con), [])

    def test_two_tabs_answering_at_once_is_not_an_error(self):
        from unittest import mock
        token = re.search(r'name="csrf" value="([^"]+)"', self.client.get("/questions").text)[1]
        q = json.loads(re.search(r'"question":\s*(\{.*?\})', self.client.get("/questions").text)[1])["id"]
        with mock.patch.object(xp, "record", side_effect=sqlite3.IntegrityError("UNIQUE")):
            r = self.client.post("/questions/answer", data={"csrf": token, "experience": q, "answer": "yes"},
                                 headers={"accept": "application/json", "origin": BASE})
        self.assertEqual((r.status_code, r.json()), (200, {"reload": True}))

    def test_the_picture_and_the_counts_agree(self):
        d = self.data()
        self.assertGreater(len(d["jobs"]), 150)
        self.assertEqual(len(d["of"]), len(d["now"]))
        self.assertEqual(d["tally"]["windows"], len(d["now"]))
        t = d["tally"]
        self.assertEqual(t["now"], sum(c != "0" for c in d["now"]))
        self.assertEqual(t["pale"] + t["gained"] + t["windows"] - t["now"], t["windows"])
        self.assertLess(d["tally"]["before"] / d["tally"]["windows"], 0.3)

    def test_a_yes_lights_windows_and_changes_nothing_else(self):
        def rest():
            con = db.connect(self.db)
            try:
                return [tuple(r) for t in ("jobs", "applications", "application_events", "documents",
                                           "approvals") for r in con.execute(f"SELECT * FROM {t}")]
            finally:
                con.close()
        before, profile = rest(), json.dumps(self.profile, default=str)
        d = self.data()
        q = d["question"]
        r = self.post("/questions/answer", {"accept": "application/json"},
                      experience=q["id"], answer="yes", key=d["key"]).json()
        self.assertGreater(r["reveal"]["changed"], 0)
        self.assertEqual(r["tally"]["gained"], r["reveal"]["changed"])
        self.assertNotEqual(r["question"]["id"], q["id"])
        self.assertEqual(rest(), before)
        self.assertEqual(json.dumps(self.profile, default=str), profile)

    def test_a_page_from_before_the_postings_changed_is_told_to_reload(self):
        q = self.data()["question"]
        r = self.post("/questions/answer", {"accept": "application/json"},
                      experience=q["id"], answer="yes", key="old").json()
        self.assertEqual(r, {"reload": True})
        self.assertEqual(self.data()["count"], 1, "the answer is kept")

    def test_a_sentence_with_nowhere_to_go_is_handed_back(self):
        q = self.data()["question"]
        r = self.post("/questions/story", experience=q["id"], text="I did <this> once.")
        self.assertIn("I did &lt;this&gt; once.", r.text)

    def test_a_degree_claim_holds_back_the_copy(self):
        q = self.data()["question"]
        self.post("/questions/answer", experience=q["id"], answer="yes")
        self.post("/questions/story", experience=q["id"], text="I have a bachelor's degree in 3 fields.")
        page = self.client.get(f"/questions/remembered?at={q['id']}").text
        self.assertIn("Check this before you use it", page)
        self.assertNotIn("Copy the sentence", page)

    def test_without_the_script_the_form_works(self):
        q = self.data()["question"]
        r = self.post("/questions/answer", experience=q["id"], answer="little")
        self.assertEqual((r.status_code, r.headers["location"]), (303, "/questions"))
        self.assertEqual(self.data()["count"], 1)
        self.post("/questions/undo")
        self.assertEqual(self.data()["count"], 0)

    def test_a_forged_or_junk_answer_is_refused(self):
        self.assertEqual(self.client.post("/questions/answer", data={"experience": "x", "answer": "yes"}
                                          ).status_code, 403)
        r = self.post("/questions/answer", {"accept": "application/json"}, experience="x", answer="yes")
        self.assertEqual(r.status_code, 400)
        self.assertEqual(self.client.get("/questions/job/999999").status_code, 404)

    def test_the_employer_is_hidden_until_the_answer(self):
        html = self.client.get("/questions").text
        card = html.split('id="qcard"')[1].split("</section>")[0]
        for row in self.data()["jobs"]:
            self.assertNotIn(row[1], card)

    def test_remember_write_and_copy(self):
        q = self.data()["question"]
        self.post("/questions/answer", experience=q["id"], answer="yes")
        self.post("/questions/story", experience=q["id"], place="exp_hotel_lead",
                  text="I <b>handled</b> 12 of these a week.")
        page = self.client.get(f"/questions/remembered?at={q['id']}").text
        self.assertIn("I &lt;b&gt;handled&lt;/b&gt; 12 of these a week.", page)
        self.assertIn("Front Desk Supervisor at Alder Street Hotel", page)
        self.assertIn(f"id: {xp.bullet_id(q['id'])}", page)

    def test_posting_text_cannot_close_the_script(self):
        self.assertNotIn("<", xp.dumps({"a": "</script><script>alert(1)</script>"}))

    def test_a_whole_round_moves_the_city(self):
        for _ in range(xp.ROUND):
            self.post("/questions/answer", experience=self.data()["question"]["id"], answer="yes")
        t = self.data()["tally"]
        self.assertGreater(t["now"], t["before"] * 2)
        self.assertLess(t["now"], t["windows"])

    def test_an_empty_tracker_says_so(self):
        from fastapi.testclient import TestClient
        from jsa import web
        with tempfile.TemporaryDirectory() as tmp:
            db.init_db(Path(tmp) / "t.db")
            app = web.create_app(db_path=Path(tmp) / "t.db", output_dir=Path(tmp),
                                 profile_loader=lambda: None)
            with TestClient(app, base_url=BASE) as c:
                for path in ("/questions", "/questions/remembered"):
                    self.assertEqual(c.get(path).status_code, 200, path)
                self.assertIn("jsa demo", c.get("/questions").text)


class TestDemo(unittest.TestCase):
    def test_the_demo_process_gets_no_key_and_no_path_of_yours(self):
        dirty = {"NVIDIA_API_KEY": "k", "JSA_DB": "/mine.db", "JSA_LLM_API_KEY": "k",
                 "MUSE_API_KEY": "k", "PATH": "/bin", "SOME_API_KEY": "k",
                 "GH_TOKEN": "k", "MY_SECRET": "k"}
        with mock.patch.dict("os.environ", dirty, clear=True):
            env = demo.clean_env(Path("/scratch"))
        self.assertEqual(set(env), {"PATH", "JSA_HOME", "PYTHONPATH"})

    def test_the_postings_are_whole_and_varied(self):
        rows, lines = demo.postings(), []
        self.assertEqual(len(rows), 240)
        for p in rows:
            self.assertIn(p["remote"], ("remote", "hybrid", "onsite"))
            self.assertNotRegex(p["description"], r"https?://|@|\d{3}[-.]\d{4}")
            lines += re.findall(r"^- (.+)$", p["description"], re.M)
        # A few stock lines recur, as they do in life ("High school diploma or GED").
        self.assertGreater(len(set(lines)) / len(lines), 0.98)


if __name__ == "__main__":
    unittest.main()
