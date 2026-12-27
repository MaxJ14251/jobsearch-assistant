# Research: interview dates and calendar export in trackers
Date read: 2026-12-27. Night-shift note; the local brainstormer decides what
to do with it. No plan or IDEAS.md edited. Counts only; no profile values.

## What I checked and what I did not
- Checked (page read, 2026-12-27): https://huntr.co/product/job-tracker
  (vendor page, so marketing). Under "Monitor Interview Milestones" it says
  "Log your interview date and time so you never miss another interview
  again." It lists interview schedules among the items you can add. The page
  did not mention calendar sync or reminders, so it does not show Huntr
  syncs a calendar.
- Search summary only, pages NOT opened (leads, not findings):
  - Third-party listicles (e.g. https://www.resumly.ai/best/best-job-application-trackers,
    https://careertoolbox.org/best/job-application-trackers) say Huntr, Teal
    and Careerflow have "calendar integration". Sources conflict and none
    names a specific calendar service or says how it works.
  - A GitHub issue on another project
    (https://github.com/sanskarpan/Latexy/issues/1328) lists calendar sync
    as a gap with Huntr as the benchmark, and says Teal keeps interview
    sub-records (round, format, interviewers). Not read in full.
  - Teal's reminders are described as follow-up dates, not calendar events.
- Not found: any user complaint about a missing or broken calendar sync.
  "Users want calendar sync" is an assumption.
- Not checked: vendor help centers (Teal pages returned HTTP 403 in earlier
  notes); whether any sync is two-way; pricing tier for it.

## What this app does today (checked in the repo, 2026-12-27)
- `jsa due` and `jsa next <job> "<text>" --due <date>` (`jsa/cli.py`,
  `jsa/approvals.py`) list follow-ups with "due today / OVERDUE" wording.
- Pipeline cards show "due <date>" and offer "set a follow-up".
- A grep for calendar files (`.ics`, "icalendar") in `jsa/` found none. The
  only "calendar" hits are about the local day for the call cap.
- I did not check whether an interview date or time is stored as its own
  field. From `jsa/db.py` and the templates I read, the interview is a stage
  and a prep sheet (`jsa prep`), not a dated event. Treat that as unconfirmed.

## Gap in this app
- Follow-ups live only inside the tool. The person's phone and calendar
  never hear about them, and the tool is only looked at when opened. With
  one interview in 28 applications (owner's tracker, as IDEAS.md states
  2026-12-04), a missed interview slot is costly even if rare.
- A plain calendar file needs no account, no network and no model call.
  The person imports it themselves. The tool sends nothing anywhere.

## The line
- No two-way sync, no writing into a calendar service, no emailing invites:
  that would send something. A downloaded file the person opens is fine.
- The tool must not guess an interview time. Only a date the person typed
  goes into the file. Stage stays the person's to change.
- Interviewer names and notes are personal; keep them out of the file's
  text by default (company and role only).

## Candidate ideas
1. **Export follow-ups and interview dates as a calendar file.**
   `jsa due --ics` (and a download link on the Pipeline page) writes a
   standard `.ics` file of dated follow-ups, with company and role in the
   title only. The person imports it into their own calendar.
   - Why: follow-ups are visible only inside the tool; vendors advertise
     calendar features (source: listicles above, weakly).
   - Beats the competition: parity on reach, ahead on privacy (a local
     file, nothing uploaded).
   - Size: small; `jsa/cli.py`, `jsa/approvals.py`, one test with fictional
     rows. No paid calls.
   - Measure: share of follow-ups overdue when first opened (count only),
     before and after the owner uses it for two weeks.
   - Risks: the owner may not use a calendar; time zones (use all-day
     events to avoid it).
2. **A typed interview date on the application.** `jsa next ... --kind
   interview --due <date> [--time HH:MM]`, shown on the card and in the
   file above. The person types it; the inbox may suggest one but never
   fills it. Size: small to medium; touches the schema, so needs the
   owner's OK on a migration. No paid calls.
   - Measure: interviews with a recorded date / interviews (count).
3. **Read Huntr's and Teal's help centers for what "calendar" means**
   before building anything. Research only; their hosts were not reachable
   from the night shift, so the owner's machine may need to do it.
