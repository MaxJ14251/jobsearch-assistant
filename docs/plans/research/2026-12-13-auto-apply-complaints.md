# Research: auto-apply tools and what users complain about
Date read: 2026-12-13. Night-shift note; the local brainstormer decides what
to do with it. No plan or IDEAS.md edited.

## What I could and could not check
- Checked: one web search on 2026-12-13 that returned summaries with source
  links; this repo's CHANGELOG and ADR file names (read only).
- NOT checked: I did not open any page. www.hiration.com could not be
  fetched (host not allowed from the night shift). No product page, pricing
  or terms was read. Every competitor claim below is a search summary.
- Most sources are vendors writing about rivals (Teal, LoopCV, Jobright), and
  one aggregator says many reviews were paid. All claims are leads only.
- Not checked: how often auto-applied forms are wrong. No independent count.

## What the public sources say (search summaries, 2026-12-13)
- LazyApply: Trustpilot about 2.1/5 from about 110 reviews. Complaints:
  fields left blank, applications skipped or half-finished, screening answers
  filled wrongly, sessions breaking mid-run, slow support, refunds.
  https://au.trustpilot.com/review/lazyapply.com
  https://tealhq.com/post/lazyapply-reviews
- Sonara: Trustpilot about 4.1/5 from 81 reviews, Product Hunt 2.8/5 from 13.
  Complaints: match relevance, application errors, poor support, price versus
  LinkedIn's free Quick Apply, a trial that renews at $23.95 a month.
  https://ca.trustpilot.com/review/sonara.ai
  https://www.producthunt.com/products/sonara/reviews
- Jobright: vendor blog describes an agent that applies on your behalf. No
  direct user feedback found.
  https://jobright.ai/blog/?p=6527
- Common thread in the summary: fast, but the user has little control over
  what was actually submitted, and has to check a dashboard afterwards.
  https://www.hiration.com/blog/ai-auto-apply-bots/ (not opened)

## Where those tools win, and the line
Auto-apply wins on volume: hundreds of submissions with no effort. This
project will not do that (goal-rules: nothing sends, a person presses
Submit). The honest answer is to compete on the thing the complaints name:
wrong or blank answers that nobody saw before they went out.

## What this app already does (checked in the repo, not run)
- Extension fills Greenhouse, Lever and Ashby forms and stops before Submit
  (ADR 0031); suggested answers are checked before they show (ADR 0034).
- Stored answers and application answers exist (ADR 0027).
- Not checked: whether the person sees, before pressing Submit, a list of
  which fields were left blank or filled from a guess. I did not read
  extension/content.js for this tonight.

## Candidate ideas (brainstormer shortlist format)
1. **Pre-Submit field report in the extension panel.** Before the person
   presses Submit, the panel lists fields still blank, fields filled from a
   stored answer, and fields filled from a suggestion, so nothing is a surprise.
   - Why: blank and wrong answers are the top auto-apply complaint (Trustpilot
     pages above, summaries only).
   - Beats the competition: they report afterwards or not at all; we report
     before, and a person submits.
   - Size: small to medium; extension/content.js and panel, Node tests on
     fixture forms; no paid calls.
   - Measure: share of fixture fields reported correctly; owner checklist
     counts of blanks caught before Submit.
   - Risks: must never click Submit; check the panel does not nag.
2. **"Filled from" label on each answer.** Each filled field carries a small
   tag (profile, stored answer, suggestion, left blank) so a person can
   review in seconds.
   - Why: same complaint (wrong screening answers nobody checked).
   - Size: small; extension only; no paid calls.
   - Measure: fixture tests that every filled field has exactly one tag.
   - Risks: may overlap idea 1; plan them as one.
3. **Honest comparison page in the README.** One short table: what an
   auto-apply tool does, what this one does, and why a person presses Submit.
   - Why: Sonara and LazyApply users report cost and control problems.
   - Size: small; docs only. Owner decision: whether to name competitors.
   - Risks: only claims sourced from pages actually read.

## Dropped
- Any "apply to many in one click" or scheduled auto-submit: crosses the line.
- Reading LinkedIn Quick Apply data: refused site.
