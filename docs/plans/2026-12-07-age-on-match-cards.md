# Plan: Posting age on every match card
Status: drafting
Refinement passes: 0
Proposed:
Approved:

From night-shift note 2026-12-07-ghost-jobs-stale-postings.md (candidate 1).

## Goal
Every match card (the Matches page and Turbo) shows how old the posting is,
for example "posted 12 days ago", or "posting date unknown" when the board
gives none, next to the flags already there. The owner sees at a glance
which strong matches are fresh and which have sat on a board for months,
before pressing Save. Nothing is hidden or re-ranked by age.

## Why
- Tracker, read only, 2026-12-07: 125 open strong (0.8 or above) unreviewed
  matches; 123 carry a posting date. By age: 5 posted in the last 7 days, 13
  in 7 to 30 days, 50 in 30 to 90, 54 more than 90 days ago. Sources: 59
  Greenhouse, 49 Ashby, 13 The Muse, 3 RSS, 1 Workday.
- The match card (`jsa/web/templates/card.html`, macro `match_card`) shows
  score, title, company, location, degree, clearance, years and stack flags,
  and no date. Pipeline shows "posted <date>" only for the saved stage
  (`jsa/web/templates/pipeline.html`, line 55, from
  `jsa/web/routes_pipeline.py` via `db.posted_date`).
- The owner's own record (IDEAS.md, 2026-12-04): 23 of 28 applications went
  out more than 30 days after the posting date.
- Public sources that stale listings are the top "ghost job" complaint are,
  for now, a search summary in the night-shift note and not read pages: a
  lead, not evidence. To be sourced or dropped in refinement; the plan does
  not depend on them.

## Done when
- A test renders `match_card` for a row with a posting date and one without,
  and finds "posted N days ago" and "posting date unknown".
- A test covers a windowed feed (rss, themuse, usajobs: `sources.WINDOWED_KINDS`)
  and checks the card's wording follows the owner's decision below.
- Saved and applied cards on Matches (built by `_pipeline_rows` in
  `jsa/web/__init__.py`, which does not select `posted_at` today) show the
  age too.
- Measured after, on the real tracker read only: the share of open strong
  unreviewed match cards with a visible age equals the share with a posting
  date (123 of 125 on 2026-12-07; before: 0 of 125 shown).
- Full suite and `tools/scan_secrets.py` pass; a CHANGELOG line.

## Steps
1. Test first: a template test for `match_card` with a fictional row
   (posted_at set, posted_at empty). Check where existing card tests live
   (`tests/test_matches_triage.py`, `tests/test_turbo.py`) and add there.
2. A display-only helper `posted_age(stamp, today)` next to `posting_flag`
   in `jsa/web/__init__.py`, using `db.posted_date`; registered as a Jinja
   global. Returns the text and a title (the date itself).
3. Use it in `card.html`'s flags row.
4. Add `m.posted_at` (and the source kind, if the windowed wording needs it)
   to `_pipeline_rows`' SELECT.
5. Measure after, read only; CHANGELOG line.

## Out of scope
- Ranking, sorting, filtering or hiding by age (that is "Fresh first",
  which waits for evidence that age matters for replies).
- Any change to discovery, scoring or stage. No new board requests.

## Paid model calls
None.

## Owner decisions
- Wording for windowed feeds, whose posting date may be when the feed
  picked it up: same "posted N days ago", or "seen since <date>". To be
  settled in refinement with a recommendation.

## Risks and undo
- Display only; undo is reverting the template line and the helper.
- Wrong age if a board's date format isn't read: `db.posted_date` returns
  None, never a guess, so the card says "posting date unknown".

## Refinement log
- 2026-12-07: drafted from IDEAS.md item 7 (pass 0). Counts above taken
  read only.
