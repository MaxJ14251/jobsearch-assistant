# Plan: Requirement coverage on the job page
Status: proposed
Refinement passes: 1
Proposed: 2026-12-09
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
  bank (16 words, `ats_keywords.have`).
- How many lines each choice of "in your profile" would mark "named"
  (measured 2026-12-08, pass 1, read only; whole-word, case-insensitive
  phrase match, the matcher step 2 specifies):
  - bank only (16 terms): 185 of 1,672 lines (11%); 8 of 115 postings
    have no named line;
  - bank plus the claimed skills lists (`skills.ai_tools`, `technical`,
    `applied_focus`, 16 terms) and project `stack` (8): 187 (11%); still
    8 postings with none;
  - a line sharing 2 or more content stems with any of the 23 profile
    bullets (`jsa.listing._stems`): 254 (15%); 3 or more: 27 (2%). Loose:
    two shared stems is often a coincidence, so not proposed as the test.
  (Pass 0's 196 used an unrecorded matcher; the figures above replace it.)
- What the 1,485 lines no profile term names are (same read, first rule
  that fits): 120 state years, 38 a degree, 116 a soft skill
  (communication, collaboration and the like), 1,211 something else, mostly
  a domain or tool the profile does not list. So under any choice above,
  about 9 in 10 requirement lines would read "not found in your profile".
  That shapes the design question in Owner decisions.
- Competitor, sourced 2026-12-08 from Jobscan's own home page
  (https://www.jobscan.co/, FAQ section): it gives a resume a "match rate"
  against one job description, weighted by hard skills, then education,
  job title, soft skills and other keywords; it recommends 75% and says a
  rate above that may mean keyword stuffing. The night-shift note's claim
  that users find the score inaccurate or opaque stays unverified (search
  summaries only) and is dropped as evidence. This plan's honest edge: no
  rate to chase, and nothing counted that the profile doesn't claim.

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
(Files and functions below checked to exist on 2026-12-08, pass 1.)
1. Test first, in `tests/test_listing.py` (exists): a fictional posting
   with a requirements heading that `jsa.listing.lines` files under
   `wants`, and a fictional term list. Expect one entry per wants line,
   each with the terms it names (empty list = "not found"); a term matched
   only inside a longer word ("Java" in "JavaScript") does not count; a
   posting with no wants section returns an empty list.
2. `jsa/listing.py`: a pure function `coverage(description, terms)` built
   on the existing `lines()`; whole-word, case-insensitive phrase match,
   longest term first. No model call, nothing stored.
3. `jsa/listing.py` (or `jsa/tailor.py` beside `collect_bullets`):
   `profile_terms(profile)` returning the terms the owner picks in Owner
   decisions, read from the loaded profile (`jsa.config.load_profile`),
   never copied into the repo. It must never include
   `skills.unverified_candidates` or `ats_keywords.aspirational_do_not_claim`
   (both exist in the profile and are things the owner does not claim).
   Test: a fictional profile with a term in each of those lists; neither
   comes back.
4. `jsa/web/routes_job.py` `job_detail` (line 48; it already loads the
   profile and calls `collect_bullets`): pass `coverage(...)` to the
   template. `jsa/web/templates/job.html`: render it just above the posting
   text (`<div class="jd">`, line 331), matched terms in `<mark>` as the
   review page does (`review.html` line 4); nothing at all, no heading,
   when the list is empty or no profile is loaded. Route test: one job with
   a wants section shows the block, one without does not.
5. CHANGELOG line; take the after-count read only (it should equal the
   Why figure for the option chosen) and record it here.

## Out of scope
- Any score, percentage or ranking change from coverage.
- Any model call, and any suggested resume wording.
- Changing what `listing.lines` sorts into sections (Suggest relies on it).
- Editing the profile.

## Paid model calls
None.

## Owner decisions
- Is a list that is about 9 in 10 "not found" worth showing? Measured
  above: whichever terms count, only 11% of requirement lines name one.
  Options: (a) show every line with its mark, as planned; (b) show only
  the lines a profile term names, with "N other requirements not matched
  to your profile" below them, collapsed; (c) drop the plan. Recommendation:
  (b), so the block shows what the profile backs without reading as a
  verdict.
- What counts as "in your profile": the keyword bank only, or the bank
  plus the claimed skills lists and project stacks? Measured: 185 versus
  187 lines named, so it barely changes the count; recommendation: bank
  plus skills and stacks (it costs nothing and is still only claimed
  terms). Experience-bullet word overlap is not recommended (loose, see
  Why).
- Where it shows: the job page only, or also the review page beside
  Approve (the note's original idea)? Recommendation: job page only first.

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
- 2026-12-08 (pass 1): checked every named file and function exists
  (`lines`, `_stems`, `collect_bullets`, `load_profile`, `job_detail`,
  `job.html` lines 103 and 331, `review.html`, `tests/test_listing.py`);
  re-measured the named share for three term sources with a recorded
  matcher (11%, 11%, 15% loose) and sorted the 1,485 unnamed lines; sourced
  the competitor claim from Jobscan's home page and dropped the unverified
  complaint; made steps concrete with tests; added the rule that
  unclaimed profile lists never count; added the "mostly not found"
  decision with options. Left drafting: one more pass to settle the
  matcher's edge cases (plurals, "C++", acronyms) on fictional fixtures
  and to re-check the counts.
- 2026-12-09: the owner asked for a council review after pass 1, so the
  owner's session marked it proposed. The planned pass on the matcher's
  edge cases (plurals, "C++", acronyms) is left to the council's review.
