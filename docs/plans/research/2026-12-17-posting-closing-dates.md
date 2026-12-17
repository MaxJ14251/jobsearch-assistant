# Research: posting closing dates and application deadlines
Date read: 2026-12-17. Night-shift note; the local brainstormer decides what
to do with it. No plan or IDEAS.md edited. No tracker here, so no owner counts.

## What I could and could not check
- Checked: one web search (2026-12-17) for deadline/closing-date features in
  Huntr, Teal and Simplify; one page read (Google's job-posting structured
  data doc); a grep of this repo's `jsa/` and `tests/`.
- Not checked: the vendors' own help pages (not opened), any real posting
  feed, which of this app's sources publish a closing date, any owner numbers.
- The search results were mostly affiliate-style review sites. Treat the
  competitor lines below as leads, not facts.

## What the public sources say (read 2026-12-17)
- Review roundups say trackers (Teal, Huntr, Simplify) offer "reminders".
  One blog says Teal's reminders stop users missing "application deadlines
  or follow-up emails". It is a generic blog, not Teal's documentation.
  Source: search summary of https://resumly.ai/best/best-job-application-trackers
  and https://www.lilachbullock.com/huntr-vs-teal/ (neither opened).
- The search found NO source showing a per-job closing-date field in Huntr,
  Teal or Simplify. So I cannot say a competitor has one. Reminders there
  appear to be follow-up reminders the user sets by hand.
- Google's job-posting doc: `validThrough` is "the date when the job posting
  will expire", recommended, and required for postings that have an expiry;
  leave it out if there is none.
  Source (read): https://developers.google.com/search/docs/appearance/structured-data/job-posting

## What I assume (not checked)
- Some employer boards in `companies*.yaml` publish a closing date (through
  `validThrough` or their own field) and many publish none. I did not check
  any board. The share is unknown until measured.
- A posting that closes before it is applied to is wasted effort. The owner's
  numbers on this live in the tracker (the earlier "fresh first" idea counted
  23 of 28 applications sent more than 30 days after posting); I have no
  access here to confirm.

## Where this app stands (checked in code, 2026-12-17)
- `grep -i "validThrough|valid_through|apply_by|expires"` over `jsa/` finds
  nothing in the source readers or the schema. Closing dates are not read.
- The app does track closure after the fact: `jobs.closed_at` and
  `archived_at` exist and the apply queue skips closed rows
  (`jsa/applyqueue.py` ~line 92-99). `jsa/companies.py` counts only open jobs.
- So the app learns a posting closed only when a later fetch no longer lists
  it. It cannot warn "this closes in 3 days" ahead of time.
- The earlier ghost-jobs note (2026-12-07) covers stale postings from the
  other side (postings that never close). This note is the opposite case:
  postings that say when they close.

## Candidate ideas
1. **Read a posting's closing date when the board states one**
   - Idea: when a public board's feed includes a closing/expiry date, store
     it on the job, and show "closes in N days" on the card and in the weekly
     apply plan. Boards that state none show nothing; never guess a date.
   - Why: nothing today warns about a deadline; the date is public data the
     fetch may already receive and drop. Evidence is a code gap plus Google's
     field definition. No competitor claim.
   - Size: small to medium. First measure how many fetched postings carry a
     date (counts only). Then a nullable column (migration), the source
     readers, a card line, and a sort hint in the weekly plan. Tests with
     fictional feeds. No paid calls.
   - Measure: share of open postings with a stated date, and how many
     ready-to-apply jobs close within 7 days.
   - Risk: low. Display only; it must not move any stage or reject anything.
     Owner decision: whether a past closing date hides a card or only labels it.
2. **Closing-soon line in the daily/weekly briefing**
   - Idea: one line listing saved or ready jobs closing within 7 days, so the
     owner sees them first. Depends on idea 1.
   - Size: small after idea 1. No paid calls.
   - Measure: count of such jobs per week; applications sent before close.
   - Risk: noise if few boards state a date; skip it if the share is low.

## The line
Nothing here auto-applies or sends. Competitors' "reminders" are fine to
match: the owner still decides and sends. Dropped: a reminder that guesses a
deadline from posting age. That would be invented data.
