# Research: fake job postings and recruiter scams, and what tools do about them
Date read: 2026-12-19. Night-shift note; the local brainstormer decides what
to do with it. No plan or IDEAS.md edited. No tracker here, so no owner counts.

## What I could and could not check
- Checked: two web searches (2026-12-19); one FTC page opened; one vendor
  tool page opened (LoopCV's free scam checker); a short grep of `main` for
  the inbox and the add-a-job routes (no run).
- Not checked: how accurate any scam checker is (none publishes a test I
  could find), any pricing beyond the one page, any real scam message, any
  owner number. Most checker listings are Chrome Web Store pages I did not
  open; their claims are from search summaries.

## What the public sources say (read 2026-12-19)
- The FTC says job-scam reports tripled from 2020 to 2024 and reported losses
  rose from $90 million to $501 million. Source (search summary, page not
  opened): https://consumer.ftc.gov/all-scams/job-scams
- Warning signs the FTC and press repeat (search summaries, not opened pages):
  a text or message you never asked for; any request to pay to get the job;
  asking early for a Social Security or bank number; a check sent with a
  request to send some back; "tasks" that start paid and turn into you
  depositing money; listings posing as well-known companies.
  Sources: https://consumer.ftc.gov/consumer-alerts/2025/09/how-spot-job-scam
  and https://www.consumer.ftc.gov/consumer-alerts/2025/06/job-seeking-servicemembers-avoid-scams-while-you-search
- I opened the September 2025 FTC alert (dated 2025-09-24). It names scam
  types (work-at-home, phony business opportunities, shady agencies, MLM) but
  the page text lists no warning signs; the advice is in a video I could not
  read. So the list above rests on the snippets only.
- Competing checkers exist, mostly as browser extensions and paste-in pages:
  LoopCV's free tool (read): paste posting text including contact emails; it
  returns a 0 to 10 risk score and red/green flags with reasons, looking for
  suspicious domains, banking requests, unrealistic pay and urgency wording.
  Source: https://www.loopcv.pro/zh/tools/job-scam-detector/
  Others (summary only, not opened): extensions named ScamShield, Fake Job
  Shield and Fake Job Detector India. Several say they read LinkedIn and
  Indeed pages as you browse, which this project refuses (ADR 0020).
- One listing says a checker also looks up whether the company appears to be
  hiring, via live search. It is a community tool with few users; treat as a
  lead only. https://apify.com/rumi7911/job-scam-checker

## What I assume (not checked)
- Postings found through this app's own employer boards (Greenhouse, Lever,
  Ashby, Workday lists in `jsa/resources/companies*.yaml`) are low scam risk,
  because the employer chose to host them there. That is a guess about the
  data, not a measured rate.
- The real exposure is the two doors where outside text comes in: a link or
  pasted text added by hand, and replies read by the inbox. Whether the owner
  has met a scam there I cannot know.
- A score from 0 to 10 invites false trust. A short list of plain reasons is
  safer. That is a design view; I found no study either way.

## Where this app stands (grep on main, 2026-12-19)
- `jsa/web/routes_add.py` adds a job from a link or pasted text (`add_paste`),
  so a pasted posting could be looked at before it is saved.
- `jsa/inbox.py` already requires the employer to be named in the sender's
  name or domain before it ties a reply to an application, and it only
  suggests. That is a partial guard; it does not say "this sender asks for
  money or a bank number".
- I found no word list for payment, bank or gift-card requests. I searched
  only a few terms, so one may exist under another name. Check before planning.

## Candidate ideas
1. **"Look before you trust" on a pasted posting**
   - Idea: when the owner adds a posting by paste or link, show a short list of
     plain reasons if the text asks for payment, a bank or ID number, or says
     the contact is a free mail address while naming a company. No score, no
     block; the owner still adds it or not.
   - Why: the competitors' core feature, built on free rules and the text
     already in hand, with no read of a refused site.
   - Size: small. A rule list, a note on the add page, fictional tests. No paid
     calls.
   - Measure: share of fictional scam samples flagged vs honest samples
     wrongly flagged, from a test set written for it.
   - Risk: false alarms on honest postings; a note must say "a hint, not a
     verdict".
2. **Flag money and ID requests in replies the inbox reads**
   - Idea: when an inbox message asks for payment, a check deposit, or a bank,
     SSN or ID number, add a plain "this asks for money or ID: confirm the
     employer another way" line beside the suggestion. It still moves nothing.
   - Why: the FTC's repeated early signs are about messages, not postings, and
     the inbox is where messages already arrive.
   - Size: small. Reuses `classify` style rules. No paid calls.
   - Measure: same fictional test set; zero change to stage suggestions.
   - Risk: real employers do ask for ID late (background checks). The wording
     has to say "early" or "before an offer", and the owner decides.

## The line
Nothing here sends or applies. Dropped: an extension that scores postings on
LinkedIn or Indeed as you browse (the competitors' main form), because those
sites are refused; the honest alternative is idea 1 on text the owner pastes.
Also dropped: a single 0 to 10 score, and any rule that auto-rejects or hides
a posting or message.
