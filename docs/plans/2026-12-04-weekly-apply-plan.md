# Plan: A weekly apply plan
Status: built on plan/weekly-apply (4720fee); phases 1, 2 and 4; phase 3 not built (not approved)
Refinement passes: 2
Proposed: 2026-12-04
Approved: 2026-12-04 (phases 1, 2 and 4; phase 3 waits until the feed-health plan is built)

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
- 126 open postings at 0.8 or above have never been reviewed (pass 1
  re-count through the view Today uses, `v_new_matches`: 108; the view
  drops copies of a posting already saved or passed). Only 2 of the 108
  have a posting date under 7 days old today, because discovery is
  stalled (the feed-health plan).
- Results so far: 28 applied, 21 receipts, 1 interview invitation, 5
  rejections, 1 ghosted, 22 waiting, 0 offers. At about 1 interview in 28,
  volume is the lever the owner controls this month.
- Time per step (averages): discovered to saved 21.6 days, saved to
  applied 5.7, posting date to applied 64 (23 of 28 more than 30 days, 6
  more than 90). Open ready jobs' postings average 300 days since their
  posting date. Checked 2026-12-04 in `jsa/sources.py`: `posted_at` is
  the board's first-published or created date (Greenhouse
  `first_published`, falling back to `updated_at`; Lever `createdAt`;
  Ashby `publishedAt`), refreshed from the feed on each sighting
  (`jsa/db.py` upsert). So an evergreen posting really does carry its
  first-listed date. Of open `ready` and `saved` jobs, 3 have no
  `posted_at` (an RSS and two custom-board jobs); of 28 applied, 1.
- The owner's own data does not yet show freshness helps: the one
  interview came from a posting 111 days old. Phase 4 measures it.
- Posting age at application, measured 2026-12-04 (posting date, else
  discovery date): up to 7 days 2, 8 to 30 days 3, over 30 days 23.
  Phase 4's buckets would start with 2 and 3 in the early groups, under
  `MIN_FOR_RATE`, so they show counts only for some time.
- External claims that early applicants hear back more often: dropped
  (pass 1). None was sourced, and the plan does not rely on them; phase 4
  measures the owner's own data instead.

What exists already (checked in code 2026-12-04; every name below
re-checked in pass 1 and found):
- Today (`jsa/web/routes_today.py`, `today_page`, `next_step`) reads only
  and shows counts and the five newest strong matches (`STRONG_MATCH = 0.8`
  in `jsa/web/routes_pipeline.py`, view `v_new_matches`).
- The apply session queue: `applyqueue.ready_to_apply` (`jsa/applyqueue.py`).
- Posting status flag: `posting_flag` in `jsa/web/__init__.py`; closed
  jobs are marked by discovery (`jsa/db.py`, `closed_at`).
- Stage moves: `/job/{id}/stage` (`do_stage`, `jsa/web/routes_job.py`) calls
  `approvals.set_stage`, which records `actor="human"`;
  `withdrawn` is a stage (`approvals.STAGES`, `CLOSED`).
- `approvals.QUIET_DAYS = 21`, and `approvals.due_items` already lists
  any open application with no next action and `last_activity_at` older
  than that as "gone quiet". `jsa due` prints it; Today's "Follow-ups
  due" counts only due or overdue next actions from it
  (`today_page`, `days=0`), so quiet `saved` and `ready` jobs never
  reach Today now. Pass 2, read only: `due_items` lists 69 today, of
  them 47 quiet `saved` (40) and `ready` (7), the rest `applied`.
  Phase 2 reuses this rule rather than adding a second one.
- Stale now (pass 1, `last_activity_at` or `saved_at` over 21 days, not
  archived): 7 of 13 `ready` (6 on open postings) and all 40 `saved`
  (20 on open postings). None has a `next_action_due`.
- `jsa outcomes` groupings: `GROUPINGS` in `jsa/outcomes.py` (`speed`
  uses discovery date, not posting date); `MIN_FOR_RATE = 10`.
- A `settings` key/value table (`jsa/resources/schema.sql`, columns
  `key`, `value`; used by `jsa/learning.py`, `jsa/pairing.py`).
