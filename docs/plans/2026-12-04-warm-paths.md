# Plan: Warm paths to a referral
Status: built on plan/warm-paths (21a7ed0)
Refinement passes: 1
Proposed: 2026-12-04
Approved: 2026-12-04 (all three phases)

## Goal
The owner can record who referred them for an application, see which jobs
in their queue are at a company where they know someone, and see in
`jsa outcomes --by referral` whether referred applications hear back more
often than cold ones. Contacts stay typed in by the owner; nothing is read
from LinkedIn and nothing is sent. Drafting a message to a contact stays
the existing button on the job page (paid, approved in Review).

Large, in phases; each phase can be approved alone, phase 1 first.

## Why
Measured 2026-12-04 from the owner's tracker (read only, counts only):
- 0 contacts, 0 outreach rows, 0 outreach approvals, 0 applications with
  `referral_contact_id` set.
- Cold results so far: 28 applications at 18 companies gave 1 interview
  invitation and 0 offers.
- The open queue (40 saved, 13 ready) spans 29 companies: the places a
  referral could still help.
- 59 outreach model calls (35 `outreach`, 24 `outreach-shorten`) were made
  between 2026-10-11 and 2026-10-26 and left no row: a draft refused by the
  check raises `FabricationError` before the insert
  (`jsa/outreach.py`, `draft()`), and ADR 0010 measured 2 of 9 drafts
  passing.
- From the code: `applications.referral_contact_id` exists in
  `jsa/resources/schema.sql` but nothing in `jsa/` reads or writes it
  (grep, 2026-12-04). Contacts can be added on the job page
  (`POST /job/{id}/contact`, `jsa/web/routes_job.py`) and from the CLI
  (`jsa contact add`), but only per job, never per company.
- Outside evidence: Burks, Cowgill, Hoffman and Housman, "The Value of
  Hiring through Employee Referrals", Quarterly Journal of Economics
  130(2), 2015, pp. 805-839 (personnel data from nine large firms in call
  centers, trucking and high tech). Its abstract reports that referred
  applicants are more likely to be hired than non-referred ones with
  similar skill characteristics. Read 2026-12-04 via the abstract
  listing at https://ideas.repec.org/a/oup/qjecon/v130y2015i2p805-839.html
  (search summary of the abstract; the full paper was not read). It
  speaks to hiring, not to interview invitations, and to large employers
  in three industries; the plan's own measure, `--by referral` on the
  owner's data, is what decides whether this works here.

## Done when
- Phase 1: the job page of a saved, ready or applied job has a "Referred
  by" choice among contacts at that company (or none); choosing writes
  `applications.referral_contact_id` and only that column; Pipeline cards
  show "referred" when set; `jsa outcomes --by referral` prints groups
  "referred" and "cold". Tests for each pass; full suite passes.
- Phase 2: a Companies page section lists the owner's contacts per company
  with an add form (name, title, relationship; no LinkedIn URL needed) and,
  under each company, its saved and ready jobs as links; Today shows
  "You know someone at N companies in your queue" linking to that section
  (`/companies#contacts`), hidden when N is 0. Tests pass.
- Phase 3: a refused outreach draft leaves a trace the owner can see (count
  of refusals per contact on the job page), without storing refused text.
  Test: a mocked refusal increments the count; no `outreach` row is made.
- Before and after, from the tracker read only: contacts, applications
  with a referral, outreach rows, and interview rate by referral group.

## Steps
1. (Phase 1) Test first in `tests/test_job_outreach.py` (existing; it
   already tests `POST /job/{id}/contact` and drafting): posting a contact
   id to a new `POST /job/{job_id}/referral` sets
   `applications.referral_contact_id`; a contact at another company or an
   archived contact is refused; an empty value clears it; a job with no
   `applications` row is refused with a message (saved jobs get their row
   in `jsa/approvals.py`, the `INSERT INTO applications ... 'saved'`);
   no `status`, `approvals` or event row changes. Then add the route in
   `jsa/web/routes_job.py` beside `add_contact` (the job page already
   loads this company's unarchived contacts into `contacts`, same file
   around the "Outreach (ADR 0010)" comment) and the select in
   `jsa/web/templates/job.html`, beside the contacts list.
2. (Phase 1) Test first in `tests/test_outcomes.py`: `_group(con, o,
   "referral")` returns "referred" when `referral_contact_id` is set,
   else "cold"; `cli.cmd_outcomes(Namespace(by="referral"))` returns 0.
   Add "referral" to `GROUPINGS` in `jsa/outcomes.py`, a branch in
   `_group()` modelled on the existing `"via"` branch (one SELECT on
   `applications`), and "referral" to the `--by` choices of the
   `outcomes` parser in `jsa/cli.py` (the list beside `"via"`). The
   existing `MIN_FOR_RATE = 10` rule stays: groups under 10 show counts
   only.
