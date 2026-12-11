# Research: reading replies to track status (competitors vs `jsa inbox`)
Date read: 2026-12-11. Night-shift note; the local brainstormer decides what
to do with it. No plan or IDEAS.md edited.

## What I could and could not check
- Checked: three web searches on 2026-12-11 that returned summaries with
  source links. I did not open any page: simplify.jobs and www.gighq.ai
  could not be fetched from the night shift (hosts not allowed).
- NOT checked: any tool's own help page, pricing, privacy terms or
  accuracy. Every competitor claim below is a search summary of a blog,
  and Simplify's own post is marketing copy.
- Checked in this repo (read only, fictional strings, no mailbox, no
  tracker): `jsa/inbox.py` and ADR 0021, plus three small `classify()`
  calls described under "Gaps".

## What the public sources say (search summaries, 2026-12-11)
- Simplify says it matches recruiting emails to your applications and
  suggests a status change (interviewing, rejected) that you approve or
  decline. https://simplify.jobs/blog/best-job-application-trackers-2026
  (written by Simplify; marketing).
- Huntr: sources disagree. Some blogs say it has Gmail status updates;
  Simplify's and GigHQ's comparisons say "not listed" on official pages;
  another review calls it clip-and-drag only.
  https://www.gighq.ai/application-trackers/
  https://www.highcircl.com/en/blog/job-search-app-with-tracker
  Treat as unresolved.
- Teal: reviews found no email-driven status feature; statuses change only
  by hand. Complaints are about marketing email, billing and "ghost"
  listings, not about email reading.
  https://www.trustpilot.com/review/tealhq.com
  https://hirecarta.com/blog/teal-review
- Open-source Gmail trackers show the usual failure modes, by their own
  pull requests: a rejection phrase split by a hard line wrap read as "not
  a rejection" (fixed by collapsing whitespace before the rules run);
  rule order mattering because rejections mention "the interview process";
  and missing applicant-tracking senders.
  https://github.com/shuakyle21/job-tracker-dashboard/pull/32
  https://github.com/Idislikedrinkamericano/tracker-agent-ALU
  https://github.com/bhuvanchandar7/gmail-job-tracker (lists
  "assessments" as its own category next to interviews and rejections)
- Assessment invites come from the coding platform itself or from the
  employer's applicant tracking system, and can be triggered right after
  you apply. https://support.codility.com/hc/en-us/articles/360043826673-How-to-Invite-Candidates
  https://support.hackerrank.com/articles/2499611070-greenhouse---hackerrank-integration-tests-user-guide-
  (vendor help pages; which sender an employer uses varies).

## Where this app stands
- Parity or ahead on the idea: suggest-only, read-only IMAP, no model, no
  mail kept (ADR 0021). Simplify's "you approve" flow matches it; the
  app's extra is that it never stores a body and never needs a vendor
  account. I did not check Simplify's privacy terms, so I make no claim
  about theirs.

## Gaps found in our own code (checked 2026-12-11, `jsa/inbox.py`)
1. **Hard line wraps.** `classify()` runs regexes with a literal space on
   the plain-text body, which `text_of()` returns with its line breaks.
   Test strings: "decided not to\nmove forward with your application" gives
   `other`; "decided to pursue other candidates" gives `rejection`. So a
   plain-text rejection wrapped mid-phrase is missed and lands as "other"
   or nothing. How often this happens on the owner's mailbox is unknown;
   ADR 0021's precision table (8 labelled) is too small to show it.
2. **No assessment kind.** "Please complete the HackerRank assessment
   within 5 days" gives `other`. A timed assessment is the one reply with
   a deadline, and it suggests no stage today.
3. **Sender list.** `HIRING_SENDERS` has 9 applicant-tracking domains;
   the coding-platform and smaller-ATS domains are not on it (assumption:
   some employers use them; not measured).

## Candidate ideas (shortlist format)
1. **Read a wrapped rejection.**
   - Idea: collapse runs of whitespace before the rules run, so a phrase
     split by a line break still matches. Nothing else changes.
   - Why: gap 1, shown with a fictional string above; the same fix landed
     in an open-source tracker (source above).
   - Beats competition: parity.
   - Size: small. One line in `jsa/inbox.py`, a test with fictional wrapped
     text for each rejection rule. No paid calls.
   - Measure: re-run `tools/measure_inbox.py` (read only) and report how
     many stored replies change kind, counts only.
   - Risks: a longer match window could turn a receipt into a rejection;
     rule order already protects that (receipt subject first). Test it.
2. **"Assessment due" reply kind.**
   - Idea: a new reply kind for "complete the assessment / coding
     challenge / take-home" phrases. It suggests no stage move; the Replies
     tab shows it first with the deadline text if one is read, and the
     owner can set a follow-up. Display only; never opens the link.
   - Why: gap 2; one competing open-source tracker keeps it as its own
     category; vendor docs show invites can arrive right after applying.
   - Beats competition: parity; the honest edge is a deadline you see
     without anything moving by itself.
   - Size: small to medium. New rule in `RULES`, template line, outcome
     counts. No paid calls.
   - Measure: count of stored "other" replies that match the phrases,
     measured read only on a copy, before building.
   - Risks: phrases overlap with receipts ("complete your application");
     keep the rule narrow. Owner decides whether the kind may count as
     "heard back" in `jsa outcomes` (recommend: yes, it is a human step).
3. **Dropped:** letting the mailbox move a stage on its own, or sending a
   reply, as some tools' "automatic" tracking implies. Crosses the line
   (a person approves every change). Honest alternative is ideas 1 and 2.
