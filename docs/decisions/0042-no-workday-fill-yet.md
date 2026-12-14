# ADR 0042 — No Workday fill in the extension, yet

Status: proposed 2026-12-13, on branch `feature/competitor-gaps`; the owner
merges or overturns it
Date: 2026-12-13
Relates to: ADR 0031 (the extension fills Greenhouse, Lever and Ashby and
never submits), plan `docs/plans/2026-12-13-competitor-gaps.md` (D4, D6),
IDEAS.md item 10.

## Decision

The extension does not learn to fill Workday forms. This was decided by the
lead engineer, as the owner asked, on the measurement below; the owner can
overturn it.

## Why

Measured 2026-12-13 on the owner's tracker, read only, by the address each
application's form is at, with the badge's own rule (`applyqueue.fill_badge`:
the host rules the extension runs on, and Workday on either of its hosts,
myworkdayjobs.com and myworkdaysite.com):

| | all | Greenhouse | Ashby | Lever | Workday | other |
|---|---|---|---|---|---|---|
| live applications | 86 | 28 | 23 | 10 | 10 | 15 |
| open queue (saved, drafting, ready) | 53 | 20 | 11 | 3 | 7 | 12 |
| open queue, posting still open | 27 | 12 | 7 | 1 | 3 | 4 |
| open strong matches (0.8+), nobody acted | 141 | 53 | 70 | 2 | 2 | 14 |

- 7 of 53 open-queue applications are on Workday (13%), and 3 of the 27
  whose posting is still open (11%). IDEAS.md item 10 counted 4 of 53; that
  count, and this build's first pass, read only myworkdayjobs.com and missed
  3 applications whose form is on myworkdaysite.com. 2 of 141 open strong
  matches are on Workday.
- A Workday application is several pages behind an account sign-in, with
  fields drawn per employer; it is the hardest form there is to fill
  reliably, and the one competitors are reviewed as brittle on (night-shift
  note 2026-12-04, search summaries only). A fill that half-works on a
  multi-page form is worse than an honest "fill by hand".
- "Other" (careers pages, aggregators) is a bigger share than Workday and no
  single fill would cover it either.

What was built instead: every saved Pipeline card now says "fillable
(Greenhouse)", "(Lever)", "(Ashby)" or "fill by hand (Workday)" / "fill by
hand (other)" (plan D4), so a Workday job is known to be by hand before the
form is opened.

## What would change this

Re-measure with the same query when either holds:

- Workday is at least 1 in 5 of the open queue with the posting still open,
  and at least 5 such applications; or
- at least 10 of the open strong matches nobody has acted on come from a
  Workday board.

Even then, Workday fill would follow ADR 0031's rules: only when asked, only
from the profile, never Submit, never a sign-in or a password, and never
anything that evades a bot check. A form behind a check is filled by hand.
