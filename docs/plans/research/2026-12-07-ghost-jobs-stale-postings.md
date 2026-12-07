# Research: ghost jobs and stale postings (what users complain about)
Date read: 2026-12-07. Night-shift note; the local brainstormer decides what
to do with it. No plan or IDEAS.md edited.

## What I could and could not check
- Checked: one web search on 2026-12-07 that returned a summary with source
  links. I did not open any of the pages.
- NOT checked: www.otta.com failed to resolve from this session (not in its
  network allowlist), so I read no job-matching product page, pricing page
  or changelog. I make no claim about how any matching tool treats
  freshness. A follow-up on "AI job matching" needs that host allowed.
- Checked in this repo: `posting_flag` in `jsa/web/__init__.py` and the
  `closed_at` filters in `jsa/applyqueue.py`, `jsa/web/routes_today.py`,
  `jsa/web/routes_matches.py`.

## What the public sources say (search summary, 2026-12-07; pages not read)
- A ResumeBuilder survey of 1,011 US adults (fielded August 2026, one
  vendor's own research) says 86% met a suspected ghost job and 58% had
  interviewed for one they later suspected. https://www.resumebuilder.com/ghost-jobs/
- A Clarify Capital analysis of over 175,000 US listings is said to put about
  1 in 7 postings in that class, 1 in 5 for senior roles. Cited in the same
  summary; I did not find the original.
- The most named warning sign is a stale listing that stays up too long or
  after it is filled. 34% of respondents check the original posting date;
  32% check the employer's own career page.
  https://www.shrm.org/topics-tools/news/talent-acquisition/ghost-jobs-fake-job-ads-phenomenon
  (SHRM says overworked recruiting teams may be the main cause.)
- An older figure (18 to 22% of listings fake, from Greenhouse) is in a
  January 2025 Fortune piece: https://fortune.com/2025/01/16/job-market-rife-fake-listing-ghosting-hiring-managers/
  Older than the rest; treat with care.

## What I assume (not checked)
- That big aggregators win by volume and do little to say which postings are
  alive. I have no page showing that either way.
- That this app is better placed than an aggregator: it reads employer
  boards directly (not refused sites), so it can see when a posting
  disappears. That is a design fact of this repo, not a competitor finding.

## Where this app stands (checked in code)
- A closed posting is already flagged ("dropped off the feed" or "posting
  taken down") and leaves the apply queue and match lists. A hand-added job
  says "not checked automatically".
- Gap: the flag answers "is it still up?" It does not say "how old is it, and
  how often do postings like it end in a reply?" The owner's own numbers in
  IDEAS.md (23 of 28 applications went out over 30 days after the posting
  date) suggest age matters here; this note has no new count.
- The tracker is not available to the night shift, so I took no counts.

## Candidate ideas

1. **Age and "seen on the board for N days" on every card.** Show how long
   ago a posting went up and how many days discovery has seen it listed,
   next to the closed flag. Evidence: stale listings are the top public
   complaint (above); our own 23 of 28 late applications. Size: small, no
   paid calls; reads dates already stored. Measure: share of open matches
   with a visible age before and after. Risk: feeds that only show recent
   postings (windowed kinds) can't show a real age; say so on the card.
   Overlaps the backlog's "Fresh first" and the weekly plan; check those first.
2. **Re-check ready jobs before the apply session.** Before the owner starts
   applying, poll the employer board once for each ready job and flag any
   that vanished, so no time goes on a closed posting. Polite public GET
   only, no refused sites, nothing sent. Size: small to medium, no paid
   calls. Measure: closed postings found in the apply queue per week.
   Risk: it already half exists (closed_at is set on discovery runs), and
   discovery has been failing since 2026-11-08 per IDEAS.md; fix that first.
3. **Employer reply record, from our own data.** After enough outcomes,
   show per employer "applied N, heard back M" so the owner can skip
   employers who never answer. Counts only, owner's data stays local.
   Size: small. Today's sample (21 receipts, 1 interview) is too small to
   say anything; wait for about 20 closed outcomes, as IDEAS.md says for
   item 8.

## The line
None of this needs auto-apply, refused sites or claims beyond the profile.
Public "ghost job" checkers that rely on LinkedIn or Indeed listing data are
out; the honest alternative is employer boards, which we already read.
