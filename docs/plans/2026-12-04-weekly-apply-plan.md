# Plan: A weekly apply plan
Status: drafting
Refinement passes: 0
Proposed:
Approved:

## Goal
Today opens with a "This week" panel: how many applications went out this
week against a weekly target the owner sets, how many days since the last
one, and the shortest path to the next. Ready and saved jobs that have sat
too long are listed with three buttons the owner presses: "apply now"
(opens the apply session or the form), "keep" (hides it for 7 days),
"withdraw" (posts to the existing stage endpoint). A "New this week" lane
shows strong matches whose posting is under 7 days old. Once a week the
daily banner gives one line: applications sent, replies heard, and the
posting age at application, and `jsa outcomes --by age` groups results by
that age, so the owner's own data can show over time whether applying
early pays. Nothing is sent, applied to, or moved without a press.

The plan is large and in four phases. Each phase stands alone and can be
approved alone; phase 1 first.

## Why
Measured 2026-12-04 from the owner's tracker (read only, counts only):
- Volume has stopped: 22 applications in October, 5 in November, none
  since 2026-11-02 (32 days). The owner's last stage change was
  2026-11-17.
- The queue is full: 13 applications at `ready`, 11 of them on postings
  still open; all 13 have an approved resume and a cover letter. Today's
  apply queue (`applyqueue.ready_to_apply`) counts 9; it leaves out 14 for
  approval, 8 by hand, 22 closed (closed counts saved jobs too).
- 40 saved, 20 of them on a posting the tool saw close.
- 126 open postings at 0.8 or above have never been reviewed.
- Results so far: 28 applied, 21 receipts, 1 interview invitation, 5
  rejections, 1 ghosted, 22 waiting, 0 offers. At about 1 interview in 28,
  volume is the lever the owner controls this month.
- Time per step (averages): discovered to saved 21.6 days, saved to
  applied 5.7, posting date to applied 64 (23 of 28 more than 30 days, 6
  more than 90). Open ready jobs' postings average 300 days since their
  posting date (`posted_at`; for evergreen board postings this may be a
  first-listed date: unchecked).
- The owner's own data does not yet show freshness helps: the one
  interview came from a posting 111 days old. Phase 4 measures it.
- External claims that early applicants hear back more often are leads
  only; none is sourced yet (a refinement pass sources or drops them).

What exists already (checked in code 2026-12-04):
- Today (`jsa/web/routes_today.py`, `today_page`, `next_step`) reads only
  and shows counts and the five newest strong matches (`STRONG_MATCH = 0.8`
  in `jsa/web/routes_pipeline.py`, view `v_new_matches`).
- The apply session queue: `applyqueue.ready_to_apply` (`jsa/applyqueue.py`).
- Posting status flag: `posting_flag` in `jsa/web/__init__.py`; closed
  jobs are marked by discovery (`jsa/db.py`, `closed_at`).
- Stage moves: `/job/{id}/stage` (`do_stage`, `jsa/web/routes_job.py`) calls
  `approvals.set_stage`, which records `actor="human"`;
  `withdrawn` is a stage (`approvals.STAGES`, `CLOSED`).
- `approvals.QUIET_DAYS = 21`.
- `jsa outcomes` groupings: `GROUPINGS` in `jsa/outcomes.py` (`speed`
  uses discovery date, not posting date); `MIN_FOR_RATE = 10`.
- A `settings` key/value table (used by `jsa/learning.py`, `jsa/pairing.py`).
- Daily run summary: `summarize` in `jsa/daily.py`.
- Tests to extend: `tests/test_today.py`, `tests/test_outcomes.py`,
  `tests/test_applyqueue.py`, `tests/test_golden_pages.py`.

Not duplicated: the approved follow-up-answers plan covers `applied`
cards (follow-ups, ghosted); this plan covers `saved` and `ready` only.
The approved feed-health plan restores discovery; phase 3 depends on it.

## Done when
Phase 1, "This week" panel (read only):
- A test in `tests/test_today.py` shows the panel counts applications
  whose `applied_at` falls in the current local week (Monday start, owner
  decision below), shows days since the last `applied_at`, and shows the
  target when the `weekly_target` setting exists and nothing when it does
  not.
- A test shows saving the target through a dashboard form writes only the
  `settings` row (no application, approval or event row).
- Golden snapshot changes only for Today.
- Checked in the preview on a tracker copy, phone and desktop, light and
  dark.

Phase 2, stale queue to decide on:
- A test shows a `ready` or `saved` application with no event for the
  stale threshold is listed with three buttons, and a fresher one is not.
