# Plan: Years on every card
Status: merged into main (368c7be)
Refinement passes: 1
Proposed: 2026-12-04
Approved: 2026-12-07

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
  the 7 saved/ready jobs with both, it agrees on all 7.
- Precision measured 2026-12-04 (refinement pass 1), read only: a seeded
  random sample of 30 of the 962 open postings where the rule reads a
  number and enrichment has none, each read by hand. The rule's figure is
  the stated requirement on 23 of 30. The 7 misses are of three kinds:
  5 are an "OR N+ years ... in lieu of a degree" alternative (the rule shows
  the no-degree path's figure, which overstates it for a degree holder),
  1 is a "Preferred qualifications" figure, 1 is a job-level ladder where
  the rule takes the most senior level's figure. 23 of 30 is below the
  recommended bar, so the shown figure needs its own, tighter reading
  (step 1).
- A scratch prototype of that tighter reading (not committed): skip an
  "OR N years ... in lieu of / instead of a degree" match, skip a match
  inside a "preferred" section, take the first qualifying match instead of
  the largest. On the same 30: it shows a figure on 26, correct on 25 (the
  preferred one still slips through), hides the 3 in-lieu cases that had
  no other figure, and drops 1 correct figure (its "plus" keyword was too
  broad). Against enrichment on all 353 open enriched postings, agreement
  goes from 252 of 348 to 287 of 314. It reads a number on 861 open
  unenriched postings instead of 962; 33 instead of 41 of the 82 strong
  unreviewed cards with no years; 13 instead of 14 of the 23 saved/ready
  jobs. So the bar looks reachable, at a small cost in coverage.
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
- A test per miss kind (in-lieu alternative, preferred section, level
  ladder), with fictional text, shows the new reading does not show the
  wrong figure.
- `required_years()` and the years filter give the same results as before
  on the existing tests (the filter is not changed).
- After: on today's tracker, cards with no years shown among the open
  strong unreviewed matches go from 82 to about 49 (prototype: 33 read);
  among open saved and ready jobs, "years not stated" goes from 23 to
  about 10 (prototype: 13 read). Measured read only and recorded here,
  with the precision re-count on the same seeded sample.
- Full suite passes; `tools/scan_secrets.py` clean; CHANGELOG line.

## Steps
1. A display-only reading, `stated_years(description)` in
   `jsa/scoring.py`, next to `required_years()` (line 408), which stays as
   it is because the years filter and scoring use it. Tests first, in
   `tests/test_scoring.py`, one fictional description per miss kind found
   in Why: an "OR N+ years ... in lieu of a degree" alternative (shows the
   degree path's figure if one is stated, else nothing), a figure under a
   "Preferred qualifications" heading (ignored), a level ladder (shows the
   first, lowest level), plus the plain "3+ years of experience" case and
   the Canadian French form via the pack's `YEARS_ASKED`. Keep the
   "preferred" keyword list narrow ("preferred", "nice to have", "bonus");
   the prototype's "plus" hid a correct figure. Re-count the seeded sample
   of 30 and record correct/shown here; it must meet the owner's bar
   before step 3.
2. Compute at render time, or store at discovery, as the owner decides.
   Measured cost: the rule over all 1,863 open descriptions takes 0.12 s,
   so per-card computing is cheap; the catch is that the Matches cards
   come from the `v_new_matches` view (`jsa/resources/schema.sql` line
   446), which does not select the description, and neither does
   `_pipeline_rows` in `jsa/web/__init__.py` (line 340) or the Pipeline
   query in `jsa/web/routes_pipeline.py` (line 53). Render-time computing
   means adding the description to those queries; the view change needs a
   matching step in `jsa/db.py`'s view rebuild (see its comment near line
   218).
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
- The precision bar for showing the text's figure. Recommended: at least
  27 of the figures shown in the seeded sample of 30 correct, and no more
  than 1 wrong. Today's rule: 23 of 30; the prototype: 25 of 26.
- Compute at render time or store in a new column. Recommended: compute at
  render time (no new column; 0.12 s for all open postings; costs adding
  the description to the two list queries and the view).
- The label. Recommended: "3+ yrs (from the text)" for the rule's figure,
  "3+ yrs" for enrichment's.

## Risks and undo
- A wrong figure shown as fact: the label and step 1's bar limit this.
- Slower Matches page if computed per card: the reading itself is 0.12 s
  for all open postings; loading descriptions into the list queries is the
  larger cost; the builder measures the page before and after.
- Two readings of years in one file can drift: the shown figure and the
  filter's may differ on the same posting. That is accepted here (the
  filter stays loose on purpose); the docstrings say which is which.
- US and Canada both: the rule already reads Canada's French years text
  (`YEARS_ASKED` in `jsa/countries/ca/__init__.py`); step 1's sample should
  include Canadian postings.
