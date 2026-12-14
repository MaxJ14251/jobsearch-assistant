# Plan: Pay missing where it is usually required
Status: drafting
Refinement passes: 1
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
- Sourced so far (official pages read 2026-12-14): California, Labor Code
  432.3, pay scale in job postings, employers with 15 or more staff, and
  the Labor Commissioner reads it as covering a job that "may ever be
  filled in California, either in-person or remotely"
  (https://www.dir.ca.gov/dlse/California_Equal_Pay_Act.htm). Washington,
  Equal Pay and Opportunities Act, wage scale or salary range in postings,
  15 or more staff
  (https://lni.wa.gov/workers-rights/wages/equal-pay-opportunities-act).
  New York State, Labor Law 194-b, compensation range for advertised jobs,
  4 or more staff (https://dol.ny.gov/pay-transparency). None of the three
  pages states the start date; still to source.
- Not yet sourced (official page refused or moved on 2026-12-14: NYC, BC,
  Ontario, Colorado, Massachusetts). Search summaries of compliance blogs
  name 13 to 14 states plus DC (among them CO, CT, HI, IL, ME, MD, MA, MN,
  NJ, VT, VA) and, in Canada, BC, PEI and Ontario (from 2026-01-01, 25 or
  more staff); the blogs disagree on several dates and thresholds, so none
  of this goes in the data file until a public page confirms it.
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
2. Data file, one per country pack, matching the existing layout
   (checked 2026-12-14: `jsa/resources/data/us/` and `ca/` hold each
   pack's files, e.g. `us_places.csv.gz`): `jsa/resources/data/us/
   us_pay_disclosure.csv` and `jsa/resources/data/ca/ca_pay_disclosure.csv`,
   plain CSV (small, readable in review). Columns: country, region code, city (empty
   for statewide), from date, threshold, source URL, read date.
3. Test first, in `tests/test_scoring.py`: the cases in "Done when",
   fictional locations and descriptions only.
4. Code: a helper that takes the posting's location text, runs
   `jsa.places.parse` (it uses the working country's pack, so the helper
   is skipped when `elsewhere` is set: the other-country branch at
   `jsa/scoring.py:805` already rewrites the reason there), and answers covered only if every parsed place's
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
- Remote postings. California's own guidance counts a remote job that may
  be filled in California. The plan flags only postings that name a
  covered place and are not remote-only, so a "Remote, US" posting keeps
  today's words. Recommend: keep remote out (a remote posting may be
  hired anywhere, and a wrong "usually must state it" is worse than none).
- The score. Recommend: the new reason never affects the score.
- (A later pass checks whether the exact wording needs the owner.)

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
- 2026-12-14 (pass 1): code re-checked (`pay_score` at `jsa/scoring.py:599`,
  call at 804, other-currency branch at 805-813, `places.parse` at
  `jsa/places.py:332`, `Placement.remote`); data-file location fixed to the
  per-pack layout; the helper skips other-country postings. Sourced CA, WA
  and NY State from official pages (start dates still missing); five
  official pages refused or moved, left unsourced. Found that California
  covers remote jobs: moved remote handling and the score question to
  "Owner decisions". Next pass: start dates, NYC, Colorado, Massachusetts,
  BC and Ontario from other public pages (statute text or law-firm
  summaries citing it), then re-measure the count with the sourced list.