3. (Phase 1) Pipeline card shows "referred" when set: add
   `a.referral_contact_id` to the card query in `pipeline()` in
   `jsa/web/routes_pipeline.py` and a label in
   `jsa/web/templates/pipeline.html`. Test the rendered text with one
   referred and one cold fictional application.
4. (Phase 2) A "People you know" section (`id="contacts"`) on
   `jsa/web/templates/companies.html` (today it holds an education table
   and "Job boards read while applying"; served by `companies_page()` in
   `jsa/web/routes_companies.py`). Per company with at least one
   unarchived contact: the contacts, and the company's saved and ready
   jobs as links. Plus an add form posting to a new
   `POST /companies/contact` that calls the existing
   `outreach.add_contact` with the chosen `company_id` and the same
   name and relationship checks as `POST /job/{id}/contact`. Tests:
   adding a contact here makes it appear on a job page at that company;
   an empty name or unknown relationship is refused.
5. (Phase 2) Today line in `jsa/web/routes_today.py` (`today_page()`):
   count of distinct companies with a saved or ready application and at
   least one unarchived contact, linking to `/companies#contacts`; no line
   when 0. Test with a fictional fixture: 0 shows nothing, 2 shows "2
   companies". The Pipeline page has no company filter today
   (`pipeline()` takes only `msg`, `bad`, `saved_sort`), so this plan
   links to the Companies section instead of adding one.
6. (Phase 3) Record refusals per the owner's storage choice (Owner
   decisions). Test first: with `outreach.attempts` mocked so `draft()`
   raises `FabricationError`, the contact's refusal count goes up by 1
   and no `outreach` row is inserted; then show the count on the job page
   next to the draft button. The refused text is never stored.
7. Each phase: CHANGELOG line, a dated note on ADR 0004, full suite,
   `tools/scan_secrets.py`.

## Out of scope
- Sending anything, or a "send" or "mark sent" path beyond what ADR 0004
  already has.
- Reading LinkedIn or any refused site to find contacts; importing
  contacts from anywhere. The owner types each one.
- Changing an application's status, or writing `decided_by='human'`.
- Any change to the outreach check's strictness (ADR 0010) or any paid
  call to measure its pass rate; that would be a separate plan.
- Contact names, titles or companies in the repo, tests or commits:
  fixtures are fictional.

## Paid model calls
None. Phases 1 to 3 add no model calls. Drafting a message stays the
existing job-page button, paid per press as today and outside this plan.

## Owner decisions
Answered by the owner on 2026-12-04 ("greenlight project warm paths"):
- All three phases approved together, built in the order written
  (phase 1, then 2, then 3).
- Phase 3 storage: the recommendation, (a) one integer column on
  `contacts` (`refused_drafts`), added through `migrate()`.
- Contacts at queue companies: not answered; it does not change the
  build, only which phase pays off first.

Questions as proposed:
- Does the owner have contacts at any of the 29 companies in the queue?
  If none, phase 1's `--by referral` will show only "cold" for a while and
  phase 2 matters more than phase 1; the order may flip.
- Phase 3 storage. Checked 2026-12-04: the `model_calls` table
  (`jsa/resources/schema.sql`) has no job or contact column, only time,
  purpose and model, so the log cannot be tied to a contact; that option
  is out. The choice is (a) one integer column on `contacts`, e.g.
  `refused_drafts INTEGER NOT NULL DEFAULT 0`, added by the existing
  `migrate()` in `jsa/db.py`, which already runs `ALTER TABLE ... ADD
  COLUMN` for new schema columns; or (b) a new table of (contact, job,
  time) rows, which also says which job each refusal was for. Or (c)
  drop phase 3. Recommendation: (a), the smallest change that answers
  "how often does this contact's draft get refused".
- Approve phase by phase or all three at once.

## Risks and undo
- Other people's names live in the owner's tracker (allowed by ADR 0004,
  never in the repo); the scan and fictional fixtures guard the repo.
- The US results are untouched: no change to discovery, scoring or
  drafting. Phase 1 writes one existing, unused column.
- Undo: each phase is its own commit on its own branch; revert it. The
  referral column can be cleared with the same select.

## Refinement log
- 2026-12-04: started from IDEAS.md candidate "Warm paths to a referral";
  baseline counts taken read-only; code paths checked by grep. Not yet
  done: source the referral-rate lead, confirm Pipeline filter support,
  check `companies.html` structure, size phase 3 storage.
