# ADR 0038 — A daily cap on model calls, checked before each one

Status: accepted 2026-12-03 (the owner's decision; built on `fix/call-cap`)
Date: 2026-12-03
Relates to: ADR 0026 (Turbo's daily limit of 20 jobs), ADR 0034 (Suggest's
20 presses a day), plan 26 (the model-call ledger), `docs/exec-budget.md`
(the exec's nightly budget, off until this is merged).

## Context

CLAUDE.md and the exec's budget say the app caps model calls at 20 a day.
On 2026-11-17 22 calls went out on one day. Measured on 2026-12-03 from the
owner's tracker, read-only (`model_calls`, counts only):

- **By UTC day, 2026-11-17: 22 calls** (11 tailor, 11 letter; 19 ok, 2 on a
  fallback model).
- **By the owner's local day** (the machine's local zone, as `jsa usage` counts):
  **17 on 2026-11-16** (an evening run of 6 resumes and 11 letters) and
  **5 on 2026-11-17** (two `tailor` operations in the morning).
- **The 21st and 22nd UTC calls were inside one operation**: one tailor
  draft whose first attempt timed out and whose second went to the fallback
  model. The 18th to 20th were the other (two 503s, then the fallback).
- **Both fallback replies stopped at exactly 1,200 of 1,200 tokens**, the
  limit `tailor` set. Neither operation left a document. Across the ledger,
  every fallback reply from that model that reached its limit did so
  exactly (2 tailor, 2 suggest at 900, 1 outreach-shorten at 600); the
  first model's longest tailor reply is 829 tokens.
- **Nothing enforced a call cap at all.** The 20s in the code were Turbo's
  jobs a day (ADR 0026) and Suggest's presses a day (ADR 0034). 8 of the 18
  local days with any calls had more than 20; the busiest had 124.

## Decision (the owner, 2026-12-03)

1. **One cap on model calls per local calendar day**: 20 by default
   (`ledger.DAILY_CALL_CAP`), every purpose, every HTTP attempt (retries,
   fallbacks and probes count, as the ledger counts them). The day is the
   one `jsa usage` shows, counted from the same `model_calls` rows, no
   second counter. `JSA_DAILY_CALL_CAP` in .env changes the number; only
   the owner edits .env.
2. **Checked before every attempt.** `llm.complete` asks the recorder's
   `admit()` before each HTTP request. Calls this process has sent but not
   yet recorded count too, so two threads at 19 can't both go. The call that
   would go over is not made and raises `CallCapReached`. Where it shows:
   `jsa tailor`, `jsa answers`, `jsa prep`, `jsa outreach` and the other
   commands print it and exit 2; the dashboard's Tailor, Answers, Prep and
   Outreach buttons show it as a message; Turbo stores it on the failed
   item; the extension's Suggest panel shows it as "No suggestions", and
   its resume button says "not drafted" with it; enrichment lists it per
   posting it skipped.
3. **Nothing half-made is kept at the cap.** A draft commits only at its
   end, so a refused call leaves no document and no approval. Where a
   failed call has a composed fallback, the cap does not use it, because
   no call failed: the cover letter, the written application answers
   (the stored set stays as it was, not archived) and a Suggest press (no
   stand-in options, and the press isn't used up) stop with the cap's
   message instead. What finished before the cap, such as a resume drafted
   before its letter, stays.
4. **A fallback model gets room for its reply**: at least
   `FALLBACK_MIN_TOKENS = 4000`. Tokens are paid as used, so the room costs
   nothing unless the reply needs it.
5. **A cut-off reply is a counted failure, never a silent draft.** A reply
   whose stop reason is `length`, or that used every token it was allowed,
   is recorded `ok = 0, error_kind = 'truncated'` and raises
   `ResponseTruncated`; it isn't re-rolled. A tailor reply that parses but
   holds no usable bullets (no list, an empty one, or none with both an id
   and text) is refused too: it used to become a draft of the profile's
   bullets, unchanged. **A cut-off cover-letter reply is different, and
   left for the owner to decide:** like any failed letter call, it still
   ends in the composed letter of ADR 0007, built from the profile's own
   sentences and labelled as such on the review page and by `jsa tailor`
   ("the model call failed (ResponseTruncated)"). It is a draft, but never
   an unlabelled one. The same holds for written answers and Suggest
   options, whose composed fallbacks are labelled the same way.
6. **The cap fails closed** (review, 2026-12-03). The check reads today's
   count itself and refuses the call when the read fails for any reason
   but an older tracker with no `model_calls` table (that is 0): a locked
   tracker used to read as 0 calls, and the call went. When a call was
   sent but its row can't be written (the tracker locked for writes), a
   warning says so, and this process keeps counting that call against
   today's cap. `jsa usage` says "Today: unknown of 20" when it can't read
   the count, never 0.

## Consequences

- `jsa usage` ends with "Today: N of 20 model calls", the number the exec
  checks before each `jsa tailor`.
- A full Turbo day (20 jobs, about 4 calls each) no longer fits under the
  default; the queue's later items fail with the cap's message until the
  next day, or until the owner raises `JSA_DAILY_CALL_CAP`.
- Two processes at once (the dashboard and a command) each see the other's
  recorded calls, not its in-flight or unrecorded ones: at most one call
  over per process at the edge.
- A tracker locked for longer than the check's wait (5 s) refuses calls
  until it is free; nothing is lost.
- The extension's resume button records its press (`ext_drafts`, 10 a day)
  before drafting, so a press refused by the cap still uses one of those.
- With no tracker (a fresh clone before `jsa init`) there is nothing to
  count, and nothing is capped, as nothing is recorded.