- Schema changes are added to `jsa/resources/schema.sql` and applied by
  `db.upgrade`, which every writing command calls first.
- `do_stage` returns to the job page only for `back=job`; any other value
  returns to Pipeline. Phase 2 needs a `back=today` branch. Today is
  served at `/today` (`today_page`); `/` is Matches.
- Small settings-style POST routes live in `jsa/web/routes_misc.py`
  (`learning_reset`, `daily_seen`), with the CSRF check applied to every
  POST by the middleware in `jsa/web/__init__.py`. No route writes the
  `settings` table from the dashboard yet.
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
- A test shows a `ready` or `saved` application whose `last_activity_at`
  (else `saved_at`) is older than the threshold, on an open posting, is
  listed with three buttons, and a fresher one, a closed-posting one and
  a snoozed one are not. Stale `saved` jobs on closed postings are only
  counted, with a link to Pipeline (20 today).
- "withdraw" posts `stage=withdrawn` to the existing `/job/{id}/stage`;
  with `back=today`, and returns to Today; "keep" writes only
  `applications.snoozed_until` (no event, no stage, no
  `last_activity_at` change); "apply now" is a link, no write.
- A test in `tests/test_followups.py` (or wherever `due_items` is
  tested) shows a job with `snoozed_until` in the future is left out of
  `due_items`, and listed again from that date.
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
   `/settings/weekly-target` route in `jsa/web/routes_misc.py` (CSRF via
   the existing middleware, integer 0 to 30, 0 hides the target,
   redirect to `/today`). Test first: writes only the `settings` row.
   The panel is at most three lines (sent / target, days since last,
   next step link) so Today still fits at 375 px.
4. Preview check on a copy (`JSA_DB=<copy>`); golden snapshot for Today.

