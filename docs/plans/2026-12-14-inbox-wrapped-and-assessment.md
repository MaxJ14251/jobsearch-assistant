# Plan: The inbox reads a wrapped line, and says when an assessment is due
Status: built on fix/inbox-wrapped-assessment (7236508)
Refinement passes: 1
Proposed: 2026-12-14
Approved: 2026-12-14 (owner, by voice in the session: "yes to both", the plan and decision 4)

From night-shift note 2026-12-11-email-status-tracking.md (its ideas 1
and 2). The note's competitor claims are search summaries only; this plan
relies on none of them. It relies on the code check below, made by the
brainstormer on 2026-12-14.

## Goal
`jsa inbox` reads a rejection, interview or receipt phrase even when the
plain-text mail breaks the line in the middle of it, so the owner sees
the right suggestion on the Replies page instead of an unlabelled "other".
A reply asking the owner to complete an assessment, coding challenge or
take-home is shown on the Replies page as "assessment". Nothing moves by itself: no stage change is
suggested for an assessment, and a person still confirms or dismisses
every reply (ADR 0021).

## Why
Checked in the code, 2026-12-14 (`jsa/inbox.py`, fictional strings, no
mailbox, no tracker):
- `text_of()` returns the plain-text part with its line breaks, and
  `classify()` runs the `RULES` patterns, which use literal spaces, on
  `subject + "\n" + text`. Results:
  - "decided not to move forward with your application." -> rejection.
  - the same with a line break after "to" -> `other`.
  - "will not be" / line break / "moving forward" -> `other`.
  - "schedule" / line break / "an interview" -> `other`.
  - "Please complete the HackerRank assessment within 5 days." -> `other`.
- Re-checked on refinement pass 1 (2026-12-14, same fictional strings plus
  more): a CRLF break, a double space ("regret  to inform"), "your" /
  break / "availability" and "pleased" / break / "to offer" all read
  `other`; a take-home "by Friday" reads `other`. The unwrapped rejection
  still reads `rejection`.
- `ABOUT_AN_APPLICATION` and `INTERVIEW_IN_SUBJECT` (`jsa/inbox.py`) are
  single-word alternations with no spaces, so wrapping does not affect
  them; only `RULES` needs the fix.
- So a rejection, offer or interview invitation wrapped mid-phrase is
  missed, and an assessment invitation, the one reply with a deadline,
  gets no label.

Measured from the tracker, read only, counts only, 2026-12-14:
- 54 stored replies: 25 received (16 by rule `receipt`, 9 by
  `receipt-subject`), 25 other (no rule), 3 rejection, 1 interview.
  8 of the 25 "other" are matched to an application.
- States: 29 confirmed, 21 dismissed, 4 pending.
- By month received: 1 in September, 24 October, 24 November, 5 December.
- Applications: 22 applied (waiting), 5 rejected, 1 ghosted.

What is NOT measured yet: how many of the 25 "other" replies would read
differently after the fix. Stored replies keep no body (ADR 0021), so this
needs `tools/measure_inbox.py`, which re-reads each stored reply from the
mailbox read-only (BODY.PEEK) and prints only counts and, per changed
reply, its id and old and new kind and rule name (checked in the script,
2026-12-14). It already compares (kind, rule), so it shows an
`assessment` rule under decision 1(a) with no change to the script. The
builder takes that number only if the owner allows it (decision 4); the
brainstormer does not open the mailbox.

## Done when
1. A test in `tests/test_inbox.py` shows, for every rejection, offer and
   interview pattern in `RULES`, that the phrase split by "\n", "\r\n" or
   several spaces classifies the same as the unsplit phrase (fictional
   text only). It fails before the change and passes after.
