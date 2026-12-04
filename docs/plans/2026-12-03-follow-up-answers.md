# Plan: Follow-ups you answer in one press
Status: drafting
Refinement passes: 0
Proposed:
Approved:

## Goal
After the owner records "I applied" on the dashboard, the confirmation
offers a follow-up already filled in ("follow up if no reply", due 7 days
after applying) that the owner sets with one press, or ignores. On Pipeline,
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
  `<details>` that needs typing; both post to existing endpoints
  (`/job/{id}/stage`, `/job/{id}/next` in `jsa/web/routes_pipeline.py`).
- `tests/test_followups.py` already guards that only the person sets a
  follow-up (`TestOnlyThePersonSetsAFollowUp.test_the_only_callers`).

No competitor claim is made; this fixes what the owner's own numbers show.

## Done when
- A test shows the dashboard "I applied" response, when the application has
  no next action, carries a prefilled follow-up form (action text and a due
  date 7 days after `applied_at`), and that nothing is written to
  `next_action` until that form is posted.
- A test shows an `applied` card that is overdue or quiet renders the three
  buttons, and a card that is neither does not.
- Tests show each button posts to the existing endpoint and writes only
  what the owner pressed: "followed up" and "keep waiting" set
  `next_action_due` to today + 7 through `approvals.set_next_action`;
  "mark ghosted" moves the stage through `approvals.set_stage` with
  `actor='human'`, as the stage form does today.
- `test_the_only_callers` still passes unchanged (no new code path sets a
  follow-up or a stage).
- A test shows Today's due count includes quiet applications with no date.
- Pipeline checked in the preview at phone and desktop widths, light and
  dark, on a copy of the tracker (`JSA_DB=<copy>`).
- Full suite passes; `tools/scan_secrets.py` clean.
- After: the counts above (dated and overdue, quiet, ghosted) re-read
  2 weeks after the build, recorded next to the "before".

## Steps
1. Offer after "I applied": in `do_applied` (`jsa/web/routes_job.py`),
   when the application has no `next_action`, pass a suggested due date
   (applied date + `FOLLOW_UP_DAYS`) to the job page, which renders a small
   form posting to `/job/{id}/next`. Move `FOLLOW_UP_DAYS` to
   `jsa/approvals.py` so the CLI and web share it. Test first, in
   `tests/test_followups.py`.
2. Buttons on overdue or quiet `applied` cards in
   `jsa/web/templates/pipeline.html`: three small forms, each a hidden-field
   post to the existing `/job/{id}/next` or `/job/{id}/stage` with the CSRF
   token, outside the `<details>`. Test first: rendered for overdue and
   quiet cards only.
3. "I followed up" and "keep waiting" both set a due date 7 days from today
   through the existing endpoint, with different action text. Decide the
   text with the owner (see Owner decisions). Test first.
4. Today's count (`jsa/web/routes_today.py`): count quiet items from
   `approvals.due_items` as well as overdue ones, or show them as a second
   number (owner's choice). Test first.
5. CHANGELOG line; dated note on ADR 0003 (application lifecycle) with the
   before numbers.

## Out of scope
- Setting a follow-up, or moving a stage, without the owner pressing.
  No default follow-up written on "I applied".
- Sending or drafting a follow-up message (that is outreach, and paid).
- Changing `QUIET_DAYS` or what counts as quiet.
- The extension's "I applied" path (`jsa/web/routes_ext.py`): a later
  step, since it needs an owner checklist.
- Any write against the real tracker.

## Paid model calls
None.

## Owner decisions
- Should "I followed up" record an application event (it is something the
  owner did, and it would reset the quiet count), or only set the next
  follow-up date? Recommended: only the date, since events change status
  history and `set_next_action` deliberately writes none.
- Today: one combined "Follow-ups due" number, or "due" and "quiet"
  shown apart? Recommended: apart, so a date the owner set stays distinct.
- Is 7 days right for both "remind me" and "keep waiting"?

## Risks and undo
- More buttons on Pipeline cards could crowd phone widths; check in the
  preview. A misplaced "mark ghosted" press is undone with the existing
  stage form (ghosted to applied keeps the submission record, per
  `approvals.set_stage`).
- No schema change; reverting the commit removes everything.

## Refinement log
- 2026-12-03: created from IDEAS.md item 2, with the tracker baseline and
  the existing follow-up code above.
