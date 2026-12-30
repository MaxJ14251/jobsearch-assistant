# Plan: Pay missing where it is usually required
Status: built on plan/pay-missing-where-required (c9059a3)
Refinement passes: 3
Proposed: 2026-12-14
Approved: 2026-12-29 (owner, in the session: "Let's just approve it.")

From night-shift note 2026-12-10-pay-transparency.md.

Still uncertain at proposal (pass 3): California's start date has no
readable public page (its statute and bill pages refuse, 403); the
Labor Commissioner's FAQ confirms the rule is in force today, so the
California row carries an empty start date. Colorado, Ontario and the
other states the blogs name stay out until a page is read. With the
sourced list the new reason reaches 0 of 19 strong no-pay matches
(see Owner decisions).

## Goal
When a posting states no pay and its location is clearly in a place whose
law requires a pay range in job postings, the card and the job page say so
in plain words: "pay not stated; postings here usually must state it".
Every other posting with no pay keeps today's words. The score does not
change: unknown pay stays neutral (ADR 0001 decision 4). The owner sees
which unstated-pay postings are unusual, and can ask about pay or skip.

## Why
- Measured 2026-12-14 (pass 1) with a provisional, unsourced list: 20 of
  157 open strong matches nobody has acted on state no pay; 5 of those 20
  name a pay-law place.
- Re-measured 2026-12-14 (pass 2), read only, counts only, with only the
  sourced US places (California, Washington, New York State, Massachusetts;
  parsed with `jsa.places.parse`, remote and partly-unplaced locations
  left out): 2,438 open postings; 583 with no pay figure and no pay text;
  105 of those 583 name only sourced places. Of the 19 open strong matches
  (score 0.8 or more) with no pay, none names a sourced place. So with
  today's sourced list the new reason would reach no strong match: the
  pass-1 count of 5 came from places that are not sourced yet.
