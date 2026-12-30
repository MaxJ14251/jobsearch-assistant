# ADR 0047: The postings interview you ("Have you ever…?")

Status: accepted; built on the `sandbox` branch, brought to `main` at the owner's word
Date: 2026-12-30
Relates to: ADR 0007 (nothing the profile doesn't say), ADR 0023 (the resume
report), plan `docs/plans/2026-12-08-requirement-coverage.md`.

## Decision

A page at `/questions` reads the requirement sentences of the best open
matches and asks plain "Have you ever …?" questions, choosing each time the
one whose yes would answer the most of them. It draws those sentences as the
windows of a city that light up. What the person remembers they then write
down in one sentence of their own, and copy into the profile themselves.

## Why

The requirement-coverage plan counted 1,672 requirement lines over 115 strong
matches, and only 196 (about 11%) named anything in the profile. The other
89% is part real gap and part things done and never written down. The second
part is the cheapest to fix, and every resume, letter and prep improves with
it, because all of them draw on the profile.

Other tools compare a resume with a posting and hand back the posting's words
to add. This asks the person first, and never offers a word to claim.

## What keeps it honest

- An answer changes only this page (`experience_answers`). Not the profile, a
  document, a score, the order of Matches, or a stage. Tested.
- A line is fully lit only when every part of it is answered. It stays half
  lit when the answer was "a little"; when the line also states years, an
  amount, a level, a degree, a licence or a clearance; when it names a product
  the question didn't name (a yes to "SAP, Oracle or NetSuite" vouches for
  none of them); or when some clause of it is touched by no answer. The panel
  says which.
- The person's own "no" stands, whatever the profile names.
- Do-not-claim terms are never asked about, and a line naming one is never
  fully lit. Unverified skills are asked about: that is what they are.
- The page says "lit" means something to say to that line, not qualified.
- The employer's name stays hidden until the answer.
- The sentence is the person's. It is checked for degree wording and
  do-not-claim terms, and never reworded.

## Measured (2026-12-30, fictional postings only)

240 postings were written by agents that had not seen the question bank, and
the bank by agents that had not seen the postings.

| | half read while tuning | other half |
|---|---|---|
| first version, 210 questions | 31% of lines | 30% |
| after tuning, 296 questions | 77% | 51% |
| after review, 352 questions | 76% | 51% |

Only the right-hand column says anything about new postings, and the agents
could see that percentage while tuning, though never its sentences. Real
postings were not measured: the sandbox where it was built has no tracker. Run
`python -m tools.question_report` for the current figures.

A fresh reviewer wrote 159 requirement lines before opening the code. With
every question answered yes, 72 lit fully and 23 of those (32%) asked for more
than had been answered. That led to the stricter rule above. The same lines
then lit 47, with a handful still too generous ("Knowledge of ICD-10 and CPT
coding"). The bank's fixes were made knowing some of those lines, so the
second figure is not an independent measure.

Reading 1,779 lines takes about a second, once per change of postings or
profile. On a copy of a real tracker (2,464 open matches, 5,817 lines drawn)
the first load took 7 seconds and later ones 0.2; 42% of lines had a question.

The review before `main` found that a line holding a row of dashes froze the
app: a repeated `[\w-]+\W+` can split it in endless ways. Every such pattern
now uses `[^\w-]+` between words, and a test runs the whole bank against rows
of punctuation. It also found lines still lit too generously ("Experience
hiring and firing staff" by having helped pick who got hired); the page says
so.

## Rejected

- **Reading the profile's own bullets with the same patterns**, to skip what
  it already says. It read "closed the day's accounts" as closing a deal. Only
  a bullet this page wrote (by its id) counts as already said.
- **Writing the sentence into the profile.** The tool never edits it.
- **A percentage or a score.** It would invite saying yes.
- **An employer-facing version** (a page that answers a pasted posting). At
  11% covered it would hand an employer a list of gaps. This comes first.
