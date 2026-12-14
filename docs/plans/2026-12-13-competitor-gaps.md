# Plan: The open competitor-gap features
Status: building on feature/competitor-gaps
Proposed: 2026-12-13
Approved: 2026-12-13 (the owner asked the agents to build items 7c, 9 and 10
and the two extension items, and to make the design decisions themselves,
recording each with its reason here instead of asking)

From night-shift notes 2026-12-04-simplify-autofill.md,
2026-12-05-interview-prep.md and 2026-12-08-ai-job-matching-explained-scores.md
(backlog items 7c, 9 and 10, and the two "considered and dropped" extension
lines, which the owner re-opened).

Already built, not rebuilt: requirement coverage (812f00b), posting age and
years on every card, the suggested follow-up date, the Pipeline "due" line.
`posting.thin` is already shown on drafts, prep and outreach; nothing here
adds another thin-posting flag.

## Measured first (tracker, read only, 2026-12-13)
- 3,628 postings; 86 live applications: 40 saved, 13 ready, 22 applied,
  5 rejected, 5 withdrawn, 1 ghosted. None is at an interview stage today.
- Where the form of each live application is (the address `form_link`
  gives, read by host): Greenhouse 28, Ashby 23, Lever 10, Workday 7,
  other 18.
- Open queue (saved, drafting or ready): 53. Greenhouse 20, Ashby 11,
  Lever 3, Workday 4, other 15. With the posting still open: 27, of which
  Workday 1.
- Open strong matches nobody has acted on (0.8 or above): 141; on a Workday
  source 2.

## Decisions (each made by the build, with its reason)

### D1. Points per reason: a stored column, not a display-time rescore
Scoring returns, beside its reasons, what each of the five weighted parts
added: `[name, points, most]` in the same order as the reasons. Discovery,
`jsa rescore`, adding a job and pasting its text store that list in a new
column `jobs.match_parts` (JSON). The card shows "+0.31 of 0.41" beside a
reason only when the row has parts and they line up with its reasons.
- Why stored: the parts are made by the same arithmetic that made the
  stored score, in the same run, so they sum to it by construction. A
  display-time rescore reads today's profile and today's pay reading; the
  moment either changed, the shown parts would add up to a different number
  than the shown score, which is the one thing this feature must not do. It
  would also run the location scoring (map lookups) for every card on every
  page view.
- Old rows: no parts, so their reasons render as text, as today.
  `jsa rescore` (no network, no model) fills every row; the owner decides
  when to run it on the real tracker. The build never runs it there.
- What "most" means: the real ceiling in the final score, so the parts add
  up on screen: title 0.405, location 0.225, keywords 0.18, seniority 0.09,
  pay 0.10 (0.90 x the fit weights, and pay). The note's example "of 0.45"
  quoted the fit weight, which does not sum to the score.
- Rounding: each part is shown to two places, rounded by largest remainder
  so the shown parts sum exactly to the shown two-place score.
- A rejected posting (score 0, one reason) has no parts.
- The score itself does not change: rescoring a copy of the tracker before
  and after must change 0 scores in the US, Canada and UK packs.

### D2. Interview day sheet: its own printable page, built from what exists
`/job/<id>/day-sheet`, offered on the job page when the application is at
phone screen, technical or onsite (`prep.INTERVIEW_ROUNDS`). At any other
stage it says it is for interview stages and shows nothing else. It reads
only; it makes no model call and stores nothing.
- Posting summary: title, company, location, pay as stated, years and degree
  flags, then the qualifications lines (`listing.lines`, section "wants"),
  else the first lines of the posting. Employer text, shown as theirs.
- Your bullets that match: the bullets `prep.sent_bullets` returns (the
  resume you sent, else the whole profile, and it says which), kept when they
  name a term the posting also names (`tailor.profile_terms`, whole-word);
  the rest are counted.
- Standard drills: `prep.standard_drills`, unchanged, which already words
  the credential exactly as the profile does.
- The credential rule, as prep applies it: when the profile holds no degree
  (`prep.holds_degree`), every bullet shown in the person's voice is passed
  through the degree deny list and any that trips it is left off with a
  count. The questions to ask are fixed text and a test holds them to the
  deny list. A course or certificate the profile does not record as issued
  is never called completed (the gap drill already reads only issued ones).
- Questions to ask: a fixed list of six, written once, about the role and
  team, none about pay or benefits (pay is the owner's to raise). Fixed
  because a model call is not allowed here, and a list drawn from the
  posting would be a guess.
- Stage history: `application_events`, oldest first.
- Printable: a print stylesheet hides the sidebar and buttons.

### D3. Self-check on a practice answer: server-side, never stored
`/self-check` (linked from the day sheet and the prep page). The person
types or pastes an answer and presses Check; the page shows four findings
and the answer back in its box. Nothing is stored, logged or sent anywhere:
the dashboard binds to this computer only, the answer lives in the request
and the response. Decided not to store because a practice answer has no
later use here and keeping it would be one more personal text in the
tracker.
- Degree phrasing: the deny list and patterns from `jsa/prep.py`, every hit
  listed (prep raises on the first). Skipped, and said so, when the profile
  records a degree it holds.
- Bullets it relies on: a profile bullet counts when a sentence of the answer
  (or two in a row) keeps at least `tailor.MIN_SOURCE_OVERLAP` of its words.
- Claims with no profile fact: a sentence in the first person whose words
  are more than half new to the profile (`tailor` stems, the unverified and
  do-not-claim lists excluded), a number the profile never states, a term
  the profile marks do-not-claim or unverified, and "completed / finished /
  earned / certified" next to something the profile does not record as
  issued.
- Length: words, and minutes at 150 words a minute; past 2 minutes it says
  so. 150 is a common speaking rate; 2 minutes is the usual ceiling for a
  behavioural answer. It states the count, never a target.
- It never rewrites the answer or suggests wording: every finding quotes
  the person's own words or names a profile entry.

### D4. "Can the extension fill this?" on saved cards
On Pipeline cards at saved, drafting or ready: "fillable (Greenhouse)",
"(Lever)" or "(Ashby)", or "fill by hand (Workday)" / "fill by hand
(other)". Read from the form's address (`applyqueue.form_link`) by the same
host rules the extension runs on (`content.js`): that is where the
extension will or will not run. Display only.

### D5. "Nothing filled" in the extension panel
When the dashboard answers "ready" but no field on the page was recognized,
or none could be filled, the panel says so plainly with the count of fields
it saw, instead of "Filled 0 fields". The words come from a pure function
in `fill.js`, tested in Node against a new fixture form whose labels match
nothing. The extension still never submits.

### D6. Workday fill: not built
Re-measured above: 4 of 53 open-queue applications are on Workday (the same
as IDEAS item 10), and 1 of the 27 whose posting is still open; 2 of 141
open strong matches. Not enough to justify a large, brittle build. ADR 0042
records what count would change that. Bot checks are never evaded either way.

## Paid model calls
None.

## Done when
- Each feature built, or not built with its reason recorded (D6).
- Tests written first; the full suite and the extension tests pass.
- Rescoring a tracker copy changes 0 scores; parts sum to the score on
  every scored row.
- Red-team and reviewer have no open blockers.

## Owner decisions
None open. `jsa rescore` on the real tracker (to show parts on old rows) is
the owner's to run when they want it.
