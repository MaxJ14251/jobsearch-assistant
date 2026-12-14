# Plan: Workday boards take turns
Status: built on plan/workday-take-turns (2159a1a)
Refinement passes: 2
Proposed: 2026-12-09
Approved: 2026-12-14 (the owner, option a)

Backlog item 7b. Not from a night-shift note: found in the tracker's own
run records on 2026-12-09.

## Goal
Every Workday employer board the owner follows gets its turn to be asked,
instead of the same board at the front of the list meeting Workday's rate
limit and leaving all the others "not reached" run after run. The owner
sees, in `jsa daily` and the dashboard's feed banner, a different Workday
board asked first each run.

Read this first (pass 1): every Workday request since 2026-12-04 has met
the limit, on the first board asked. Taking turns spreads that failure
across the boards; on its own it brings back no postings while the limit
lasts. See "Owner decisions".

## Why
Measured 2026-12-09 from the tracker, read only, counts only:
- 12 Workday boards are followed (all in `jsa/resources/companies.yaml`;
  none in the Canada or UK lists).
- No Workday board has added a posting since 2026-11-15 (24 days). Before
  that they added 96 postings in September, 75 in October and 35 in
  November.
- Daily runs since feed health (2026-12-03): 6 recorded in `daily_runs`.
  5 of them carry per-feed records with kinds (runs 16 to 20, 2026-12-04 to
  2026-12-09 local); in every one, exactly 1 Workday board was asked, it met the
  limit (429 after the 20 s + 60 s waits, `WORKDAY_BACKOFF_S` in
  `jsa/sources.py`), `_workday_send` paused the rest, and 10 or 11 boards
  were "not reached (Workday paused)". In run 20 one more board was
  skipped by back-off ("rate limited 3 runs") and the next board in file
  order was asked instead: it was one of the same two. Distinct Workday
  boards asked across those 5 runs: 2. (The earliest run stores its feeds as plain text and is
  not counted.)
- `sources` today (2026-12-09): all 12 Workday boards show a rate-limit
  failure as their last status. 10 were last asked 2026-12-04 (streak 1);
  2 were asked on 2026-12-09 (streaks 2 and 3), one of them in a poll of
  110 feeds at 07:00 UTC that has no `daily_runs` row (which command ran it
  was not checked). 1 of 12 has a `last_ok_at`.
- So the limit is not the brief burst the code comment above
  `WORKDAY_BACKOFF_S` describes ("lets up within minutes", measured
  2026-11-16): it has met the first Workday request of every recorded run
  for 5 days. Why is not known; this plan does not find out.
- Back-off already rotates a little: a board limited twice in a row
  (`BACKOFF_AFTER = 2`) is skipped for 1, 2, 4, then 7 days
  (`BACKOFF_DAYS`), so the next board in file order goes first. That moves
  one place per two failures, so the last of 12 boards waits weeks.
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


## Done when
- A unit test with three fictional Workday boards: in run 1 the first board
  meets the limit and the other two are not reached; in run 2 a board not
  asked in run 1 is asked first. The test fails before the change.
- Non-Workday feeds keep their order (a test that the list of non-Workday
  entries is unchanged).
