# ADR 0040 — More than one country in one tracker

Status: accepted 2026-12-06 (the owner approved the plan
`docs/plans/2026-12-06-country-switch.md`, every recommendation)
Date: 2026-12-06
Relates to: ADR 0036 (country packs: one home country), ADR 0037 (Canada),
ADR 0001 (the pay floor), ADR 0034 (suggested answers).

## Context

A profile has one home country (ADR 0036). The owner, at home in the US,
asked for a switch on Matches: "if you click on the country it only will
show listings from that specific country to minimize listing bloat". Two
things stood in the way. Discovery threw every Canadian posting away for a
US profile (scored 0 as outside the US), and `countries.using()` swapped one
process-wide country, so a request working in Canada would flip units and
labels in every other thread of the web app.

## Decision

1. **The opt-in.** `job_search_preferences.also_countries: [CA]`, written by
   the owner in their own profile. Unset or empty, nothing anywhere changes:
   discovery, scores, pages and counts are as before (pinned below).
2. **`using()` is per thread** (a `ContextVar` that `active()` reads first).
   `activate()` stays process-wide and is still called only where the live
   profile is loaded.
3. **A posting's country** is decided by `jsa/where.py` and stored in
   `jobs.country` ("US", "CA", "CA US", or NULL for unknown). Each pack
   claims a location on its own terms (`CLAIM_SIGNAL`, its towns, Canada's
   `LARGE_CITIES` and province names, the US's weak bare "CA"); a source that
   searches one country decides only when nothing else does; an employer's
   board never decides. The column is filled on every upsert, by the upgrade
   of an older tracker, and again by `jsa rescore`.
4. **A posting in a followed country alone** (Canada for a US profile) is
   read in that country's pack: pay in its currency (a bare "$" is CAD, a
   stated USD stays USD), its title in its language. It is not rejected as
   abroad; with no home there, its location part is neutral (0.5) on site
   and the remote rule when remote (owner's decision 3). CAD is never
   compared with the floor or ranked, and the reason says so. Its copies
   fold among themselves (a ` @CA` mark on `dedup_key`, kept by the upgrade's
   re-key, removed by a rescore without the opt-in), so a US card never
   turns into a Canadian one.
5. **Views.** `?country=CA` lists cards with any copy in Canada; the home
   view (bare, or `?country=US`) lists every card but Canada-only ones.
   Postings in both countries are in both views, scored by US rules
   (decision 4); postings nobody can place stay in the US view (decision 2).
   Today, Pipeline, the morning summary and `jsa matches` count the home
   view. The choice lives in the query string only (decision 5).
6. **Work authorization.** A job in another country alone asks that
   country's question and answers only from the profile's key for it
   (`authorized_to_work_ca`); the home `work_authorization` and
   `needs_visa_sponsorship` never answer it, with or without the opt-in, and
   the extension is never sent `authorized_to_work_us` for it.

## Measured (2026-12-06)

On copies of the owner's tracker (2,919 postings), rescored three ways:
main's code, this branch with the profile as it is, and this branch with
the opt-in given in code (never written into the profile).

| Check | Result |
|---|---|
| Scores, reasons or pay readings changed, main vs this branch, no opt-in | 0 of 2,919 |
| `dedup_key` changed, same | 0 |
| Postings decided US / both / Canada / unknown | 2,646 / 4 / 1 / 268 |
| Changed by the opt-in | 1 (the one Canada-only posting: 0.386 to 0.433, its pay unchanged) |

The 9 "<US town>, CA" postings, the 4 "Ontario - Remote" and "Remote - CA"
are decided US or unknown, as the plan's hand reading found; "Ontario, CAN"
is the one Canadian. The 25 golden pages are byte-identical to main's with
no opt-in, and `tests/fixtures/country_switch_before.json` pins what main
stored for a fictional board mixing US and Canadian postings.

## Consequences

- Undo: remove `also_countries` from the profile. Canadian cards stay in
  the tracker, out of the US view; the next rescore unmarks their groups.
- A deviation from the plan's rule for bare towns: besides the 42 town
  names on Canada's map, `LARGE_CITIES` holds seven large cities inside a
  metro the map names once (Mississauga, Brampton and five more, plus "Quebec City" and "Sudbury"), because bare
  "Mississauga" was one of the measured board shapes.

## Note, 2026-12-08

The United Kingdom is the third pack (ADR 0041), built without changing
this design: a profile may follow GB as it follows CA. Its
aggregator sources (Adzuna, Reed) search near the profile's home, so a
profile that only follows the UK skips them and reads the UK's employer
boards.

## Note, 2026-12-13

Ireland can be followed as the UK is (`also_countries: [IE]`, ADR 0043).
Its employer list switches on only the boards with at least a quarter of
their postings in Ireland, because following a country reads whole boards
and their postings elsewhere land in the home view. Measured on a copy of
the owner's tracker with `also_countries: [CA, GB, IE]`: 0 rows changed
(the tracker has no Irish postings).

## Note, 2026-12-13 (Germany)

Germany can be followed the same way (`also_countries: [DE]`, ADR 0044),
with the same quarter rule for its boards. On a copy of the owner's tracker,
10 postings ("Frankfurt", "Stuttgart", "Düsseldorf") are decided DE instead
of unknown. With `also_countries: [CA, GB, DE]` only those 10 move to the
German view, and nothing else changes.

## Note, 2026-12-13 (the Netherlands)

The Netherlands can be followed the same way (`also_countries: [NL]`, ADR
0045), with the same quarter rule for its boards. On a copy of the owner's
tracker, "The Hague" is decided NL instead of unknown, and "Delft, NL" NL
instead of CA. With `also_countries: [CA, GB, NL]` only those 2 move to the
Dutch view, and nothing else changes.

## Note, 2026-12-14 (Australia)

Australia can be followed the same way (`also_countries: [AU]`, ADR 0046),
with the same quarter rule for its boards. On a copy of the owner's tracker
no posting is decided AU, with or without `also_countries: [CA, GB, AU]`, and
nothing changes.
