# Plan: The inbox reads a wrapped line, and says when an assessment is due
Status: drafting
Refinement passes: 0
Proposed: (the date it becomes proposed)
Approved: (left empty; only the owner's session fills it in)

From night-shift note 2026-12-11-email-status-tracking.md (its ideas 1
and 2). The note's competitor claims are search summaries only; this plan
relies on none of them. It relies on the code check below, made by the
brainstormer on 2026-12-14.

## Goal
`jsa inbox` reads a rejection, interview or receipt phrase even when the
plain-text mail breaks the line in the middle of it, so the owner sees
the right suggestion on the Replies page instead of an unlabelled "other".
A reply asking the owner to complete an assessment, coding challenge or
take-home is shown on the Replies page as "assessment", with its deadline
words if the mail states one. Nothing moves by itself: no stage change is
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
- So a rejection or interview invitation wrapped mid-phrase is missed, and
  an assessment invitation, the one reply with a deadline, gets no label.

Measured from the tracker, read only, counts only, 2026-12-14:
- 54 stored replies: 25 received, 25 other, 3 rejection, 1 interview.
  8 of the 25 "other" are matched to an application.
- States: 29 confirmed, 21 dismissed, 4 pending.
- By month received: 1 in September, 24 October, 24 November, 5 December.
- Applications: 22 applied (waiting), 5 rejected, 1 ghosted.

What is NOT measured yet: how many of the 25 "other" replies would read
differently after the fix. Stored replies keep no body (ADR 0021), so this
needs `tools/measure_inbox.py`, which re-reads each stored reply from the
mailbox read-only (BODY.PEEK) and prints kinds and counts only. A
refinement pass or the builder takes that number; see Owner decisions.

## Done when
1. A test in `tests/test_inbox.py` shows, for every rejection, offer and
   interview pattern in `RULES`, that the phrase split by "\n", "\r\n" or
   several spaces classifies the same as the unsplit phrase (fictional
   text only). It fails before the change and passes after.
2. A test shows an assessment invitation (fictional: "complete the coding
   assessment", "take-home exercise", "online assessment") classifies as
   the assessment reading, and that a receipt saying "complete your
   application" and a rejection mentioning "the assessment" do not.
3. The Replies page shows "assessment" for such a reply, and its deadline
   words ("within 5 days", "by Friday") when the text has them; no stage is
   suggested for it.
4. `tools/measure_inbox.py` run before and after (owner's say-so, see
   Owner decisions) reports how many stored replies change kind, counts
   only; recorded in a dated note on ADR 0021.
5. Full suite green; `tools/scan_secrets.py` clean; a CHANGELOG line.

## Steps
1. Test first: in `tests/test_inbox.py`, a table of wrapped fictional
   phrases for each rule in `RULES` (`jsa/inbox.py`), asserting
   `classify()` gives the same kind and rule as the unwrapped phrase. Also
   cover `about_an_application()` and `ABOUT_AN_APPLICATION`, which have
   the same literal-space problem if their patterns contain spaces (check).
2. Fix: in `classify()` (and `about_an_application()`), collapse runs of
   whitespace in the text to one space before the patterns run. Do it
   there, not in `text_of()`, so nothing else that reads `text_of()` (for
   example `match()` and `_names()`) changes behaviour. Run the whole
   inbox test file: the receipt-subject rule must still win over the
   softer interview phrases (the 2026-10-23 case in the `RULES` comment).
3. Test first for the assessment reading: fictional mails for an
   assessment invitation (several platform and wording variants), a
   receipt that says "complete your application", a rejection that says
   "after reviewing your assessment", and an interview invite that
   mentions an assessment later. Decide the expected results from Owner
   decision 1.
4. Add the assessment rule to `RULES`, placed after the rejection and
   offer rules and the receipt-subject rule, so a rejection or receipt
   still wins. Keep the phrases narrow; "assessment" alone is not enough.
   `suggest()` returns None for it.
5. Deadline words: a small pattern for "within N days/hours", "by
   <weekday or date>", "expires" near the matched phrase; shown as text,
   never parsed into a follow-up date and never stored beyond what the
   chosen storage (decision 1) allows. ADR 0021 says no mail body is kept:
   if storing a short deadline phrase counts as keeping body text, show it
   only at fetch time or drop this step (decision 2).
6. Replies page (`jsa/web/templates/replies.html`, and `today.html` /
   `pipeline.html` wherever a reply's kind is shown): show "assessment" and
   the deadline words. Check `jsa/outcomes.py` line 126: replies with
   kind other than 'received' and not dismissed count as hearing back; say
   in the ADR note whether an assessment counts (decision 3).
7. Measure (if the owner allows it): `tools/measure_inbox.py` before step 2
   and after step 4; record the counts on ADR 0021 with the date.
8. CHANGELOG line; full suite; scan.

## Out of scope
- Moving any application's stage, or suggesting one for an assessment.
- Opening any link in a mail (assessment links included), replying, or
  sending anything.
- Adding sender domains to `HIRING_SENDERS` (the note's gap 3): not
  measured; a later plan if counts show missed senders.
- Model calls of any kind; reading mail outside `jsa inbox`'s existing
  read-only search.
- Changing `text_of()` or `match()`.

## Paid model calls
None.

## Owner decisions
1. How an assessment is stored. (a) Keep `kind = 'other'` and set
   `rule = 'assessment'`: no schema change, since `inbox_replies.kind` has
   a CHECK list in `jsa/resources/schema.sql` and `rule` is free text; the
   page reads the rule to show "assessment". (b) A new kind
   `'assessment'`: needs a table rebuild migration for the CHECK
   constraint on the owner's tracker. Recommendation: (a).
2. Deadline words: may a short phrase ("within 5 days") be stored with the
   reply, or only shown when fetched? ADR 0021 stores subjects but no
   body. Recommendation: store at most the matched phrase, capped at 40
   characters, like the subject; or drop step 5 if the owner prefers.
3. Does an assessment count as "heard back" in `jsa outcomes`?
   Recommendation: yes (a person at the employer took a step), which is
   already the case under (a), because `outcomes.py` counts every
   non-received, non-dismissed reply.
4. May the builder run `tools/measure_inbox.py` against the owner's
   mailbox (read-only, BODY.PEEK, counts only) before and after? Without
   it, "Done when" 4 is replaced by the fixture tests alone.

## Risks and undo
- A longer match window could turn a receipt into a rejection or
  interview: rule order already puts the receipt-subject rule before the
  softer interview phrases; step 2's full test run guards it.
- Collapsing whitespace changes nothing for stored replies until the next
  `jsa inbox` run, which only reads new mail (`known` message ids are
  skipped). Old replies keep their stored kind.
- Undo: revert the commit. Under decision 1(a) there is no schema change
  to undo.
- US results: untouched (inbox only; no scoring, discovery or Pipeline
  logic changes).

## Refinement log
- 2026-12-14: created from night-shift note
  2026-12-11-email-status-tracking.md. Code check of `classify()` and
  `text_of()` with fictional strings; tracker counts of stored replies.
