# Plan: Requirement coverage on the job page
Status: drafting
Refinement passes: 0
Proposed: (the date it becomes proposed)
Approved: (left empty; only the owner's session fills it in)

From night-shift note 2026-12-06-resume-tailoring.md (backlog item 7a).

## Goal
On a job's page, under the posting, the owner sees the posting's
requirements one line each, every line marked "named in your profile" or
"not found in your profile". No score, no percentage, no rewording of the
posting and no wording suggested for the resume. The owner reads it before
pressing Save or drafting, and decides alone what a gap means.

## Why
- Tracker, read only, 2026-12-08: 152 open matches scored 0.8 or above with
  no application row and not passed or archived. `jsa.listing.lines` finds a
  requirements ("wants") section in 115 of them, a median of 15 lines each
  (3 to 34; 1,672 lines in all). Today nothing on the job page separates
  those lines from the rest of the posting.
- The card's one keyword reason ("JD mentions ...", `jsa/scoring.py`
  `keyword_score`) checks the whole posting against the profile's keyword
  bank (16 words, `ats_keywords.have`). Of the 1,672 requirement lines, 196
  (12%) name a bank word; 7 of the 115 postings have none. So a line-by-line
  view built only on the bank would mark nearly every line "not found":
  the test must also read the profile's skills and experience (see Owner
  decisions).
- Competitor claim (from the night-shift note): resume tools score a
  "match %" against a posting, and users complain the number is opaque.
  The note's sources are search summaries only; unverified. A refinement
  pass must source this from a public product page or drop it. No step
  depends on it.

## Done when
- A unit test on a fictional posting and fictional profile: each
  requirement line comes back with exactly one of the two marks, and a line
  that names a profile skill is marked "named".
- The job page shows the list for a posting with a wants section, and shows
  nothing (no empty heading) for one without.
- Measured after, on the real tracker read only: of the 115 strong postings
  with a wants section, the share of lines marked "named" (before: 12% with
  the bank alone); recorded as a count in the plan, not judged against a
  target until the owner sees it.
- Full suite passes; `tools/scan_secrets.py` clean.

## Steps
(Pass 0 sketch; each step still needs its files and tests confirmed.)
1. Test first: `tests/test_listing.py` gains a fictional posting with a
   requirements heading and a fictional profile; expect per-line marks.
2. `jsa/listing.py`: a pure function `coverage(description, terms)` that
   returns the wants lines, each with the profile terms it names. No model.
3. Where the terms come from: the keyword bank plus the profile fields the
   owner picks (Owner decisions). Read through `jsa/config.py`, never
   copied into the repo.
4. `jsa/web/templates/job.html` and its route: render the list under the
   posting; a line names the matched terms in `<mark>`, like the review
   page's "not in your profile" line does today.
5. CHANGELOG line; measure the after-count read only.

## Out of scope
- Any score, percentage or ranking change from coverage.
- Any model call, and any suggested resume wording.
- Changing what `listing.lines` sorts into sections (Suggest relies on it).
- Editing the profile.

## Paid model calls
None.

## Owner decisions
- What counts as "in your profile": the keyword bank only, or the bank plus
  the profile's skills list and experience bullets? (Pass 1 will measure
  the "named" share for each option, counts only.)
- Where it shows: the job page only, or also the review page beside
  Approve (the note's original idea)?

## Risks and undo
- A "not found" mark may read as "you don't qualify" when the profile says
  it in other words. The wording stays "not found in your profile", never
  "missing" or "you lack".
- Headings the section reader misses put role lines into the list; the
  after-measurement counts lines, and the list is display only.
- Undo: the template block and the function are new; removing both
  restores today's page. Scores and the US results are untouched.

## Refinement log
- 2026-12-08: drafted from backlog item 7a; baseline counts taken read
  only (152 strong, 115 with a wants section, 1,672 lines, 196 naming a
  bank word).
