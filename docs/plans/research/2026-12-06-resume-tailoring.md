# Research: resume tailoring and ATS match scores (Jobscan, Rezi)
Date read: 2026-12-06. Night-shift note; the local brainstormer decides what
to do with it. No plan or IDEAS.md edited.

## What I could and could not check
- Checked: one web search (2026-12-06) that returned result summaries.
- NOT checked: www.jobscan.co and scale.jobs both failed to resolve from this
  session (hosts not in its network allowlist), so I read no vendor page,
  pricing page or changelog, and no review page. Everything about
  competitors is second-hand from the search summary. Treat each line as a
  lead, not a finding. Several of the sources are comparison or affiliate
  sites, and one comparison is published by Jobscan itself.
- Checked in this repo: ADR 0023 (the resume report, `jsa/coach.py`) and
  the CHANGELOG (no match to "keyword" or "ATS" as a score feature).

## What the tools are (search summary, 2026-12-06)
- Jobscan: scores a resume against one job description (a match score).
  Source: search results listing https://www.jobscan.co/blog/jobscan-vs-rezi/
  and https://tealhq.com/post/jobscan-review (neither read).
- Rezi: a resume builder whose score is mostly a quality audit (bullet
  structure, verbs, numbers, formatting), not a match to one posting.
  Per the search summary, one test showed 92 with no job description and 96
  with one added, and no edits between.

## What users complain about (second-hand, unverified)
- The match score is called inaccurate, and some people ignore it. It is
  said to reward keyword stuffing. (Search summary citing the Teal roundup.)
- Price and a tight free tier. The summary quotes $49.95 a month from a
  Resumly article; I did not see a pricing page.
- Rezi's AI is said to invent numbers or overstate scope.
- A 75% on one tool is not comparable to a 75% on another.
- Trustpilot for Jobscan shows about 4.5 of 5 from 321 reviews (search
  snippet only).

## What I assume (not checked)
- That tools which score "keywords found" push people to add terms they
  can't back up. That is the likely cause of the "keyword stuffing"
  complaint, but I have no page showing how the score is computed.

## Where this app stands
- The app already drafts a resume from the profile and never writes a claim
  the profile doesn't hold (ADR 0023, `jsa tailor`).
- `jsa coach` reports gaps in the profile and the draft, with no model, and
  never blocks Approve.
- What it does not seem to show: for one posting, which of the posting's
  stated requirements the approved resume already covers, and which it
  doesn't (so the owner can add a true fact to the profile, or leave it).
  I did not check whether a posting-requirements list is stored. The
  brainstormer should check that before planning anything.

## Where a competitor wins by crossing the line
- A score that rises when you add a term, true or not, and AI rewriting
  that invents figures. The honest alternative: show coverage of the
  posting's requirements against the profile only, never suggest wording,
  never count a term the profile doesn't hold, and say "not in your
  profile" rather than offering a sentence.

## Candidate ideas (brainstormer shortlist format)

1. **Requirement coverage beside Approve**
   - Idea: on the resume review page, list the posting's stated
     requirements and mark each "in your profile" or "not in your profile",
     next to the existing coach report. No score, no wording suggested.
   - Why: users distrust a single match number and ignore it (second-hand,
     2026-12-06); this shows the reason instead of a number.
   - Beats the competition: parity on information, better on honesty
     (no stuffing incentive, no invented text).
   - Size: small to medium. Touches `jsa/coach.py`, the review template.
     Free if the posting's requirements are already extracted; else it needs
     model calls, count unknown until the code is read.
   - Measure: share of reviewed drafts where the owner adds a true profile
     fact after seeing a "not in your profile" line.
   - Risks: reading requirements wrongly; owner decides whether the
     "not in your profile" list may ever lead to a profile edit prompt.

2. **Say what no score means**
   - Idea: a short line on the review page: "No match score: a number would
     reward adding terms you can't back up."
   - Why: the main complaint above; cheap way to state the project's edge.
   - Size: small (copy only, plus a CHANGELOG line). No model calls.
   - Measure: none; it is wording. Owner may well decline.
