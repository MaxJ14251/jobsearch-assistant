# Remote and hybrid labels that mislead (night shift, 2027-01-02)

Topic: job postings often say "remote" when the job is not, and this app
stores one word (`remote`, `hybrid`, `onsite`, `unknown`) that scoring trusts.
No earlier note covers this. Night-shift note only; I edited no plan and not
IDEAS.md.

## What I checked (public pages, read 2027-01-02)
- Kelly Services survey, published 2025-06-26, over 1,000 US hiring managers
  and over 1,000 US job seekers: 54% of managers admit misrepresenting remote
  availability to win hires; 76% of seekers met a gap between what was said
  and what was true; 58% think companies are open about remote policy. Kelly
  is a staffing firm with its own interest, so the figures are indicative.
  The page does not give the base for the managers' reasons.
  https://www.kellyservices.com/insights/dishonest-job-search-survey-results
- Slate (Alison Green), 2022-06-20: partly remote roles may be listed as
  remote, some office roles too, "to attract more applicants"; candidates
  often learn the real rule in later interview rounds. It is one writer's
  argument with examples, not a measurement.
  https://slate.com/human-interest/2022/06/remote-work-job-listings-lies-why.html
- A search summary (not a page I read) mentioned TikTok reports and a
  Greenhouse survey on "bait-and-switch" hiring in general. I rely on neither.

## What I did not find
No large independent measurement of how often a "remote" label is wrong. I
also read no competitor page on this, so I make no claim about what any
tool does. Nothing here says how often it happens in this app's postings.

## What the app does today (read in code, not run)
- `classify_remote(location, description)` in `jsa/sources.py` (line 78) looks
  at the location plus the first 600 characters of the description. "hybrid"
  anywhere wins, then "remote" anywhere, then any location means `onsite`.
- Read literally, a sentence like "this role is not remote" or "no remote
  work" in those 600 characters gives `remote`. So does "remote-friendly" or
  "remote during onboarding". I did not run it on any posting.
- Some sources give a real flag (`isRemote`, `telecommuting`, `remote`,
  `RemoteIndicator`), and those skip the text guess.
- `location_score` in `jsa/scoring.py` (line 346) gives a `remote` posting
  1.0 or 0.7 and skips the distance check. A wrong `remote` label therefore
  lifts a posting the owner may be unable to do.
- Cards show the word (`jsa/web/templates/card.html` line 9) with no hint of
  where it came from (a board flag or a text guess).

## Gap
A text-guessed `remote` is treated like a board-stated one. The Kelly and
Slate pieces say the label is the weak point, and here it also sets the
location score and hides the distance.

## Honest line
Some tools win by hiding the doubt. This app should show it: say "remote
(guessed from text)" and let the person decide. Nothing is sent or changed.

## Candidate ideas (brainstormer shortlist format)

1. **Say where the "remote" word came from, and catch its denials**
   - The idea: cards show "remote (board says so)" or "remote (guessed from
     text)". The text guess reads a negation ("not remote", "no remote",
     "on-site required") as `onsite` or `unknown`, not `remote`.
   - Why it matters: Kelly 2025 (76% met a gap); the `classify_remote` read
     above. Whether it bites here is unmeasured.
   - How it beats the competition: unknown, since I read no competitor page.
     It is in line with the app's "nothing made up" stance.
   - Size: small (days). Touches `jsa/sources.py`, a new `remote_source`
     column (migration), `card.html`, tests. No paid calls.
   - How we'd know: count, read only, of open postings whose text guess hits
     a negation phrase, before and after; and how many strong matches change
     score.
   - Risks: a migration; old rows have no source. Owner decides whether a
     guessed `remote` should lose the 0.7 and the distance skip.

2. **Remote check list on the job page**
   - The idea: one line on the job page quoting the sentences that mention
     "remote", "hybrid", "on-site" or "days in office", so the owner sees the
     evidence before saving. Read-only, no model call.
   - Why it matters: Slate says the truth often arrives late; this moves it
     earlier. Partly assumption.
   - Size: small. Touches `jsa/web/templates/job.html` and a helper.
   - How we'd know: owner-reported, by counting jobs saved then dropped for
     office rules (needs a reason code, and reason codes were rejected on
     2026-12-04; do not propose them again).
   - Risks: phrase lists miss wording. Show the quote, never a verdict.

3. **A "remote unclear" filter** (fold into idea 1 if the owner wants less)
   - The idea: on Matches, a filter for postings whose label is guessed.
   - Size: small. Risk: little value if few postings are affected; measure
     first.
