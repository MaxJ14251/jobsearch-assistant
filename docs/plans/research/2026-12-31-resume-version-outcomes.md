# Which resume version was sent, and did it matter? (night shift, 2026-12-31)

Topic: do competing trackers tie each application to the resume sent, and do
any report results per resume? Not covered by earlier notes (the tailoring
note is about writing the resume, not about learning from what was sent).

## What I checked (public pages, read 2026-12-31)
- GotResumeBuilder's free tracker: "Log an application and choose the resume
  you used"; it "flags when the linked resume has changed since you applied".
  The page does not mention results per resume; it shows overall funnel
  numbers only. https://www.gotresumebuilder.com/job-application-tracker
- Huntr's tracker page: can "store a unique resume and cover letter per job".
  No mention of comparing resumes by outcome; metrics are overall progress.
  https://huntr.co/product/job-tracker
- A search summary (not a page I read) said Teal keeps the resume version on
  each saved job, and that Huntr's free plan caps tailored resumes at 2.
  Treat as a lead only. https://www.tealhq.com/post/teal-vs-huntr
- In the same search I found no source that reports "this resume got more
  replies". Vendor comparison pages are written by the vendors.

## What the app already has (checked in code, not run)
- Resume drafts are stored per job with a version number (`documents` table,
  `kind = 'resume'`; `jsa/applyqueue.py` lines 109-128 pick the newest
  approved version for the apply queue and warn when a newer one is pending).
- Not checked: whether the applied row records which version was actually
  filled, and whether a later edit changes what "sent" shows.

## What I assume
- Per-resume results only mean something with many applications. The latest
  numbers in IDEAS.md are 28 applications and 1 interview invitation. Any
  "resume A beat resume B" line from that would be noise, and showing it would
  mislead the owner. Competitors that skip this are being sensible, not lazy.
- Because every resume here is tailored per job, there is no small set of
  "versions" to compare. The useful question is what was sent, not which won.

## Where competitors win, and the honest version
Nobody in what I read wins with auto-apply or refused sites on this topic, so
nothing to refuse. The one gap that is real: a frozen record of what was
sent. GotResumeBuilder flags drift after sending. This app can do it without
any model call.

## Candidate ideas
1. **"What I sent" on the application card.** Record the document ids and
   version applied, plus a hash, when the owner marks a job applied; show a
   line on the card ("sent v2; a newer draft exists, not sent").
   - Why: owner can answer a recruiter's call about the exact resume; parity
     with GotResumeBuilder, and the inbox view gets a precise anchor.
   - Size: small. The tracker write is the owner's own mark-applied action;
     no stage move by an agent. No paid calls.
   - Measure: share of applied rows with a recorded version (before: not
     checked; read-only count needed on the owner's machine).
   - Risks: schema change needs a migration and an ADR; owner decision on
     whether to backfill old rows (suggest no, show "not recorded").
2. **Outcome-by-document only after enough data.** A line "too few closed
   outcomes to compare resumes (n of about 20 needed)" instead of a table,
   until the threshold is met. Size: small, no paid calls. Measure: closed
   outcomes count. Risk: low; it prevents a misleading chart.
3. **Skip: per-resume win rates now.** Dropped for the small-n reason above.
