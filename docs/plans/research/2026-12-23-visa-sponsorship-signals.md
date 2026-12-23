# Research: visa sponsorship labels in job-search tools
Date read: 2026-12-23. Night-shift note; the local brainstormer decides what
to do with it. No plan or IDEAS.md edited. Counts only; no profile values.

## What I checked and what I did not
- Checked (read the page, 2026-12-23): https://blog.loopcv.pro/h1b-sponsor-database/
  (a vendor blog; LoopCV sells a job tool, so it is not neutral).
- Search summary only, pages NOT opened (leads, not findings): the Jobright
  "H1B Sponsor Likely" explainer at
  https://www.f1jobs.io/resources/blog/jobright-froghire-h1b-sponsor-likely-filters,
  the Apify actor docs at https://apify.com/constructive_calm/visa-sponsor-tracker.md,
  and Chrome Web Store sponsor-checker listings (one listing showed 26 ratings).
- Not checked: any product's own pricing or changelog, any Migrate Mate page
  (the search found nothing on it), and any UK or Canada sponsor register.
- Checked in this repo (2026-12-23): `needs_visa_sponsorship` is a stored
  yes/no/unknown preference (`jsa/config.py`), shown in setup, and used only
  to answer the "will you require sponsorship?" form question
  (`jsa/answers.py`). ADR 0001 says it is stored and NOT used by scoring.
  `jsa/posting.py` (measured 2026-09-27) says work-authorisation lines sit
  late in postings: only 28% fall within the first 4,000 characters, 84%
  within 6,000. I found no card flag, filter or tracker column that reads
  a posting's sponsorship wording. Searched `jsa/`, templates and CHANGELOG.

## What the tools do
- Sponsor databases and extensions list employers with past US H-1B filings,
  built from public government data: USCIS Employer Data Hub approvals and
  Department of Labor LCA and PERM disclosures (read on the LoopCV page).
- Job boards turn that into a label on each posting. Jobright's "H1B Sponsor
  Likely" means the posting itself does not mention sponsorship, but the
  company sponsored similar roles in the past three years (search summary of
  the F1Jobs explainer, not opened).

## What is wrong with them (the vendor's own caveats)
All from the LoopCV page, read 2026-12-23:
- An LCA is an early step, not proof a petition was filed, so LCA counts
  overstate sponsorship.
- Past sponsorship does not guarantee sponsorship for a given role. The
  data shows what an employer did, not what it will do.
- Recent US policy changes (a new fee on some petitions, a wage-weighted
  lottery) may make current practice differ from past filings.
- Employers file under several legal names, so a name match can undercount.
- Totals include extensions for people already employed, so initial
  approvals are the better signal for new hires.
Assumption, not checked: users act on the label as if it were a promise.
The Jobright wording suggests the vendors know it is only a prediction.

## The line
A "likely sponsors" label is a prediction about the employer, not a fact in
the posting. Nothing here needs auto-apply, a refused site or a claim beyond
the profile. The honest version for this app reads only what the posting
says, quotes the line, and labels any employer history as history.

## Candidate ideas

1. **Show what the posting says about sponsorship**
   - Idea: when the profile says the owner needs sponsorship, each match card
     shows one of: "says it sponsors", "says it does not sponsor", "says
     authorisation required", "silent", with the quoted sentence. A "does not
     sponsor" line gets a plain warning; the owner decides. No auto-reject.
   - Why: the field exists but only fills forms; ADR 0001 left it out of
     scoring. Competitors infer; quoting the posting is checkable.
   - Beats the competition: every label links to a sentence the owner can read.
   - Size: small to medium. A rule-based phrase check in the card code, tests
     on fictional posting text; no paid model calls.
   - Measure: before building, count open postings with such a line (read-only
     tracker) and how many the rule catches against a hand-checked sample.
   - Risks: negation wording ("will not require us to sponsor"). Ship only
     if the sample check is clean; owner decides whether it affects ranking.

2. **Sponsorship column in outcomes**
   - Idea: `jsa outcomes --by sponsorship` groups results by the posting's
     wording at the time the owner applied.
   - Why: tests, with the owner's own numbers, whether the wording matters.
   - Size: small, after idea 1. Measure: needs about 20 decided outcomes
     (IDEAS.md says today's count is too thin). No paid calls.

3. **An optional employer-history note, labelled as history (owner decision)**
   - Idea: a note per employer, "filed H-1B petitions in years X to Y per
     public data", typed or imported by the owner from a public file.
   - Why: parity with the databases above, but honest about being history.
   - Size: medium to large (a data file and a build tool; a country-specific
     feature). Risks: name matching, stale data, US only. Listed last; the
     owner may prefer idea 1 alone.
