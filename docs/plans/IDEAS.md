# Ideas backlog (brainstormer)

Ranked, best first. One line each: the idea, the evidence, the size.
Counts come from the owner's tracker, read only, on the date shown. Nothing
here is approved; the top idea not yet planned becomes the next plan when
none is in hand. Competitor claims are only leads until a refinement pass
sources them from a public page.

Refreshed 2026-12-14 (nothing drafting or proposed; approved and not
merged: workday take-turns, built on plan/workday-take-turns; the four
country packs (Australia, Germany, Ireland, Netherlands), not built; card
honesty fixes, merged from fix/card-honesty though its plan still reads
approved. Night-shift notes read: all ten, four new since 2026-12-09:
2026-12-10, 12-11, 12-12, 12-13). Tracker counts dated 2026-12-14 unless
an item says otherwise.

Built and merged: feed health, follow-up answers, warm paths, hook in
worktrees, weekly apply plan (phases 1, 2, 4), years on every card,
country switch, posting age on match cards, requirement coverage, the
competitor gaps (points per reason, interview day sheet, self-check,
fillable badge, "nothing filled"; D6 not built, ADR 0042), card honesty
fixes. Weekly plan phase 3 ("New this week" lane) still not approved.

1. **The inbox reads a wrapped line, and says when an assessment is due** (from night-shift note 2026-12-11-email-status-tracking.md): drafting, pass 0. Checked 2026-12-14 with fictional strings: a rejection or interview phrase split by a line break classifies as `other`, and an assessment invitation is `other`. 25 of 54 stored replies are `other` (8 matched to an application); 22 applications wait. Small, no paid calls. Plan: `2026-12-14-inbox-wrapped-and-assessment.md`.
2. **Sameness check on approved letters** (from night-shift note 2026-12-12-ai-cover-letters-generic.md): say when a draft's first sentence or closing matches a recent approved letter, and mark a stock opener. Evidence: vendor blogs only (search summaries); the fallback frame in `jsa/letter.py` `compose()` is fixed. Not measured: how many approved letters share a first sentence (count it first; 34 letters drafted as of 2026-12-04). Small, no paid calls. Drop if the count shows nothing.
3. **Pay missing where usually required** (from night-shift note 2026-12-10-pay-transparency.md): a card note when a posting in a pay-disclosure place states no pay; score unchanged. Measured 2026-12-14: 20 of 157 open strong matches nobody has acted on state no pay. The law list is unsourced (the note read no page). Small, needs a dated, sourced data file. Modest reach.
4. **Re-read pay on old "not stated" postings** (same note): count read-only how many stored descriptions give pay under today's `salary.extract`. Measure-only first; build only if more than a handful.
5. **Ask the Workday boards less often while the limit lasts**: follows the take-turns build (not merged); waits for its results.
6. **Screen-out check before saving**: 5 rejections, 1 ghosted, 22 waiting; the years and degree flags exist. Waits for about 20 closed outcomes.
7. **Employer reply record** (from night-shift note 2026-12-07-ghost-jobs-stale-postings.md): per employer, applied N, heard back M. Waits for about 20 closed outcomes, like item 6.
8. **Interview to offer kit, the rest**: day sheet and self-check built; debriefs and thank-you drafts wait until interviews come (none at an interview stage today).
9. **Workday fill**: not built by decision (ADR 0042); 7 of 53 queued applications on Workday (2026-12-13).

Considered and dropped, 2026-12-14:
- Pre-Submit field report in the extension (from night-shift note 2026-12-13-auto-apply-complaints.md): the panel already lists "What was filled (N)" with each field's source and the open questions left empty (`extension/content.js`), and says "Nothing filled". Parity already. "Filled from" tags per field: the same list gives the source; parity.
- Honest comparison table in the README (same note): its claims are search summaries only (no page read); naming competitors is the owner's call. Not a plan.
- "Plain and true" line on the letter draft (from night-shift note 2026-12-12-ai-cover-letters-generic.md): copy only; fold into item 2 if that is planned.
- Second fallback letter frame leading with the closest requirement (same note): depends on item 2's count; changes the ADR 0007 frame, so the owner's decision. Waits.
- More hiring-system sender domains for the inbox (from night-shift note 2026-12-11-email-status-tracking.md): not measured; later, if counts show missed senders.
- Salary estimates for postings with none (2026-12-10 note's own drop): claims beyond the posting.
- Any auto-apply (2026-12-13 note's own drop): crosses the line.

Rejected by the owner:
- **Reason codes on every Deny** (`2026-12-04-reason-codes-everywhere.md`): "not worth it at today's rate (1 rejection since 2026-10-02)". Not re-proposed unless the rejection rate rises.

Considered and dropped, 2026-12-08:
- "Thin posting" flag (from night-shift note 2026-12-08-ai-job-matching-explained-scores.md): measured, of 152 open strong matches nobody has acted on, none has a description under 1,000 characters (2 under 1,500), and none says "no overlap with your keyword bank". Across all 2,330 open scored matches nobody has acted on, 67 are under 1,000. No problem to fix in the strong matches.
- "Why ranked above" compare (same note): waits on item 7b.
- The note's recruiter-side "override the score" item: not a copy target; no score moves anything here.

Considered and dropped, 2026-12-07:
- Re-check ready jobs before the apply session (from night-shift note 2026-12-07-ghost-jobs-stale-postings.md): discovery is running again (173 postings found and 104 closed since 2026-12-01), and closed postings already carry "posting taken down" on Pipeline (`posting_flag`). 3 of 13 ready jobs are on closed postings and already say so. Parity.
- "Say what no score means" (from night-shift note 2026-12-06-resume-tailoring.md): copy only; folded into item 7a if that is planned.
- For the owner, outside docs/plans (not edited here): the 2026-12-05 night-shift note reports that `jsa/prep.py`'s module docstring states personal facts in a public repo. Checked 2026-12-07: it does. The scan does not flag prose.

Considered and dropped, 2026-12-04:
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
