# Ideas backlog (brainstormer)

Ranked, best first. One line each: the idea, the evidence, the size.
Counts come from the owner's tracker, read only, on the date shown. Nothing
here is approved; the top idea not yet planned becomes the next plan when
none is in hand. Competitor claims are only leads until a refinement pass
sources them from a public page.

Refreshed 2026-12-04, third time (after the owner rejected the reason-codes plan; night-shift notes read,
unchanged: 2026-12-04-simplify-autofill.md, 2026-12-04-application-trackers.md).

1. **Feed health across runs**: built on plan/feed-health, merged. Plan: `2026-12-03-feed-health.md`.
2. **Follow-ups you answer in one press**: built on plan/follow-up-answers, merged. Plan: `2026-12-03-follow-up-answers.md`.
3. **Warm paths to a referral**: built on plan/warm-paths, merged. Plan: `2026-12-04-warm-paths.md`.
4. **Hook and scanner in worktrees**: built on plan/hook-python-in-worktrees, merged. Plan: `2026-12-04-hook-python-in-worktrees.md`.
5. **A weekly apply plan**: built on plan/weekly-apply (phases 1, 2, 4), not merged. Phase 3 (the "New this week" lane) waited for feed-health, which is now merged: approving it is the owner's call. Plan: `2026-12-04-weekly-apply-plan.md`.
6. **Years on every card** (now drafting): the card's years flag comes only from model enrichment; the free scoring rule reads a number on 41 of the 82 strong unreviewed matches that show none, and on 14 of the 23 saved/ready jobs Pipeline calls "years not stated". Small, no paid calls. Plan: `2026-12-04-years-on-every-card.md`.
6a. **Country switch, US / Canada** (proposed 2026-12-06, at the owner's request in chat): discovery drops Canadian postings for a US profile; 341 Canada-only postings on the 22 Canadian boards (69 matching target titles), up to 80 on boards already followed. Medium, 3 phases, no paid calls. Plan: `2026-12-06-country-switch.md`.
7. **Fresh first**: 23 of 28 applications went out more than 30 days after the posting date; of 127 open strong unreviewed matches, 6 were posted in the last 7 days and 102 more than 30 days ago. Mostly covered by the weekly plan's phases 3 and 4; anything more waits for phase 4's `--by age` numbers.
8. **Screen-out check before saving**: re-measured: of 6 closed outcomes, 4 had no years stated and 2 asked within the profile's years; none asked for more. The years and degree flags already exist on cards. What is left became item 6; the rest waits for about 20 closed outcomes.
9. **Interview to offer kit**: 1 interview in 28. Low leverage until interviews come. Medium.
10. **Workday share before any Workday fill** (from night-shift note 2026-12-04-simplify-autofill.md): 4 of 53 open-queue applications on Workday. Too few today. Large if ever built.

Rejected by the owner:
- **Reason codes on every Deny** (`2026-12-04-reason-codes-everywhere.md`): "not worth it at today's rate (1 rejection since 2026-10-02)". Not re-proposed unless the rejection rate rises.

Considered and dropped this refresh:
- French pay text for Canada (was item 10): already read. `FRENCH_PAY = True` in `jsa/countries/ca/__init__.py` (measured 2026-11-11: 1 of 727 Canadian postings states pay that way). The CHANGELOG line saying French pay text is not read yet is stale; the owner may want it fixed (outside docs/plans, so not edited here).
- Row view with the next action visible (from night-shift note 2026-12-04-application-trackers.md): Pipeline cards already show "due <date>" and offer "set a follow-up" (`jsa/web/templates/pipeline.html`). Parity already. The note's source (one Teal Trustpilot review) was a search summary only.
- Suggested follow-up date on mark-applied (same note): built by the follow-up-answers plan.
- Read Huntr and Teal reminder docs (same note): research only, and their hosts were not reachable from the night shift; no plan depends on it.
- "Can the extension fill this?" badge (from night-shift note 2026-12-04-simplify-autofill.md): the apply session on Pipeline already counts which ready jobs are by hand (`by_hand`), and Pipeline says the extension covers Greenhouse, Lever and Ashby. Parity already.
- "Say so on a form it can't read" (same note): the extension already says "Nothing to fill here." (`extension/content.js`). Already exists.
- The note's competitor complaints (Simplify speed, Workday brittleness, field mapping) were search summaries only, not read pages; no plan relies on them.

## Major candidates (2026-12-04)

The owner asked for a major implementation: the biggest change to
interviews and offers, even over several build steps. Measured 2026-12-04
from the tracker, read only, counts only:

- Funnel: 2,750 postings discovered (954 since closed), all scored; 126
  open postings at 0.8 or above never reviewed. 86 jobs ever saved; now 40
  saved (20 of them on a posting that has closed) and 13 ready (11 still
  open, every one with an approved resume and a cover letter; Today's apply
  queue counts 9). Drafted: 75 resumes and 34 cover letters; the owner
  approved 74 drafts and rejected 16. Applied: 28, at 18 companies. Heard:
  21 receipts, 1 interview invitation (1 in 28), 5 rejections (8.8 days
  after applying on average), 1 ghosted, 22 waiting. Offers: 0.
- Pace: 22 applications in October, 5 in November, none since 2026-11-02
  (32 days). The owner's last stage change was 2026-11-17.
- Time per step (averages): discovered to saved 21.6 days; saved to ready
  2.7; saved to applied 5.7; posting date to applied 64 (27 of 28 have a
  posting date; 23 of 28 went out more than 30 days after it, 6 more than
  90). The one interview came from a posting 111 days old.
- Warm paths: 0 contacts, 0 outreach rows, 0 applications with a referral.
  All 59 outreach model calls were made on two measurement days
  (2026-10-11 and 2026-10-26).
- Fresh supply: 4 to 19 postings at 0.8 or above discovered a week between
  late September and late November; 2 open ones posted in the last 7 days,
  while discovery has failed every daily run since 2026-11-08 (the
  feed-health plan, approved, fixes that).

Ranked on this evidence, best first:

1. **A weekly apply plan.** The leak today is volume: 0 applications in 32
   days while 11 open ready jobs wait with every document approved, and
   126 strong matches sit unreviewed. A "This week" panel on Today with a
   target the owner sets, progress, the stale ready and saved jobs to
   decide on (apply now, keep, withdraw: the owner presses), a lane of
   postings new this week, and a weekly line of what went out and what came
   back, so the owner's own data can later show whether freshness pays.
   Large: 4 phases, each approvable alone. No paid calls (drafting stays on
   the existing buttons). Goal-rule risks: none if every stage change stays
   a press by the owner and nothing nags by email. Plan:
   `2026-12-04-weekly-apply-plan.md`. Absorbs backlog items 5 and 6.
2. **Warm paths to a referral.** 0 of 28 applications had a referral, and
   cold applications gave 1 interview in 28. Contacts and outreach are
   already on the job page but have never been used for real, and the
   outreach check passed 2 of 9 measured drafts (ADR 0010). Build: a
   company-level contact list the owner fills, a "who could refer me"
   prompt on saved jobs at companies with a contact, referral status on the
   application, `jsa outcomes --by referral`, and work on the outreach pass
   rate. Large: 4 to 5 phases. Paid: 1 to 3 calls a message (35 outreach
   plus 24 shorten calls made 18 measured drafts, about 3 each), so about
   30 for 10 messages, each batch approved. Risks: other people's names in
   the tracker (ADR 0004 tiers; never in the repo), never sending, never
   reading LinkedIn: the owner types every contact. Unknown, and the
   owner's: how many contacts the owner has at target companies. The claim
   that referrals convert better is a lead, not yet sourced.
3. **Fresh first.** 23 of 28 applications went out more than 30 days after
   the posting date; open ready jobs' postings average 300 days old. Rank
   fresh postings higher, poll the owner's top-priority boards more often
   (within each board's polite delay), and badge age on cards. Medium to
   large: 3 phases, no paid calls. Depends on feed-health. The owner's own
   data does not show freshness helps (the one interview was 111 days
   old), so this goes after candidate 1, whose weekly line measures it.
4. **Screen-out check before saving.** 5 of 6 decided outcomes were
   rejections, 8.8 days after applying on average, which reads like
   screening. A rule-based check of the posting's stated years, degree
   and must-have stack against the profile, shown on the card, with
   outcomes grouped by it. Medium, no paid calls. Evidence too thin today
   (6 outcomes); revisit at about 20.
5. **Interview to offer kit.** 1 interview invitation in 28; prep exists and
   was drafted for 3 applications. Debriefs, a question bank across
   interviews, and thank-you drafts. Medium; about 1 to 3 paid calls per
   interview. Low leverage until interviews come.

Considered and dropped:
- Any auto-apply or auto-send to raise volume: crosses the line (ADR 0026,
  0031).
- Reading LinkedIn to find contacts or recruiters: refused (ADR 0020);
  candidate 2 is the honest version.
