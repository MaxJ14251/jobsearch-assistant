# Research: AI job matching and explained match scores
Date read: 2026-12-08. Night-shift note; the local brainstormer decides what
to do with it. No plan or IDEAS.md edited.

## What I could and could not check
- Checked: one web search on 2026-12-08 that returned a summary with source
  links. I did not open any page (the search summary is all I have).
- NOT checked: no product page, pricing page or changelog of any matching
  tool (LinkedIn, Indeed and the like are refused sites anyway). No
  independent user-review dataset; the search itself said it found none on
  explanations specifically.
- Checked in this repo: `score_job` and the weights in `jsa/scoring.py`,
  and where reasons are shown (`jsa/web/templates/card.html`, `job.html`).
- No tracker here, so no counts from the owner's results.

## What the public sources say (search summary, 2026-12-08; pages not read)
- Irrelevant matches are the common complaint. A recruiting-software vendor
  cites a survey saying 58% of talent-acquisition leaders find their AI
  tools give too many irrelevant matches (vendor-affiliated, so directional).
  https://www.goperfect.com/blog/why-is-my-ai-recruitment-software-not-finding-qualified-applicants-7-fixes-10-better-tools
- A job seeker in a news piece said a flood of recommendations after the
  pandemic was mostly irrelevant.
  https://gulfnews.com/business/markets/beyond-the-resume-how-job-searching-sites-like-linkedin-ziprecruiter-and-indeed-use-ai-1.1691294197870
- "A match score looks authoritative but is a prediction." Some systems are
  black boxes that show a score with no reason.
  https://hackajob.com/talent/job-search-guide/how-ai-job-matching-works
- JobScore's own support page says you can click a score to see how it was
  calculated, tied to the job's criteria (vendor's claim about itself).
  https://support.jobscore.com/hc/en-us/articles/202000280
- Privacy International reports one vendor lets recruiters override the AI
  match score with their own. https://privacyinternational.org/long-read/5798/humanless-resources-uncovering-ai-recruitment-software
- Bad input gives bad scores: a posting read as "Python mentioned once"
  instead of "10 years of Python" scores wrong whatever the model.
  (https://pin.com/blog/ai-job-matching-explained, same summary)
- Most of this is for recruiters matching candidates, not for a job seeker
  ranking postings. How far it carries over is my assumption.

## What I assume (not checked)
- Job-seeker-side tools mostly show one number or a star rating. I did not
  read any to confirm.

## Where this app stands (checked in code)
- Every score comes with reasons, saved as `match_reasons` and shown as a
  bullet list on each card (`card.html:20`). Title, place, keywords, years,
  pay each get a line. This already meets what the sources ask for.
- The score is a plain weighted sum, no model: title 0.45, place 0.25,
  keywords 0.20, seniority 0.10 inside a fit weight of 0.90, pay 0.10
  (`jsa/scoring.py:24-38`). The weights are not shown to the owner.
- Gap 1: the reasons say what matched but not what each part added to the
  score, so "0.82 vs 0.74" can't be traced to a line.
- Gap 2: "no overlap with your keyword bank" and "seniority unstated" look the
  same whether the posting text was long or a stub. The sources' point
  (bad input, bad score) applies: a short description can't match keywords.
- Gap 3: the owner can't say "this match was wrong" in a way that tunes
  anything except the deny reason codes (which the owner declined to extend).

## Candidate ideas
1. **Points per reason on the card.** Next to each reason, show what it
   added (for example "title +0.36 of 0.45"), computed from the same
   functions, so the score adds up on screen. Evidence: opacity is the named
   complaint above; our reasons are half of the answer. Beats competition:
   most tools show a score or stars (assumed); this shows the sum. Size:
   small, no paid calls; touches `score_job` return and `card.html`; old
   rows keep their text reasons. Measure: share of cards where the shown
   parts sum to the shown score (target 100%, tested). Risk: stored reasons
   are strings; a migration or a second column is the owner's call.
2. **"Thin posting" flag.** When the description is shorter than a set
   length, say "short posting: keywords and years can't be judged" on the
   card, so a low or neutral score isn't read as a verdict. Evidence: the
   input-quality point above. Size: small, no calls. Measure: count of open
   matches with a stub description (needs the tracker; not taken here).
   Risk: the cut-off is a guess until measured on the owner's data.
3. **Why-ranked-above compare.** On two cards, one click shows the line-by-
   line gap between their scores. Size: medium, no calls. Wait for idea 1.

## The line
No competitor idea here needs auto-apply, refused sites or claims beyond the
profile. Recruiter-side overrides of a score (Privacy International item)
are not a copy target: our owner already decides everything and no score
moves a stage.
