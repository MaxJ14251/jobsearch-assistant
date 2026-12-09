# Plan: Requirement coverage on the job page
Status: built on plan/requirement-coverage (see git log)
Refinement passes: 1
Proposed: 2026-12-09
Approved: 2026-12-09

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
  with a wants section, the share of lines marked "named" (before: 11%,
  185 of 1,672, with the bank alone; council fix 2026-12-09, was 12%);
  under the owner's choice (b) each entry comes back with its named terms
  and the page shows the named entries and a collapsed count of the rest;
  recorded as a count in the plan, not judged against a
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

## Council 2026-12-09
Plan review, run at the owner's request (ADR 0039, `docs/council-rules.md`).
Switches off, so this records the result only: Status stays `proposed`,
no builder started, nothing merged or pushed. Two revision rounds (the
maximum). Paid model calls: none.

Vote: 5 of 5 YES (unanimous), on the round-2 spec below.
- explorer: YES. Blast radius medium (shared job page, no schema or
  scoring change, no protected path). Major under the small-fix gate.
- tech-lead: YES. Pure, display-only, about 8 files.
- red-team: YES. No blockers; four round-0 majors and two round-1 majors
  answered; only minors left.
- qa-security: YES, veto unused, on the test conditions below.
- builder: YES on clarity after round 2 (NO after round 1: matcher rules
  and counting unit were underspecified). Estimate 8 to 10 hours. Waits on
  the owner's three decisions.

### The matcher's edge cases (the pass the brainstormer did not run)
Settled by the council; every rule gets a fictional test.
- Unit: one entry per sentence of a `wants` line. `coverage()` splits;
  `lines()` is not changed (Suggest uses it). No split after a period
  when the word before it has 2 or fewer letters ("e.g.", "U.S.") or is
  etc, vs, inc, ltd, co, jr, sr, no, approx. Long sentences are capped.
- Terms (`tailor.profile_terms`): claimed = `ats_keywords.have`, every
  `skills.*` list not in `UNPRINTED_SKILLS`, every `projects[].stack`;
  parentheses stripped, split on " / " only ("CI/CD" stays whole),
  deduped case-insensitively; empty or non-string items dropped. Blocking
  = `_not_printable(profile)` (`skills.unverified_candidates`,
  `ats_keywords.aspirational_do_not_claim`). A term on both sides is
  blocking only.
