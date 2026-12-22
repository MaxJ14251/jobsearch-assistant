# Research: pacing, goals and burnout in job-search tools
Date read: 2026-12-22. Night-shift note; the local brainstormer decides what
to do with it. No plan or IDEAS.md edited. No tracker here, so no owner counts.

## What I could and could not check
- Checked: two web searches and two pages opened (2026-12-22), plus a search
  of `origin/main` for the weekly target (CHANGELOG, `jsa/web/routes_today.py`,
  `jsa/web/routes_misc.py`).
- Not checked: Teal's goals (only a third-party summary, no vendor page
  read); user complaints about goal or streak features (found none);
  whether the dashboard shows a quiet-week message today (not run here).
- Most search hits were vendor blogs or affiliate-style comparisons. I treat
  their claims as leads, not facts.

## What the public sources say (read 2026-12-22)
- Huntr's goals feature is built for coaches and organisations. Staff set
  recurring weekly or monthly goals (the page's examples: 10 applications a
  week, 2 interviews a month, one meetup a week). Job seekers are enrolled,
  get deadline notifications, and staff see who is behind. Dated 6 Jan 2022,
  so it may have changed.
  Source: https://huntr.co/product-updates/design-and-track-goals
- A search summary says Teal lists "goals" among its free-tier features but
  gave no detail; I did not open a Teal page. Treat as unknown.
  Source (comparison blog, not opened): https://www.careerflow.ai/blog/huntr-vs-teal-vs-careerflow
- One hobby project (a hackathon prototype, by its author's own account)
  goes the opposite way from "apply more": a small daily application budget
  after which the app stops ("the rest of the day is yours"); statuses shown
  once a day; a 48-hour wait before a newly added role can be marked applied;
  a self-reported mood slider with a 7-day trend. The author says it came
  from being made redundant and applying to dozens of jobs a day.
  Source: https://dev.to/mpmike/i-built-a-job-search-app-that-fights-you-back-because-slow-and-steady-is-the-only-strategy-that-3mc4
  One person's prototype, not evidence that it works.
- A search summary cites a Resume Genius study that 72% of applicants say the
  search harmed their mental health. I did not open it; unverified.
  Source (search result only): https://medium.com/@ziebarth.dm/in-the-thick-of-it-application-burnout-4c181a772f39
- I found no solid public complaints about goal or streak features in
  trackers. Absence in one search is not evidence there are none.

## What this app already does (checked in `origin/main`, 2026-12-22)
- Today has a "This week" panel: applications sent this week against a
  weekly target the owner sets; none is set for you and 0 hides it
  (CHANGELOG line ~218; `WEEKLY_TARGET_KEY`, `WEEKLY_TARGET_MAX = 30` in
  `routes_today.py`). So a personal target already exists, owner-set.
- The weekly-apply plan's phases 1, 2 and 4 are built on `plan/weekly-apply`
  (not merged). Its stale-job list has "apply now", "keep" (hide 7 days).
- A daily model-call cap (20) exists, but that limits spend, not effort.
- Not found: any "enough for today" message, any wording for a long quiet
  stretch, or any self-report of how the search feels (assumption: a grep
  for these terms on `origin/main` is not proof; the brainstormer can check
  the templates).

## Gaps and where a competitor wins
- Huntr wins on accountability, but only through a coach who sees your
  numbers. A solo user gets no equivalent. Our tool is single-user, so the
  honest version is a private nudge, never a score shown to anyone.
- The hobby prototype's stop line and hold are a different bet: less, better.
  This matches our rule that a person approves each application. A hold must
  stay the owner's choice (a setting, off by default); the tool suggests.
- Streaks and points would punish a quiet week and reward quantity over
  fit. Not recommended. (Assumption: I have not checked that volume is or
  is not the owner's problem; IDEAS.md's pace figures are counts only.)
- Nothing here needs auto-apply, a refused site or anything beyond the
  profile. No line is crossed. If a competitor adds auto-apply "to hit your
  goal", the honest alternative is a smaller target and better-fit jobs.

## Candidate ideas

1. **A plain note after a long quiet stretch**
   - The idea: when no application has gone out for N days (N set by the
     owner, default off), Today shows one sentence: how long, and the single
     shortest next step (the best ready job). No red, no streak, no guilt.
   - Why it matters: Huntr's goals only work with a coach watching; solo
     users get nothing. Burnout sources (above) are secondhand.
   - How it beats the competition: private, suggests only, shows one step.
   - Size: small. Reads the weekly panel's data; one template line, one
     setting. No paid model calls.
   - Measure: applications sent in the 7 days after the note vs 7 days
     before, per owner (counts only).
   - Risks: can feel like nagging; keep it off by default and dismissible.

2. **An optional "enough for today" line**
   - The idea: an owner-set daily number; once reached, Today says "that is
     enough for today". It never blocks anything.
   - Why it matters: the prototype above, and common advice to cap
     submissions, aim at the same problem; both are unverified as to effect.
   - Size: small, no model calls; same setting pattern as the weekly target.
   - Measure: days with more than the number applied vs not.
   - Risks: the owner may find it pointless; drop it if unused after a month.

3. **Hold on a freshly saved job before "ready" (owner decision)**
   - The idea: an optional wait (for example 24 to 48 hours) between saving
     a job and marking it ready, shown as "sleep on it"; the owner can skip.
   - Why: the prototype's 48-hour hold; unproven. This app's saved-to-ready
     step is already a person's decision, so the gain may be small.
   - Size: small. Risks: friction. Needs the owner to say whether they want
     it at all, so list it last.
