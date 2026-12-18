# Research: job-alert noise and weekly goals in competing tools
Date read: 2026-12-18. Night-shift note; the local brainstormer decides what
to do with it. No plan or IDEAS.md edited. No tracker here, so no owner counts.

## What I could and could not check
- Checked: two web searches (2026-12-18); one vendor page read (Huntr's
  Goals announcement); the code on `main` for the daily banner and the
  weekly target (grep and a short read, no run).
- Not checked: any vendor help center beyond that one page, any pricing, any
  real alert feed, any owner number. The complaint sources are forum posts and
  vendor blogs with a stake in the answer; there is no study of alert quality.

## What the public sources say (read 2026-12-18)
- Users of big boards say alerts stay off-target even after they tighten
  filters. Examples: a PNet review, Upwork forum threads, a JobLeads complaint
  page. A vendor blog says people with alerts on several sites get "20 to 50"
  alert emails a day, mostly irrelevant. That figure is the blog's claim and
  I could not trace it to data.
  Sources (from search summaries, pages not opened): 
  https://www.hellopeter.com/pnet/reviews/pnet-great-ui-ghosting-my-filters-6273888
  https://www.sikayetvar.com/en/jobleads-us/jobleads-alerts-are-useless-how-can-i-fix-notifications-to-see-relevant-jobs-q-34195
  https://www.tryapplynow.com/blog/job-sites-personalized-alerts
- Common advice: one broad saved search causes most of the noise; add location,
  work type, salary and seniority; move low-value alerts to a weekly digest and
  keep a few on instant. (Same search summaries; advice, not measured results.)
- Huntr's Goals (read): recurring weekly or monthly goals, deadline reminders
  and progress tracking, such as 10 applications a week. It is sold to career
  centers, bootcamps and coaches, not to a single job seeker.
  Source (read): https://huntr.co/product-updates/design-and-track-goals
- Teal: a search summary says its dashboard lets a user set weekly goals for
  applications and saves. I did not open Teal's page, so this is a lead.
  Simplify: I found no weekly goal feature; its coverage is about autofill.

## What I assume (not checked)
- This app's matches are not email alerts, so "noise" shows up as a long
  unreviewed list rather than an inbox. Whether the owner feels it as noise is
  the owner's call; the earlier backlog says 126 strong matches sat unreviewed.
- A short "what's new since you last looked" list beats a long full list. That
  is a design guess; I found no source that tests it.

## Where this app stands (checked in code on main, 2026-12-18)
- `jsa/web/routes_misc.py` has a daily banner with a "Got it" button that sets
  `daily_runs.seen_at`. So a "since last visit" marker exists for the run, not
  for individual matches.
- The same file has the weekly target (`/settings/weekly-target`), so the
  Huntr/Teal-style weekly goal is already matched for one person.
- I did not find a per-match "new since you last looked" flag. I did not read
  every template, so this may exist under another name. Check before planning.

## Candidate ideas
1. **"New since you last looked" on the match list**
   - Idea: mark matches first discovered after the owner last pressed "Got it"
     (or last opened the list), with a count and a filter, and a "mark all as
     seen" press. Seen state is the owner's; nothing is rejected or moved.
   - Why: the competitor complaint is a pile of undifferentiated alerts. The
     app already stores `discovered_at` and `seen_at`, so this reuses data.
   - Size: small. A query, a badge and a filter. No paid calls.
   - Measure: matches reviewed within 7 days of discovery, before and after.
   - Risk: low. It must not hide anything by default.
2. **Say why a match is on the list when it is long**
   - Idea: when the strong-match list passes a size the owner sets, show the
     top few by score with a "show the rest" press, never dropping the rest.
   - Why: the same pile problem; the cap is a view, not a filter.
   - Size: small. No paid calls. Skip it if idea 1 is enough.
   - Measure: share of the top few the owner opens.
   - Risk: low; owner decision on the default size.

## The line
Nothing here sends or applies. Competitors' alert emails push postings to the
user, which is fine for them; this app keeps it in the owner's own list and
sends no email. Dropped: an "auto-pause the noisy board" rule, because it would
change what the owner sees without the owner's say.