- 2026-12-04 (pass 1): re-took the baseline read-only (unchanged: 0
  contacts, 0 outreach rows, 0 referrals; 40 saved, 13 ready, 22
  applied; outreach calls 35 and 24). Verified every named file, route
  and function exists. Replaced the unsourced "interviewed more often"
  lead with the Burks et al. 2015 QJE abstract, which says hired, not
  interviewed. Found no company filter on Pipeline, so phase 2's Today
  link now goes to a new Companies section. Found `model_calls` has no
  contact column, so phase 3 storage narrowed to a column, a table or
  dropping it, with a recommendation. Steps now name the exact queries
  and the `"via"` branch to copy. Readiness bar met: set to proposed.
  Night-shift notes read this run (application-trackers,
  simplify-autofill); neither bears on this plan; kept for the next
  IDEAS.md refresh.

## Build notes
Built 2026-12-04 by the builder on `plan/warm-paths` from 504b992, one
commit per phase: 2f142ed (phase 1), 1f2e734 (phase 2), b8c3a17 (phase 3).

Steps done:
1. `POST /job/{id}/referral` (`jsa/web/routes_job.py`) and a "Referred
   by" select in `job.html`, beside the contacts. It writes only
   `applications.referral_contact_id`. Refused: another company's contact,
   an archived one, a non-number, a job with no application row ("Save
   this job first"). An empty choice clears it. Tests:
   `tests/test_job_outreach.py` TestReferredBy.
2. `"referral"` in `outcomes.GROUPINGS`, a `_group()` branch (one SELECT
   on `applications`), the `--by` choice in `jsa/cli.py`. Tests:
   `tests/test_outcomes.py` (`_group` referred/cold, `cmd_outcomes(by=
   "referral")` returns 0, `jsa outcomes --by referral` parses).
3. Pipeline cards: `a.referral_contact_id` in the card query, a
   "referred" flag. Test: TestReferredOnPipelineCards.
4. "People you know" (`id="contacts"`) on Companies and
   `POST /companies/contact`. Tests: `tests/test_warm_paths.py`
   TestPeopleYouKnow.
5. Today's line via `known_in_queue()` (`routes_companies.py`). Tests:
   TestTodayLine (0 shows nothing; 2 shows "2 companies"; a contact
   outside the queue or archived doesn't count).
6. `contacts.refused_drafts INTEGER NOT NULL DEFAULT 0` via `migrate()`;
   `outreach.draft()` counts a refusal (`count_refusal`) and re-raises;
   the job page and `jsa outreach-draft` commit it; the job page shows
   "N drafts refused". Tests: `tests/test_refused_drafts.py` (model
   mocked, `llm.complete` asserted never called; no outreach row; the
   refused text searched for in every table).
7. CHANGELOG lines and a dated note on ADR 0004 per phase.

Deviations (small, inside the goal):
- "Referred by" is offered at drafting too (saved, drafting, ready,
  applied); later stages show "Referred by X" without the choice. The
  route accepts any saved application.
- The Companies add form offers companies with an open application or a
  contact, not every company in the tracker, and no aggregator feed
  (30 on the owner's tracker; 33 before feeds were left out).
- The refusal checks moved into a helper `_checked()` in `outreach.py` so
  one `except` counts every `FabricationError` after drafting; the checks
  themselves are unchanged. A draft over the length limit
  (`OutreachError`) is not counted as a refusal.
- `tests/test_form_limits.py` lists the two new POST routes; README's
  test count is now "about 2,250" (its 5% check failed at 2,220).

Measured, owner's tracker read only (before = after; nothing here wrote
to it): 0 contacts, 0 applications with a referral, 0 outreach rows; 40
saved and 13 ready across 29 companies, 0 of them with a contact.
`jsa outcomes --by referral` on a copy: one group, cold, 28 applications,
7 heard back, 0 reached an interview stage, 0 offers (no rate: the
grouping shows a rate only from 10 per group, and "referred" has none).
`db.upgrade` on a copy added `contacts.refused_drafts` and nothing else.

Tests: full suite 2,258 run, OK (29 skipped); 2,260 OK (29 skipped)
after the review follow-ups; new modules clean under
`PYTHONWARNINGS=always::ResourceWarning`; `tools/scan_secrets.py` clean.
Golden pages (`tests/golden_pages.py`, 25 pages) byte-identical before and
after; its fixture has no contacts, and Companies is not in that set.

Visual check: the session checked 2026-12-04, on a tracker copy with a
fictional contact: Companies "People you know" and its add form, the job
page "Referred by" select and saving it, the Pipeline "referred" flag and
the Today line, at narrow width, light and dark, with no console errors.
The "N drafts refused" note is covered by tests only: triggering it for
real needs a paid call.

Review follow-ups (2026-12-04, after the review passed):
- `str.isdigit()` accepted "²", which `int()` refuses: a crafted POST to
  `/job/{id}/referral` or `/companies/contact` was a 500. Both use
  `isdecimal()` now and give the usual refusal. Tests post "²".
- The Companies add form's company select started on an aggregator feed.
  Feeds (companies named "(aggregator) ...") are left out; real employers
  only, by name. Test: an aggregator company is not offered.
