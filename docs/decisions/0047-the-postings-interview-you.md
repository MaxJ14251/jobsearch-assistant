# ADR 0047: The postings interview you ("Have you ever…?")

Status: built on the `sandbox` branch; for the owner to keep or drop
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
- A line is only half lit when the answer was "a little", or when it also
  states years, a degree, a licence or a clearance, names a product the
  answer didn't cover, or asks for a second thing not confirmed.
- Do-not-claim terms are never asked about, and a line naming one is never
  fully lit. Unverified skills are asked about: that is what they are.
- The page says "lit" means something to say to that line, not qualified.
- The employer's name stays hidden until the answer.
- The sentence is the person's. It is checked for degree wording and
  do-not-claim terms, and never reworded.

## Measured (2026-12-30, fictional postings only)

240 postings were written by agents that had not seen the question bank, and
the bank by agents that had not seen the postings.

| | tuned-on half | other half |
|---|---|---|
| first version, 210 questions | 31% of lines | 30% |
| after tuning, 296 questions | 77% | 51% |

Only the right-hand figure says anything about new postings, and the agents
could see that percentage while tuning, though never its sentences. Real
postings were not measured: there is no tracker in the sandbox. Run
`python -m tools.question_report` for the current figures.

Reading 1,779 lines takes about a second, once per change of postings or
profile.

## Rejected

- **Reading the profile's own bullets with the same patterns**, to skip what
  it already says. It read "closed the day's accounts" as closing a deal. Only
  a bullet this page wrote (by its id) counts as already said.
- **Writing the sentence into the profile.** The tool never edits it.
- **A percentage or a score.** It would invite saying yes.
- **An employer-facing version** (a page that answers a pasted posting). At
  11% covered it would hand an employer a list of gaps. This comes first.
