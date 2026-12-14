# Research: owning your data (export and lock-in in tracker tools)
Date read: 2026-12-14. Night-shift note; the local brainstormer decides what
to do with it. No plan or IDEAS.md edited.

## What I could and could not check
- Checked: one web search on 2026-12-14 that returned result summaries and
  links. I did not open any page: huntr.co and www.esecurityplanet.com both
  failed to resolve from this session (not in its network allowlist). So there
  is NO read vendor page, pricing page or changelog here.
- The search found nothing about Huntr, Teal or Simplify specifically on
  export or data sale. I make no claim about those three.
- Checked in this repo: `jsa/cli.py` (backup and restore commands),
  `CHANGELOG.md`, `README.md`, and a search of `jsa/` for CSV writing.

## What the search summary said (second-hand, unverified)
Source: web search, 2026-12-14. Links it returned (titles only, unopened):
- Firefox add-on privacy pages for small trackers (JobCapture, AppliTrack):
  summary says data stays on the device, nothing goes to third parties, and
  uninstalling removes the stored data. https://addons.mozilla.org/firefox/addon/applitrack/privacy/
- A cloud tracker, ApplyTrack: summary says users can export from a settings
  page and warns that deleting the account is permanent, so export first.
  https://mintlify.com/philtechphilips/applytrack/resources/data-privacy
- eSecurity Planet, "Are Job Search Platforms Putting Your Data at Risk?":
  summary says many job platforms sell candidate data. That is about job
  boards, not trackers. https://www.esecurityplanet.com/threats/are-job-search-platforms-putting-your-data-at-risk/

What I can say from that: small trackers advertise "local storage" and
"export" as selling points, and one summary pairs export with a delete
warning. That is a lead, not a finding. Several of these are tiny apps, and
nothing I read says users complain at scale.

## What this app already does (checked in the repo, 2026-12-14)
- Everything lives on the owner's machine in one SQLite file. No account, no
  cloud copy. That is already stronger than the cloud trackers on privacy.
- `jsa backup` makes a verified copy of the tracker, drafts and profile
  (`cmd_backup`, `jsa/cli.py:74`), and `jsa restore` puts one back. CHANGELOG
  lists it under "Backups".
- Gap: both are SQLite snapshots. I found no command that writes the
  applications to a plain, human-readable file (CSV). The only CSV code in
  `jsa/` reads data files (`places.py`, `roles.py`, the country packs); none
  writes one. So someone without SQLite tools cannot open their own history in
  a spreadsheet, send a month of results to a career coach, or keep a copy
  outside the tool. I did not check whether the dashboard has a download
  button; I only searched the CLI and the README for "export" and "csv".

## What I assume (not checked)
- That the owner would use a spreadsheet copy. Nothing in the tracker was read
  here (no tracker in the cloud session), so there is no count to cite.
- That "export" is table stakes for trackers. Only one second-hand summary
  mentions it.

## Ideas that must not be proposed
No competitor claim here touches the refused list (no auto-apply, no refused
sites). An export must keep private fields out by default: no identity and no
pay floor in the file unless the owner asks, and it must write nothing back.

## Candidate ideas (brainstormer shortlist format)
1. **`jsa export`: your applications in a spreadsheet file**
   - The idea: one command (and a button on Pipeline) writes a CSV of every
     application: company, title, country, stage, dates applied and heard
     back, follow-up due. No profile text, no drafts, no contact details.
   - Why it matters: backups are unreadable without SQLite (checked in
     code). Competitor evidence is thin: one search summary on small trackers
     (2026-12-14).
   - How it beats the competition: parity with trackers that export; beats
     cloud trackers on privacy because the file never leaves the machine.
   - Size: small (days). A new `jsa/export.py`, one CLI command, one test on a
     fictional database. Read-only on the tracker. No paid calls.
   - How we'd know it worked: the file opens in a spreadsheet and its row
     count equals the applications count in the tracker (compare counts).
   - Risks: the file could hold personal values, and the repo is public, so
     `output/` must stay ignored. Owner decides which columns are in.
2. **Say plainly where the data lives, on the first page**
   - The idea: a short "Your data" note on the dashboard: where the file is,
     when the last verified backup ran, that nothing is uploaded.
   - Why it matters: this is the one place the app clearly beats the cloud
     trackers, and it is not stated on screen (not checked on the dashboard
     templates; assumption).
   - Size: small. Copy plus reading the last backup date. No paid calls.
   - How we'd know it worked: nothing to measure beyond "the note shows".
   - Risks: low. Do not claim more than the code does.
