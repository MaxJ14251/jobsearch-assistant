# Plan: Pay missing where it is usually required
Status: drafting
Refinement passes: 0
Proposed:
Approved:

From night-shift note 2026-12-10-pay-transparency.md.

## Goal
When a posting states no pay and its location is clearly in a place whose
law requires a pay range in job postings, the card and the job page say so
in plain words: "pay not stated; postings here usually must state it".
Every other posting with no pay keeps today's words. The score does not
change: unknown pay stays neutral (ADR 0001 decision 4). The owner sees
which unstated-pay postings are unusual, and can ask about pay or skip.

## Why
- Measured 2026-12-14 from the tracker, read only, counts only, with a
  provisional list of pay-law places (not yet sourced): 20 of 157 open
  strong matches nobody has acted on state no pay; 5 of those 20 name a
  pay-law place. Across all open postings, 127 of 2,448. Small reach; it
  must be re-measured once the list is sourced (step 1).
- The app today shows the same reason, "pay not stated (scored neutral)"
  (`jsa/scoring.py`, `pay_score`), for a posting in a place with no rule
  and one in a place where omitting pay is unusual.
- Night-shift note leads (search summary only, pages not read; not yet
  evidence): an Indeed report via SHRM on the share of US postings with
  pay; survey figures on workers skipping postings with no range; that
  California and New York City require ranges. To be sourced from public
  pages or dropped in a refinement pass.

## Done when
- A dated data file lists each covered place (US state or city, Canadian
  province) with the rule's start date, the employer-size threshold, and
  a public source URL read on a stated date. No entry without a source.
- `pay_score` (or a new helper next to it) returns the new reason only
  when pay is None, the location parses to places all inside covered
  places, and the posting is not remote-only. Tests cover: covered city,
  uncovered city, "Remote, US", a mix of covered and uncovered places,
  a covered place with pay stated, and another country's posting.
- No stored score moves: a test scores a spread of fictional postings
  before and after and compares the numbers exactly.
- Re-measured, read only: the count of open strong matches with no pay
  that get the new reason, with the sourced list.
- Full suite passes; CHANGELOG line; a dated note on ADR 0001 (or a new
  ADR) saying the reason changes and the score does not.

## Steps
1. Source the list. From public pages (state labor departments, provincial
   governments, or law-firm summaries that cite the statute), list each US
   state or city and Canadian province that requires a pay range in job
   postings as of 2026-12, with the start date and employer-size threshold.
   Read date and URL per entry. Drop anything unsourced.
2. Data file: `jsa/resources/data/pay_disclosure.csv` (or one file per
   country pack under `jsa/resources/data/us/` and `ca/`; pack layout to be
   checked in a refinement pass). Columns: country, region code, city (empty
   for statewide), from date, threshold, source URL, read date.
3. Test first, in `tests/test_scoring.py`: the cases in "Done when",
   fictional locations and descriptions only.
4. Code: a helper that takes the posting's location text, runs
   `jsa.places.parse`, and answers covered only if every parsed place's
   state (and city where the rule is city-level) is in the file and
   `remote` is false. Called from the scoring path at `jsa/scoring.py`
   where `p_reason` is set (around line 804), after the other-currency
   branch, only when `pay is None`.
5. Check the reason reaches the card (`jsa/web/templates/card.html`) and the
   job page (`job.html`) unchanged by template code; check at phone and
   desktop widths in the browser pane.
6. Re-measure (read only) and record the count in the ADR note.

## Out of scope
- Any change to the score, the ranking or the pay floor.
- Guessing or estimating pay for any posting.
- Contacting employers or drafting a message about pay.
- Flagging employer size: the threshold is recorded, but employer
  headcount is not known, so the words say "usually".
- UK, Ireland, Germany, Netherlands, Australia: not unless step 1 finds a
  posting-level rule with a public source (EU pay-transparency rules are
  a refinement-pass question).

## Paid model calls
None.

## Owner decisions
- (none yet; refinement passes will check whether the exact wording and
  whether the reason may ever affect the score need the owner. Recommend:
  never affects the score.)

## Risks and undo
- The list goes stale as laws change: the file carries read dates, and the
  wording says "usually". Undo: delete the file and the helper; the reason
  falls back to today's text.
- Loose locations ("US", "Remote") must not be flagged; only a clear place.
- The owner's US results: no score moves, so no order changes.

## Refinement log
- 2026-12-14: created from IDEAS.md item 2 (pass 0). Named code checked:
  `pay_score` at `jsa/scoring.py:599`, its caller at line 804,
  `jsa.places.parse` and `Placement` (`places`, `remote`, `unplaced`),
  `tests/test_scoring.py`. Law list not yet sourced.
