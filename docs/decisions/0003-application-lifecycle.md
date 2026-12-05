# ADR 0003 — Application lifecycle and the approval surface

Status: accepted
Date: 2026-09-15
Decided by: /software-design-council, chaired during the "application lifecycle
and approval CLI" goal.

## Context

`jsa/approvals.py` has been complete and tested since Goal 03 — `queue()`,
`pending()`, `approve()`, `reject()`, `is_approved()`, `record_event()`, 19
tests. The four commands Goal 03 specified were never built, so approval was
reachable only through the web UI, and **no code path created an
`applications` row at all**. The tracker — deliverable 2 of the original brief
— had never held a single application.

### What the evidence already settled

Two of the five questions turned out to be answered in the code, and the
answers are better than the guesses:

- **The web UI does not duplicate the approval logic.** `web.py::do_approve`
  calls `approvals.approve(con, approval_id)` and `do_reject` calls
  `approvals.reject(...)`. There is already exactly one path to
  `decided_by='human'` — `approvals._decide()`. The CLI joins that path rather
  than creating a second one.
- **`applications.job_id` is `NOT NULL UNIQUE`.** One application per job is
  a database constraint, not a convention. Saving the same job twice cannot
  produce a duplicate.

Also relevant: `_decide()` already refuses to re-decide an approval that is
not pending, and `reject()` already refuses empty feedback. The library was
built for this; only the surface was missing.

## Decisions

### 1. An application is created explicitly, by `jsa save`

Not implicitly on first tailor.

The status vocabulary in the schema already models this — `saved`
("discovered and kept") precedes `drafting` precedes `ready`. Auto-creating
an application whenever someone drafts a speculative resume would fill
`v_pipeline` with roles that were never pursued, and the pipeline view is the
tracker's whole point.

**Consequence, accepted:** `jsa tailor` will refuse to run on a job with no
application and tell the reader to run `jsa save <job_id>` first. That is one
extra command. The alternative — a tracker whose contents mean "I once ran a
command" rather than "I am pursuing this" — is worse.

### 2. `documents.job_id` is authoritative. `applications.resume_doc_id` is a cache

The schema already says so, in a comment above the column: *"Denormalized for
fast dashboard sorting; kept in sync by the app layer."*

That phrase is also a warning. "Kept in sync by the app layer" is how two
copies of a fact drift apart, and this project has already paid for that twice
(the seniority vocabulary versus the schema CHECK; three rival copies of the
personal-data scan).

So:

- The **document** is the record. `documents.job_id` is the real link.
- `applications.resume_doc_id` / `cover_doc_id` point at the **current**
  document of that kind, for dashboard sorting. They are derived.
- Exactly one function may set them, and a test asserts the invariant: when
  `applications.resume_doc_id` is set, that document's `job_id` must equal the
  application's `job_id`. A pointer that crosses jobs is corruption, not a
  quirk.

**Can a job have documents with no application?** The schema permits it —
`documents.job_id` references `jobs`, not `applications`. In practice decision
1 prevents it, because tailoring requires a saved application. The permissive
schema is left alone: tightening it would buy nothing and break the ability to
keep a document whose application was withdrawn.

### 3. A tailored resume is approved as `subject_type='document'`

Not `'application'`. Approval is **per document version**: re-rendering after
a rejection creates a new document and a new pending approval, and never
inherits the old decision. `_decide()` already enforces the second half by
refusing to re-decide a settled approval.

`idx_approvals_one_pending` is `(subject_type, subject_id) WHERE decision =
'pending'`, so one pending decision per document falls out of the index.

**`subject_type='application'` is deliberately unused.** It remains in the
CHECK constraint for a future "approve this application as a whole" step if
one is ever wanted. A later session should not assume it means something
today.

### 4. `jsa applied` records reality, and does not require an approval

`applications.status='applied'`, `applications.applied_at`, plus an
`application_events` row with `actor='human'`.

It does **not** refuse when no approved document exists. This looks like a
hole in the approval gate and is not, because the two things protect different
parties:

> The approval gate exists to stop **the agent** acting autonomously. It does
> not exist to stop **the human** doing what they choose.

A person may legitimately apply with a resume this tool never generated, or
one they edited by hand afterwards. The tracker's job is to be accurate about
what happened. Refusing to record a fact the human is reporting would make the
tracker wrong, and a tracker that argues with reality gets abandoned.

It **warns** when no approved document exists, and the event note records that
the submission had no approved document behind it — so the trail stays honest
without becoming an obstacle.

`jsa applied` on a job with no application row is an error, not a silent
create. Reporting a submission for something never saved means one of the two
is a mistake, and guessing which would be wrong.

### 5. One path to `decided_by='human'`, locked mechanically

Already true; now guarded. A test asserts that `approvals.py` is the only
module in `jsa/` containing the string `decided_by`, so a future contributor
adding a convenient shortcut breaks the build rather than the guarantee.

### 6. The dashboard shows documents; it does not add a second path to anything

Added when the dashboard learned to show documents (2026-09-17). It follows
decisions 1-5 rather than adding new ones:

