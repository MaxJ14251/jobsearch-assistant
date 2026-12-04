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
- **By the owner's local day** (Pacific, as `jsa usage` counts):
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
   one `jsa usage` shows: `ledger.on_day`, the same counter, no second one.
   `JSA_DAILY_CALL_CAP` in .env changes the number; only the owner edits
   .env.
2. **Checked before every attempt.** `llm.complete` asks the recorder's
   `admit()` before each HTTP request. Calls this process has sent but not
   yet recorded count too, so two threads at 19 can't both go. The call that
   would go over is not made and raises `CallCapReached`, a clear error that
   every caller already reports as a failed model call (`jsa tailor` prints
   it and exits 2; Turbo stores it on the item; the dashboard shows it).
3. **Nothing half-made is marked complete.** A draft commits only at its
   end, so a refused call leaves no document and no approval. The cover
   letter no longer falls back to composed sentences when the cap stops it
   (it still does when a call fails): that stand-in was recorded as a
   finished letter. What finished before the cap, such as a resume drafted
   before its letter, stays.
4. **A fallback model gets room for its reply**: at least
   `FALLBACK_MIN_TOKENS = 4000`. Tokens are paid as used, so the room costs
   nothing unless the reply needs it.
5. **A cut-off reply is a counted failure, never a draft.** A reply whose
   stop reason is `length`, or that used every token it was allowed, is
   recorded `ok = 0, error_kind = 'truncated'` and raises
   `ResponseTruncated`; it isn't re-rolled. A tailor reply that parses but
   holds no bullet list is refused too (it used to become a draft of the
   profile's bullets, unchanged).

## Consequences

- `jsa usage` ends with "Today: N of 20 model calls", the number the exec
  checks before each `jsa tailor`.
- A full Turbo day (20 jobs, about 4 calls each) no longer fits under the
  default; the queue's later items fail with the cap's message until the
  next day, or until the owner raises `JSA_DAILY_CALL_CAP`.
- Two processes at once (the dashboard and a command) each see the other's
  recorded calls, not its in-flight ones: at most one call over per
  process at the edge.
- With no tracker (a fresh clone before `jsa init`) there is nothing to
  count, and nothing is capped, as nothing is recorded.
