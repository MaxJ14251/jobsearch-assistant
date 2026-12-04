# Plan: Reason codes on every Deny
Status: rejected: not worth it at today's rate (1 rejection since 2026-10-02); the owner, 2026-12-04
Refinement passes: 1
Proposed: 2026-12-04
Approved:

## Goal
When the owner denies a draft from the extension's panel, they can pick the
same optional kind of problem (fabrication, wrong bullets, missing section,
formatting, weak content, wrong summary) that the review page and
`jsa reject --reason` already offer. All three places where a person
rejects a draft then record a code the same way, so the deferred
`jsa feedback-report` (ADR 0024: wait for 30 coded rejections) can ever
have data.

## Why
Measured 2026-12-04 from the tracker, read only, counts only:
- 16 rejections, all by the owner, all on documents, all with free text;
  0 with a reason code. 15 of 16 were made before reason codes existed
  (ADR 0024, 2026-10-02); 1 came after (2026-10-30) and has no code.
- 0 rejections so far came from the extension panel ("Denied from the
  extension's panel." default text: 0 rows), but the panel's Approve/Deny
  (added 2026-11-03) is the path where the owner reads drafts on the job's
  own page.

Checked in the code 2026-12-04:
- `approvals.reject(con, id, feedback, reject_reason=None)` validates a code
  against `approvals.REJECT_REASONS` (`jsa/approvals.py`).
- Review page: `<select name="reason">` in `jsa/web/templates/review.html`,
  posted to `/reject` in `jsa/web/routes_review.py`. Sends a code.
- CLI: `jsa reject --reason` with `choices=approvals.REJECT_REASONS`
  (`jsa/cli.py`). Sends a code.
- Extension: `/ext/decide` in `jsa/web/routes_ext.py` already accepts a
  `reason` form field and passes it on, but `decide()` in
  `extension/background.js` never sets it, and `draftCard()` /
  `denyDraft()` in `extension/content.js` offer only a free-text box. So
  the panel is the one path that can never record a code.

## Done when
- `tests/test_ext_decide.py` has a test that a Deny with `reason=formatting`
  stores `approvals.reason = 'formatting'`, and one that an unknown code is
  refused with "Nothing decided" and nothing is written.
- `/ext/review` returns the list of codes (from `approvals.REJECT_REASONS`,
  not a copy in the extension), and a test checks it.
- `extension/test/background.test.mjs` checks, with its existing `worker()`
  harness (background.js run in `vm` with `fetch` stood in for), that
  `decide` posts `reason` trimmed to at most 40 characters, and an empty
  `reason` when none was picked.
- `tests/test_ext_decide.py`'s source checks still pass: `type: "decide"`
  appears exactly twice in `content.js`, `denyDraft` is still called only
  from its definition and its Deny button, and `window.confirm` still comes
  before the message.
- The panel's deny card shows an optional "Kind of problem" select with a
  "none" first option; Deny still works with none picked
  (`test_deny_without_a_reason_still_says_where_it_came_from` still passes).
- `tests/test_reject_reasons.py` still passes (no code reaches a prompt).
- Full suite and `node --test extension/test/*.test.mjs` pass; owner
  checklist written for one real Greenhouse, Lever or Ashby page with a
  waiting draft: the select shows, Deny with a code picked, then the review
  page or `jsa outcomes`-style read shows 1 more coded rejection. Stop
  before any Submit.
- Before/after number: coded rejections in the tracker, 0 of 16 today.

## Steps
1. Test first, server side: in `tests/test_ext_decide.py` add the two
   reason tests above, and one that `/ext/review` includes
   `"reasons": [...]` equal to `list(approvals.REJECT_REASONS)`.
2. In `jsa/web/routes_ext.py`, add `"reasons": list(approvals.REJECT_REASONS)`
   to the `ext_review` answer. `ext_decide` needs no change (it already
   passes `reason or None`); confirm the unknown-code test passes through
   the existing `ApprovalError` branch.
3. Test first, extension: in `extension/test/background.test.mjs`, a test
   using the file's `worker()` harness that sends a `decide` message with
   `reason: "formatting"` and one with none, and checks the posted form body
   has `reason=formatting` and `reason=` respectively. (No `decide` test
   exists in that file today; the only `decide` checks are the source-text
   tests in `tests/test_ext_decide.py`, class at line ~125.)
4. In `extension/background.js` `decide()`, add
   `form.set("reason", String(message.reason || "").slice(0, 40));`.
5. In `extension/content.js`, `draftCard()` adds a `<select>` built from
   the review answer's `reasons` (label: code with `_` as a space; first
   option empty, "Kind of problem (optional)"), with an `aria-label`;
   `denyDraft()` sends its value as `reason`. Pass `reasons` from
   `loadDrafts` into `draftCard`. Keep the select out of the `reason`
   CSS class's free-text meaning only if it renders badly; reuse it
   otherwise. Change `denyDraft(w, label, reasonBox, holder)` to also take
   the select, keeping the one call from the Deny button (the source test
   counts exactly two `denyDraft(` occurrences). If `answer.reasons` is
   missing (older server), render no select and send no `reason`.
   `content.js` card building has no Node test today; rely on the source
   tests plus the owner checklist.
