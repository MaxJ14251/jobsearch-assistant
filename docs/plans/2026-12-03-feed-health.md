# Plan: Feed health across runs
Status: built on plan/feed-health (3a39ba3)
Refinement passes: 0
Proposed:
Approved: 2026-12-03

## Goal
When a feed keeps failing, the owner sees which feeds are stale and since
when, in the daily banner and `jsa daily` output, instead of a daily run
that is simply "failed" every day. A feed refused for a rate limit run
after run is tried less often (fewer requests, never a workaround), and a
known, already-reported limit no longer marks the whole daily run failed.

## Why
Measured 2026-12-03 from the owner's tracker (read only, counts only):
- 14 daily runs recorded; the last 10 in a row (2026-11-08 to 2026-11-29)
  are `ok = 0`, and in every one the failed step is `discover`. Backup and
  inbox succeeded each time.
- In the latest runs 13 of 56 feeds fail: all 12 enabled Workday boards
  (`FAIL WorkdayRateLimited`) and The Muse (`rate limited by The Muse (403)`).
  The first failing run had 1 failed feed (The Muse).
- The newest Workday posting in the tracker was discovered 2026-11-15; on
  2026-11-29 all 12 Workday boards were polled within about two minutes,
  which matches the first board waiting out its 429s (80 s) and the rest
  failing at once under the run-wide pause in `jsa/sources.py`
  (`_workday_send`, `WORKDAY_PAUSE_S`).
- No daily run has ever been marked seen (`daily_runs.seen_at` is empty for
  all 14), so the banner has not been reaching the owner either.
- Workday boards hold 206 of 2,750 tracked jobs and 7 of 86 applications.

Not checked yet: whether the 429 now comes on the very first Workday
request of a run (an address-level block) or after some requests; that
needs a look at the request log or one careful probe (see Owner decisions).

## Done when
- A test shows a feed that failed with a rate limit on its last 2 runs is
  not requested on the next run inside its back-off window, and is reported
  as "skipped: rate limited N runs in a row, next try <date>".
- A test shows Workday boards not reached because of the run-wide pause are
  reported as "not reached (Workday paused)", and do not add to their
  failure streak.
- A test shows a daily run whose only `discover` failures are feeds already
  in back-off is reported per the owner's decision below (not `failed` if
  the owner picks the recommended option), and that a new kind of failure
  still marks it failed.
- `jsa daily` output and the dashboard banner list each failing or skipped
  feed with the days since its last successful poll.
- Full suite passes; `tools/scan_secrets.py` clean.
- After: one `jsa discover` on a copy of the tracker (`JSA_DB=<copy>`)
  shows the count of Workday requests made, recorded next to the "before"
  (to be measured in a refinement pass).

## Steps
1. Schema: add `fail_streak INTEGER DEFAULT 0` and `last_ok_at TEXT` to
   `sources` through `db.upgrade` (`jsa/db.py`, `jsa/resources/schema.sql`).
   Test first: upgrading an old tracker adds both columns and keeps rows.
2. `db.mark_source_polled` (`jsa/db.py`) sets `last_ok_at` and resets the
   streak on `ok`, adds 1 on a failure. Test first in a new
   `tests/test_feed_health.py`.
3. `discover()` (`jsa/discover.py`) skips a source inside its back-off
   window: after 2 failures in a row, wait 1 day, then 2, 4, capped at 7,
   so every feed is still tried at least weekly. Report it with a
   `SourceReport` status starting "skipped". Test first.
4. Workday pause (`jsa/sources.py`, `_workday_send`): boards not reached
   because of the run-wide pause get a distinct status and do not count
   toward the streak; the board that met the 429 does. Extend
   `tests/test_workday_ratelimit.py` first.
5. Daily run (`jsa/daily.py`, `Run.ok`, `summarize`): carry, per failing
   or skipped feed, its name and days since `last_ok_at` in
   `summary["feeds"]`; apply the owner's choice on what counts as failed.
   Extend `tests/test_daily.py` first.
6. Banner (`jsa/web/routes_misc.py` and its template): show the stale-feed
   list. Check in the preview at phone and desktop widths, light and dark.
7. CHANGELOG line; dated note on ADR 0009 (the feed list) with the before
   and after numbers.

## Out of scope
- Anything that gets around a rate limit or bot check: proxies, other
  addresses, changed or rotated user agents, headless browsers, cookies.
- Disabling or removing a board from `companies.yaml`; that is the owner's.
- Changing The Muse's key or settings.
- Any write against the real tracker; tests use fixtures, the after-check
  uses a copy.

## Paid model calls
None.

## Owner decisions
Answered by the owner in chat, 2026-12-03, when approving at pass 0 (before
any refinement pass, so the "before" Workday request count is not yet
measured: take it as the first step of the build, on a copy).
- A daily run whose only failures are feeds already in back-off does NOT
  count as failed: mark it ok and list the stale feeds in the banner, so
  "failed" means something new went wrong.
- Back-off schedule: as proposed. Start after 2 failures in a row, then
  wait 1, 2, 4 and 7 days, capped at 7, so every feed is tried at least
  weekly.