2. A test shows an assessment invitation (fictional: "complete the coding
   assessment", "take-home exercise", "online assessment") classifies as
   `("other", "assessment")` (decision 1(a)), that `suggest()` gives None
   for it, and that a receipt saying "complete your application" and a
   rejection mentioning "the assessment" do not read as assessment.
3. A new test in `tests/test_web.py` (there is no Replies page test today;
   checked 2026-12-14) shows `/replies` labels a pending reply with
   kind `other` and rule `assessment` as "assessment", and an `other` reply
   with no rule still as "other". The existing `test_no_body_is_stored`
   still passes.
4. `tools/measure_inbox.py` run before and after (owner's say-so, see
   Owner decisions) reports how many stored replies change kind, counts
   only; recorded in a dated note on ADR 0021.
5. Full suite green; `tools/scan_secrets.py` clean; a CHANGELOG line.

## Steps
1. Test first: in `tests/test_inbox.py`, a table of wrapped fictional
   phrases for each rule in `RULES` (`jsa/inbox.py`), asserting
   `classify()` gives the same kind and rule as the unwrapped phrase, for
   "\n", "\r\n" and double-space breaks. (`about_an_application()` needs
   no change: its patterns have no spaces.) Put it in
   `TestClassification` (`tests/test_inbox.py`, line 168).
2. Fix: in `classify()` (`jsa/inbox.py`, line 394), collapse runs of
   whitespace in both subject and text to one space
   (`re.sub(r"\s+", " ", ...)`) before the patterns run. Do it there, not
   in `text_of()`, so nothing else that reads `text_of()` (for example
   `match()` and `_names()`) changes behaviour. Run the whole
   inbox test file: the receipt-subject rule must still win over the
   softer interview phrases (the 2026-10-23 case in the `RULES` comment).
3. Test first for the assessment reading: fictional mails for an
   assessment invitation (several platform and wording variants), a
   receipt that says "complete your application", a rejection that says
   "after reviewing your assessment", and an interview invite that
   mentions an assessment later (expected: interview).
4. Add the assessment rule to `RULES` as `("other", "assessment", ...,
   "all")`, placed after the receipt-subject rule and the interview
   "invitation" rule and before the plain "receipt" rule, so a rejection,
   offer, interview or receipt subject still wins. Keep the phrases
   narrow: "complete (?:the|our|a|an|your) (?:online |coding |technical )?
   (?:assessment|challenge|exercise|test)", "take-home", "online
   assessment"; "assessment" alone is not enough. `suggest()` already
   returns None for `other`; `fetch()` already keeps an `other` only if
   `about_an_application()` is true, so an assessment mail must also say
   "application" or "candidate", or the rule's kind check in `fetch()`
   (line 456) must treat rule `assessment` as kept: the builder adds the
   latter, with a test.
5. Replies page: `jsa/web/templates/replies.html` line 22 is the only
   place a reply's kind is shown (checked 2026-12-14; `today.html` and
   `pipeline.html` do not show it). Show "assessment" when
   `r.rule == 'assessment'`; `inbox.pending()` already selects `r.*`, so
   the rule is there. `jsa/outcomes.py` (around line 126) counts every
   non-received, non-dismissed reply as hearing back, so an assessment
   counts with no change (decision 3); say so in the ADR note.
6. Measure (only if the owner allows it, decision 4):
   `tools/measure_inbox.py` before step 2 and after step 4; record the
   counts on ADR 0021 with the date.
7. CHANGELOG line; full suite; scan.

## Out of scope
- Moving any application's stage, or suggesting one for an assessment.
- Opening any link in a mail (assessment links included), replying, or
  sending anything.
