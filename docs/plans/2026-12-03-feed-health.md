# Plan: Feed health across runs
Status: approved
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