- Case, first rule that fits: blocking terms case-insensitive; claimed
  terms of 2 or fewer letters (Go, R, C#) and a short fixed list of
  ambiguous words (Excel, Swift, Spark, Ruby and similar) match the
  profile's case; everything else case-insensitive ("python" matches).
- Plurals: s/es on an all-letter last word of 3 or more letters only;
  "-ies", "analyses" and "A.I." are recorded misses.
- Boundaries: escaped terms with lookarounds, not `\b`. "C++", "C#",
  ".NET", "Node.js" match; "SQL" not in "NoSQL" or "PostgreSQL"; "Java"
  not in "JavaScript"; "R" not in "R&D"; "CI/CD" only as written. Unicode
  dashes map 1:1 to "-" for matching only; the page shows the posting's
  own characters.
- Overlap: blocking spans first, then claimed, longest first; an
  overlapping span is dropped. A sentence is named only if a claimed span
  survives. Over-blocking is intended.
- Page: under "From the posting's qualifications section", the line
  "N requirements below name a term from your profile" (no ratio, omitted
  at 0), named sentences in full with only the matched words highlighted
  in a new neutral `.named` style (`review.html`'s `<mark>` means the
  opposite), labelled "names from your profile: X", then the rest
  collapsed. Autoescape only, no `|safe`. `tailor.term_pattern` and
  `check_skills` unchanged. Golden pages: no job page gains the block.

### QA-security's conditions for the build
Escaped posting text, tested with script and onerror inputs; unclaimed
terms never counted or highlighted, with tests for a term on both lists
and a longer unclaimed phrase; `re.escape` on every term and a timed test
of about 500 terms against a 200 KB posting; bad YAML types, empty or
None inputs and terms empty after stripping never raise or give an empty
pattern; "overlap" means overlapping, not adjacent; fictional fixtures
only; tracker read only for the after-count; the golden fixtures asserted
to have no headings.

### Fixes to this plan's wording (for the builder, on approval)
- Done when: the baseline is 11% (185 of 1,672), bank alone, not 12%.
- Step 5: re-measure with the shipped terms and matcher and record both
  sentences named and lines named (lines comparable with 185); the count
  will differ from the Why figures. The 187 figure is superseded until
  then (it may include a stack term that is also unclaimed).
- Done when: under (b), each entry comes back with its named terms; the
  page shows named entries and a collapsed count of the rest.
- A claimed everyday word in the bank (for example a "sales" term) will
  match everyday uses; that is by design, since the profile names it.

### Recommendation on the three owner decisions
1. Show: (b), only the sentences a profile term names, with the rest
   collapsed under "N other requirements not matched to your profile".
   With about 9 in 10 lines unnamed, (a) reads as a verdict; (c) loses a
   free, honest view. Under (a) the build drops the collapse and labels
   each other line "not found in your profile"; nothing else changes.
2. Terms: the keyword bank plus the claimed skills lists and project
   stacks, minus the unclaimed lists (which also block). Bank only would
   change `profile_terms` and its tests only.
3. Where: the job page only. On the review page `<mark>` already means
   "not in your profile"; the spec has no review-page design, so adding
   it later is new scope.
These are the council's recommendations; the owner decides.

## Owner decisions (2026-12-09)
The owner approved this plan in chat on 2026-12-09 "with the recommended
options", which settles the three decisions as the council recommended:
1. Show: (b), only the sentences a profile term names, with the rest
   collapsed under "N other requirements not matched to your profile".
2. Terms: the keyword bank plus the claimed skills lists and project
   stacks, minus the unclaimed lists (which also block).
3. Where: the job page only.
The build follows the Council 2026-12-09 section (the matcher spec,
QA-security's conditions and the wording fixes), which overrides the
Steps above where they differ.

## Build notes (2026-12-09, branch plan/requirement-coverage)
Built from the Council 2026-12-09 section and the owner's decisions
(b), bank plus claimed skills and stacks minus the unclaimed lists, job
page only. No paid model calls.

Steps done:
- `jsa/listing.py`: `coverage(description, claimed, blocking)`, `Requirement`
  (text, parts, terms), `AMBIGUOUS`, the sentence splitter and the term
  regex. `lines()` is untouched.
- `jsa/tailor.py`: `profile_terms(profile)` returning (claimed, blocking);
  reuses `_not_printable` on a sanitized copy. `term_pattern` and
  `check_skills` are untouched.
- `jsa/web/routes_job.py`, `job.html` (block above the posting text),
  `base.html` (one `mark.named` rule). Autoescape only; the template walks
  (text, is_match) pairs, no `|safe`, no HTML built in Python.
- Tests: `tests/test_coverage.py` (41: matcher, terms, safety, a timed
  500-term run against a 200 KB posting), `tests/test_web.py`
  `TestRequirementCoverage` (8: route, escaping, no heading without a
  section), `tests/test_golden_pages.py` (golden job descriptions have no
  headings). CHANGELOG line added.

After-count (real tracker, read only via `mode=ro`; the same population as
the Why figures: 152 strong open matches, 115 with a wants section, 1,672
lines; the profile gives 28 claimed and 16 blocking terms):
- Lines named: 204 of 1,672 (12.2%), against 185 (11%) with the bank alone
  before. More than the bank-only figure because of the skills lists and
  stacks, plurals, and case-insensitive matching.
- Entries (sentences) named: 206 of 1,873.
- Postings with a wants section and no named entry: 6 of 115 (before: 8).
- The "187" figure in Why is superseded by the above, as the council said.

Deviations: the matcher tests live in `tests/test_coverage.py`, not
`tests/test_listing.py` (step 1 named the latter; its imports are heavy);
a sentence of more than 600 characters is cut at a space into several
entries rather than dropped (the spec said "capped").

Known misses, as specified and tested: "-ies" and "analyses" plurals,
"A.I.", sentence-initial "Excel", "e.g.Python" with no space, and a merge
after an abbreviation such as "U.S." Over-blocking is intended.

Golden pages: no golden job has a headed description, so no job page gains
the block; the only diff on any golden page is the one `mark.named` CSS line.