Phase 2
5. Test first in `tests/test_today.py`: stale listing for `saved` and
   `ready` on open postings, using `approvals.QUIET_DAYS` (or the
   owner's threshold) over `last_activity_at`, else `saved_at`; capped at
   5 with a "more" link to Pipeline; buttons rendered only for those.
6. "keep": add a nullable `snoozed_until TEXT` column to `applications`
   in `jsa/resources/schema.sql` (applied by `db.upgrade`); a new
   `POST /job/{id}/keep` (CSRF) sets it to today plus 7 days. Test first:
   it writes no `application_events` row, leaves `status` and
   `last_activity_at` unchanged, and hides the job until the date.
   Chosen over a `settings` key per job: one row per job in a key/value
   table is harder to query and to clear. Also considered (pass 2) and
   not chosen: posting to the existing `/job/{id}/next` with a 7-day due
   date. It needs no schema change, but `due_items` lists actions due
   within 7 days, so the job would move straight into "Follow-ups due"
   instead of going out of sight, and the action text would be the
   tool's words in a field that is the owner's.
6b. `approvals.due_items` skips rows whose `snoozed_until` is after
   today, so `jsa due` agrees with Today. Test first.
7. "withdraw": hidden-field form to `/job/{id}/stage` with
   `stage=withdrawn&back=today`; add the `back == "today"` branch in
   `do_stage` (`jsa/web/routes_job.py`) with a test that it redirects to
   `/today`. "apply now": link to the apply session item when the job is in
   `applyqueue.ready_to_apply`, else `applyqueue.form_link`.

Phase 3 (after feed-health is built)
8. Test first: lane query over `v_new_matches` joined to `jobs` (the
   view has no `posted_at` column) with an age filter on
   `COALESCE(j.posted_at, j.discovered_at)`.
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
Answered by the owner in chat, 2026-12-04: "Approve the weekly-apply plan",
taking the recommendations below as given.
- Phases approved now: 1, 2 and 4. Phase 3 is not approved yet; it waits
  until the feed-health plan is built and needs the owner's word then.
- Weekly target: shown, no default; the owner types the number.
- Week start: Monday.
- Stale threshold for `saved` and `ready`: 21 days (`QUIET_DAYS`).
- Phase 3 lane, when approved: Today, capped at 5.
- Phase 4 age buckets: up to 7, 8 to 30, over 30 days.

The recommendations as proposed:
- Which phases to approve now. Recommended: phases 1 and 2 now; phase
  3 only once the feed-health plan is built (2 fresh matches today
  would make an empty lane); phase 4 any time. The builder builds only
  the phases named in `Approved:`.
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
- 2026-12-04 (pass 1): every file, function, test and template named was
  checked and exists. Found and recorded: `due_items` already applies
  the 21-day quiet rule (phase 2 reuses it); `v_new_matches` has no
  `posted_at` (step 8 joins `jobs`); `do_stage` needs a `back=today`
  branch (step 7). Decided "keep" storage: `snoozed_until` column.
  Checked `posted_at` meaning per board. Measured stale counts (7 ready,
  40 saved), fresh-lane size today (2), and posting age at application
  (2 / 3 / 23). Dropped the unsourced freshness claims. Read two
  night-shift notes (application trackers, autofill); neither bears on
  this plan, kept for IDEAS.md at the next refresh. Still open for
  pass 2: phone-width check of how much Today can hold; whether phases
  should be split into separate plan files.
- 2026-12-04 (pass 2): re-checked `db.local_date`,
  `applyqueue.form_link`, `card.html`, `tests/test_daily.py`, ADR 0003
  and the follow-up caller test: all exist. Corrected: Today lives at
  `/today` (redirect target fixed), and Today's due count leaves out
  quiet items, so stale `saved` and `ready` jobs are invisible on Today
  today (47 of 69 `due_items`, measured read only). Added step 6b:
  `due_items` must skip snoozed jobs. Considered and rejected reusing
  `/job/{id}/next` for "keep". Named `routes_misc.py` for the settings
  route; capped the panel at three lines for phone width (the builder's
  preview check confirms). Settled phase splitting as an owner decision
  (approve by phase) rather than separate files. Night-shift notes: the
  same two as pass 1, not re-read; neither bears on this plan. Nothing
  left to refine: set to proposed.

## Build notes (2026-12-04, builder)
Steps done: 1-7 and 6b (phases 1 and 2), 10-12 (phase 4). Phase 3
(steps 8-9) not built: not approved. Commits on `plan/weekly-apply`:
494c438 (phase 1), 400b065 (phase 2), 4720fee (phase 4). Full suite 2204
tests OK (29 skipped); `tools/scan_secrets.py` clean before each commit.

Before (tracker read-only): 28 applied, none since 2026-11-02; no
`weekly_target` setting; `due_items` 69.
Checked on a copy (`JSA_HOME`/`JSA_DB` in a scratch folder): the stale
list shows 26 jobs on open postings (5 shown, 21 more) and counts 21 on
closed postings; one "keep" and one "withdraw" took `due_items` from 69
to 67 and wrote one human stage event (the withdraw). Today previewed at
1280 px light and dark and at 375 px light and dark, target form included.
Golden pages: only `today.html` changed.
`jsa outcomes --by age` on the tracker: up to 7 days 2, 8 to 30 days 6,
over 30 days 18, not recorded 2 (pass 1's 2 / 3 / 23 counted every
`applied_at`; this counts what `jsa outcomes` counts, and a found-date
later than the application is "not recorded").

Deviations, all small:
- The stale "closed postings" count includes stale `ready` jobs too (1
  today), not only `saved`, so none drops out of sight.
- `/job/{id}/keep` lives in `routes_today.py` beside the list it serves.
  It accepts any non-archived `saved` or `ready` job, not only stale ones.
- Quiet uses `>= QUIET_DAYS`, as `due_items` does.
- The panel's third line is the first job in `ready_to_apply`, linking to
  its job page.
- The `due_items` test is in `tests/test_stages.py`, where `due_items` is
  tested; `tests/test_form_limits.py` lists the two new POST routes.
- The weekly line reports the previous local week (Monday to Sunday) on
  the first daily run of a new week; "replies heard" counts inbox replies
  that are not receipts and not dismissed, as `jsa outcomes` does.

Not verified: the daily banner's weekly line in the browser (covered by a
test that renders /pipeline; no daily run was made on the copy, since
`jsa daily` reads job boards). Left: the after-measure 2 weeks after this
lands (applications per week, ready queue size, stale count).
