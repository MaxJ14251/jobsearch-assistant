# Research: AI interview-prep tools
Date read: 2026-12-05. Night-shift note; the local brainstormer decides what
to do with it. No plan or IDEAS.md edited.

## What I could and could not check
- Checked: one web search (2026-12-05) that returned summaries of ten
  comparison blogs. One direct fetch of a vendor site failed (host not in the
  session's allowed network domains), so I read NO vendor page, pricing page
  or changelog.
- Everything below about competitors is second-hand from SEO-style
  comparison blogs that the search itself said "often conflict". Treat each
  line as a lead, not a finding.
- Checked in this repo (read the files today): `jsa/prep.py`, the CHANGELOG
  line on interview prep, `jsa/cli.py` prep commands.

## What the competitors offer (search summaries, unverified)
Sources (all read as search summaries, 2026-12-05):
https://dev.to/fourleaf/best-ai-interview-prep-tools-in-2026-10-compared-1h1e,
https://favtutor.com/best-ai-mock-interview-tools-2026/,
https://www.hiredkit.ai/blog/best-ai-interview-prep-tools-2026,
https://essa.app/best-ai-interview-practice-apps-compare-feedback-features-and-pricing/
- Two kinds of product: practice tools (mock questions, feedback) and "live
  copilots" that feed answers during a real interview.
- Final Round AI: reviews cite billing and refund complaints (charges after
  cancellation, a 72-hour refund window) and list prices that disagree
  between blogs (monthly from about $25 to $150 depending on plan).
- Big Interview: cited at about $39 per 30 days, $99 for 3 months, $299
  lifetime; often free through a school or library; AI grading called less
  sophisticated than newer tools.
- Google Interview Warmup: listed as free, but one source says it is gone.
  Unconfirmed.
- Yoodli: free tier reported capped at five sessions.
- Common complaint across blogs: price, and practice that "does not feel like
  a real conversation".

## What this app already does (checked in the code)
- `jsa prep` builds prep from one posting: standard drills plus questions
  drawn from the posting and the profile's sent bullets; every answer is
  checked against a deny list for degree claims, with tests.
- Prep is suggested when an application reaches an interview stage, with a
  button on the job page (CHANGELOG).
- Not found in the code: practice with feedback on the person's own spoken
  or typed answer; a single page that gathers everything about one company
  before an interview.

## The line
The live copilots win on "help during the interview". That is outside this
project's rules in spirit: the person's words must be their own and nothing
may be made up. Not proposed. The honest alternative is preparing before the
interview, from facts in the profile and the posting.

## Something to fix (found while reading)
`jsa/prep.py`'s module docstring states specific personal facts about the
owner (a date for an employment gap, the state of a degree, a percentage).
CLAUDE.md says the repo is public and allows categories and counts only. I
did not edit it (outside research scope) and did not copy the values here.
The owner should look at that docstring and `git log` for it; the secret
scan may not catch prose.

## Candidate ideas
1. **Interview day sheet.** One printable page per interview: posting
   summary, the person's own sent bullets that match, the standard drills,
   questions to ask, and the stage history. No model call. Evidence: no
   competitor page was read, so this is parity at best; the code already has
   every piece. Small. Measure: share of interview-stage applications with a
   sheet opened (needs 1 to 2 interviews to mean anything; the tracker had 1
   in 28 on 2026-12-04, per IDEAS.md).
2. **Self-check on my own answer (no model).** The person pastes or types a
   practice answer; the tool checks it locally for degree-claim phrasing, the
   bullets it relies on, and length, and says so. Competitors score answers
   with a model; this one only flags rule breaks, for free. Small. Needs no
   paid calls. Risk: feels thin next to model feedback.
3. **Drop the idea of a live copilot** (recorded so it is not re-proposed).
