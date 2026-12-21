# Research: funnel and metrics in job-search trackers
Date read: 2026-12-21. Night-shift note; the local brainstormer decides what
to do with it. No plan or IDEAS.md edited. No tracker here, so no owner counts.

## What I could and could not check
- Checked: one web search and two pages opened (2026-12-21), plus a read of
  `jsa/outcomes.py` and the CHANGELOG lines about `jsa outcomes`.
- Not checked: Teal, Simplify and other trackers' metrics; real user
  complaints about Huntr's metrics (the one review opened gave none about
  them); how accurate any tool's numbers are. Assumptions are marked below.

## What the public sources say (read 2026-12-21)
- Huntr's metrics page lists a funnel (applications to interviews, interviews
  to offers), simple stats (roles applied to, interviews done, contacts
  followed up), a timeline of application and interview dates showing how
  long recruiters take to reply, and a weekly application count.
  Source: https://huntr.co/product/job-search-metrics
- That page's only price line is "$40/month to gain access to job search
  metrics". It does not say which charts are free (same page). A 2025
  comparison (search summary only, not opened) calls the free tier "limited
  metrics". So the plan split is unclear; I would not rely on it.
- A review says Free tracks up to 100 jobs and Pro is $40 a month, $90 a
  quarter or $160 every six months; the review praises Huntr's aggregate data
  (598,627 applications) more than any in-app report, and notes only that
  some features work better on desktop.
  Source: https://resumehog.com/blog/posts/huntr-review-2026-is-this-job-tracker-worth-it.html
- Huntr's aggregate figures (for example a 10% application-to-interview
  rate for one source) are the vendor's own and from a secondhand review;
  treat them as unchecked.

## What this app already does (checked in code, 2026-12-21)
- `jsa outcomes` counts applied, heard back, interview and offer, grouped by
  source, role kind, cover letter, redraft, speed, channel, posting age and
  referral (`jsa/outcomes.py`, `GROUPINGS`).
- It shows counts only, with no rate, for any group under 10 applications
  (`MIN_FOR_RATE`). Most trackers show a funnel percentage at any size; this
  is a real honesty edge, and the code says why (a percentage on 4
  applications is luck).
- It never says "ghosted": `quiet` is a report and the person decides.
- A weekly line (applied, replies, median posting age) is in the daily run.
- Pipeline shows a one-line summary (`outcomes.summary`).
- Assumption, not checked in a browser: there is no single chart or page that
  shows the funnel and the week-by-week cadence together. Pipeline has a
  line; the full table is on the command line. The local brainstormer can
  confirm by looking at the dashboard.

## Gaps and where a competitor wins
- Competitor strength: a visual funnel and a reply-time timeline, in the app
  you already use. This app has the numbers but, as far as I can tell from
  code, mostly as text and a CLI table.
- Time to reply is not in `jsa outcomes` groupings. The data should exist
  (applied date and first reply event) but I did not verify the field names.
- Competitors show percentages from day one. We should not copy that: keep
  the 10-application floor and say "too few to rate yet" on screen.
- Nothing here needs auto-apply, a refused site or anything beyond the
  profile. No line is crossed.

## Candidate ideas

1. **A "how it's going" page with a funnel and reply times**
   - The idea: one dashboard page: applied, heard back, interview, offer as
     counts, a plain bar per step, and median days to first reply, grouped
     like `jsa outcomes`. Under 10 in a group it says "too few to rate".
   - Why it matters: Huntr's metrics page leads with this; ours is text only
     (checked in code, not in the browser).
   - How it beats the competition: no paywall, no invented percentages, and
     it says when the sample is too small.
   - Size: small to medium (a week). Reads `outcomes.all_outcomes`; one
     template and route. No paid model calls.
   - Measure: pages opened per week vs `jsa outcomes` runs (assumption: both
     are low today; the owner can say).
   - Risks: a chart on few applications can mislead; keep counts first.

2. **Median days to first reply as an outcomes column**
   - The idea: add "days to first reply" (median, counts only under 10) to
     `jsa outcomes` and the weekly line.
   - Why: Huntr's timeline shows reply time; ours has no such number.
   - Size: small (days), no model calls. Needs a check that the reply date
     is recorded for inbox-confirmed replies only (the inbox suggests and
     the person confirms, so unconfirmed replies must not count).
   - Measure: share of applied rows with a reply date.

3. **"Too few to say yet" hint beside every rate**
   - The idea: where a rate is hidden under 10 applications, show how many
     more are needed to show it.
   - Why: turns our honesty rule into guidance. Parity-plus; tiny.
   - Size: small, no model calls.
