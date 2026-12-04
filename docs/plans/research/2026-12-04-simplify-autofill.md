# Research: Simplify Copilot (autofill extension)
Date read: 2026-12-04. Night-shift note; the local brainstormer decides what
to do with it. No plan or IDEAS.md edited.

## What I could and could not check
- Checked: web-search result summaries (2026-12-04) of the Firefox
  Add-ons review pages and two third-party review blogs.
- NOT checked: simplify.jobs, the two blogs and addons.mozilla.org all
  failed to load from this session (hosts not allowed by its network
  settings). So the blog claims below are second-hand search summaries, not
  pages I read. No pricing or changelog was verified.

## What Simplify is (from search summaries, unverified)
A browser extension that autofills job applications, with a paid tier
("Simplify+") that adds AI-written answers. One blog headline calls it
"Free Autofill, Not Auto-Apply".
Source: https://blog.loopcv.pro/simplify-review/amp/ (2026-12-04, via search summary).

## What users complain about (source, read 2026-12-04, via search summary)
- Speed and breakage: high CPU and lag on every page load; one reviewer says
  it broke MS Teams. https://addons.mozilla.org/en-US/firefox/addon/simplify-jobs/reviews/?score=2
- Workday is "often quite brittle" per one reviewer; another says it makes
  Workday applications much easier. Mixed. Same reviews page.
- Field mapping on small or custom career sites: certifications filed under
  education, wrong dates, nothing filling. https://blog.loopcv.pro/simplify-review/amp/
- Missed fields and misread labels leave gaps to fill by hand; AI answer
  feedback is "mixed". https://www.adzuna.co.uk/blog/simplify-jobs-review-alternatives-2025/
- Per LoopCV, the AI-answer complaints cluster in the paid tier.
- Not found: a large body of complaints that the free autofill gives wrong
  answers. Treat "wrong answers" as plausible, not shown.

## How this app compares (checked in this repo)
- Our extension fills only Greenhouse, Lever and Ashby, only when asked,
  never presses Submit, and guesses nothing: yes/no answers come only from
  the profile, salary is never filled (docs/decisions/0031).
- It already lists every filled field with its source and flags required
  fields left empty (same ADR).
- Gap: no Workday support, and no word on what happens on a form it
  doesn't recognize. Assumption (not measured): Workday is a big share of
  large-employer postings; the tracker could give the count.
- Gap: a user can't tell, before opening the form, which of their saved jobs
  the extension can fill. Assumption: this would save wasted clicks.

## Where a competitor may cross our line
If Simplify's paid tier auto-sends or writes claims beyond the resume, I did
not verify it. Either way we don't copy it: the honest alternative is what we
already do, fill and mark unsupported sentences for the person to check.

## Candidate ideas (brainstormer shortlist format)
1. **"Can the extension fill this?" badge on each saved job.**
   - Idea: the job card says "fillable: Greenhouse/Lever/Ashby" or "fill by
     hand: Workday/other", from the posting's board.
   - Why: competitors' pain is forms that half-fill; saying up front is honest.
     Evidence is indirect (reviews above); tracker count of saved jobs per
     board would be the real evidence.
   - Beats competition: honesty about limits; parity otherwise.
   - Size: small (days); dashboard job card plus a board lookup that exists
     for intake; no model calls.
   - Measure: share of "Fill" clicks on unsupported pages, before and after.
   - Risks: board detection wrong for embedded forms; none for the rules.
2. **Fill report on unrecognized forms.**
   - Idea: on a page the extension can't read, the panel says "0 fields
     matched, nothing filled" instead of staying silent.
   - Why: "nothing filled" is a listed complaint (LoopCV, unverified).
   - Size: small; extension panel text plus a fixture form test; no calls.
   - Measure: fixture test passes; owner checklist of 3 pages.
   - Risks: needs a fixture; owner must check on a real page.
3. **Workday fill, read-only first.**
   - Idea: measure how many saved postings are Workday, then decide.
   - Why: Workday is the most-mentioned weak spot, and mixed reviews show it
     is hard. Large; treat as a decision for the owner, after idea 1's numbers.
   - Size: large; no model calls; new fixture forms needed.
   - Risks: brittle selectors, multi-page flows, bot checks (never evade).
