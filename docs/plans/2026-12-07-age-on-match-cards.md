# Plan: Posting age on every match card
Status: built on plan/age-on-match-cards (see git log)
Refinement passes: 1
Proposed: 2026-12-07
Approved: 2026-12-08

From night-shift note 2026-12-07-ghost-jobs-stale-postings.md (candidate 1).

## Goal
Every match card (the Matches page and Turbo, and the owner's own saved and
applied cards on Matches) shows how old the posting is, for example "posted
12 days ago", or "posting date unknown" when the board gives none, in the
flags row next to the flags already there. Hovering shows the date itself.
The owner sees at a glance which strong matches are fresh and which have sat
on a board for months, before pressing Save. Nothing is hidden, sorted or
re-ranked by age.

## Why
- Tracker, read only, 2026-12-07 (pass 1): 110 open strong (0.8 or above)
  unreviewed matches; 108 carry a posting date that `db.posted_date` reads.
  By age: 6 posted in the last 7 days, 12 in 8 to 30 days, 41 in 31 to 90,
  49 more than 90 days ago. Sources: 51 Greenhouse, 47 Ashby, 8 The Muse,
  3 RSS, 1 Workday. Across all 1,598 open unreviewed cards, 1,568 have a
  readable date. (The draft's 125 / 123 was taken earlier the same day;
  discovery closed or the owner triaged some since.)
- No match card shows a date today. The card (`jsa/web/templates/card.html`,
  macro `match_card`, used by `matches.html` and `turbo.html`) shows score,
  title, company, location, degree, clearance, years and stack flags. Only
  Pipeline's saved stage shows "posted <date>" (`jsa/web/templates/pipeline.html`
  line 55, from `jsa/web/routes_pipeline.py` line 149 via `db.posted_date`).
- The data is not even loaded for the card: the view the cards come from,
  `v_new_matches` (`jsa/resources/schema.sql`, line 450), does not select
  `posted_at`, and neither does `_pipeline_rows` (`jsa/web/__init__.py`,
  line 340), which builds the owner's saved and applied cards on Matches
  (75 live applications; 69 have a readable date).
- The owner's own record (IDEAS.md, 2026-12-04): 23 of 28 applications went
  out more than 30 days after the posting date.
- Dropped in pass 1: the night-shift note's public "ghost job" survey
  figures. They were a search summary, not read pages, and this plan does
  not need them: the tracker numbers above are the case.

## Done when
- A test renders the Matches page (`/?anywhere=1`) with fictional jobs, one
  with `posted_at` 12 days before the test's today and one with no
  `posted_at`, and finds "posted 12 days ago" on the first card and
  "posting date unknown" on the second.
- The same check passes on Turbo (`/turbo`) for the dated job.
- A saved application's card on Matches shows its age (the `_pipeline_rows`
  path).
- Unit tests of the helper: today gives "posted today", 1 day gives
  "posted 1 day ago", a date after today gives "posted today" (never a
  negative age), an unreadable stamp gives "posting date unknown".
- `tests/test_view_sync.py` and the other tests touching `v_new_matches`
  (`test_folding*.py`, `test_live_map.py`, `test_country_*.py`,
  `test_learning.py`, `test_turbo.py`) still pass: the changed view is
  replaced on an existing tracker by `_sync_views` (`jsa/db.py`).
- Measured after, on the real tracker read only: open strong unreviewed
  cards with a visible age equal those with a readable date (108 of 110 on
  2026-12-07; before: 0 shown).
- Full suite and `tools/scan_secrets.py` pass; a CHANGELOG line.

## Steps
1. Tests first, in `tests/test_matches_triage.py` (it already builds the
   Matches app on the `Tracker` fixture from `tests/test_turbo.py`): the
   page checks in "Done when", with fictional rows. The helper's unit tests
   can sit in the same file.
2. Add `r.posted_at` to `v_new_matches` in `jsa/resources/schema.sql`, after
   `r.country`, with a one-line comment. No other column, no join. Run
   `tests/test_view_sync.py` to confirm an existing tracker picks it up.