- "withdraw" posts `stage=withdrawn` to the existing `/job/{id}/stage`;
  "keep" writes only a `settings`-style snooze (or a new column, per the
  refinement pass) and no event; "apply now" is a link, no write.
- `TestOnlyThePersonSetsAFollowUp.test_the_only_callers` in
  `tests/test_followups.py` still passes unchanged; no new caller of
  `set_stage`.

Phase 3, "New this week" lane:
- A test shows the lane lists open, unreviewed matches at or above
  `STRONG_MATCH` whose posting date (or discovery date when missing) is
  under 7 days old, newest first, and only those.
- No new paid call path: the lane's buttons are the existing save and
  draft buttons.

Phase 4, weekly line and outcomes by age:
- A test in `tests/test_outcomes.py` shows `jsa outcomes --by age` groups
  applications by posting age at application (buckets per owner decision),
  with counts only under `MIN_FOR_RATE`.
- A test shows the daily summary carries a weekly line (sent, replies,
  median posting age) once per local week.
- README and `tests/test_docs_agree.py` agree on the new grouping.

Every phase: full suite passes; `tools/scan_secrets.py` clean; CHANGELOG
line; after-measure recorded in this plan 2 weeks after the phase lands
(applications per week, ready queue size, stale count).

## Steps
Phase 1
1. Test first in `tests/test_today.py`: week count, days since last
   application, target shown or absent.
2. `jsa/web/routes_today.py`: compute the counts (local week via
   `db.local_date`), read `weekly_target` from `settings`; pass to
   `jsa/web/templates/today.html`.
3. A small form on Today posting the target to a new
   `/settings/weekly-target` route (CSRF, integer 0 to 30, 0 hides the
   target). Test first: writes only the `settings` row.
4. Preview check on a copy (`JSA_DB=<copy>`); golden snapshot for Today.

Phase 2
5. Test first: stale listing for `saved` and `ready` using the threshold
   the owner picks; buttons rendered only for those.
6. "keep": refinement pass decides storage (a `snoozed_until` column via
   `db.upgrade`, or a `settings` key per job); test that it writes no
   event and hides the job until the date.
7. "withdraw": hidden-field form to `/job/{id}/stage` with `stage=withdrawn`
   and a return to Today; "apply now": link to the apply session item or
   `applyqueue.form_link`.

Phase 3 (after feed-health is built)
8. Test first: lane query over `v_new_matches` with an age filter.
9. Lane on Today (or Matches, per owner decision), reusing the card
   template `card.html`.

Phase 4
10. Test first: `age` added to `GROUPINGS` in `jsa/outcomes.py`, using
    `posted_at`, falling back to `discovered_at`.
11. Weekly line in `summarize` (`jsa/daily.py`) and the banner; test in
    `tests/test_daily.py`.
12. CHANGELOG; dated note on `docs/decisions/0003-application-lifecycle.md`
    (or a new ADR if the owner prefers) with before numbers.

## Out of scope
- Applying, submitting, sending, or moving a stage without the owner's
  press. No default target written for the owner.
- Reminders by email, notification, or anything outside the dashboard.
- Any new paid model call or automatic drafting.
- Changing scoring or ranking (that is candidate 3 in IDEAS.md).
- `applied` cards and follow-ups (the follow-up-answers plan).
- Any write against the real tracker; tests use fixtures, checks use a copy.

## Paid model calls
None.

## Owner decisions
To be answered before approval (recommendations to be refined):
- Weekly target: shown at all, and the default the form offers.
  Recommended: shown, no default; the owner types a number (October's
  pace was about 5 a week).
- Week start: Monday or Sunday. Recommended: Monday.
- Stale threshold for `saved` and `ready`. Recommended: 21 days, matching
  `QUIET_DAYS`.
- Phase 3 lane on Today or on Matches. Recommended: Today, capped at 5.
- Phase 4 age buckets. Recommended: up to 7, 8 to 30, over 30 days.

## Risks and undo
- Today gets busier; check at phone width and keep the panel to a few
  lines.
- A wrong "withdraw" press is undone with the existing stage form.
- A target could read as pressure; it is the owner's number, and 0 hides
  it.
- US results: nothing in discovery, scoring or drafting changes.
- Each phase is its own commit; reverting one removes it. A new column is
  additive and harmless if left unused.

## Refinement log
- 2026-12-04: created from the major candidates in IDEAS.md (candidate 1),
  with the tracker baseline above. Open for refinement: source or drop the
  freshness claims; check `posted_at` meaning on evergreen postings; decide
  the "keep" storage; confirm template and test names line by line.