- Sourced so far (official pages read 2026-12-14): California, Labor Code
  432.3, pay scale in job postings, employers with 15 or more staff, and
  the Labor Commissioner reads it as covering a job that "may ever be
  filled in California, either in-person or remotely"
  (https://www.dir.ca.gov/dlse/California_Equal_Pay_Act.htm). Washington,
  Equal Pay and Opportunities Act, wage scale or salary range in postings,
  15 or more staff
  (https://lni.wa.gov/workers-rights/wages/equal-pay-opportunities-act).
  New York State, Labor Law 194-b, compensation range for advertised jobs,
  4 or more staff (https://dol.ny.gov/pay-transparency; statute text
  read 2026-12-14 at https://www.nysenate.gov/legislation/laws/LAB/194-B,
  "four or more employees").
- Start dates (pass 3, read 2026-12-14): Washington, "This act takes
  effect January 1, 2023." (Notes, 2022 c 242, read verbatim at
  https://app.leg.wa.gov/RCW/default.aspx?cite=49.58.110). New York
  State, "The law goes into effect on September 17, 2023."
  (https://dol.ny.gov/pay-transparency-act-frequently-asked-questions).
  California: no page read gives it (leginfo statute and bill pages and
  Justia refused, 403; three DIR and Civil Rights pages 404); the
  California row's start date stays empty.
- Sourced in pass 2 (read 2026-12-14):
  - New York City: "Effective November 1, 2022", a good-faith pay range
    in all job advertisements for work performed in New York City; no
    threshold on the page
    (https://www.nyc.gov/site/cchr/media/pay-transparency.page). Inside
    New York State, so it changes no flag; its date goes in the file.
  - Massachusetts: G.L. c.149 s.105F, pay range in the posting, employers
    with "25 or more employees in the commonwealth", effective October 29,
    2025 (https://malegislature.gov/Laws/GeneralLaws/PartI/TitleXXI/Chapter149/Section105F).
  - British Columbia: Pay Transparency Act, SBC 2023 c.18, section 2,
    expected wage or range in publicly advertised jobs, in force
    November 1, 2023, no employer-size threshold in the Act for postings
    (https://www.bclaws.gov.bc.ca/civix/document/id/complete/statreg/23018).
- Still unsourced after pass 2: Colorado (the legislature's bill page
  gives the act's 2021-01-01 date but describes announcing openings to
  employees, not public postings; CDLE's guidance PDF refused, 403) and
  Ontario (ontario.ca refused, 403; law-firm search summaries say
  2026-01-01, but disagree on "25 or more" versus "more than 25"). Not in
  the file until a page is read.
- Not sourced (pass 1 found official pages refused or moved for NYC,
  BC, Ontario, Colorado and Massachusetts; pass 2 sourced NYC, BC and
  Massachusetts elsewhere). Search summaries of compliance blogs
  name 13 to 14 states plus DC (among them CO, CT, HI, IL, ME, MD, MA, MN,
  NJ, VT, VA) and, in Canada, BC, PEI and Ontario (from 2026-01-01, 25 or
  more staff); the blogs disagree on several dates and thresholds, so none
  of this goes in the data file until a public page confirms it.
- The app today shows the same reason, "pay not stated (scored neutral)"
  (`jsa/scoring.py`, `pay_score`), for a posting in a place with no rule
  and one in a place where omitting pay is unusual.
- Night-shift note leads (an Indeed report via SHRM on the share of US
  postings with pay; survey figures on workers skipping postings with no
  range) were never read on a public page: dropped in pass 3. The note's
  California and New York City claims are now sourced above.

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
   Read date and URL per entry. Drop anything unsourced. Done in the
   refinement passes (see Why): the builder writes exactly these rows,
   with the URLs and read dates given there, and no others:
   US CA statewide (start empty, 15+), US WA statewide (2023-01-01, 15+),
   US NY statewide (2023-09-17, 4+), US NY New York City (2022-11-01, no
   threshold stated), US MA statewide (2025-10-29, 25+), CA BC
   provincial (2023-11-01, none for postings). The builder re-reads
   nothing and adds nothing.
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
   Note: `tests/fixtures/country_switch_before.json` stores reason
   strings including "pay not stated (scored neutral)". Checked in pass 3:
   all 4 such entries are remote roles, so none gets the new reason and
   the fixture should not change; if it does, stop and report.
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
Approved 2026-12-29 without changes, so the session took each
recommendation below as the answer: remote postings stay out, the score never
moves, build it for all postings, and use the recommended words. From the
council's review, the words reach the match card and `jsa matches` only; the
job page shows no score reasons and gets no template work.

- Remote postings. California's own guidance counts a remote job that may
  be filled in California. The plan flags only postings that name a
  covered place and are not remote-only, so a "Remote, US" posting keeps
  today's words. Recommend: keep remote out (a remote posting may be
  hired anywhere, and a wrong "usually must state it" is worse than none).
- The score. Recommend: the new reason never affects the score.
- Whether to build at all with today's reach. With the sourced list, 0 of
  19 open strong matches with no pay would get the new reason (105 of 583
  open no-pay postings overall). Recommend: build only if the owner wants
  it for all postings, not just strong matches; otherwise park until more
  places are sourced or the owner's search moves into a covered place.
- The words. Recommend: "pay not stated (scored neutral); postings here
  usually must state it". The builder uses the owner's wording if given,
  otherwise this.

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
- 2026-12-14 (pass 2): read the 11 night-shift notes (nothing new for this
  plan beyond the 2026-12-10 note already used). Sourced NYC (official
  page), Massachusetts (statute, 25+, 2025-10-29), British Columbia (Act,
  2023-11-01) and New York State's threshold (statute). Official pages for
  Massachusetts, BC, Ontario, Colorado and California's statute refused
  (403/404); Colorado and Ontario stay unsourced. Re-measured with the
  sourced list: 0 of 19 strong no-pay matches covered, 105 of 583 open
  no-pay postings. Added the reach question to "Owner decisions" and the
  reason fixture to step 4. Code re-checked: `pay_score` at
  `jsa/scoring.py:599`, call at 804, `places.parse` at `jsa/places.py:332`.
  Next pass: CA and NY State start dates (statute history notes from
  another public page), WA verbatim, then decide whether to mark proposed.
- 2026-12-14 (pass 3): same 11 night-shift notes, nothing new for this
  plan. Code re-checked (`pay_score` at `jsa/scoring.py:599`, call at
  804, other-currency branch 812, `places.parse` at `jsa/places.py:332`,
  per-pack data folders, `card.html`, `job.html`). Sourced WA (verbatim
  RCW note) and NY State (DOL FAQ) start dates; California's date has no
  readable page and stays empty. Dropped the unread SHRM and survey
  leads. Checked the reason fixture: its 4 no-pay entries are remote, so
  it does not change. Fixed step 1 to the exact sourced rows, moved the
  wording to Owner decisions. Marked proposed: every step names real
  code, the baseline is measured, every remaining claim has a source.

## Council 2026-12-14
Reviewed by the council chair (scheduled run). Revision rounds: 0 (the red team raised no blockers).

Votes:
- tech-lead: NO - design buildable and meets "Done when" except the job-page wording; votes NO only because four Owner decisions are open (procedural, not feasibility).
- red-team: YES - no open blockers; buildable and rule-safe; owner decisions still gate approval.
- explorer: YES - large blast radius by rule (scoring) but additive and text-only; add the `jsa matches` caller to the plan.
- qa-security: YES - score-neutral and sourced; no veto; needs the named tests below.
- builder: YES - clear and buildable, about 2-3 hours, about 8 files, about 8 new tests.

Result: 4/5 YES, not unanimous. Not approved; and with four open Owner decisions it waits for the owner whatever the vote.

Final Design (tech lead, round 0):
1. Data: `jsa/resources/data/us/us_pay_disclosure.csv` (the 5 US rows of step 1) and `jsa/resources/data/ca/ca_pay_disclosure.csv` (the BC row), columns as step 2. Add `resources/data/*/*.csv` to package-data in `pyproject.toml` (only `*/*.gz` ships today, so without it an installed copy silently does nothing).
2. Helper `pay_rule_applies(location, remote_col)` in `jsa/scoring.py` beside `pay_score`: loads the pack's CSV through a cache keyed by country code (missing or bad file gives an empty set, never raises; empty start date and threshold allowed); runs `places.parse`; True only if the job is not remote, `placement.remote` is false, `places` is non-empty, `unplaced` is empty, and every `place.state` is in the statewide set. `Place.state` is a `SUBDIVISIONS` code ("NY", "CA", "BC"), checked by the explorer at `places.py:226-230`.
3. Call site `jsa/scoring.py:804-814`, after the other-currency branch, only when `elsewhere is None` and `pay is None`: append "; postings here usually must state it" to the same `p_reason` string. No new list entry (`card.html:26` aligns parts with reasons by index). `pay_score`'s signature unchanged (`tests/country_baseline.py` calls it).
4. Tests in `tests/test_scoring.py`: the six Done-when cases; CSV rows each have URL and read date; region codes exist as parser `state` values; exact score equality helper-off vs on; reasons list length unchanged.
5. `tests/test_salary.py:326-327` asserts the old exact string for a San Diego onsite job and will break: relax to a prefix match.
6. CHANGELOG line; dated note on ADR 0001 with the re-measured count.

Size: major (about 8 files, about 100 lines, protected paths `pyproject.toml` and `docs/decisions/`). Branch would be `plan/pay-missing-where-required`.

Open majors (for the builder and the owner):
- The plan's Goal and step 5 say "card and the job page", but `job.html` shows no score reasons; the words reach the card (and `jsa matches`) only. Either drop "job page" or the owner accepts template work.
- The `jsa matches` CLI (`cli.py:570-571`) prints stored reasons and is not in the plan; it gets the new words too.
- The NYC row is dead data (New York State already covers it); record it as informational only.
- Stored reasons change only on rescore.

Tests qa-security asks for: "Vancouver, BC" under the US pack and "Sacramento, CA" under the CA pack give no flag; the cache is cleared on a pack switch; empty or None location and an empty place list return False (`all([])`); "Remote (WA)" returns False; a missing or BOM-prefixed CSV does not raise; `country_switch_before.json` unchanged; a fresh-clone check that the CSVs ship.

Minors: the loader repeats the `places`/`roles` data-file pattern (reuse the pack's `DATA`); prefer a shared constant for the reason text.

Dissent: tech-lead's NO (owner decisions open). Red team's counter-proposal: park until the owner answers the reach question (0 of 19 strong no-pay matches today).

Council recommendation to the owner: the design is sound. Build it only if you want the note on all postings (105 of 583 open no-pay postings), not just strong matches. Otherwise park it.

## Build notes
Built 2026-12-30.

Steps done: 1 to 6. The two data files hold exactly step 1's rows and ship
with an installed copy (checked in a built wheel). The words show on the
match card (phone and desktop width, light and dark, no overflow) and in
`jsa matches`.

Deviations:
- Added a check the design didn't have. `places.parse` keeps only the first
  town of a list such as "San Francisco, New York City, Austin", and drops
  text in brackets, without marking anything unplaced; the design's rule
  alone would flag those. A location that lists several towns, or names an
  uncovered region anywhere, keeps today's words. This changed 1 of 100
  open postings the design's rule alone would have flagged.
- Pay stated in another currency, on a posting not read as another
  country's, keeps today's words: it is stated, just not compared.
- Where a row's facts came from more than one page, `source_url` holds each
  URL, separated by a space.
- The job page is unchanged, as the Owner decisions say.

Measured read-only, 4,000 stored postings, old code against new:
- Scores changed: 0. Parts changed: 0. Reasons per posting changed: 0.
- Open postings with no pay figure: 835; 99 get the new words.
- After review, by the owner's decision (2026-12-29): only postings with 300
  or more characters of stored text get them. 40 open ones do; 0 scores
  changed on the same 4,000.
- Open strong ones (0.8 or more, not acted on): 21; 0 get the new words.

Left: stored reasons change only at a rescore, and the owner's tracker was
not rescored. A town named only inside brackets, without its region
("San Francisco, CA (or Austin)"), is not noticed and would still be flagged.