3. Add `m.posted_at` to `_pipeline_rows`' SELECT in `jsa/web/__init__.py`.
4. A display-only helper `posted_age(stamp, today=None)` next to
   `posting_flag` in `jsa/web/__init__.py`: reads the stamp with
   `db.posted_date`, returns `{"text": "posted N days ago", "title": "Posted
   <date>, as the board gives it"}`, or `{"text": "posting date unknown",
   "title": "The board gives no posting date"}`. Register it as
   `env.globals["posted_age"]`, like `posting_flag`.
5. In `card.html`'s flags row, after the years flag:
   `{% set pa = posted_age(r.posted_at) %}<span class="flag" title="{{ pa.title }}">{{ pa.text }}</span>`.
6. Measure after, read only (the same query as the baseline); CHANGELOG line.

## Out of scope
- Ranking, sorting, filtering or hiding by age (that is "Fresh first",
  which waits for evidence that age matters for replies).
- Pipeline's own "posted <date>" flag: leave it as it is.
- Any change to discovery, scoring, sources or stage. No new board requests.
- A "seen on the board for N days" count (the night-shift note's second
  half): not planned here.

## Paid model calls
None.

## Owner decisions
None. The draft asked how to word windowed feeds (RSS, The Muse, USAJOBS),
in case their date was when discovery picked the posting up. Checked in
pass 1: every board's `posted_at` is the date the feed itself states
(`jsa/sources.py`: RSS `published` or `updated`, The Muse
`publication_date`, USAJOBS `PublicationStartDate`), never a discovery
time, so one wording fits all. Where a board falls back to an "updated"
date (RSS, Greenhouse), the age may read younger than the first posting;
the hover text says the date is "as the board gives it".

## Risks and undo
- Display only, plus one column added to a view. Undo: revert the template
  line, the helper, the `_pipeline_rows` column and the view column;
  `_sync_views` puts the old view back on the next start.
- Wrong age if a board's date format isn't read: `db.posted_date` returns
  None, never a guess, so the card says "posting date unknown".
- The owner's US results: unchanged; no list, filter or score changes.

## Refinement log
- 2026-12-07: drafted from IDEAS.md item 7 (pass 0). Counts above taken
  read only.
- 2026-12-07 (pass 1): found that `v_new_matches` and `_pipeline_rows` don't
  load `posted_at`, so added a view step (`_sync_views` handles existing
  trackers) and named the tests touching the view. Settled the windowed-feed
  wording from `jsa/sources.py` (board-stated dates everywhere), so no owner
  decision is left. Re-took the baseline (110 / 108). Dropped the unsourced
  survey figures. Made "Done when" checkable page by page. Set proposed.

## Council 2026-12-08
Votes (5/5 YES; `Council approves plans` is off, so the plan stays
`proposed` for the owner):
- tech-lead: VOTE: YES - display only, about 30 lines plus tests, no schema
  or protected path; meets every "Done when" item once the build follows
  the Final Design below.
- explorer: VOTE: YES - medium blast radius (two owner pages, one shared
  macro), no missed caller or breaking test; small debt.
- red-team: VOTE: YES - no open blockers; its one major (the plan body
  sends a builder to `schema.sql`) is closed by the override below.
- qa-security: VOTE: YES - on condition that `posted_age` catches
  `OverflowError`/`OSError`/`ValueError` from `db.posted_date` (with a test),
  the loader keys rows on `job_id` falling back to `id`, and the build
  follows the Final Design rather than Steps 2-3.
- builder: VOTE: YES - clear and buildable, about 1.5-2.5 hours, 6 files,
  about 8 tests.

**The Final Design overrides Steps 2 and 3 and the `test_view_sync` "Done
when" bullet.** No change to `v_new_matches`, `jsa/resources/schema.sql`
(protected) or the `_pipeline_rows` SELECT. If the builder or reviewer
finds any `schema.sql` change in the branch, stop and flag it. That bullet
reads instead: no view or schema change; the full suite passes.

