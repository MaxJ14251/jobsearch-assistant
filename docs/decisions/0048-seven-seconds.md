# ADR 0048: Seven seconds, tested on a real person

Status: built on the `sandbox` branch; for the owner to keep or drop
Date: 2026-12-30
Relates to: ADR 0023 (the resume report), ADR 0047 (the postings interview you).

## Decision

A page shows a resume to a real person for seven seconds, hides it, asks what
they remember, and shows the page again with only those lines lit.

## Why

The app checks what is ON a resume: coverage, the resume report, the draft
beside its sources. Nothing measured what gets OFF it into a reader. A line
that is true, relevant and never noticed does nothing.

"Seven seconds" is a widely repeated figure, not a law, and wasn't checked.
The time can be set to 15 or 30.

## What keeps it honest

- It shows what this reader typed and where it sits. No score or percentage.
- A memory is placed, asked about ("maybe this line?") or left as "not on the
  page". The person can place it by hand, and that is marked.
- "Try it higher up" moves a line to the top of its own job or section on the
  test page only. The document never changes.
- The address line is covered by where it stands, not by what it looks like,
  and nothing about the reader is asked or kept.
- A line that never reached the reader's screen is not called missed.
- One memory lights two lines at most.
- A fictional stranger is looked at by one person again and again, who has
  been told the answers, so those looks are never added up or compared.

## Measured (2026-12-30)

Written recalls, over four fictional resumes. `held` was written by an agent
that hadn't seen the matcher, after it was tuned on the others. The "maybe"
state was added after seeing the held counts, not its cases.

| | read while tuning (120) | held (100) |
|---|---|---|
| right: on a true line, or rightly on none | 97 | 59 |
| asked "maybe this line?", a true line | 9 | 23 |
| asked "maybe this line?", not a true line | 9 | 8 |
| on the page, not found | 2 | 9 |
| lit the wrong line | 2 | 0 |
| lit a line for something the page doesn't say | 1 | 1 |

No real person has been timed yet. Run `python -m tools.recall_report`.

## Rejected

- **A model to match recall.** It would cost a call per reader and send the
  resume out. Asking the person is cheaper and more accurate.
- **Reordering the real document.** It would need a new version and approval;
  the test page answers the question first.
