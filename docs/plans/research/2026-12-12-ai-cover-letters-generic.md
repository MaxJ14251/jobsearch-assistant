# Research: AI cover letters and the "reads as generic" complaint
Date read: 2026-12-12. Night-shift note; the local brainstormer decides what
to do with it. No plan or IDEAS.md edited.

## What I could and could not check
- Checked: one web search on 2026-12-12 that returned summaries with source
  links. I did not open any page: www.jobscan.co and www.coursera.org could
  not be fetched from the night shift (hosts not allowed).
- NOT checked: any tool's own product page, pricing, billing terms or output.
  Every competitor claim below is a search summary of a blog. Most of the
  sources are vendors writing about each other, so they are leads only.
- No independent data on how often recruiters spot AI letters, or whether
  spotting one changes the outcome. The search found none.
- Checked in this repo (read only, no tracker, no model calls): `jsa/letter.py`
  (CONNECTIVES list, `compose()`) and ADR 0007.

## What the public sources say (search summaries, 2026-12-12)
- Generic output is the main complaint. Coursera's article says recruiters
  can spot AI letters quickly and that letters reading as generic or robotic
  get rejected.
  https://www.coursera.org/articles/ai-cover-letter-red-flags-recruiters-spot-fast-video
- Jobscan (a vendor) says most tools give near-identical first drafts from
  the same inputs, and that a one-click generic letter reads as AI.
  https://www.jobscan.co/blog/best-ai-cover-letter-generators/
- Kickresume (a vendor) concedes output can feel repetitive because the model
  follows patterns.
  https://www.kickresume.com/en/help-center/best-ai-cover-letter-generators
- A recruiting-forum thread says suspicion comes when a letter is generic or
  evasive, not from AI use itself; recruiters look for concrete fit
  (experience, outcomes, knowledge of the company).
  https://www.jeffbullas.com/thread/do-ai-generated-cover-letters-raise-red-flags-for-recruiters/
- Billing: Resumly's roundup says billing and cancellation problems are the
  most common failure among the tools it looked at, including "unlimited"
  plans with usage limits. Jobscan warns some trials turn into recurring
  charges.
  https://resumly.ai/best/best-ai-cover-letter-generators
- Trustpilot and G2 pages came back as listings without usable review text:
  https://uk.trustpilot.com/review/coverlettercopilot.ai
  https://www.g2.com/products/ai-cover/reviews

## What this app does today (checked in the code)
- The letter is held to the profile's own vocabulary (`jsa/letter.py`
  header; ADR 0007), so it cannot invent claims or flatter the employer
  ("industry-leading" is not in the profile). That answers the honesty half
  of the complaint and no competitor in these sources claims it.
- It does not check for the other half: sameness. Two things in the code:
  1. The fallback letter (`compose()`, when the model's letter fails a
     check) is one fixed frame: greeting, "I am applying for the <title> role
     at <company>.", the summary, three bullets, a fixed closing line.
     Only the title, company and bullet choice differ between jobs.
  2. `CONNECTIVES` allows "excited", "keen", "drawn", "looking forward" as
     filler words, so a stock opener such as "I am excited to apply" passes
     the word check. Whether the model writes it often is NOT measured: I
     read no real letters and made no calls.
- Not checked: how many of the owner's letters open alike. A count of the
  first sentence across approved letters (read only, counts only) would show
  whether this is a real gap or only a risk.

## What I assume (not checked)
- That a recruiter's "generic" verdict hurts more than a plain, true letter.
  The sources are blogs and a forum thread, not data. This tracker has few
  interview signals (1 in 28 applications, per IDEAS.md, 2026-12-04), so the
  owner's own results cannot settle it either.

## Where competitors win and where we should not follow
- Competitors win on speed: one click, a letter in seconds. That is also what
  the sources blame for the sameness. Nothing here proposes sending or
  auto-attaching; the person reviews and approves every letter already.
- Some tools say they add company research to the letter. In this app that
  would mean posting words in the prose, which ADR 0005 and 0007 refused after
  measured bad output ("strict turnaround requirements", "SLA adherence").
  Do not follow. The honest version is below.

## Candidate ideas (brainstormer shortlist format)

1. **Sameness check on letters you approve**
   - The idea: when you open a letter draft, the page says if its first
     sentence or closing matches one of your last few approved letters, and
     marks a stock opener ("I am excited to apply"). It only says so; you
     decide.
   - Why it matters: "generic" is the most repeated complaint in the sources
     above (vendor blogs, unverified); our fallback frame is fixed and our
     filler list allows enthusiasm words. Real size of the problem: unknown
     until the first-sentence count is taken.
   - Versus competition: parity on the complaint; none of the sources
     describe a check across your own letters.
   - Size: small, no paid calls. Touches `jsa/letter.py` and the draft page.
   - Measure: before building, the count of approved letters sharing a first
     sentence; after, the same count over the next 10 letters.
   - Risks: may find nothing (few letters exist). If so, drop it.

2. **A second fallback frame that leads with the closest requirement**
   - The idea: when the model's letter fails, the fallback opens with the one
     profile bullet that best matches the posting (reusing requirement
     coverage, built on plan/requirement-coverage) instead of the fixed
     "I am applying for..." line.
   - Why it matters: the fixed frame is the only letter shape that ships when
     checks fail. Concrete fit is what the forum source says recruiters look
     for.
   - Versus competition: honest alternative to "company research" letters; no
     posting words in prose, only a choice among verified profile bullets.
   - Size: small to medium, no paid calls. Depends on idea 1's measurement
     and on requirement coverage being merged.
   - Risks: ADR 0007 owner decision if the frame changes; it must not put a
     posting word in the letter.

3. **Say "plain and true" on the draft, with the check list**
   - The idea: beside each letter, a short line listing what was checked
     (every word from your profile, no degree claim, no unfinished work as
     done). Copy only.
   - Why it matters: competitors' billing and honesty complaints are the
     other recurring theme; our checks exist but the page may not show them.
     Not verified: what the draft page shows today.
   - Size: small, no paid calls. Check `jsa/web/templates` first; it may
     already exist, in which case drop it.