Final Design:
1. Tests first in `tests/test_matches_triage.py` (the `Tracker` fixture),
   fictional rows, bare ISO dates computed from `date.today()`: Matches
   (`/?anywhere=1`) shows "posted 12 days ago" on a dated card and
   "posting date unknown" on an undated one; the same on `/turbo`; a saved
   card shows its age after save and reload; helper unit tests with an
   injected `today=` (today, 1 day, a future date, an unreadable stamp, an
   overflowing all-digit stamp); a row with no `posted_at` key shows the
   unknown text; a folded card shows its best copy's date. Assert on the
   date, not the full hover text.
2. `posted_age(stamp, today=None)` in `jsa/web/__init__.py` beside
   `posting_flag`, registered in `env.globals`. It reads the stamp with
   `db.posted_date` inside `try/except (OverflowError, OSError, ValueError)`.
   The age in days is never below 0. Text: "posted today", "posted 1 day
   ago", "posted N days ago". Title: "Posted <ISO date>, as the board gives
   it for this copy", built from `date.isoformat()`, never the raw stamp.
   Otherwise: "posting date unknown" / "The board gives no posting date".
3. Matches: `attach_posted_at(con, rows)` beside `attach_text_years`
   (`?` placeholders, chunks of 500, key `r.get("job_id", r.get("id"))`),
   called in `routes_matches.matches` right after
   `attach_text_years(shown_con, rows)`, which covers new cards and the
   owner's own saved and applied cards.
4. Turbo: no new helper; its existing by-id SELECT also reads `posted_at`
   and sets `r["posted_at"]` in the existing loop.
5. `card.html` flags row, after the years flag:
   `{% set pa = posted_age(r.posted_at) %}<span class="flag" title="{{ pa.title }}">{{ pa.text }}</span>`
   (autoescaped).
6. CHANGELOG line, naming the folded-card limit. After-measure read-only
   (`mode=ro`), counting cards whose helper output is a date, recorded here.
Files: `jsa/web/__init__.py`, `jsa/web/routes_matches.py`,
`jsa/web/routes_turbo.py`, `jsa/web/templates/card.html`,
`tests/test_matches_triage.py`, `CHANGELOG.md`.

Size: major (6 files, over the gate's 3; no protected path).

Open majors: none.
Accepted limits:
- A folded card shows the best-scoring copy's date, so a repost can read
  younger. The hover says "for this copy".
- Near midnight an age can be a day off.
- A future date reads "posted today", and the hover shows the raw date.
Follow-up noted, not in this plan: Pipeline's "posted <date>" wording
differs from the card's.

Dissent: none. Paid model calls: none. Owner decisions: none.

## Owner decision 2026-12-08
The owner approved the plan in chat ("Approve it"), as the council's
Final Design describes it: the Final Design overrides Steps 2 and 3, and any
`schema.sql` change found in the branch stops the build.

## Build notes
Built 2026-12-08 on `plan/age-on-match-cards` from 1edec51, following the
Council's Final Design (steps 1 to 6). No change to `v_new_matches`,
`schema.sql` or the `_pipeline_rows` SELECT.
- Files: `jsa/web/__init__.py` (`posted_age`, `attach_posted_at`),
  `jsa/web/routes_matches.py`, `jsa/web/routes_turbo.py`,
  `jsa/web/templates/card.html`, `tests/test_matches_triage.py`, `CHANGELOG.md`.
- Tests: 14 new (helper incl. future date and overflow, the three caught
  errors, loader keys and 500-chunks, Matches, Turbo, saved card, folded
  card). Full suite 2523 tests OK (29 skipped); `tools/scan_secrets.py` clean.
- Deviation: the overflow test uses an 18-digit stamp; a 13-digit one is a
  valid year-2286 date and correctly reads "posted today".
- After-measure, tracker read only (`mode=ro`), counts only, 2026-12-08:
  open strong (0.8 or above) unreviewed cards 120, of which 117 show an age
  (before: 0 shown); all open unreviewed 1767, 1731 with an age. The three
  strong cards without one have no readable date, so they say "posting date
  unknown". (The plan's 110 / 108 baseline has drifted since discovery ran.)
- Left open: reviewer pass on the branch; Pipeline's "posted <date>" wording
  differs from the card's (noted in the plan, not changed).