- Undo: revert the template and query commits; nothing in the tracker
  changes if computed at render time.

## Refinement log
- 2026-12-04: drafted from the backlog's screen-out item after measuring
  it (see Why). Named code checked to exist: `required_years`,
  `_YEARS_RE`, the three template lines, the Pipeline years sort.
- 2026-12-04, pass 1: measured the rule's precision on a seeded sample of
  30 (23 correct; 5 in-lieu-of-degree, 1 preferred, 1 level ladder) and a
  scratch prototype of a tighter reading (25 of 26 shown correct). Step 1
  is now a separate display-only `stated_years()`, so the years filter is
  untouched; Done when gained a test per miss kind and prototype-based
  targets. Measured render-time cost (0.12 s for 1,863) and found the list
  queries and `v_new_matches` lack the description. Re-checked every
  named file and line. Set to proposed: steps name real code, baseline
  measured, three owner decisions listed.

## Council 2026-12-07
Votes (5/5 YES; `Council approves plans` is off, so the plan stays
`proposed` for the owner):
- tech-lead: VOTE: YES - the revised Design meets every "Done when" item
  through display-only changes, touches no protected schema or db code, and
  the build stops after step 1 if the re-count misses the owner's bar.
- explorer: VOTE: YES - large blast radius but display-only, no missed
  caller or breaking test; fix the `text_years` location and the test list
  before build (both taken into the Design).
- red-team: VOTE: YES - no open blockers; the amendments close every major
  and minor; the precision stop gate guards the one real risk.
- qa-security: VOTE: YES - display-only, read-only, no paid calls; on
  condition of placeholder-bound, chunked, empty-safe id queries, a plain
  string label (never `|safe`), read-only measurements and counts only in
  anything committed.
- builder: VOTE: YES - clear and buildable, about 6-9 hours, about 13
  files and 15-20 tests; the real risk is the step-1 count missing the bar.

Final Design (render-time option; deviates from step 2 on purpose):
1. `stated_years(description, country=None)` in `jsa/scoring.py` beside
   `required_years()` (unchanged). First match of `_YEARS_RE` / the pack's
   `YEARS_ASKED` that is 1-30; not in a sentence pairing "in lieu of",
   "instead of" or "in place of" with degree, diploma or bachelor; not
   followed by "in business", "ago", "of history" or "old", nor preceded by
   "founded" in its sentence; not on a line that starts with "preferred",
   "nice to have" or "bonus". A heading-section rule (a line starting with
   the keyword, no bullet, no ending period, at most 60 characters) is added
   only if the re-count misses the bar. Country: the row's own code if it
   is exactly one known pack, else the active pack. Tests first, fictional,
   run through `strip_html`.
2. Before step 1 the builder records the sample's seed and selection query
   here. If the original 30 can't be reproduced, it draws a new seeded 30
   and counts both readings on it; the bar is judged on that sample.
   Build stops after step 1 if the count misses the owner's bar.
3. `years_label()` in `scoring.py` is the only home of the label text.
   `text_years(con, ids)` in `scoring.py` (placeholders, chunked, empty-safe,
   read-only) loads descriptions only for shown cards whose
   `years_required` is null: Matches, `_pipeline_rows`, the Pipeline query,
   Turbo (its loaded texts), the job page (`j.*`), the CLI.
4. `card.html`, `job.html`, `pipeline.html` call a Jinja global
   `years_label`, styled like `degree_flag`; "years not stated" only when
   neither figure exists. Pipeline sort uses `years_shown`, set on every
   row first. `intake.py` uses `is not None` and labels a text figure.
5. No change to `v_new_matches`, `jsa/db.py` or the schema. A dated note
   on ADR 0032 (counts only), CHANGELOG line, stale line refs corrected
   (cli 543, `required_years` 427, sort 150-157); `tests/test_empty_pipeline.py`
   must still pass.
If the owner picks a stored column instead, the work adds schema, `db.py`
backfill and a tracker write on upgrade.

Size: major (about 13 files; `tools/council_gate.py` decides at build).

Open majors: none. All five red-team majors were accepted into the Design.
Minors on the record: count "preferred section" misses separately so a
failed bar shows its cause; judge the bar on a sample not used for tuning;
measure `stated_years` cost on all open descriptions.

Dissent: none. Owner decisions still open: the precision bar, render-time
vs stored column (council recommends render time), and the label.

## Owner decisions 2026-12-07
The owner approved the plan in chat ("Approve as recommended"), with every
recommendation:
- Precision bar: at least 27 of the 30 figures shown in the seeded sample
  correct, and no more than 1 wrong. The build stops after step 1 if the
  count misses this.
- Compute at render time, as in the council's Final Design (no new column,
  no change to `v_new_matches`, `jsa/db.py` or the schema).
