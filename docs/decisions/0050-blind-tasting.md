# ADR 0050: Blind tasting, the work first and the label after

Status: built on the `sandbox` branch; for the owner to keep or drop
Date: 2026-12-30
Relates to: `jsa/listing.py` (what each line of a posting is about).

## Decision

A page deals five pairs of the person's own open matches. They choose once by
three lines of the work, with everything else covered, and once more by title,
company, place and pay, with the work covered. The page then uncovers the
pairs where the two choices differ.

## Why

Every list in the app, and on every job board, leads with the title. A job
whose work someone would like and whose title they skip is one they never
read. Nothing here or in the tools compared before shows that.

## What keeps it honest

- Every line is the posting's own. Only a lead-in ("You will", a heading and
  its colon) is taken off the front.
- The covered half's page has no title, company, place or pay in its source.
  A line that names the employer or the city, or shares two words with the
  title, isn't used.
- It says "you chose differently", never which choice was right. Pay and place
  are good reasons.
- One pair comes round twice. If it goes the other way the second time, it is
  shown as too close to call and counted as neither.
- Counts only, and "a hint, not a verdict". Pay is compared only where both
  postings state it.
- Every route is a GET. The choices are in the page's address: nothing is
  stored, scored or sent, and no job changes stage. No model.

## Measured

The line filter was written against 67 public postings from 12 employers and
measured once on 95 from 12 others (none kept in the repo). A reader who hadn't
built it went through every line:

- 70 of the 95 postings gave three lines; the rest aren't dealt.
- Of the 210 lines, 15 (7%) weren't duties and 9 (4%) hinted at the title or
  the employer.

The filter was tightened after that, for the causes found; 65 of the 95 now
give a card. The new error rate hasn't been measured on fresh postings.

## Left out

"More work like this", matching the chosen lines to other postings by words in
common: about half the matches were wrong ("reference cards" for "references").