- The full suite passes.
- After the owner's next two daily runs (not run by the builder), each run
  asked a Workday board not asked in the run before (from
  `daily_runs.summary_json` feeds of kind `workday`, fields `name`, `state`
  and `detail`, read only; a board was asked when its state is not "not
  reached" or "skipped"). Before: 2 distinct boards over 5 runs (16 to 20).
- Not a "done when": postings from Workday. They depend on the limit
  lifting, which this plan does not change.

## Steps
1. Write the failing test first, in `tests/test_workday_ratelimit.py`, as a
   new class modelled on `TestDiscoveryKeepsDeferredPostings` (scratch
   tracker via `db.init_db`, `load_sources` patched to three fictional
   Workday entries, `sources._client` patched to a fake that answers 429
   to the first board, `sources.time.sleep` patched). Reset
   `sources._workday_paused_until = 0.0` between the two `discover()`
   calls, as that class's `setUp` does, or run 2 starts paused.
2. In `jsa/discover.py`, a helper `_workday_turns(con, entries)` called
   once before the `for entry in entries:` loop in `discover()`: it reads
   `last_polled_at` from `sources` by name (`f"{slug}-workday"`, the name
   the loop passes to `db.upsert_source`), and reorders only the Workday
   entries among the positions Workday entries already hold: never asked
   first, then oldest `last_polled_at`, ties in file order. Every other
   entry keeps its place. Its own unit test with a plain list and a
   scratch tracker. Boards not reached keep their old `last_polled_at`
   (no request went out), so the board that met the limit moves to the
   back and the next one leads.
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
1. Is a turn-taking fix worth building while every Workday request meets
   the limit? Options:
   a. Build it as written: small, no new requests, each board gets its
      turn; postings return only if the limit lifts.
   b. Replace it with a plan to find out why the limit now lasts days
      (for example, what the 07:00 poll was, and whether a run that starts
      with Workday after a quiet hour gets through). That would make a few
      read-only public requests to Workday, at the polite delay.
   c. Park Workday ideas until the limit is seen to lift on its own.
   Recommendation: b, then a if the limit turns out to lift for a first
   request after a gap: a without b changes which board fails, not
   whether postings arrive.
   Decided 2026-12-14 by the owner in chat: (a), build it as the council
   designed it (see "Council 2026-12-13").
(Settled in pass 1, not a decision: order by time since last asked, not by
`priority` in companies.yaml. The 12 boards hold priorities 1 to 4, and
ordering by priority would put the same board first every run again.)

## Risks and undo
- A board the owner cares most about may be asked later in the order than
  today. With one limit per run it still gets its turn within about 12
  runs. Undo: revert the one commit; the order goes back to file order.
- No effect on US scoring or matching: only the order of requests changes.

## Refinement log
- 2026-12-09: started (pass 0) from the tracker's run records; before
  figures above measured read-only.
- 2026-12-09 (pass 1): checked `discover()`, `next_try`, `BACKOFF_AFTER`,
  `BACKOFF_DAYS`, `_workday_send`, `WORKDAY_BACKOFF_S`,
  `WORKDAY_PAUSE_S`, `db.upsert_source` and the test classes in
  `tests/test_workday_ratelimit.py` exist as named; the 12 Workday entries
  sit at 12 of 60 positions in companies.yaml, all verified and enabled.
  Measured: 4 of 4 per-feed runs asked 1 Workday board and it met the
  limit; 2 distinct boards over those runs; all 12 boards' last status is
  a limit. Corrected the waits (20 s + 60 s, not 80 s). Rewrote Goal and
  "Done when": turn-taking cannot promise postings. Settled the priority
  question; raised the real one as owner decision 1. Steps 1 and 2 now
  name the test class, helper and source name to use. Night-shift notes:
  6 listed, none new since 2026-12-08; none bears on this plan.
- 2026-12-09 (pass 2): re-checked `discover()` (loop at line 264, source
  name `f"{entry['slug']}-{kind}"`), `BACKOFF_AFTER`/`BACKOFF_DAYS`/
  `next_try` (in `jsa/discover.py`, not `jsa/sources.py`), `_workday_send`,
  `WORKDAY_BACKOFF_S` and `_workday_paused_until` (`jsa/sources.py`), both
  test classes and ADR 0009: all exist as named. New daily run 20 measured
  read-only: same pattern (1 limit, 10 not reached, 1 skipped by
  back-off), so 5 of 5 per-feed runs, still 2 distinct boards; "Done when"
  now names the summary fields to read. Followed Canada/UK boards hold no
  Workday entries, so reordering after `load_followed_sources` is safe.
  Not checked: which command made the 07:00 UTC poll (part of owner
  decision 1b). Nothing left to refine without that decision: set to
  proposed. Night-shift notes: 6 listed, none new since 2026-12-08.

## Council 2026-12-13
Reviewed option (a) as written; one debate round (red team NO on round 0,
YES on round 1).

Votes (final Design):
- tech-lead: YES - option (a) buildable in about 25 lines of discover.py, a
  tenant-routed test fake and new tests; meets "Done when" with no extra
  requests; waits on the owner's a/b/c choice.
- red-team: YES - the tenant-routed fake makes the existing test independent
  of timing, key 0 keeps held-over postings first, and back-off keeps one
  board from leading forever.
- explorer: YES - medium blast radius: one shared function (four callers)
  reordering only Workday requests; no missed caller or test.
- qa-security: YES - low-risk reorder with no new requests; needs the pause
  reset in each test, stamp-independent tests and a back-off-on-the-third-run
  test.
- builder: YES - clear and buildable; about 2-3 hours, 4 files, 4 new tests
  plus a test-fake rework.

Final Design:
1. In `tests/test_workday_ratelimit.py`, replace `discover_two`'s call-order
   fake (`next(it)`) with a Router fake that picks a FakeBoard by the tenant
   in the URL; the existing assertions stay as they are. Round 0 found that
   `test_a_first_limit_on_a_detail_request_fails_the_run` would otherwise
   pass or fail on a one-second clock boundary.
2. Failing tests first: (a) three fictional boards, a different board asked
   first in run 2; (b) a board whose last status says "left for the next
   run" leads the next run (name the exact status text); (c) non-Workday
   order unchanged; (d) `_workday_turns` unit test with NULL and set stamps;
   (e) the leading board is backed off on its third run and the next leads.
   Reset `sources._workday_paused_until` in setUp/tearDown and between runs;
   never rely on the clock (set stamps directly).
3. `_workday_turns(con, entries)` in `jsa/discover.py`, called after
   `load_followed_sources` is appended and before the entry loop. One
   read-only SELECT of name, last_status, last_polled_at for kind workday,
   matched by `f"{slug}-workday"`. Reorders only the positions Workday
   entries hold, key: (0 if "left for the next run" in last_status, else 1
   if never polled, else 2; then last_polled_at; then file order).
4. Unchanged: `_workday_send`, `WORKDAY_PAUSE_S`, `next_try`, `BACKOFF_*`.
   At most one limit per run, no new requests.
5. CHANGELOG line; dated note on ADR 0009 with the before count, that
   back-off will rarely skip with about 12 runs between turns, and that the
   "Done when" check compares each daily run with the poll just before it
   in `sources`.

Size: major (4 files, over 50 lines, ADR 0009 under protected
`docs/decisions/`). The built branch goes to the owner as a draft PR.
Open majors: none. Dissent: none.
Minor notes: a shared constant for the "left for the next run" text would
be safer than matching the wording; the helper repeats a by-name
`last_polled_at` lookup that `companies.py` also does.

Not approved by the council: owner decision 1 is open. Council
recommendation: the design for (a) is sound and ready; the choice between
(a), (b) and (c) is the owner's. The owner says "approve plan
workday-take-turns" (option a) or picks b or c.

## Build notes
Built 2026-12-14 on `plan/workday-take-turns`, from the council's Final Design.
- Done: Router fake replaces the call-order fake (existing assertions
  unchanged); tests (a) to (e) written first and failing (2 failures, 3
  errors), then `_workday_turns` in `jsa/discover.py`; CHANGELOG line; dated
  note on ADR 0009. `_workday_send`, `WORKDAY_PAUSE_S`, `next_try` and
  `BACKOFF_*` untouched.
- Deviations: the helper is called right after the tracker connection opens
  (it needs `con`), still after `load_followed_sources` and before the entry
  loop. Added a `LEFT_FOR_NEXT_RUN` constant in `jsa/discover.py`, used by the
  status text and the helper (the council's minor note). Test (c) is a unit
  test on `_workday_turns`, not a full-run test.
- Tests: `tests.test_workday_ratelimit` 14 pass (5 new). Full suite: 2635 run,
  1 failure, 29 skipped. The failure is `tests/test_history_scan.py` flagging
  blobs in the `country-packs` branch's history (nl data files), not this
  branch's commits; it predates this work. `tools/scan_secrets.py` clean.
- Not verified: the "Done when" check on the owner's next two daily runs
  (not run by the builder). No real tracker was touched.
- Council review 2026-12-14: main merged into the branch (97aa3c3, only
  CHANGELOG.md conflicted; both entries kept). qa-security (c207be9) moved the
  `_workday_turns` call to the first line inside `discover()`'s try/finally,
  so the connection always closes, and added a full-run test with a
  non-Workday board between two Workday boards (test (c) is now covered end
  to end too). `tests.test_workday_ratelimit` 15 pass; full suite 2910 run,
  0 failures, 29 skipped (`tests/test_history_scan.py` passes on this branch
  and on main); `tools/scan_secrets.py` clean.
