# Plan: Workday boards take turns
Status: drafting
Refinement passes: 0
Proposed:
Approved:

Backlog item 7b. Not from a night-shift note: found in the tracker's own
run records on 2026-12-09.

## Goal
Every Workday employer board the owner follows gets asked again within a
week or so, instead of the same one or two boards at the front of the list
meeting Workday's rate limit and leaving all the others "not reached" run
after run. The owner sees, in `jsa daily` and the dashboard's feed banner,
a different Workday board asked first each run, and new postings from
Workday employers again.

## Why
Measured 2026-12-09 from the tracker, read only, counts only:
- 12 Workday boards are followed (all in `jsa/resources/companies.yaml`;
  none in the Canada or UK lists).
- No Workday board has added a posting since 2026-11-15 (24 days). Before
  that they added 96 postings in September, 75 in October and 35 in
  November.
- The last two daily runs (2026-12-07, 2026-12-08): the first Workday board
  asked met the limit (429 after the 80 s of waits in `jsa/sources.py`),
  `_workday_send` paused every Workday board for the rest of the run, and
  10 to 11 other boards were "not reached (Workday paused)".
- In `sources`: 10 of the 12 Workday boards were last asked on 2026-12-04;
  11 of 12 have no `last_ok_at` (the column came with feed-health on
  2026-12-03, so "none since then").
- Cause in the code: `discover()` in `jsa/discover.py` walks the entries in
  file order, so the same Workday boards are always asked first. The
  CHANGELOG's feed-health entry already says that "under that run-wide
  pause each Workday board may actually be asked less often than weekly";
  this plan closes that gap.
- What the boards are worth: 206 postings ever came from Workday boards,
  9 of them scored 0.8 or above (4 still open), against 279 of 3,497 over
  all feeds. 0 applications so far came from a Workday posting. So this is
  a coverage fix, not a big yield win: the honest reason to do it is that
  the owner chose these employers and is currently hearing nothing from
  11 of them.

To check in a refinement pass: the exact count of daily runs since
2026-12-03 in which some Workday board was "not reached", and per board,
the runs since it was last asked.

## Done when
- A unit test with three fictional Workday boards: in run 1 the first board
  meets the limit and the other two are not reached; in run 2 a board not
  asked in run 1 is asked first. The test fails before the change.
- Non-Workday feeds keep their order (a test that the list of non-Workday
  entries is unchanged).
- The full suite passes.
- After the owner's next two daily runs (not run by the builder), the
  number of distinct Workday boards asked across those runs is above the
  before figure of 2 (counted from `daily_runs.summary_json`, read only).

## Steps
1. Write the failing test first, in `tests/test_workday_ratelimit.py`,
   reusing that file's fictional-board setup: two `discover()` runs against
   a scratch tracker (`JSA_HOME`/`db_path`), with the first-asked board
   returning 429.
2. In `jsa/discover.py`, before the loop in `discover()`: reorder only the
   Workday entries among the Workday positions, longest since last asked
   first (`sources.last_polled_at`, never-asked first, ties in file order).
   Every other entry stays where it is. A helper with its own small test.
3. Leave `_workday_send`'s pause, back-off and the 1/2/4/7-day window
   (`next_try`) unchanged: still one limit met per run at most, so the
   number of Workday requests per run does not grow.
4. A CHANGELOG line, and a dated note on ADR 0009 with the before count.

## Out of scope
- Asking Workday more often, retrying after the pause, or anything that
  raises the request rate. The pause stays.
- Dropping or adding Workday boards (the owner's list).
- Running `jsa discover` or `jsa daily` against the real tracker.

## Paid model calls
None.

## Owner decisions
None yet. A refinement pass may raise one: whether to order by "longest
since last asked" or by the employer's `priority` in companies.yaml first.

## Risks and undo
- A board the owner cares most about may be asked later in the order than
  today. With one limit per run it still gets its turn within about 12
  runs. Undo: revert the one commit; the order goes back to file order.
- No effect on US scoring or matching: only the order of requests changes.

## Refinement log
- 2026-12-09: started (pass 0) from the tracker's run records; before
  figures above measured read-only.