- No Workday probe. The builder makes no extra request to any Workday
  board; the ADR note says the first-request question is unchecked.

## Risks and undo
- A feed in back-off misses postings for up to a week; the weekly cap and
  the banner's list keep that visible. US results: only the 12 Workday
  boards and The Muse are affected today; the 43 working feeds are polled
  as now.
- The new columns are additive; reverting the commit leaves them unused and
  harmless.

## Refinement log
- 2026-12-03: created from IDEAS.md item 1, with the tracker baseline above.
- 2026-12-03: approved by the owner at pass 0, with the three owner decisions answered above.

## Build notes
Built 2026-12-03 by the builder on `plan/feed-health`, one commit per step:
225d1e3 (steps 1-2), aa805ef (3), 64c20fd (4), ba92807 (5-6), 3cd3684 (7).

Steps done:
1-2. `sources.fail_streak` and `sources.last_ok_at` (additive); upgrade
   fills them from the old columns: `last_ok_at = last_polled_at` where the
   last status was ok, `fail_streak = 1` where it was a FAIL.
   `mark_source_polled` resets/stamps on ok, adds one otherwise.
   Tests: `tests/test_feed_health.py` TestSchema, TestMarkPolled.
3. Back-off in `discover()` (`BACKOFF_DAYS = (1, 2, 4, 7)`, `next_try`).
   Tests: TestBackOff (skip inside the window with the exact status text,
   window sizes, retry outside it, non-rate-limit failures not backed off).
4. `WorkdayPaused` / `FetchResult.not_reached`: boards not reached are
   reported "not reached (Workday paused)" and their record is untouched.
   Tests: `tests/test_workday_ratelimit.py`
   `test_a_board_not_reached_under_the_pause_says_so`,
   `test_boards_not_reached_keep_their_streak`.
5-6. `daily.feed_list`, `summary["feeds"]` (now a list of name, kind,
   state, detail, known, days), stale-feed lines in `jsa daily` output, and
   the banner list. Tests: `tests/test_daily.py` TestStaleFeeds.
7. CHANGELOG line; ADR 0009 note with the numbers below.

Deviations (small, inside the goal):
- "Already in back-off" is read as: skipped by back-off, not reached under
  the Workday pause, or a rate-limit failure whose previous poll was also a
  rate-limit failure (the second limit in a row, which is the one that
  starts back-off). A first limit, or any other failure, still fails the run.
- Only rate-limit failures back off (the goal's wording); a broken feed
  (404, timeout) is still asked every run and still fails the run.
- "Wait N days" counts local calendar days from the last poll: after 2
  failures the next day's run tries again (1 day), after 3 one daily run
  is skipped, and so on to a weekly try.
- The banner lives in `jsa/web/templates/base.html`, fed by
  `daily_banner` in `jsa/web/__init__.py`, not `routes_misc.py`; only the
  template changed.
- The upgrade seeds the new columns from the old ones (above), so the
  owner's 13 failing feeds start at streak 1 rather than 0.
- Steps 5 and 6 were committed together (one test class covers both).

Measured, one `jsa discover` on a copy of the tracker each (JSA_HOME
scratch home, requests counted through `sources.REQUEST_GUARD`; no extra
requests):
- Before: 3 Workday requests (the first board's listing, 429 three
  times), 1 The Muse request, 13 feeds failed, 140 new postings, 226 s.
- After: 3 Workday requests, 1 The Muse request; 2 feeds failed (both a
  repeated limit, so known), 11 Workday boards not reached; 0 new
  failures, so `jsa daily` would mark the run ok; 140 new, 231 s.
- Requests drop from the next run on, when back-off starts (streak 2).
  None of the 13 has a recorded last good poll, so they show "never
  worked on record" until they next succeed.
- Full suite: 2201 tests OK (29 skipped). `tools/scan_secrets.py` clean.

Left for the owner's session:
- Step 6's visual check: the banner's stale-feed line in the preview at
  phone and desktop widths, light and dark (not possible from the builder).
  It is a `.meta` line under the banner's counts, one entry per feed.
- The first-request question stays unchecked (no probe, as decided).

Review fix, 2026-12-03 (f3268c7, 3a39ba3): the reviewer blocked on a first
Workday limit met on a detail request, which left that board "ok" (streak
reset), paused Workday, and made every later board "not reached" and
known, so the daily run was ok, possibly forever. Now a limit met partway
(`SourceReport.limited`) counts toward the streak and back-off (and still
stamps `last_ok_at`, since postings were read), and is news the first time;
a not-reached board is known only when this run's Workday limit was, or
it is itself in back-off. Test:
`tests/test_workday_ratelimit.py`
`test_a_first_limit_on_a_detail_request_fails_the_run`; the reviewer's
repro now shows the run failed with Alpha named. Also: "due at least
weekly" wording (a Workday board under the pause may be asked less often),
and the schema's `created_at` alignment restored. The before/after
numbers above were measured before this fix and were not re-run (one
discover run each was the limit).
