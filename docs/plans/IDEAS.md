# Ideas backlog (brainstormer)

Ranked, best first. One line each: the idea, the evidence, the size.
Counts come from the owner's tracker, read only, on the date shown. Nothing
here is approved; the top idea not yet planned becomes the next plan when
none is in hand. Competitor claims are only leads until a refinement pass
sources them from a public page.

Refreshed 2026-12-03 (no plans rejected yet; one night-shift note read).

1. **Feed health across runs**: approved 2026-12-03, waiting for the builder. Plan: `2026-12-03-feed-health.md`.
2. **Follow-ups you answer in one press**: 22 applications sit at `applied` (31 to 61 days since applying, 39 on average), none has moved since; 8 have a follow-up date, all overdue by 38 days on average; the other 14 show only a "quiet" flag. The CLI suggests a follow-up after `jsa applied`, but the dashboard's "I applied" does not, and answering an overdue or quiet card means opening a form and typing. Offer a prefilled follow-up after "I applied", and on overdue or quiet cards buttons the owner presses: "I followed up (next in 7 days)", "keep waiting 7 days", "mark ghosted". Today's "Follow-ups due" counts only the 8 dated ones. Small. Plan: `2026-12-03-follow-up-answers.md`.
3. **Rejection reasons actually recorded**: 16 rejected approvals, all 16 with free-text feedback, none with a reason code (column `approvals.reason`, ADR 0024). Find which rejection path skips the code before proposing a change. Small.
4. **Outreach that leaves a trace**: 59 outreach model calls recorded, 0 outreach rows, 0 contacts. Find out whether drafts are discarded or never saved. Small investigation first.
5. **Closed postings in the queue**: 20 `saved` and 2 `ready` applications point at a posting the tool saw close (about 23 days ago on average). Pipeline already flags closed postings (`posting_flag`); what is left is a one-press "withdraw" the owner chooses, or a filter. Small; lower than before because the flag exists.
6. **Apply while a posting is fresh**: applications went out on average 62 days after the posting's date (posted date, or discovery date when missing; `posted_at` coverage not yet checked). A "new this week" lane or badge. Medium; check the measure first.
7. **Workday share before any Workday fill** (from night-shift note 2026-12-04-simplify-autofill.md): 4 of 53 open-queue applications and 7 of 86 overall are on Workday boards. Too few today to justify a large Workday autofill; revisit if the share grows. Large if ever built.
8. **French pay text for Canada**: the Canada pack does not read French pay text yet (CHANGELOG, Unreleased). Medium; needs real French postings from allowed boards to measure.

Considered and dropped this refresh:
- "Can the extension fill this?" badge (from night-shift note 2026-12-04-simplify-autofill.md): the apply session on Pipeline already counts which ready jobs are by hand (`by_hand`), and Pipeline says the extension covers Greenhouse, Lever and Ashby. Parity already.
- "Say so on a form it can't read" (same note): the extension already says "Nothing to fill here." (`extension/content.js`). Already exists.
- The note's competitor complaints (Simplify speed, Workday brittleness, field mapping) were search summaries only, not read pages; no plan relies on them.