- Adding sender domains to `HIRING_SENDERS` (the note's gap 3): not
  measured; a later plan if counts show missed senders.
- Model calls of any kind; reading mail outside `jsa inbox`'s existing
  read-only search.
- Changing `text_of()` or `match()`.
- Deadline words ("within 5 days"): dropped on refinement pass 1. ADR 0021
  stores the subject and the rule NAME and has no body column; a phrase
  from the body would be body text. Only if the owner says otherwise in
  decision 2.
- A schema change to `inbox_replies` (its `kind` CHECK list in
  `jsa/resources/schema.sql`, line 201), unless the owner picks 1(b).

## Paid model calls
None.

## Owner decisions
1. How an assessment is stored. (a) Keep `kind = 'other'` and set
   `rule = 'assessment'`: no schema change, since `inbox_replies.kind` has
   a CHECK list in `jsa/resources/schema.sql` and `rule` is free text; the
   page reads the rule to show "assessment". (b) A new kind
   `'assessment'`: needs a table rebuild migration for the CHECK
   constraint on the owner's tracker. Recommendation: (a).
2. Deadline words: the Replies page reads stored rows, so "show only at
   fetch time" is not possible there; the choice is store a short body
   phrase (an exception to ADR 0021, which keeps no body text) or leave
   it out. Recommendation: leave it out (the plan's steps assume this);
   the owner opens the mail for the deadline.
3. Does an assessment count as "heard back" in `jsa outcomes`?
   Recommendation: yes (a person at the employer took a step), which is
   already the case under (a), because `outcomes.py` counts every
   non-received, non-dismissed reply.
   (Each decision has a recommendation; the steps follow the
   recommendations. If the owner approves without answering, the builder
   follows the recommendations, except decision 4, which defaults to no
   mailbox run.)
4. May the builder run `tools/measure_inbox.py` against the owner's
   mailbox (read-only, BODY.PEEK, counts only) before and after? Without
   it, "Done when" 4 is replaced by the fixture tests alone.

## Risks and undo
- An assessment rule could catch a receipt that says "complete the
  assessment below" as part of applying: the receipt-subject rule runs
  first, and step 3's receipt test guards the body case.
- A longer match window could turn a receipt into a rejection or
  interview: rule order already puts the receipt-subject rule before the
  softer interview phrases; step 2's full test run guards it.
- Collapsing whitespace changes nothing for stored replies until the next
  `jsa inbox` run, which only reads new mail (`known` message ids are
  skipped). Old replies keep their stored kind.
- Undo: revert the commit. Under decision 1(a) there is no schema change
  to undo.
- An interview phrase beats an assessment invitation, by design: a mail
  that says "phone screen" or "your availability" and also asks for a
  coding assessment reads as an interview (added after review, 2026-12-14).
- Marketing mail from a matched employer that names "application" or
  "candidate" and uses assessment wording may be labelled "assessment"
  rather than "other". It was already stored as `other` on main, so only
  the label changes; the heard-back count does not (added after the third
  review, 2026-12-14).
- US results: untouched (inbox only; no scoring, discovery or Pipeline
  logic changes).

## Refinement log
- 2026-12-14: created from night-shift note
  2026-12-11-email-status-tracking.md. Code check of `classify()` and
  `text_of()` with fictional strings; tracker counts of stored replies.
- 2026-12-14, pass 1: re-ran the fictional classify check (9 strings, 8
  read `other`). Confirmed `ABOUT_AN_APPLICATION` needs no change, that
  only `replies.html` shows a reply's kind, that no Replies page test
  exists, and that `measure_inbox.py` already reports rule changes. Took
  the stored replies' rule split. Dropped deadline words (ADR 0021 keeps
  no body text), fixed the assessment rule's place in `RULES` and the
  `fetch()` keep check, gave every decision a default. Set proposed.
  Night-shift note read this run: 2026-12-14-data-export-ownership.md
  (input for the next IDEAS refresh, not this plan).

## Owner's answers (2026-12-14)
- Approved. Decisions 1-3: the recommendations (1(a), no deadline words,
  an assessment counts as heard back).
- Decision 4: yes. The builder may run `tools/measure_inbox.py` against the
  owner's mailbox, read-only (BODY.PEEK), counts only, before and after.

## Build notes (builder, 2026-12-14)
- Steps 1-2: `classify()` collapses whitespace in subject and text before
  the rules run. Test `test_a_phrase_broken_across_lines_reads_the_same`
  splits every phrase of every spaced rule at every break point with "\n",
  "\r\n", double space and a mixed break: 351 subtests failed before, all
  pass after. Receipt-subject still wins over the softer interview phrases.
- Steps 3-4: rule `("other", "assessment", ..., "all")` placed after the
  interview "invitation" rule and before the plain "receipt" rule;
  `fetch()` keeps an `other` with rule `assessment` without the
  "application" word check. Tests: six invitation variants (one wrapped),
  `suggest()` None, and the non-cases (receipt "complete your
  application", rejection "after reviewing your assessment", interview
  invitations that mention an assessment later, "self-assessment" alone),
  plus a fetch test that stores it with no stage moved.
- Step 5: `replies.html` shows "assessment" for rule `assessment`.
  `outcomes.py` unchanged (decision 3); said so on ADR 0021.
- Full suite: 2900 tests OK (29 skipped); scan_secrets clean.
- Step 6 (decision 4: yes): `tools/measure_inbox.py`, read-only, counts
  only. Before (main's code): 54 stored, 5 found again, 0 read
  differently. After (this branch's code): 54, 5, 0. Recorded on ADR 0021.
- Deviation: the plan said no Replies page test existed and put the new
  one in `tests/test_web.py`; one does exist (`TestTheDashboard` in
  `tests/test_inbox.py`), so the new page test went there, beside its
  fixtures. `test_no_body_is_stored` still passes.
- Left open: only 5 of 54 stored replies are found again by Message-ID,
  so the mailbox measure says little; why was not investigated (it would
  mean looking past counts). Not verified in the browser pane; the page
  label is covered by the test only.

### After review (reviewer FAIL, 2026-12-14)
- Blocker fixed: the assessment rule was too wide, and with the `fetch()`
  exception it stored an employer's newsletter wording as a pending
  assessment (which `outcomes` counts as heard back). The rule now needs a
  verb (complete, take, invited to, invitation to) and a qualifier
  (online, coding, technical, programming or a platform name) before
  assessment/challenge/exercise/test; or a platform name right before
  assessment/challenge/test; or "take-home" followed by
  assignment/exercise/project/challenge/test. Platforms: HackerRank,
  CodeSignal, Codility, HackerEarth, TestGorilla, Karat, CoderPad,
  Qualified.io, CodinGame. The plan's own example ("complete the
  HackerRank assessment") now reads assessment. The bare "online
  assessment" phrase was dropped. The `fetch()` exception is kept, since
  every review probe is now skipped (new fetch tests check each one,
  beside the product-news test).
- Medium fixed: a receipt body that says what may come later
  ("shortlisted candidates", "may be asked", "if selected ... will be
  invited") now reads `received`, not assessment, via a guard in
  `classify()`. A receipt that plainly asks for an assessment still reads
  assessment.
- Low fixed: the wrapped-phrase test now covers "invite you to (a)
  conversation" / "to interview" and all twenty "schedule a/an/your/some
  time/call/chat/interview/conversation" forms.
- The mailbox measure was not re-run (the coordinator said not to).
- Full suite after the fixes: 2902 tests OK (29 skipped); scan_secrets clean.

### After the second review (reviewer FAIL, 2026-12-14)
- `fetch()` exception removed: an assessment is kept only if
  `about_an_application()` is true or the sender passes the existing
  `is_hiring_sender()`. Seven more newsletter probes from a matched
  employer's news address are skipped (the test also checks each was
  matched first, then skipped). Positive fetch tests: an assessment that
  says "candidate", the HackerRank sentence with "your application", and
  one from a hiring system.
- Karat dropped from the platform list ("18 karat test kit").
- Receipt guard narrowed: it applies only when the "later" wording is in
  the same sentence as the assessment phrase, and bare "shortlisted" and
  "successful/selected candidates" are gone from it. Two must-stay-
  assessment tests added. One existing conditional-receipt test relied on
  bare "shortlisted": its wording changed to "Shortlisted candidates may be
  asked to complete an online assessment."
- Risks: added that an interview phrase beats an assessment, by design.
- ADR 0021: the sentence about `fetch()` keeping mail that never says
  "application" now says what it does.
- Full suite after the second fixes: 2904 tests OK (29 skipped); scan_secrets clean.

### After the third review (one blocker, 2026-12-14)
- The receipt guard now counts the "later" wording only when it starts
  before the assessment phrase in the same sentence (`_asks_now()`), so a
  request followed by "and if successful you will be invited..." stays an
  assessment. Four must-stay-assessment tests added; the three
  conditional-receipt tests pass unchanged.
- Risks: added that marketing mail naming "application" or "candidate"
  may be labelled assessment instead of other (label only).
- Full suite after the third fix: 2904 tests OK (29 skipped); scan_secrets clean.

### After the fourth review (guard replaced, 2026-12-14)
- The receipt guard is replaced, not patched: `_LATER` and `_asks_now()`
  are gone. When the mail has a receipt phrase, the assessment wins only
  if the assessment phrase's own sentence has a direct-request cue
  (`_ASKS_NOW`): "please", "we'd/we would like you to", "you are/you're
  invited", "invite you to", "within N days/hours", "by <weekday or
  date>", "below", "attached". With no receipt phrase the rule is
  unchanged.
- Five receipts that describe the process added as must-stay-receipt
  tests; all five failed on 53e3f58 and pass now. The three earlier
  conditional receipts and all eight must-stay-assessment sentences pass
  unchanged.
- ADR 0021's sentence on the guard rewritten to match.
- Full suite after the fourth fix: 2904 tests OK (29 skipped); scan_secrets clean.

### After the fifth review (reviewer's minimal fix applied, 2026-12-14)
- The cue could sit anywhere in the sentence ("Please note our process
  may include a take-home assignment" read as an assessment). Applied the
  reviewer's fix as given: `_ASKS_NOW` replaced by `_ASKED_BEFORE` (a
  request word right before the assessment phrase, or the sentence start)
  and `_ASKED_AFTER` ("is/are below/attached" right after it), checked per
  match by `_asks_now()`. The only change from the given text: the curly
  apostrophe is written `\u2019` so the source stays ASCII.
- Five more must-stay-receipt sentences and three more
  must-stay-assessment sentences; earlier ones all pass unchanged.
- ADR 0021's sentence on the guard rewritten to match.
- Full suite after the fifth fix: 2904 tests OK (29 skipped); scan_secrets clean.