- **Tailor** runs `jsa.drafting.draft_document`, the function `jsa tailor`
  now calls. Pressing the button is the explicit request for a new version, so
  it passes `force=True`. It queues an approval and decides nothing.
- **Save** calls `approvals.save_application`, as `jsa save` does.
- **Approve/Reject** call `approvals.approve` / `approvals.reject`, as before.
  A test puts two identical trackers through `jsa approve` and the dashboard
  and requires the resulting rows to match.
- **Downloads** serve a path from `documents` only after resolving it and
  confirming it is a `.docx` inside `output/` (`jsa.review.safe_document_path`).
  A row pointing at `.env` or the profile gets the same 404 as a missing row.
  The traversal tests were run against an unguarded route first: 7 of 8 failed.

Loopback binding is not enough on its own, because the browser that holds the
dashboard also visits other sites:

- Requests must name a loopback host. This stops DNS rebinding, where a hostile
  domain resolves to 127.0.0.1 and reads responses as same-origin.
- Every form carries a per-process token. Any page can make the browser POST
  to 127.0.0.1; it cannot read the token, so it cannot forge an approval.
- Templates autoescape unconditionally. `select_autoescape(["html"])` keys on
  the template name, and these are named `base`, `job`... so escaping had been
  off since the dashboard was written, and a job description from a
  third-party board rendered as live HTML. On a page that holds the form token
  that would have been an approval forgery, so it is fixed and tested here.

The review queue re-runs the ADR 0005 added-words check on what the document
actually says and shows each line beside its profile source. Documents drafted
before that check existed are where it matters.

### Note, 2026-12-04: follow-ups offered, never set (plan follow-up-answers)

Measured 2026-12-03 and re-read 2026-12-04 (owner's tracker, read only):
22 applications at `applied`, 31 to 61 days since applying; 8 had a
follow-up date, all overdue (38 days on average); 14 had none and showed only
"quiet"; 1 application had ever been marked `ghosted`. Today counted 8
follow-ups due while Pipeline flagged 22.

Decided by the owner on 2026-12-04:
- The job page offers a filled-in follow-up ("follow up if no reply", due
  `approvals.FOLLOW_UP_DAYS` = 7 days after applying) while an application
  is at `applied` with no next action. "I applied" itself still sets nothing.
- An overdue or quiet `applied` card on Pipeline offers three presses: "I
  followed up" ("follow up again if no reply") and "keep waiting" ("check for
  a reply"), both due 7 days from the press through `set_next_action`, and
  "mark ghosted", the stage form's own `set_stage` move. "I followed up"
  records no application event: an intention is not an event (as
  `set_next_action` says), and the quiet count is left as it was.
- Today shows "due" and "gone quiet" as two numbers. Quiet counts sent
  applications only (applied and later), not saved or ready jobs, which
  are not waiting on a reply: on 2026-12-04 that was 8 due and 14 quiet.
  Counting every live stage would have read 61 (40 saved, 7 ready, 14
  applied); review caught it before merge.

Each is a hidden-field post to the existing `/job/{id}/next` or
`/job/{id}/stage`; no new caller of `set_next_action` or `set_stage`. To be
re-read two weeks after the build: dated and overdue, quiet, ghosted.

## Consequences

- The tracker holds real applications for the first time.
- Both surfaces (CLI and web) reach a decision through `approvals._decide()`.
- `jsa tailor`, when built, must call `require_application()` and must set the
  denormalized document pointers through the single function named in
  decision 2.

## Note, 2026-12-04: the weekly apply plan

Built from `docs/plans/2026-12-04-weekly-apply-plan.md` (phases 1, 2 and 4;
the owner's decisions are recorded there). Measured before, from the
tracker read-only (counts only): 28 applications, none since 2026-11-02;
13 `ready` and 40 `saved`; `due_items` listed 69.

- Today shows this local week's applications (Monday start), days since
  the last one, and the owner's weekly target from `settings.weekly_target`.
  No target is written for the owner; 0 hides it.
- Saved and ready jobs quiet for `QUIET_DAYS` (21) since their last
  activity, else since saved, are listed on Today with three presses. Same
  threshold as `due_items`, which also skips a job until its
  `applications.snoozed_until`. "Keep" writes only that column: no event,
  no stage, no `last_activity_at`, because keeping a job is not progress
  on it. "Withdraw" goes through `/job/{id}/stage` and `set_stage` as every
  other move does. On a copy: 26 listed on open postings (5 shown), 21 on
  closed postings counted.
- `jsa outcomes --by age` groups by the posting's age when applied (posting
  date, else the day found; a stand-in date after the application counts as
  not recorded). On the tracker: up to 7 days 2, 8 to 30 days 6, over 30
  days 18, not recorded 2; only "over 30" reaches `MIN_FOR_RATE`. The
  plan's estimate (2 / 3 / 23) was a separate count; this is what
  `jsa outcomes` counts.
- The daily run's first report of each local week carries last week's
  applications sent, replies heard and median posting age.
