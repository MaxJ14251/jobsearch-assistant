# Research: using the tracker from a phone
Date read: 2026-12-29. Night-shift note; the local brainstormer decides what
to do with it. No plan or IDEAS.md edited. Counts only; no profile values.

## What I checked and what I did not
- Checked (pages read, 2026-12-29):
  - https://huntr.co/pricing : lists a "Mobile app" link (/mobile) but gives
    no description of what it does. Free plan tracks up to 100 jobs; Pro is
    $40/month ($30 billed quarterly, $26.66 billed every 6 months), with
    unlimited tracking. Autofill is listed as unlimited on Free. Page says
    nothing on push notifications.
  - https://trackjobs.co/blog/huntr-vs-teal : a comparison blog (not
    neutral). Says Huntr has iOS and Android apps, and that some users find
    the app "isn't as smooth as the desktop experience". Says Teal has no
    mobile app, only a site that works in a phone browser.
- Search summaries only, no page read (leads, not facts): sources disagree
  on whether Simplify has a phone app (one lists an iOS app, another says
  none in a store). Prices for Teal+ and Simplify+ differ by source.
- Not checked: any app store listing, any review text from real users,
  whether the Huntr app works offline or sends reminders.

## What the competitors do
- Only one of the three (Huntr) is reported to have native phone apps, and
  the one detail I found is a complaint that it is less smooth than the web.
- The rest work in a phone browser. Tracking from a phone is mostly to
  look up status, note a call or mark a follow-up done.
- All of them keep the data on their servers, which is what makes phone
  access easy for them. That is the trade the app refused (ADR 0008 and the
  loopback-only bind).

## Gap in this app (checked in the code, 2026-12-29)
- The dashboard binds to 127.0.0.1 only and refuses any non-loopback Host
  header (`jsa/web/__init__.py`, `HOST`, `ALLOWED_HOSTS`, `host_allowed`).
  So from a phone the tracker is unreachable by design. This is a safety
  rule, not an oversight; the module docstring gives the reasons (DNS
  rebinding, a per-process form token).
- Pages are not built phone-first: `base.html` has the viewport tag and
  4 files have `@media` rules (base 6, job 1, today 1, turbo 1), but the
  owner would only see them in a narrow desktop window.
- Whether a phone view is wanted at all is unmeasured. Away from the desk
  the real needs are likely: "what is due today", "an interview is
  tomorrow, what do I know about the company", "mark a follow-up done".
  That is an assumption; I have no usage data.

## The line
- Do not open the dashboard to the network (no 0.0.0.0, no tunnel, no
  hosted copy). That would put a real job search and contact details on a
  reachable port, and weaken the guards the code was built around.
- A phone view may only read. Approving, rejecting and marking applied stay
  at the desk, in the dashboard, by the owner.
- Nothing sends. No push notifications from a server that is not there.

## Candidate ideas
1. **`jsa pocket`: one static page of "today", written to a folder the
   owner syncs themselves.** A single self-contained HTML file (due
   follow-ups, interviews in the next 7 days with company and time, ready
   jobs count), no scripts, no forms, no links back to the dashboard.
   - Why: gives phone access with nothing running and nothing opened to the
     network; the owner chooses whether to sync the file.
   - Beats the competition: ahead on privacy (a file, not an account);
     parity at best on convenience.
   - Size: small to medium. New function over `jsa/daily.py` data, a CLI
     command, tests on a fictional database. No paid calls.
   - Measure: whether the owner opens it (ask once after two weeks).
   - Risks: the file holds company names and dates, so it must stay off
     the repo and out of backups the owner shares; needs the owner's
     decision on what it may contain (company names? contact names?).
     Owner decision: where it is written and whether to include contacts.
2. **Phone-width check of the three pages the owner would use** (Today,
   Pipeline, a job card), with screenshots at phone width, before any new
   feature. Size: small. Measure: count of layout problems found. No paid
   calls. Makes idea 1 unnecessary if the pages already read well.
3. **Calendar file with the due dates** (an `.ics` of follow-ups). Overlaps
   the 2026-12-27 calendar note; fold into that one if it is planned.
