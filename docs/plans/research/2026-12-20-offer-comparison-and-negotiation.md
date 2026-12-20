# Research: offer comparison and negotiation tools
Date read: 2026-12-20. Night-shift note; the local brainstormer decides what
to do with it. No plan or IDEAS.md edited. No tracker here, so no owner counts.

## What I could and could not check
- Checked: two web searches (2026-12-20); one calculator page opened
  (NegotiateIt); a grep of `jsa/` for how offers are handled (no run).
- Not checked: the accuracy of any paid tool's pay benchmarks, real user
  complaints (the search found only vendor pages, no reviews or forum
  threads), Levels.fyi, Teal and Huntr (the search did not return them).
  Prices below come from search summaries, not opened pages.

## What the public sources say (read 2026-12-20)
- Free offer-comparison calculators are common and need no account.
  Opened page: https://negotiateit.ai/tools/job-offer-comparison-calculator
  takes base, bonus target and expected payout, sign-on bonus, yearly raise,
  retirement match, other benefits and optional equity (vesting, cliff), for
  1 to 5 years. It outputs a year-by-year pre-tax total and splits each into
  guaranteed pay and at-risk pay. The page says the math runs in the browser
  and nothing is sent or stored.
- Another free one (search summary only) scores offers 0 to 100 on weighted
  factors but compares raw values, with no tax or cost-of-living change:
  https://talencat.ai/tools/job-offer-comparison-calculator
- Paid tools (search summaries only): WhatsMyOffer, a $15 90-day pass
  (https://www.whatsmyoffer.com/); Counteroffer, an AI coach at $24 to $199 a
  month (https://counteroffer.ai/pricing); AnalyzeMyOffer, from $19.99 once
  (https://inite.ai/en/atlas/analyzemyoffer.com); a contract reviewer at
  $7.99 per comparison (https://www.fineprintfix.com/employment-contracts.html).
- One vendor says its AI only sees what you type in and is told not to quote
  market rates; another calls its benchmark "general"
  (https://killam.ca.expertini.com/candidate/offer-genius/,
  https://jobicy.com/ai-offer-coach). A guide says to check AI pay figures
  against a real source (https://freeacademy.ai/books/ai-for-job-search-and-career-growth/salary-negotiation-and-offer-comparison).
  These are hints that benchmarks are the weak part, not measured complaints.

## What this app does today (checked by grep of `main`, 2026-12-20)
- `offer` is a stage in `jsa/outcomes.py` and the inbox suggests it from
  wording like "pleased to offer" (`jsa/inbox.py`). The app counts offers.
- I found no place to record an offer's terms, compare two offers, or note a
  counter. (A grep for "offer" only; I did not read the web templates.)

## Gaps and the honest alternative
- Competitors win on structure: one table, guaranteed vs at-risk pay.
  That needs only what the person types. No model call, no outside data.
- Paid "AI negotiation coaches" invite made-up market numbers. The honest
  version leaves benchmarks out, or uses only pay the app already read from
  postings (counts, with the posting date), and says so.
- Nothing here sends anything. A counter-offer message would be a draft the
  person edits and sends themselves.

## Candidate ideas (shortlist format)
1. **Offer sheet**: on a job at the offer stage, the person types the terms
   (base, bonus, sign-on, equity, benefits, start date) into a form; the page
   shows year-by-year totals, split into guaranteed and at-risk pay, and
   compares up to 3 offers side by side. Why: competitors offer it free, and
   the app has no place for offer terms. Touches: new table or notes field,
   a job-page panel, `jsa/outcomes.py` for the stage. Paid calls: none.
   Measure: whether it is used when offers exist. Size: medium. Risk: with
   0 offers on record in earlier notes, low leverage today; the owner decides.
2. **Pay seen on the same role family, from the app's own postings**: next to
   the offer sheet, show the range of stated pay across postings already in
   the tracker for the same title family and country (counts and dates, "n
   postings state pay"), never an invented market rate. Why: answers the
   weak spot vendors admit to, honestly. Paid calls: none. Size: small to
   medium. Risk: thin data for some roles; show "not enough postings".
3. **Counter-offer draft for the person to edit**: a draft built only from
   the typed terms and the person's own stated priorities; no identity or pay
   floor in any prompt, shown for editing, never sent. Why: the paid coaches
   sell this. Paid calls: 1 per draft if a model is used, or none with a
   fill-in template. Size: small with a template. Risk: tone claims; keep to
   facts the person entered.
