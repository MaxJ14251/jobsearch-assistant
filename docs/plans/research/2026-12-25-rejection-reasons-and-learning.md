# Research: recording why an application closed (Huntr, Teal, email trackers)
Date read: 2026-12-25. Night-shift note; the local brainstormer decides what
to do with it. No plan or IDEAS.md edited. Counts only; no profile values.

## What I checked and what I did not
- Checked (page read, 2026-12-25): https://huntr.co/product/job-tracker
  (vendor page, so marketing). It promises "detailed metrics" from
  "applications, to booking interviews, to landing offers" and says
  "Without data and analytics it can be hard to know what you're doing
  wrong." It does not mention rejection, a reason, or feedback.
- Checked (page read, 2026-12-25):
  https://jobwizard.ai/blog/job-application-tracker-follow-up-system
  (a vendor blog). Its status list has one "Closed" status: "rejected, offer
  declined, or role filled". It says a "Rejection" email reply "updates
  status to Closed automatically". It says nothing about recording a reason.
- Could not open: Teal's journal page
  (https://tealhq.com/tool/job-search-journal) and Teal's help article
  (https://help.tealhq.com/en/articles/14435727-how-to-track-your-job-applications)
  both returned HTTP 403, as in earlier notes.
- Search summary only, page NOT opened (a lead, not a finding): a search
  tool reported that Teal's journal keeps per-application notes, deadlines
  and status, and that one aggregator page says Teal records "disposition
  reasons". I could not verify that. Treat as unknown.
- Not checked: any independent review or user complaint about rejection
  tracking. I found none in the search results.
- Checked in this repo (2026-12-25), `jsa/resources/schema.sql` and
  `jsa/outcomes.py`: `applications` has a free-text `notes` column and a
  stage that can be `rejected`, `withdrawn` or `ghosted`. `inbox` rows have a
  `kind` of rejection and a `rule` (which pattern matched). `jsa outcomes`
  counts what happened by stage and by group, and refuses rates under a
  minimum count. No column holds a picked "why this closed" value for a
  rejection from an employer. (The only reason code in the schema is on a
  document the person rejects, `reason` on the approvals table.) I did not
  read the web templates, so a notes field on the Pipeline card may already
  cover this in free text.

## What the tools do (from the pages above)
- The two pages I could read treat a rejection as a status, not as a
  lesson. One says metrics exist; neither says the person can record why.
- Email-based tools update the status from a rejection reply. In this repo
  the inbox only suggests; the person confirms. That difference is the app's
  edge and should stay.

## What users complain about
Nothing sourced. I found no public review complaining about missing
rejection reasons. So this note claims no competitor gap.

## The line
A tool that moves an application to Closed by itself, from an email, crosses
our line (no agent moves a stage). The honest alternative is already built:
the inbox suggests, the person confirms. Do not "improve" it by auto-closing.

## The gap in our own code
Most rejections give no reason, so a picked reason would often be "none
given". Where a reason is known (the posting was filled, an assessment was
failed, a screening question ended it), it can only live in free-text notes,
which `jsa outcomes` cannot count. Assumption, not measured: the owner's
tracker has too few closed outcomes for a breakdown by reason to mean much.
Earlier notes put the wait at about 20 closed outcomes. I did not read the
tracker (none in the cloud).

## Candidate ideas (shortlist format)

1. **Optional "what happened" pick when closing an application.**
   - Idea: when the person confirms a rejection (or marks ghosted or
     withdrawn), show an optional short list: no reason given, role filled,
     failed screening question, failed assessment, pay mismatch, I withdrew,
     other. Skipping is one press. Nothing is guessed from the email text.
   - Why it matters: `jsa outcomes` can count stages but not causes; free
     text cannot be counted. Competitor evidence: none found (see above).
   - Beats competition: unverified; at best parity with one unconfirmed tool.
   - Size: small. A nullable column on `applications` (migration), the
     Pipeline close action, `outcomes.py`, tests. No paid calls.
   - Measure: share of closed applications with a pick, and whether
     `jsa outcomes` can show a count per pick.
   - Risks: new column means a schema decision for the owner. Counts under
     the minimum must stay hidden, as `outcomes` already does. Waits for
     about 20 closed outcomes to be worth showing.

2. **Show the inbox rule that matched, next to the suggestion.**
   - Idea: on the inbox suggestion for a rejection, show in plain words which
     pattern matched, so the person can judge a wrong suggestion quickly.
   - Why: `rule` is stored on the inbox row (checked in schema); whether the
     page shows it I did not check.
   - Beats competition: parity at most. Check the templates first; it may
     already exist.
   - Size: small. No paid calls.
   - Measure: dismissed suggestions as a share of rejection suggestions.
   - Risks: none beyond clutter.

3. **Honest drop: auto-close on a rejection email.**
   - Idea to avoid: moving an application to Closed from an email without a
     press. A competitor does it (one vendor blog, above). It crosses our
     line. The alternative is the existing confirm step plus idea 1.
   - Size: not proposed.
