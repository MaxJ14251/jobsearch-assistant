# Card honesty fixes: stray stack tag, thin posting, taken-down posting

Status: approved
Approved: 2026-12-14 (the owner, in chat: "do all of them")

## What and why

Three small things on the Matches and Turbo cards, no paid calls, no new
network calls:

1. **Stray "years_required" stack tag.** At least one card (a Baseten
   posting) shows `years_required` as a tech-stack tag. That is a field
   name leaking from enrichment data into the stack list. Find where the
   stack tags come from (`jsa/enrich.py` and what the card reads), stop
   field names from being shown or stored as stack tags, and count how
   many stored rows carry one (read-only count on the real tracker). If
   stored rows are affected, the display filter is enough; do not rewrite
   the owner's tracker.
2. **Thin posting on the match card.** `posting.thin` is already shown on
   drafts, prep and outreach (see `docs/plans/2026-12-13-competitor-gaps.md`).
   IDEAS.md measured 67 open scored matches under 1,000 characters (none
   among strong matches). Show the same thin-posting flag on Matches and
   Turbo cards, using the existing rule, with wording like "short posting:
   the score has little to go on". Reuse, don't add a second rule.
3. **Taken-down posting on the match card.** Closed postings already carry
   "posting taken down" on Pipeline (`posting_flag`). Show that flag on
   Matches and Turbo cards too, from the same data. No live re-check: the
   existing discover runs already mark postings closed.

## Limits

No paid model calls. No new requests to any job board. Tracker read-only
(counts only). No profile edits. Tests for each part; full suite green;
`tools/scan_secrets.py` clean. Commit locally on the branch; don't push or
merge.
