# Research: duplicate and reposted listings in job aggregators
Date read: 2026-12-15. Night-shift note; the local brainstormer decides what
to do with it. No plan or IDEAS.md edited.

## What I could and could not check
- Checked: one web search (2026-12-15) and ONE opened page, the Jooble
  duplicates thread below. Everything else here is a search-result summary
  and is marked second-hand.
- Checked in this repo: `jsa/db.py` (`find_duplicate`), `jsa/discover.py`
  (duplicate counter), `docs/decisions/0017-what-folds-into-one-card.md`, and
  a search of `jsa/` for "repost" and "first seen".
- Not checked: any tracker numbers (none here), vendor pricing or changelogs.

## What users complain about
- Read page: a user "keeps seeing the same jobs" on Jooble and asks how to
  filter duplicates. The reply is on a complaint-platform site, from a
  resolution specialist and not from Jooble: narrow the filters, set tighter
  alerts, scan for near-identical postings by hand, report duplicates.
  Source: https://www.sikayetvar.com/en/jooble-us/i-keep-seeing-the-same-jobs-on-jooble-how-can-i-filter-duplicates-q-5754
  (read 2026-12-15). So the competitor's answer is "you do the dedup".
- Second-hand (search summary only, pages not opened): SimplyHired reviews
  mention old postings in alerts and duplicate or fake jobs
  (https://bestjobsearchapps.com/articles/en/simplyhired-review-2026-job-aggregator-with-indeed-ties-but-user-complaints);
  Jooble reviewers say alerts do not match their background
  (https://uk.trustpilot.com/review/jooble.org?page=5).
- Second-hand, vendor claims: Joveo says duplicates come from scraping career
  sites, ATS feeds, third-party boards and staffing agencies, and that stale
  postings are not retired (https://www.joveo.com/?p=8213). Linkup says boards
  scrape each other (https://linkup.com/insights/blog/job-board-data-pollution-duplicate-jobs-part-2).
  Both sell something in this area; treat the figures as their own claims.
- Second-hand: Indeed says it removes duplicate and spam jobs and will limit
  "refresh" reposts meant to make old roles look new
  (https://se.indeed.com/lead/how-we're-improving-search-quality-at-indeed).
  Indeed is a refused site for this app; I used only the search summary and
  did not open the page.

## What this app already does (checked in code)
- It stores postings from employers' own boards, so most of the aggregator
  duplicate problem does not arise. `db.find_duplicate` catches the same
  company, title and first city arriving from a different source, and refuses
  to merge when the location is missing (a wrong merge hides a job).
- `v_new_matches` folds same-company same-title postings into one card
  (ADR 0017). That ADR measured 69 cards folding more than one distinct title
  on 2026-09-27 and fixed the rule. Not re-measured tonight.
- Parity with competitors on duplicates, and better on one point: nobody has
  to scan by hand.

## The gap I found
- Searching `jsa/` for "repost", "first seen" and "reappear" finds nothing
  about reposts (one unrelated comment in `jsa/enrich.py`). `find_duplicate`
  only looks at postings that are open and not archived
  (`closed_at IS NULL AND archived_at IS NULL`). So an employer that closes
  a role and lists it again shows as a brand-new posting with a fresh date.
- Caveat: `jsa/db.py` (around lines 668-675) clears `closed_at` when the same
  source and posting id comes back, so a repost under the SAME id reopens the
  old row (its first-seen date stays). The gap is a repost under a NEW id.
- I assume this happens (competitor pages say "refresh reposts" exist) but I
  have NO count of how often it does in this owner's tracker. That number
  needs a read-only query on the owner's machine.
- Related: earlier notes (2026-12-07 ghost jobs) cover stale postings; this
  is the other half, a stale role that looks new.

## Candidate ideas
1. **"Listed before" line on a match card**
   - Idea: when a new posting has the same company, title and first city as a
     closed earlier posting, the card says "listed before: first seen <date>,
     closed <date>". The owner decides; nothing is hidden or re-scored.
   - Why: the competitors' answer is "scan by hand"; the app already holds the
     closed rows needed to say it. Evidence is thin on frequency: unmeasured.
   - Size: small. `jsa/db.py` (a lookup beside `find_duplicate`), the card
     template. No paid calls.
   - Measure first: read-only count of open postings that match a closed one.
     If it is near zero, drop it.
   - Risk: same-title roles that really are new (a second opening). Wording
     must say "listed before", never "fake" or "repost".
2. **Duplicate count in the daily summary** (parity only)
   - Idea: show "N postings folded into existing ones" for the run; the
     counter already exists in `discover.py` and `cli.py` (`dup`).
   - Why: makes the existing dedup visible. Size: small. Low value; fold into
     idea 1 if that is planned.

Dropped: reading Indeed or similar to compare duplicate rates (refused
sites); hiding or auto-removing suspected reposts (it moves nothing the owner
did not choose, and a wrong guess hides a real job).
