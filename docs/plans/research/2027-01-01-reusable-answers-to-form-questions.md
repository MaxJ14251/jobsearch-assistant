# Reusing answers to repeated form questions (night shift, 2027-01-01)

Topic: how competing tools handle the open questions on application forms
("why this company?", "describe a project"), and whether this app's stored
answers have a gap. Earlier notes cover autofill speed and AI cover letters;
none covers answer reuse.

## What I checked (public pages, read 2027-01-01)
- Simplify Copilot: it "analyzes the application questions and maps them to
  the data you provided on your profile". For job-specific questions it can
  generate a response from your resume and work history. In Copilot mode you
  "review and submit it yourself". The page names a separate Autopilot mode
  that submits for you. The page does not say "saved answers".
  https://simplify.jobs/copilot
- Huntr autofill page: autofill covers repetitive information; you "manually
  answer questions to add a flair of personality". It describes AI for
  resumes and cover letters, not for form questions. It says "one click per
  application" and does not say whether a review step comes before submit.
  https://huntr.co/product/job-application-autofill
- Teal's tracker page returned HTTP 403, so I read nothing from it.
  https://www.tealhq.com/tools/job-application-tracker

## What the app already has (checked in code, not run)
- An `answer_bank` table; `earlier()` in `jsa/suggest.py` (about line 1263)
  finds past answers to the same or a similar question, newest and most used
  first, with no model call. The company name is stored as `{company}`.
  Each hit is labelled "your own words" or checked against the profile
  (ADR 0034).
- `jsa answers` in `jsa/cli.py` and `draft_answers` in
  `jsa/web/routes_job.py`. The CHANGELOG describes suggested answers checked
  against the profile.
- Not checked: whether the dashboard has one page to browse, edit or retire
  bank entries, or how many entries the owner has. That needs the tracker,
  which is not here.

## What I assume
- Competitor pages are marketing. I read no reviews this time, so I have no
  evidence about how users rate these features.
- A reused answer can go stale: a fact in it (years, a tool, a date) may
  have changed in the profile since it was stored. I did not check whether
  `earlier()` re-checks stored bodies against today's profile for every
  entry. The code above suggests it does for non-"yours" entries only.

## Where competitors win, and the honest version
- Simplify's Autopilot submits for you. That crosses the line: nothing here
  sends. The honest alternative is what the app does: reuse plus a person
  approving each answer.
- Generating answers from resume text is parity; this app already does it
  with the profile as the limit on what may be claimed.

## Candidate ideas
1. **Stale-answer flag on reused answers.** When `earlier()` offers an
   answer the owner wrote, re-run the profile check and show "mentions a
   fact the profile no longer states" if it fails. Small. No paid calls.
   Measure: count of bank entries that fail the check today (read-only, on
   the owner's machine). Risk: "yours" answers are the owner's words, so
   the flag only warns; it never edits or hides.
2. **One page to review the answer bank.** List entries by question, use
   count and last used, with an archive button for the owner. Small to
   medium. No paid calls. Measure: entries, and how many were never reused.
   Risk: check first that no such page exists; if it does, drop this.
3. **Skip: auto-fill of open questions without review.** Dropped; it is the
   Autopilot pattern.