6. CHANGELOG line under Unreleased; a dated note on ADR 0024 saying all
   three rejection paths now take a code, with the 0 of 16 baseline.

## Out of scope
- Assigning a code automatically, or classifying the existing 16
  free-text rejections (ADR 0011 refused this).
- Making the code required.
- Building `jsa feedback-report` (ADR 0024 defers it to 30 coded).
- Any change to approve, to stages, or to what the panel fills.
- Putting a code or feedback into any prompt.

## Paid model calls
None.

## Owner decisions
- Is this worth building at today's rate? 1 rejection since 2026-10-02;
  at that rate 30 coded rejections is years away. The case for it is
  consistency across the three paths and that it is small (about a day).
  Brainstormer's recommendation: approve only if you expect to deny drafts
  from the panel; it is about a day and touches nothing risky. Otherwise
  reject it, which frees the next idea in IDEAS.md ("Fresh first": 23 of
  28 applications went out more than 30 days after posting), though that
  one is meant to wait for the weekly apply plan's `--by age` numbers.

## Risks and undo
- Extension and server out of step: an older extension sends no `reason`,
  which the server already treats as none. A newer extension against an
  older server gets no `reasons` list: the select must not render then.
- No change to the owner's tracker schema (`approvals.reason` exists).
- Undo: revert the commit; no data migration.

## Refinement log
- 2026-12-04: created from IDEAS.md item 5 ("rejection reasons actually
  recorded"). Found which path skips the code: the extension panel's Deny.
  Baseline measured: 0 of 16 rejections coded, 15 of 16 predate codes.
- 2026-12-04 (pass 1): checked every named piece exists:
  `approvals.reject` and `REJECT_REASONS` (jsa/approvals.py:93-117, unknown
  code raises before anything is written), `ext_review`/`ext_decide`
  (jsa/web/routes_ext.py:420-462, `reason` already passed on),
  `decide()` (extension/background.js:159, no `reason` set),
  `loadDrafts`/`draftCard`/`denyDraft` (extension/content.js:968-1020),
  `test_deny_without_a_reason_still_says_where_it_came_from`, and
  tests/test_reject_reasons.py. Corrected step 3: background.test.mjs has
  no decide test yet, but its `worker()` harness can host one. Added the
  source-text tests in test_ext_decide.py to Done when, and the
  older-server case to step 5. Re-measured the baseline read-only: still
  0 of 16 coded, 1 since 2026-10-02. No competitor claims to source.
  Added a recommendation to the owner decision. Read two night-shift notes
  (2026-12-04 application trackers, Simplify autofill), unchanged since
  IDEAS.md's last refresh, which already ranked or dropped their ideas;
  neither bears on this plan. Set proposed.