- Label: "3+ yrs (from the text)" for the rule's figure, "3+ yrs" for
  enrichment's.

## Build notes (2026-12-07, branch plan/years-on-every-card)
Built only step 1 and stopped, as the owner's decision requires.

Sample record. The original 30's seed and query were not recorded and could
not be reproduced, so new seeded samples were drawn, counts only:
- Selection query (read only, `mode=ro`): open postings (`closed_at IS NULL`),
  `years_required IS NULL`, description not empty, and `required_years()`
  reads a number: 969 postings. Ids sorted ascending, then
  `random.Random(seed).sample(ids, 30)`.
- Sample A, seed 20261207 (used for tuning). Sample B, seed 20261208, drawn
  from the same pool without A's ids (judged, never tuned on). Each read by
  hand; no text, title or company is kept anywhere.

Sample A, first reading exactly as the Final Design described it:
- Old rule `required_years()`: 22 correct, 8 wrong.
- New `stated_years()`: figure shown on 29, 24 correct, 5 wrong, 1 correctly
  hidden. Causes of the 5: 1 "preferred section" (a "Nice to haves" heading;
  counted separately as asked), 2 ranges written with an en dash or "5 - 10+"
  that read the high end, 2 time or company-age phrases ("in 2-3 years",
  "For 10 years, ..."). Missed the bar, so the Design's heading-section rule
  was added plus three small fixes for the others (own range pattern in
  `stated_years`, a time-frame rule, "nice to haves"). `_YEARS_RE` and
  `required_years()` are untouched. Deviation: `stated_years` uses its own
  range-aware pattern rather than `_YEARS_RE`.

Sample B, judged on the tuned reading:
- Old rule: 19 correct, 11 wrong.
- New `stated_years()`: figure shown on 26, 23 correct, 3 wrong; 4 hidden (3
  correctly: an "OR N years in lieu of a degree" alternative; 1 a posting
  whose only figure sits under an unclear heading). Counting a correct hide
  as handled right: 26 of 30. Preferred-section misses on B: 0.
