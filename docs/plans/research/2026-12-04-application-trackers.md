# Research: application trackers (Huntr, Teal)
Date read: 2026-12-04. Night-shift note; the local brainstormer decides what
to do with it. No plan or IDEAS.md edited.

## What I could and could not check
- Checked: one web search (2026-12-04) returning result summaries of
  Trustpilot pages for Teal, Huntr's own blog, Product Hunt and a LoopCV review.
- NOT checked: huntr.co failed to resolve from this session (host not in the
  network allowlist), so no Huntr or Teal product page, pricing page or
  changelog was read. Everything below is a search summary, second-hand.

## What the trackers are (search summaries, unverified)
- Both are kanban-style trackers with a browser extension that saves a posting.
  Huntr says it also helps with tailoring and follow-ups; its own blog is
  marketing, so treat it as a claim, not a finding.
  Source: https://huntr.co/blog/huntr-vs-teal (2026-12-04, via search summary).
- Huntr is described by a third party as a tracker and resume helper, not an
  auto-apply service. Source: https://www.loopcv.pro/fr/directory/huntr/ (2026-12-04).
- Huntr cites a 4.8/5 Chrome rating (1,300+ ratings) and 4.5 on Trustpilot;
  these are Huntr's own figures. https://huntr.co/blog/huntr-reviews (2026-12-04).

## What users say (search summary, 2026-12-04)
- Praise: everything about an application and its interviews in one place.
  https://www.trustpilot.com/review/tealhq.com?page=3
- One Teal reviewer wanted custom columns so notes show without opening each
  job. Same source.
- One Teal reviewer objected that the "free" tier is billed weekly. Same source.
- Not found: any review that discusses reminders or follow-up behaviour in
  either tool. Whether their reminders are good or bad is unknown.
- Evidence is thin (a few reviews, mostly positive). No pattern of complaints
  is established.

## How this app compares
- Checked in this repo's backlog (docs/plans/IDEAS.md, owner's counts of
  2026-12-03, not re-measured): 22 applications sit at `applied` about 39 days
  on average, only 8 have a follow-up date, all 8 past due. The app has due
  dates; the gap is that few get set.
- Assumption (not checked): trackers' extensions save a posting in one click,
  so "no data entry" is their edge. Our intake already covers boards we may read.
- A weakness we can't copy and shouldn't: nothing here shows that trackers
  auto-send, and we would not match that anyway.

## Where a competitor may cross our line
Not seen in what I could read. If any tracker moves a stage or sends a
follow-up by itself, the honest version is a suggestion the person confirms.

## Candidate ideas (brainstormer shortlist format)
1. **Row view with the next action visible.**
   - Idea: Applications list shows stage, days since applying, and follow-up
     date (or "none set") as columns, so nothing needs opening.
   - Why: a Teal reviewer asked for exactly this (Trustpilot, above); our own
     count shows follow-up dates mostly unset.
   - Beats competition: parity on layout; ahead by flagging "no date set".
   - Size: small; dashboard template and an existing query; no model calls.
   - Measure: share of `applied` rows with a follow-up date, before and after.
   - Risks: none for the rules; shows data only.
2. **Suggested follow-up date on mark-applied.**
   - Idea: pre-fill a date (say 7 days) the person can change or clear.
   - Why: 8 of 22 have a date today (IDEAS.md). Suggest only; the person
     confirms and no stage moves.
   - Size: small; no model calls. Measure: same share as above.
   - Risks: default length is the owner's call.
3. **Check reminder behaviour of competitors properly.**
   - Idea: before building more, read Huntr and Teal docs once their hosts are
     allowed, and record how their follow-up reminders work.
   - Why: this note found no evidence either way; an idea built on that
     silence would be a guess.
   - Size: small (research only). Needs the owner to allow huntr.co and tealhq.com.
