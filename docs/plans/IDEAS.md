# Ideas backlog (brainstormer)

Ranked, best first. One line each: the idea, the evidence, the size.
Counts come from the owner's tracker, read only, on the date shown. Nothing
here is approved; the top idea becomes the next plan when none is in hand.
Competitor research has not been done yet: no idea below claims a
competitor gap until a refinement pass sources one.

Refreshed 2026-12-03 (no plans rejected yet).

1. **Feed health across runs**: stop retrying a rate-limited feed every run, say which feeds are stale and for how long, and don't call the whole daily run failed for a known limit. Evidence: the last 10 of 14 daily runs are marked failed, all by `discover`; 13 of 56 feeds fail each run (all 12 Workday boards, plus The Muse); no new Workday posting since 2026-11-15. Small to medium. Plan: `2026-12-03-feed-health.md`.
2. **Follow-up dates that exist**: 22 applications sit at `applied`, on average 39 days since applying; only 8 have a follow-up date, and all 8 are past due. Suggest a follow-up date when an application is marked applied, and a "no reply after N days: mark ghosted?" prompt the owner answers (never moved automatically). Small.
3. **Closed postings in the queue**: 22 saved or ready applications point at a posting the tool has seen close; 13 `ready` applications have waited 37 days on average. Flag them on Review with a one-press withdraw the owner chooses. Small.
4. **Rejection reasons actually recorded**: 16 rejected approvals, none with a reason code, although ADR 0024 added reason codes. Find out why (UI friction or a path that skips it) before proposing a change. Small; needs a look at the Review page first.
5. **Apply while a posting is fresh**: applications went out on average 62 days after the posting's date (posted date, or discovery date when missing; coverage of `posted_at` not yet checked). A "new this week" lane or badge. Medium; check the measure first.
6. **Outreach that leaves a trace**: 59 outreach model calls recorded, but 0 outreach rows and 0 contacts in the tracker. Find out whether drafts are discarded, archived elsewhere, or never saved. Small investigation first.
7. **French pay text for Canada**: the Canada pack does not read French pay text yet (CHANGELOG, Unreleased). Medium; needs real French postings from allowed boards to measure.