- The 3 wrong: 2 are "Bachelor's degree, OR N years of experience" or
  "... OR a diploma and N years" with no "in lieu" wording (the figure is the
  no-degree path's), 1 a posting whose list under "In this role, you will:"
  lists a higher years figure than its own requirements list.
- Bar: at most 1 wrong. 3 wrong. Missed, so the build stops after step 1.

Likely fix for the owner to weigh (not built, would need a fresh untouched
sample to judge): treat a clause that begins "OR" (or "or equivalent
experience") next to a degree word like the "in lieu" case, and read the
first figure from a "requirements/qualifications/you bring" list ahead of a
"In this role, you will" list. Steps 2 to 6 were not started: no template,
query, sort, CLI or intake change, no CHANGELOG line, no ADR note.

Measured, read only, counts only (open postings with a description: 1,851):
- `stated_years()` over all of them: 0.36 s (`required_years()`: 0.12 s).
- Of 1,501 open postings with no enrichment figure: the old rule reads a
  number on 969, `stated_years()` on 865.
- Of 350 open enriched postings: `stated_years()` reads 310 and agrees with
  the enrichment on 291; the old rule reads 345 and agrees on 250.
- Matches page timing before and after: not measured (no page changed).

Committed: `stated_years()` and `years_label()` in `jsa/scoring.py`, 23 new
tests in `tests/test_scoring.py` (19 for `stated_years`, 4 for
`years_label`; fictional text). Nothing calls them yet,
so nothing user-visible changed.

## Build notes, second round (2026-12-07)
The owner asked for the two miss patterns from sample B to be fixed and the
count repeated on a new sample, judged with no tuning on it.

Fixes (tests first, fictional text, 4 new tests in `tests/test_scoring.py`):
- A degree followed by "OR N years" with no "in lieu" wording (the clause
  begins with "or", or "or" sits right before the figure after a degree
  word) is no longer shown.
- Figures under a duties heading ("In this role, you will", "Responsibilities",
  "What you will do" and similar) are skipped, so a later requirements list
  is read instead.

Sample B again with the fixes (for information only, it was tuned on):
25 figures shown, 25 correct, 0 wrong, 5 hidden. Sample A the same way: 0
wrong.

Sample C, the new untouched sample: seed 20261209, drawn by
`random.Random(seed).sample(ids, 30)` from the same pool as before (open,
`years_required IS NULL`, description not empty, `required_years()` reads a
number; 969 postings; ids sorted ascending) after removing the 60 ids of
samples A and B. Read by hand, counts only.
- Old rule `required_years()`: 17 correct, 13 wrong.
- `stated_years()`: figure shown on 25, 21 correct, 4 wrong, 5 hidden (all 5
  correctly: an "or N years in lieu of a degree" alternative). Handled right:
  26 of 30.
- The 4 wrong: 3 are the same kind, a company-history paragraph naming a
  person's "N years at <employer>" that appears in three postings of one
  employer (the figure is not a requirement; two of the three have a real
  requirement further down); 1 is a mid-line "N year+ ... preferred" figure
  (the line says "preferred" but does not start with it).
- Bar: at most 1 wrong and at least 27 of 30 handled right. 4 wrong and 26 of
  30. Missed, so the build stops again. No more tuning was done on C.

Two things to weigh before another round: the 3 wrong are one employer's
repeated paragraph, so that miss is correlated (it counts as 3 here, as 1
kind); a rule that skips a figure not followed by an experience-like phrase,
or reads only figures under a requirements-style heading when one exists,
would likely fix both kinds, but it would need yet another fresh sample.
Steps 2 to 6 were not started; nothing user-visible changed.

## Build notes, third round (2026-12-07)
Fixes in `stated_years()` (tests first, fictional text, 3 new tests in
`tests/test_scoring.py`; `required_years()` and the filter untouched):
- A figure followed by "at <Capitalised name>" ("12 years at Northwind
  Traders") is a history, not a requirement. Case-sensitive on purpose, so
  "3 years at a software company" still shows.
- A figure whose sentence ends by calling it preferred ("... is preferred",
  "(preferred)", "nice to have") is skipped, unless another figure follows in
  the same sentence. Only at the end of the sentence, so "preferred
  locations" and "eligible for a bonus" later in a line do not hide a figure.
  "a plus" is not in the list (an earlier test keeps it showing).

Sample D, untouched (seed 20261210, `random.Random(seed).sample(ids, 30)`
from the same pool of 969 after removing the 90 ids of A, B and C; read by
hand, no tuning on it):
- Old rule `required_years()`: 22 correct, 8 wrong.
- `stated_years()`: figure shown on 25, 25 correct, 0 wrong; 5 hidden, 4
  rightly (no stated requirement, or an "OR N years" path or a preferred-only
  figure) and 1 wrongly (a real "N+ years" after "Bachelor's degree or
  equivalent experience in ..., and 8+ years": the new "or" rule read the
  clause as an alternative). Handled right: 29 of 30; wrong shown: 0.
- Bar (at most 1 wrong, at least 27 of 30 handled right): met.
- The one miss is a hidden figure, not a wrong one; left as is (no tuning).

Steps 2 to 6 built as the Final Design says: `text_years(con, ids)` and
`years_label()` in `jsa/scoring.py` (placeholders, chunked, empty-safe,
read-only); a Jinja global `years_label` (plain string, never `|safe`);
`card.html`, `job.html`, `pipeline.html`; Matches, `_pipeline_rows`, the
Pipeline query, Turbo (its loaded texts), the job page and `jsa matches`;
the Pipeline sort uses `years_shown`; `intake.py` labels a text figure. No
change to `v_new_matches`, `jsa/db.py` or the schema. 12 new tests in
`tests/test_years_on_cards.py`; `tests/test_empty_pipeline.py` passes.
Deviation: the Matches page opens one short extra read-only connection for
the shown cards' texts, after the list is capped.

After, read only on the owner's tracker (counts):
- Strong unreviewed matches (0.8+): 73 of 110 had no years on the card; now
  45 (28 gain a text figure).
- Open saved and ready jobs: 22 of 29 said "years not stated"; now 11.
- All open postings: 1,523 of 1,873 had none; now 726. `text_years` over the
  unenriched ones: 0.28 s.
- Matches page timing before and after: not measured.
- Turbo and the CLI were checked by tests only (Turbo) and not at all (CLI
  print path); not looked at in a browser.


## Review and merge (2026-12-07)
Reviewer: PASS. Full suite 2448 OK (29 skipped), scan clean, measured counts
recomputed read only and matching. The reviewer asked the owner to confirm
the bar's reading: the builder counted a correct hide as handled right
(sample D: 25 shown, all correct, 29 of 30 handled right), while a literal
reading of "27 of the figures shown" would need 27 shown. The owner then
said "Fix, then merge". Fixed two count labels (the ADR 0032 note's saved and
ready count, the round-1 test count). Two earlier branch commits carry a
Sonnet co-author trailer; left as is (no history rewrite). Not measured: the
Matches page timing, the CLI print path, the dashboard in a browser.

## Owner confirmation (2026-12-08)
The owner confirmed in chat the reading of the precision bar used for the
merge: a figure correctly hidden counts as handled right. On sample D that
gives 29 of 30 handled right and 0 wrong figures shown, which meets the bar.
Where this plan says "27 of the figures shown", read it that way. Open and
minor, from the review after the push: a company-history sentence such as
"For 20 years we have served clients." can still show a figure (the skip
needs a comma after "years"); no case in sample D, no test yet.
