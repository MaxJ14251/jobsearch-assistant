# Plan: Years on every card
Status: drafting
Refinement passes: 0
Proposed:
Approved:

## Goal
When a posting's text says how many years it asks for, the owner sees it
on the card, the job page and the Pipeline saved card, even when the
model enrichment never ran on that posting. Today those cards say nothing,
or "years not stated" on Pipeline, while the free scoring rule has already
read a number from the same text. A figure that comes from the free rule
is marked as read from the text, so the owner can tell it from the
enrichment's figure. The "fewest / most years first" sort on Pipeline uses
the same figure.

## Why
Measured 2026-12-04 from the tracker, read only, counts only:
- The years flag on cards comes only from `jobs.years_required`, which only
  model enrichment (`jsa/enrich.py`) fills. The free rule
  `required_years()` in `jsa/scoring.py` reads "N years" from the text for
  scoring and the years filter, but its figure is never stored or shown.
- Open strong matches never reviewed (score 0.8 or above): 127. The card
  shows no years on 82; on 41 of those 82 the free rule reads a number.
  49 of the 82 were never enriched.
- Open saved and ready jobs: 30. Pipeline says "years not stated" on 23;
  on 14 of those 23 the free rule reads a number.
- All open postings: 1,863. No years on the card for 1,510; the free rule
  reads a number on 962 of them.
- Where both exist, they don't always agree: on the 45 strong unreviewed
  matches with an enrichment figure, the rule agrees on 23 and reads
  higher on 22 (it takes the largest "N years" anywhere in the text). On
  the 7 saved/ready jobs with both, it agrees on all 7. So the rule's
  precision must be measured before its figure is shown (step 1).
- Origin: backlog item "Screen-out check before saving" (IDEAS.md). Its
  outcome evidence did not hold up: of the 6 closed outcomes (5 rejected,
  1 ghosted), 4 had no years stated and 2 asked for years within the
  profile's; none asked for more. What remains of it is this: the years
  fact is hidden on more than half the cards.

## Done when
- Step 1's precision count is recorded in this plan before any template
  changes, and is at or above the owner's bar (Owner decisions).
- A test shows a job with no `years_required` and a description stating
  "3+ years of experience" renders "3+ yrs (from the text)" on the Matches
  card, the job page and the Pipeline saved card.
- A test shows a job with an enrichment figure still renders that figure,
  unmarked, whatever the rule reads.
- A test shows "years not stated" appears on Pipeline only when neither
  figure exists.
- A test shows the Pipeline years sort orders by the shown figure.
- After: on today's tracker, cards with no years shown among the open
  strong unreviewed matches go from 82 toward 41; among open saved and
  ready jobs, "years not stated" goes from 23 toward 9. Measured read only
  and recorded here.
- Full suite passes; `tools/scan_secrets.py` clean; CHANGELOG line.

## Steps
1. Precision first, no code change: sample up to 30 open postings where
   the rule reads a number and enrichment has none; for each, check by
   reading the text whether the number is a stated experience requirement.
   Record only counts (correct, wrong, and the wrong kinds, such as
   "years in business" or a benefit). If below the bar, tighten
   `_YEARS_RE` (for example, require "experience" within a few words) with
   a fictional-text test for each wrong kind, then re-measure.
2. Store or compute: decide between computing `required_years()` at render
   time from the description, or storing it in a new column at discovery
   (Owner decisions). Test first in `tests/test_scoring.py` or a new test
   file, with fictional descriptions.
3. Templates: `jsa/web/templates/card.html` (line 17),
   `jsa/web/templates/job.html` (line 9), `jsa/web/templates/pipeline.html`
   (line 54) show the enrichment figure if present, else the rule's figure
   with "(from the text)". Queries that feed them:
   `jsa/web/__init__.py` (around line 349), `jsa/web/routes_pipeline.py`
   (line 56), `jsa/web/routes_job.py`. Tests in `tests/test_web.py`.
4. Pipeline sort: `jsa/web/routes_pipeline.py` lines 132-138 sort by the
   shown figure. Test first.
5. CLI and intake: `jsa/cli.py` line 521 and `jsa/intake.py` line 422 show
   the same figure, marked the same way.
6. After-measure, read only, recorded in this plan.

## Out of scope
- Hiding, ranking or rejecting by the shown figure. The years filter in
  `jsa/scoring.py` already uses the rule and is unchanged.
- Any model call, including re-running enrichment on unenriched postings.
- Changing what enrichment stores in `years_required`.
- Comparing the figure with the profile's years on the card (the old
  screen-out idea); the evidence for it is too thin today.

## Paid model calls
None.

## Owner decisions
- The precision bar for showing the rule's figure. Recommended: at least
  27 of 30 correct.
- Compute at render time or store in a new column. Recommended: compute at
  render time (no schema change; the descriptions are already loaded for
  the job page; to be checked for the Matches list's cost in a
  refinement pass).
- The label. Recommended: "3+ yrs (from the text)" for the rule's figure,
  "3+ yrs" for enrichment's.

## Risks and undo
- A wrong figure shown as fact: the label and step 1's bar limit this.
- Slower Matches page if computed per card: measure in a refinement pass.
- US and Canada both: the rule already reads Canada's French years text
  (`YEARS_ASKED` in `jsa/countries/ca/__init__.py`); step 1's sample should
  include Canadian postings.
- Undo: revert the template and query commits; nothing in the tracker
  changes if computed at render time.

## Refinement log
- 2026-12-04: drafted from the backlog's screen-out item after measuring
  it (see Why). Named code checked to exist: `required_years`,
  `_YEARS_RE`, the three template lines, the Pipeline years sort.
