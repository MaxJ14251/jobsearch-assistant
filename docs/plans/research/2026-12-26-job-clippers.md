# Research: "save this job" clippers (Huntr, small store extensions)
Date read: 2026-12-26. Night-shift note; the local brainstormer decides what
to do with it. No plan or IDEAS.md edited. Counts only; no profile values.

## What I checked and what I did not
- Checked (page read, 2026-12-26): https://huntr.co/product/job-tracker
  (vendor page, so marketing). It says "Store all application information in
  one click with the Chrome Job Clipper" and that saved postings help you
  prepare "without having to worry about job listings being taken down". It
  does not say which fields are captured or which sites work.
- Search summary only, store pages NOT opened (leads, not findings):
  - JD Clipper (Chrome Web Store, https://chromewebstore.google.com/detail/jd-clipper/dljonpdjlglfijicjhlfmkbkgibebddd)
    is described as parsing title, company, location, description and URL,
    and letting you review and edit before saving.
  - Job Application Log (https://addons.mozilla.org/firefox/addon/job-application-log/)
    is described as making "a good guess" on sites with no standard job data,
    and letting you fix title and company before saving.
  - Job Application Tracker by SimpleTask
    (https://addons.mozilla.org/firefox/addon/jobapplicationtracker/) is
    described as offering manual entry when a page is unsupported.
- Not found: any independent review or complaint about a clipper capturing
  the wrong company or title. The search returned only store listings and
  developer text. Treat "clippers get fields wrong" as an assumption.
- Not checked: Teal's and Simplify's clippers (Teal pages returned HTTP 403 in
  earlier notes). Whether any clipper works on the refused sites.
- Checked in this repo (2026-12-26): `jsa/intake.py` docstring and
  `jsa/cli.py` `cmd_add`. A link on Greenhouse, Lever, Ashby, Workday or
  Recruitee is read through the public API. Any other site is never fetched:
  the person must paste the text and give `--company` and `--title`
  (`--paste` errors without them). The extension has an "Add, save and draft
  a resume" button (`extension/content.js`, `offerPrepare`) that, from the
  code I read, covers the supported boards only. I did not read the manifest
  or the dashboard's Add form, so a paste form there may already prefill
  company and title.

## What the tools do (from the pages above)
- Clippers run in the person's own browser on the page they are already
  viewing, capture fields, and show them for editing before saving.
- The honest pattern in the listings is "best guess, you confirm". None
  claims to save without the person looking (as far as the summaries go).

## Gap in this app
- Postings on a company's own career site (outside the five boards) take
  the slowest route: copy the whole text, type the company and title.
  ADR 0020 forbids fetching them, and that stays. But the person already has
  the page open, so no fetch is needed: the extension could read what the
  page itself publishes (many career pages embed a standard `JobPosting`
  block, schema.org) and prefill the paste form.
- Assumption, not measured: how many of the owner's hand-added jobs came by
  paste. The brainstormer can count `description_origin` values in the
  tracker (read only).

## The line
- Refused sites (LinkedIn, Indeed, Glassdoor, ycombinator.com, Job Bank):
  the extension must not run the clipper there. Competitors do clip these
  pages; we do not, and should say so on the add form.
- Nothing is saved until the person presses Save on the prefilled form.
  Fields the page does not state stay empty; none is guessed.

## Candidate ideas
1. **Prefill the paste form from the page you are on.** On a non-refused
   career page, the extension reads the page's own `JobPosting` data (title,
   company, location, pay if stated, description) and fills the Add form for
   the person to edit and save. Missing fields stay empty.
   - Why: paste needs company and title typed by hand; clippers prefill.
   - Beats the competition: parity, plus "stated by the page, never
     guessed" labels per field.
   - Size: medium; `extension/content.js`, `jsa/intake.py` (the local
     endpoint), fixture pages under `extension/test/`. No paid calls.
   - Measure: share of hand-added jobs needing any typed field, before and
     after (count only).
   - Risks: pages with no structured data fall back to paste; manifest
     host permissions may need owner OK (see the 2026-12-16 privacy note).
2. **Say why a page can't be clipped.** On refused sites and unsupported
   pages the extension badge says which route to use (paste) and why.
   Small, no paid calls. Measure: owner's time to add one job (manual).
3. **Count paste-added jobs in `jsa usage`-style stats** to size idea 1
   before building it. Small, read only.
