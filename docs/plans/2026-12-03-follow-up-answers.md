# Plan: Follow-ups you answer in one press
Status: built on plan/follow-up-answers (b36ad55)
Refinement passes: 1
Proposed: 2026-12-03
Approved: 2026-12-04

## Goal
After the owner records "I applied" on the dashboard, the job page's
"Your application" section offers a follow-up already filled in ("follow up
if no reply", due 7 days after applying) that the owner sets with one press,
or ignores. The offer shows whenever the application is at `applied` with no
next action, so it is there on any later visit too, not only right after
the press. On Pipeline,
an `applied` card that is overdue or quiet shows three buttons the owner
chooses from: "I followed up: remind me in 7 days", "keep waiting 7 days",
"mark ghosted". Today's "Follow-ups due" count includes quiet applications,
so it matches what Pipeline flags. Nothing is set or moved unless the owner
presses.

## Why
Measured 2026-12-03 from the owner's tracker (read only, counts only):
- 22 applications at `applied`, 31 to 61 days since applying (39 on
  average). All 22 have had no event for more than 21 days
  (`approvals.QUIET_DAYS`).
- 8 of the 22 have a follow-up date; all 8 are overdue, by 38 days on
  average. The other 14 have none and show only a "quiet Nd" flag.
- 1 application has ever been marked `ghosted`.
- Today's "Follow-ups due" (`jsa/web/routes_today.py`, the `due` count)
  counts only dated, overdue items, so it shows 8 while Pipeline flags 22.

What exists already (checked in code 2026-12-03):
- `jsa applied` prints a suggested `jsa next ... --due <applied+7>` line
  (`jsa/cli.py`, `FOLLOW_UP_DAYS = 7`); suggested, never set.
- The dashboard's "I applied" (`do_applied` in `jsa/web/routes_job.py`)
  returns "Recorded: you applied via ..." with no follow-up offer.
- Pipeline (`jsa/web/templates/pipeline.html`) flags overdue and quiet
  cards and has a "Move stage or set a follow-up" form behind a
  `<details>` that needs typing. Its forms post to existing endpoints:
  `/job/{id}/next` (`set_follow_up` in `jsa/web/routes_pipeline.py`,
  redirects to `/pipeline#app-{id}`) and `/job/{id}/stage` (`do_stage` in
  `jsa/web/routes_job.py`, returns to Pipeline unless `back=job`).
- Pipeline's quiet flag and `approvals.due_items` use the same rule: no
  due date and no event for `QUIET_DAYS`, so "overdue" and "quiet" never
  both apply to one card.
- The job page (`jsa/web/templates/job.html`, section `your-application`)
  loads the application with `SELECT *`, so `next_action` and `applied_at`
  are already available to the template.
- `approvals.set_stage` takes no actor argument; it records every stage
  event with `actor="human"` itself.
- Pipeline and job pages are covered by golden-page snapshots
  (`tests/golden_pages.py`, `tests/test_golden_pages.py`).
- `tests/test_followups.py` already guards that only the person sets a
  follow-up (`TestOnlyThePersonSetsAFollowUp.test_the_only_callers`).

No competitor claim is made; this fixes what the owner's own numbers show.

## Done when
- A test shows the job page, for an application at `applied` with no
  next action, renders a form posting to `/job/{id}/next` with the action
  text and a due date 7 days after `applied_at`; that it is absent when a
  next action exists or the stage is not `applied`; and that
  `applications.next_action` stays NULL after `POST /job/{id}/applied`
  until that form is posted.
- A test shows an `applied` card that is overdue or quiet renders the three
  buttons, and a card that is neither does not.
- Tests show each button posts to the existing endpoint and writes only
  what the owner pressed: "followed up" and "keep waiting" set
  `next_action_due` to today + 7 through `approvals.set_next_action`;
  "mark ghosted" posts `stage=ghosted` to `/job/{id}/stage`, which calls
  `approvals.set_stage` as the stage form does today.
- `test_the_only_callers` still passes unchanged (no new code path sets a
  follow-up or a stage).
- A test in `tests/test_today.py` shows Today counts quiet applications
  with no date, in the form the owner chose (see Owner decisions).
- Golden-page snapshots updated only for the Pipeline and job-page changes
  this plan makes; every other snapshot unchanged.
- Pipeline checked in the preview at phone and desktop widths, light and
  dark, on a copy of the tracker (`JSA_DB=<copy>`).
- Full suite passes; `tools/scan_secrets.py` clean.
- After: the counts above (dated and overdue, quiet, ghosted) re-read
  2 weeks after the build, recorded next to the "before".

## Steps
1. Move `FOLLOW_UP_DAYS = 7` from `jsa/cli.py` to `jsa/approvals.py`
   (the CLI imports it), so the CLI and web share one value. Existing
   tests must pass unchanged.
2. Offer on the job page: in the job route (`jsa/web/routes_job.py`, where
   it loads `application`), when status is `applied` and `next_action` is
   empty, compute the suggested due (local date of `applied_at` +
   `FOLLOW_UP_DAYS`) and pass it to `job.html`, which renders a small form
   in `your-application` posting `action` and `due` (hidden) to
   `/job/{id}/next` with the CSRF token. `do_applied` is not changed; its
   redirect already lands on this page. The endpoint is not changed either,
   so after pressing, the owner lands on Pipeline at that card. Test first,
   in `tests/test_followups.py`.
3. Buttons on overdue or quiet `applied` cards in
   `jsa/web/templates/pipeline.html`: three small forms, each a hidden-field
   post to the existing `/job/{id}/next` or `/job/{id}/stage` with the CSRF
   token, outside the `<details>`. Test first: rendered for overdue and
   quiet cards only, and not for stages other than `applied`.
4. "I followed up" and "keep waiting" both post a due date 7 days from today
   (server-rendered) to `/job/{id}/next`, with the action text the owner
   picks in Owner decisions. Test first: each writes only `next_action` and
   `next_action_due`, and no `application_events` row.
5. Today (`jsa/web/routes_today.py`, the `due` count built from
   `approvals.due_items(con, days=0)`): add quiet items (`days_out is None`)
   in the form the owner picks. Test first in `tests/test_today.py`.
6. Check Pipeline and the job page in the preview on a tracker copy
   (`JSA_DB=<copy>`), phone and desktop, light and dark; update golden
   snapshots for those two pages only.
7. CHANGELOG line; dated note on `docs/decisions/0003-application-lifecycle.md`
   with the before numbers.

## Out of scope
- Setting a follow-up, or moving a stage, without the owner pressing.
  No default follow-up written on "I applied".
- Sending or drafting a follow-up message (that is outreach, and paid).
- Changing `QUIET_DAYS` or what counts as quiet.
- Changing the `/job/{id}/next` or `/job/{id}/stage` endpoints, or adding
  a new caller of `set_next_action` or `set_stage`.
- The extension's "I applied" path (`jsa/web/routes_ext.py`): a later
  step, since it needs an owner checklist.
- Any write against the real tracker.

## Paid model calls
None.

## Owner decisions
Answered by the owner on 2026-12-04: yes to all four recommendations.
- "I followed up" sets only the next follow-up date; no application event.
- Today shows "due" and "quiet" as separate numbers.
- 7 days for both "remind me" and "keep waiting".
- Action text: "follow up again if no reply" (after "I followed up") and
  "check for a reply" (after "keep waiting").

Questions as proposed:
- Should "I followed up" record an application event (it is something the
  owner did, and it would reset the quiet count), or only set the next
  follow-up date? Recommended: only the date, since events change status
  history and `set_next_action` deliberately writes none.
- Today: one combined "Follow-ups due" number, or "due" and "quiet"
  shown apart? Recommended: apart, so a date the owner set stays distinct.
- Is 7 days right for both "remind me" and "keep waiting"? Recommended:
  yes, matching the existing `FOLLOW_UP_DAYS`.
- Action text for the two date buttons. Recommended: "follow up again if
  no reply" (after "I followed up") and "check for a reply" (after "keep
  waiting").

## Risks and undo
- More buttons on Pipeline cards could crowd phone widths; check in the
  preview. A misplaced "mark ghosted" press is undone with the existing
  stage form (ghosted to applied keeps the submission record, per
  `approvals.set_stage`).
- Golden-page snapshots for Pipeline and job pages will change; a diff
  outside those two pages means something else moved.
- No schema change; reverting the commit removes everything.

## Refinement log
- 2026-12-03: created from IDEAS.md item 2, with the tracker baseline and
  the existing follow-up code above.
- 2026-12-03 (pass 1): re-measured the baseline read-only (unchanged: 22
  at applied, 8 dated and all overdue by 38 days on average, 22 quiet,
  1 ghosted, 31 to 61 days since applying). Corrected two code facts:
  `/job/{id}/stage` lives in `routes_job.py`, and `set_stage` has no actor
  argument. Moved the offer from the "I applied" redirect to the job page
  itself (shows on any visit while no next action is set; `do_applied`
  untouched). Split the shared-constant move into its own step, added the
  preview and golden-snapshot step, made each "Done when" a named test, and
  moved the button text into Owner decisions with recommendations. Read
  one night-shift note (2026-12-04-simplify-autofill.md); it does not bear
  on this plan. Ready: set to proposed.

## Build notes
Built 2026-12-04 on `plan/follow-up-answers`, from a84428d.
- Steps 1-5 and 7 done, tests first; step 6 partly (see below).
- Before (re-read 2026-12-04, read only): 22 at `applied`, 8 dated and all
  overdue, 14 quiet with no date, 1 ghosted.
- On a tracker copy with this code (test client, counts only): Today reads
  8 due and 14 gone quiet; 22 applied cards show the three answers (8
  overdue + 14 quiet), 14 applied job pages show the offer, no other stage
  does, and page loads wrote nothing.
- Review fix (2026-12-04): the first build counted quiet at every live
  stage, so Today read 61 (40 saved, 7 ready, 14 applied). Quiet now counts
  applied and later only, the Today test has a quiet saved and ready row
  that would have caught it, and Pipeline's `first-quiet` anchor sits on
  the first quiet sent card, the one with the answers.
- Golden pages, before and after: only the applied job's page, Pipeline
  and Today differ. Today's change is step 5's new row, which the "every
  other snapshot unchanged" line did not foresee.
- Deviations: steps 2-4 went in one commit (they share one test file).
  Pipeline gained a `first-quiet` anchor so Today's quiet row links to the
  first quiet applied card, as "Follow-ups due" links to `first-due`.
- Visual check: done by the session on 2026-12-04 on a tracker copy
  (Pipeline at phone light and dark and desktop dark, the job-page offer,
  Today's row): no console errors; on a phone the three buttons stack in
  three rows with no overlap. The builder could not run it (the preview
  tool could not start this worktree's server).
- Left: re-read the counts two weeks after the build (about 2026-12-18).
