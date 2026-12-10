# Research: pay transparency and "pay not stated" postings
Date read: 2026-12-10. Night-shift note; the local brainstormer decides what
to do with it. No plan or IDEAS.md edited.

## What I could and could not check
- Checked: one web search on 2026-12-10 that returned a summary with source
  links. I did not open any page (the search summary is all I have).
- NOT checked: any tool's own salary feature, pricing or changelog. The
  search found no tool-specific complaints about salary features, so that
  part is unresolved. Current (2026) law and compliance were not checked;
  the coverage found is mostly 2022-2023 and may be dated.
- Checked in this repo: `pay_score` in `jsa/scoring.py` (line 418) gives an
  unknown pay a neutral 0.5 and the reason "pay not stated (scored
  neutral)". `jsa/salary.py` only reads pay; it never says whether a
  posting should have stated it. Cards and the job page show the reason.
- No tracker here, so no counts from the owner's results.

## What the public sources say (search summary, 2026-12-10; pages not read)
- Share of US postings with pay rose from 18.4% to 43.7% between Feb 2020
  and Feb 2023, per an Indeed report cited by SHRM.
  https://www.shrm.org/ResourcesAndTools/hr-topics/talent-acquisition/Pages/Indeed-Includes-Salary-Ranges-All-Job-Ads.aspx
- Survey figures (vendor/survey, directional): 4 in 5 workers say they are
  unlikely to apply without a pay range (ResumeLab, via SHRM).
  https://www.shrm.org/ResourcesAndTools/hr-topics/compensation/Pages/Workers-Unlikely-to-Apply-to-a-Job-Without-a-Pay-Range.aspx
- Wasted effort: an Adzuna survey says 54% declined an offer after learning
  the salary, and 13% spent 10 hours on interviews for roles under their
  expectations (via CNBC).
  https://www.cnbc.com/2022/11/07/us-workers-waste-millions-of-hours-applying-to-jobs-with-wrong-salary.html
- Some places require a range in postings: California (employers over 15
  staff, from 2023) and New York City were named. "Good faith" standard.
  https://fortune.com/2023/03/20/job-ads-salary-ranges-pay-transparency-laws-a/

## What I assume (not checked)
- Which US states and which Canadian provinces require pay in postings today
  and from what employer size. I know of several from memory (Colorado,
  Washington, New York and others) but did not verify any this run. A data
  file would need a dated, sourced list.
- That a posting in a covered place which omits pay is more often a stub or
  a loose range than a real "negotiable". Unmeasured.
- That the owner sees "pay not stated" often. The code scores it neutral on
  purpose (ADR 0001 decision 4: about half of postings state none). I have
  no count of how many open strong matches state none.

## Where this app stands
- Scoring is honest: no pay means neutral, not a penalty. Good parity with
  the survey complaint, which is about wasted time, not about scoring.
- Gap: nothing tells the owner *which* unstated-pay postings are the ones to
  ask about. A posting in a pay-disclosure place with no figure is a
  different thing from one in a place with no such rule, and the card shows
  the same words for both.

## Candidate ideas (shortlist format)
1. **"Pay missing where it is usually required" note on a card.**
   - Idea: when a posting's location is in a place with a pay-disclosure
     rule and no pay was read, the card says so in plain words, and the
     reason line reads "pay not stated; this place usually requires it".
     Display only; the score does not change.
   - Why: sources above on laws and wasted effort; the app has no signal
     today. Law list is an assumption until sourced.
   - Beats competition: parity at best (boards show pay when given); the
     honest edge is saying when its absence is unusual, without guessing a
     number.
   - Size: small. A dated data file under `jsa/resources/data/`, a check
     in `jsa/scoring.py`/`jsa/salary.py`, one template line. No paid calls.
   - Measure: count of open strong matches with no pay, and how many sit in
     covered places (read only, before building).
   - Risks: law list goes stale; location text is often loose ("Remote,
     US"), so only flag a clear state or city. Owner decides whether it
     may touch the score (recommend: no).
2. **Re-read pay on stale "not stated" postings.**
   - Idea: postings first read before a pay parser fix (the changelog notes
     several) may now yield pay. A read-only count of how many stored
     descriptions give a figure under today's `salary.extract`.
   - Size: small, no paid calls, on a copy of the tracker. Measure first;
     build only if the count is more than a handful.
   - Risk: none to rules; a rescoring changes order, so report how many
     moved, as the builder rules require.
3. **Dropped:** a salary-estimate feature (inventing a range for postings
   with none). It claims beyond the evidence in the posting, and the pay
   floor must never reach a prompt. Honest alternative is idea 1.
