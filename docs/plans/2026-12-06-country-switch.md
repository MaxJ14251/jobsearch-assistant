# Plan: Country switch (US / Canada) on the dashboard
Status: built on plan/country-switch (dccc260), review fixes included
Refinement passes: 1
Proposed: 2026-12-06
Approved: 2026-12-06 (all three phases; the owner took every recommendation in "Owner decisions")

Written at the owner's direct request in chat on 2026-12-06, while
`2026-12-04-years-on-every-card.md` is also `proposed`; that plan is left
as it is. The owner's words: "if you click on the country it only will
show listings from that specific country to minimize listing bloat".

## Goal
A US / Canada switch at the top of Matches. On US (or with no switch
pressed) the owner sees exactly the list they see today. On Canada they
see only postings located in Canada, across the whole country (their home
is in the US, so there is no radius), with pay in the currency the posting
states. Turbo follows the same switch. Today, Pipeline, the daily summary
and `jsa matches` keep counting the US view, so none of the owner's US
numbers move.

Getting Canadian listings in at all is part of the work: today discovery
throws every Canadian posting away for a US profile (it scores 0 as
"outside the US"), and the owner's tracker follows none of the 22 Canadian
employer boards. Both are covered, behind one opt-in the owner writes in
their own profile. With the opt-in absent, nothing anywhere changes.

## Why
Measured 2026-12-06. Tracker read only
(`sqlite3.connect("file:jobsearch.db?mode=ro", uri=True)`); boards read
with public GETs at the polite delay, no tracker access, no writes. Counts
and categories only.

**The tracker today.** 2,919 postings (1,874 open), 1,599 cards in
`v_new_matches`. 459 stored reasons say a posting is outside the working
country (rescored rows; discovery never stores the ones it drops).
Postings whose location names Canada: 5. Of those, 1 is Canada only and 4
also name the US (one also names a third country). 0 of the 22 Canadian
employers (`jsa/resources/companies_ca.yaml`) are in the tracker's
`companies` table, by slug or by name; the US list has no slug in common
with them.

**Deciding a posting's country is the hard part.** A first, naive rule
(a pack "claims" a location when its home signal matches or its places
data places a town, and it is not abroad) put 18 tracker postings in
Canada. Read one by one, only 5 are:

| Shape | Postings | Truth |
|---|---|---|
| "<US town>, CA": the Canada pack places a Canadian town of the same name | 9 | California |
| "Ontario - Remote" (the text names California, a US employer) | 4 | ambiguous: Ontario, California |
| "Remote - CA" | 1 | California |
| "Ontario, CAN" | 1 | Canada |
| Canada plus the US in one field ("Edmonton-Alberta-Canada; York-Pennsylvania-United States of America", and a four-country list) | 4 | both |

The same check on the 22 Canadian boards' live postings found more traps
the other way: bare towns the Canada pack places that are abroad (a
French and a Northern Irish city sharing a name with a small Canadian
municipality, 1 each), and bare Canadian cities the US pack does not place
at all ("Mississauga", "Calgary": US scoring keeps them today as
unplaced). "CA" alone is California to one posting and Canada to the next
(ADR 0037 already leaves it out of the Canada pack's "City, ST").

**What the boards hold (2026-12-06).** Strict rule (Canadian signal, US
pack places nothing):

| Boards | Answered | Postings | Canada only | Canada and US | Canada only, title matches a target | Canada only, remote | Kept today by US scoring | Fetch time |
|---|---|---|---|---|---|---|---|---|
| The 22 Canadian (`companies_ca.yaml`) | 22 / 22 | 737 | 341 | 75 | 69 | 209 | 15 | 28.3-28.8 s |
| The 36 US Greenhouse/Lever/Ashby boards already followed | 36 / 36 | 9,245 | up to 80 | 52 | 18 | 57 | 4 | 58.7 s |

"Kept today" are bare Canadian towns the US pack cannot place: a few
Canadian postings already slip into the US list, and the switch should
put them where they belong. "Up to 80": the strict rule still counts the
"Ontario - Remote" shape, so the real figure is lower.
"Title matches" uses the owner's own target and fallback titles
(`scoring.title_score` at 0.5 or more, no title rejection), so about 70 to
90 Canadian postings would be worth a card.

**The daily run.** The last five runs took 3 min 56 s to 5 min 19 s
(`daily_runs`, ids 13-17; the latest 3 min 58 s over 45 feeds). The 22
Canadian boards: 13 Ashby, 6 Greenhouse, 3 Lever, **no Workday**, so they
add nothing to the Workday rate limit (`sources.WORKDAY_NOT_REACHED`; 12
Workday sources in the tracker; the last two runs met it) and
about 30 seconds of fetching (one request each, 1 s polite delay).

**Where the code assumes one country** (read 2026-12-06):
- `jsa/countries/__init__.py`: `activate()` sets a process-wide `_active`;
  `using()` swaps that same global and puts it back. The web app reloads
  the profile on every request (`create_app.profile()` calls
  `config.load_profile`, which calls `countries.activate`), and runs sync
  routes on a thread pool. The setup page also runs discovery in a thread
  of the web process (`jsa/setup.py` `Discovery`). A `using("CA")` in one
  thread would flip units, labels and the map in every other thread.
- `jsa/discover.py` `discover()`: reads pay with `salary.extract` under the
  working pack (a bare "$" is USD in a US profile), scores with
  `scoring.score_job`, and drops anything under `min_score` (0.35).
  `scoring.score_job` rejects `is_non_us(location)` with score 0, and
  `scoring.location_score` scores distance from the US home.
  `discover.rescore()` re-reads pay and re-scores every stored posting the
  same way.
- `salary.from_row()` already treats a figure in another currency as
  unknown pay: never compared with the floor, never rewarded in ranking.
- `jsa/answers.py` `fact_answers()` asks the working pack's
  `AUTH_QUESTION` and answers from `work_authorization`;
  `jsa/web/routes_ext.py` sends the extension `authorized_to_work_us` from
  the working pack's `AUTHORIZED_KEY`. On a Canadian posting in a US
  profile both would answer the US question with the US answer, and the
  extension recognises "legally entitled" questions (ADR 0037 second pass).
- Every reader of `v_new_matches`: `jsa/web/__init__.py` `new_rows()`
  (Matches and Turbo, through `match_filters()`), `routes_today.py`
  `today_page()` (the strong count and top list), `routes_pipeline.py`
  `pipeline()` (the strong count), `daily.py` `summarize()` (the morning
  summary), `cli.py` `cmd_matches()`.
- `mapview` and `basemap` draw with the working pack (projection, outline,
  ground tiles); `routes_matches.matches()` draws the local map only when
  there is a home.
- `config.companies_path()` / `load_sources()`: the owner runs a clone, so
  the employer list in use is the tracked `jsa/resources/companies.yaml`,
  the public US starter list. Adding Canadian employers there would change
  it for every US user.

## Done when
Phase 1 (the switch, with the opt-in):
- Full suite passes; `tests/test_country_baseline.py` and the 25 golden
  pages (`tests/test_golden_pages.py`) are byte-identical; the extension
  tests pass if `extension/` was touched (it should not be).
- New tests pass: the country decision on every shape in the table above
  plus the board traps; `using()` in one thread leaves another thread's
  `active()` alone; discovery and rescore with no opt-in keep and score
  exactly as before on a fixture board mixing US and Canadian postings;
  with the opt-in, the Canadian postings are kept, read in CAD, never
  compared with the floor; `/?country=CA` lists only Canadian cards and
  `/` and `/?country=US` list the same cards as before; Today's and
  Pipeline's strong counts do not include Canada-only cards; a
  Canada-only job's prepared answers ask Canada's question and answer it
  only from the profile's Canada key, and the extension is not sent
  `authorized_to_work_us` for it.
- On a copy of the tracker (`JSA_DB=<copy>`), with the owner's profile as
  it is (no opt-in): `jsa rescore` changes 0 scores, reasons or pay
  readings. With the opt-in given in code to a measurement script (never
  written into the profile): only postings decided Canada-only change;
  their number is recorded in the ADR. Before: 1 such posting by hand
  (above).
- In the browser pane (`preview_start`), on a scratch home with the
  example profile plus the opt-in and a few fictional Canadian postings:
  Matches at 375 px and desktop width, light and dark, switch on US and on
  Canada, no console errors.

Phase 2 (the Canadian boards): `jsa verify --country CA` lists 22 lines
and touches no tracker; on a scratch home, one `jsa discover` with the
opt-in reads the 22 boards in about 30 s more than without; with no opt-in
it reads exactly today's list. Then the owner's own run (checklist below)
shows a Canada count above 0 on Matches.

Phase 3 (Canada's map, Today's line, remembering the choice): the Canada
view draws Canada's national map; Today shows a "Canada: N strong" line
that links to `/?country=CA`; the golden pages are still identical with
no opt-in.

## Steps

### Phase 1: the switch (the owner's ask, on boards already followed)

1. **`using()` per thread.** In `jsa/countries/__init__.py`, keep
   `activate()` process-wide and make `using()` set a
   `contextvars.ContextVar` override that `active()` checks first. Test
   first (`tests/test_countries_thread.py`): a thread inside
   `using("CA")` while the main thread reads `active().CODE == "US"`.
   This makes the later steps safe in the web process and in the setup
   page's discovery thread. The package keeps no other `jsa` imports
   (ADR 0036).

2. **A posting's country.** New `posting_countries(location, source_kind)`
   in `jsa/places.py` (or a small `jsa/where.py`), returning a set of
   codes, empty when unknown. Tests first, from the measured shapes (real
   place names are fine; no tracker rows, no employers):
   - The US claims a location its pack places or its home signal names;
     a bare "CA" ("Remote - CA", "<town>, CA") is the US.
   - Canada claims it only on an explicit sign: "Canada"/"CAN", a province
     name or a province code after a comma, or a bare town that is one of
     Canada's larger cities (the 42 basemap city names, 50,000 people or
     more, ADR 0037) and that neither pack lists as abroad. A province
     name that is also a US town the US pack resolves ("Ontario") with
     nothing else Canadian is unknown.
   - Both claim it: both ("Remote (United States | Canada)", the
     Edmonton/York shape, the four-country list).
   - Neither: the source's country if it has one
     (`countries.country_of_source`: USAJOBS and The Muse are US);
     otherwise unknown. An employer board belongs to no country (ADR 0036
     decision 5), so it never decides.
   Pack-explicit: it runs each pack under `countries.using()` (safe after
   step 1) and caches by location string.

3. **Store it.** A nullable `jobs.country` column (text: "US", "CA",
   "CA US", or NULL for unknown) in `jsa/resources/schema.sql` and
   `db.migrate()`, filled at discovery (the `discover()` payload) and by a
   `db.backfill_country(con)` that `discover.rescore()` calls, as
   `db.backfill_degree()` is. Test: a fresh and an upgraded tracker both
   have it; backfill fills it from `location` alone. No network.

4. **The opt-in.** `job_search_preferences.also_countries: [CA]` in the
   profile, read by `config.Preferences.from_profile` (default empty; an
   unknown code is a plain `ConfigError`, as `country` is; the home
   country in the list is ignored). One commented line in
   `jsa/resources/master_profile.example.yaml`. The owner writes it in
   their own profile; no agent edits the profile. With it empty, steps 5
   to 9 change nothing (tests pin that).

5. **Discovery and rescore keep Canadian postings fairly.** In
   `discover.discover()` and `discover.rescore()`, when the opt-in names a
   country and a posting is decided that country only:
   - pay is read under that pack (`with countries.using("CA")`), so a bare
     "$" is CAD and an explicit "USD" stays USD (ADR 0037 decision 5);
   - `scoring.score_job` gets an optional `country` argument: the
     outside-the-US rejection is skipped; the location part is the
     remote rule for a remote posting and a fixed value otherwise (owner
     decision 3), with a reason worded from that pack's `IN_TEXT` (no
     distance: there is no home there); the title is read with that pack's
     `title_in_english` (French Lightspeed titles, ADR 0037); the floor is
     not compared (`salary.from_row` already returns None for CAD).
   Everything else (title rules, years, keywords, degree) is unchanged.
   Tests in `tests/test_canada.py` style, fictional postings.

6. **The filter.** `match_filters()` in `jsa/web/__init__.py` takes a
   `country` argument. With no opt-in: no clause at all. With the opt-in:
   "US" (or absent) keeps every card except Canada-only ones; "CA" keeps
   cards with any copy in Canada (a folded group counts if any copy is,
   as `_copies` treats the radius). `routes_matches.matches()` and
   `routes_turbo.turbo_page()` read `country` from the query string;
   `here` already carries it into Save and Not-for-me links.

7. **The Canada view.** In `routes_matches.matches()`, on `country=CA`:
   no radius and no home box (as "anywhere"), no distance on cards, the
   labels from `countries.get("CA")` (`IN_TEXT`, `REMOTE_LABEL`), and in
   place of the map one sentence saying Canada's map comes in phase 3.
   Units and the active pack stay the profile's: nothing in a request
   calls `activate()`. Pay shows as stored ("... CAD" when not the working
   currency, `salary._money`).

8. **The switch.** In `jsa/web/templates/matches.html`, above the filter
   form: two links, "US" and "Canada" (names from each pack's `NAME`),
   the current one marked `aria-current`, each with a count of cards.
   Shown only with the opt-in. At phone width it takes its own line above
   the filters. `tests/test_web.py`: present with the opt-in, absent
   without.

9. **US counts stay US.** With the opt-in, the same "not Canada-only"
   clause in `routes_today.today_page()`, `routes_pipeline.pipeline()`,
   `daily.summarize()` and `cli.cmd_matches()`. Tests in
   `tests/test_today.py` and `tests/test_matches_cmd.py`.

10. **Work authorization.** For a posting decided a country other than
    the profile's home, `answers.fact_answers()` asks that pack's
    `AUTH_QUESTION` and answers only from the profile's key for that
    country (`authorized_to_work_ca`) when it is set; otherwise "Not
    decided in your profile for Canada" (source "undecided"), and the
    sponsorship answer the same way (the profile's
    `needs_visa_sponsorship` is about the home country). In
    `routes_ext.py`, `authorized_to_work_us` is not sent for such a job;
    the profile's Canada key is sent only when set. Tests in
    `tests/test_answers.py` and `tests/test_ext.py`. No page or card says
    or implies the owner can work in Canada.

11. **Measure and record.** On a copy of the tracker: the rescore checks
    under "Done when"; a dated ADR 0040 ("more than one country in one
    tracker"), a dated note on ADR 0036 (one home country, plus optional
    "also" countries), a CHANGELOG line.

### Phase 2: the Canadian boards for an existing US tracker

12. **Read the opted-in country's list as well.** `config.load_sources()`
    (or `discover.discover()`) also reads each opted-in pack's employer
    list: the pack's `SEED_COMPANIES` in a clone, a copy seeded into
    `HOME/config/` in an installed copy (as `seed_companies()` does).
    Entries already present (same kind and board) are not doubled. The
    US list is never edited. Test with a scratch `JSA_HOME`.
13. **`jsa verify --country CA`**: probes only that list (read-only
    GETs, no tracker); `--write` records into that list, as today.
14. **The owner's checklist** (the owner runs it; no agent writes to the
    real tracker): add `also_countries: [CA]` to the profile;
    `jsa verify --country CA` (expect 22 lines, about 30 s); `jsa backup`;
    `jsa discover` (or wait for the 7:00 run); open `/?country=CA`. Report
    back: the Canada count, the run's duration from Today's banner, any
    failed feed. To stop: remove the line; the next run reads only the US
    list, and Canadian cards stay in the tracker but out of the US view.

### Phase 3: Canada's map, Today's line, remembering the choice

15. **Canada's map** in the Canada view: `mapview.build(drawn, None, None)`
    inside `countries.using("CA")` in the request (safe after step 1), so
    the national Canada map and outline (ADR 0037) draw with dots. No
    local map (no home in Canada).
16. **Today**: one line, "Canada: N strong matches", linking to
    `/?country=CA`, only with the opt-in.
17. **Remembering the choice** (owner decision 5): if wanted, a cookie set
    by pressing the switch, read when Matches has no `country` parameter.
18. **Pipeline**: a small "Canada" tag on cards of Canada-only jobs; no
    filter there.

## Out of scope
- Changing the profile's home country, or calling `activate()` anywhere
  but `config.load_profile`.
- Any nationwide Canadian source: Job Bank stays refused (ADR 0020, 0037),
  The Muse stays left out for Canada. No LinkedIn, Indeed, Glassdoor or
  ycombinator.com.
- Editing `jsa/resources/companies.yaml` (the public US list) or the
  owner's profile, `.env` or the budget file.
- Running `jsa discover`, `jsa daily`, `jsa rescore` or `jsa inbox`
  against the real tracker: copies and scratch homes only.
- A Canadian pay floor, currency conversion, or comparing CAD with the
  USD floor.
- Any wording that says or implies the owner can work in Canada; any
  answer not taken from the profile.
- More than US and Canada in the switch; French page wording.
- Moving any application's stage, or anything that sends.

## Paid model calls
None. Building, testing and measuring use no model. (Drafting a resume for
a Canadian posting later is the owner's usual per-job choice and is not
part of this plan.)

## Owner decisions
1. **Where the opt-in lives.** (a) `also_countries: [CA]` in the profile,
   which the owner writes; (b) a setting on the dashboard stored in the
   tracker. Recommend (a): discovery runs from the command line and the
   7:00 task, which read the profile, not the dashboard, and the opt-in
   also changes what discovery keeps.
2. **Postings with no country** (288 today: 260 unplaced, mostly bare
   "Remote" or a town neither pack finds, and 28 empty). (a) US view only,
   as today; (b) both views; (c) a third "Unknown" choice. Recommend (a):
   the US view stays exactly today's, and the Canada view shows only
   postings that say Canada.
3. **How a Canadian on-site posting ranks**, with no home in Canada. (a) A
   neutral location part (0.5, like a posting whose place is not stated is
   0.4 today), so title, keywords and pay decide; (b) as a remote posting;
   (c) by real distance from the US home (near-border commutes). Recommend
   (a), and the Canada view lists by score as Matches does.
4. **Postings in both countries** (4 in the tracker, 75 on the Canadian
   boards today). Recommend: in both views, scored as today (US rules),
   since the owner can take the US side.
5. **Remembering the switch.** (a) Query string only: every bare visit is
   the US view; (b) a cookie that remembers the last choice. Recommend (a)
   in phase 1 (US results never change by surprise), (b) only if the owner
   asks after using it.
6. **The Canada-only postings already in the US list** (1 in the tracker
   by hand; of the boards' current postings, 15 on the Canadian boards and 4 on the US
   boards would be kept by today's US rules). With the opt-in they leave
   the US view for the Canada view. Recommend yes: that is the "less
   bloat" asked for. With the opt-in off, nothing moves.
7. **Phase 2's boards**: all 22 (ADR 0037's list, re-checked today: 22 of
   22 answer) or a subset. Recommend all 22: none is Workday, and together
   they cost about 30 seconds a run.
8. **Work authorization in Canada.** The profile has no Canada answers
   today, so every Canadian form's authorization and sponsorship questions
   will say "not decided in your profile" and be left for the owner, unless
   the owner adds `authorized_to_work_ca` (and, if built, a Canada
   sponsorship key) to the profile. Recommend leaving them unset until the
   owner chooses to apply in Canada.

## Risks and undo
- **The owner's US results.** Everything is behind the opt-in; with it
  absent the US baseline and golden pages are pinned byte-identical, and a
  rescore of a tracker copy must change 0 rows. With it present, only
  Canada-only postings change, and that count is measured on a copy before
  the owner turns it on.
- **Wrong country.** The measured traps ("<town>, CA", "Remote - CA",
  "Ontario - Remote", bare towns shared with Europe) are tests. A mistake
  sends a posting to the other view, never out of the tracker; the switch
  shows counts so a drop is visible.
- **The thread-local `using()`.** It changes how a nested `activate()`
  inside `using()` behaves (the override wins). The full suite and the
  Canada tests catch a caller that relied on that; if one does, the
  builder stops and reports.
- **Pay.** A Canadian posting read in CAD is shown with "CAD" and never
  compared with the floor; one stating USD stays USD. The floor never
  enters a prompt (no prompts are touched).
- **The daily run** grows by about 30 s in phase 2 and adds no Workday
  request.
- **Undo.** Remove `also_countries` from the profile: discovery reads the
  US list only and the switch disappears; `jobs.country` is a nullable
  column nothing else reads. Code: revert the plan branch.

## Refinement log
- 2026-12-06 (pass 1): written at the owner's request. Measured the
  tracker read-only (country shapes, sources, run times) and the 22
  Canadian and 36 followed US Greenhouse/Lever/Ashby boards (public GETs,
  counts only); checked every function, route, template and test named
  above exists; found that discovery drops Canadian postings for a US
  profile and that `using()` is process-wide, and planned both; moved
  eight choices to Owner decisions. Set to proposed.

## Build notes (2026-12-06, builder)
Branch `plan/country-switch`, from main at aaa4f51. Full suite: 2,391 tests,
OK (29 skipped), no ResourceWarning; 2,323 before the build. The extension
is untouched, so its tests were not needed. `tools/scan_secrets.py` clean.

**Phase 1 (steps 1-11).** `using()` is a per-thread `ContextVar`
(`tests/test_countries_thread.py`). `jsa/where.py` decides a posting's
country (`tests/test_where.py`: every measured shape and the board traps).
`jobs.country` is added by `migrate()` and filled on upgrade, upsert and
rescore; `v_new_matches` carries it (`tests/test_country_column.py`).
`also_countries` is read by `Preferences` (`tests/test_also_countries.py`).
Discovery and rescore read a Canada-only posting in Canada's pack
(`tests/test_country_discover.py`, pinned against what main stored for a
fictional mixed board, `tests/fixtures/country_switch_before.json`). The
filter, the switch, the Canada view, Turbo and the home-view counts:
`tests/test_country_switch_web.py`. Work authorization:
`tests/test_answers.py`, `tests/test_ext.py`. ADR 0040, a note on ADR 0036,
CHANGELOG and README.
- Measured on three copies of the owner's tracker (never the tracker
  itself; the copies are now in the Recycle Bin): main's rescore against
  this branch's, with the profile as it is: 0 of 2,919 scores, reasons or
  pay readings changed, and 0 `dedup_key`s. Postings decided US 2,646,
  both 4, Canada 1, unknown 268. With the opt-in given in code: 1 changed,
  the one Canada-only posting (0.386 to 0.433, its pay unchanged).
- The 25 golden pages rendered from main's code and from this branch are
  byte-identical (compared after each web step and at the end).

**Phase 2 (steps 12-13).** `config.load_followed_sources()` adds a followed
country's list (the pack's file in a clone; `config/companies_ca.yaml`,
seeded once, in an installed copy). No board is read twice and the US list
is never written. `jsa verify --country CA` (`tests/test_followed_boards.py`).
Live, on a scratch home: `jsa verify --country CA` printed 22 lines, 22/22
answered, about 40 s while the suite was running, and created no tracker.
`jsa discover` with one US board took 2 s without the opt-in (1 feed) and
30 s with it (23 feeds, none failed; 88 Canada-only postings kept for the
example profile's titles, 64 of them with pay read in CAD).

**Phase 3 (steps 15, 16, 18).** The Canada view draws Canada's national
map and outline, with labels and scale in its own unit (read under
`using()`). Today shows "Canada: N strong matches", linking to
`/?country=CA`. Pipeline cards of Canada-only jobs carry a "Canada" tag.
All of it only with the opt-in; golden pages still identical. Step 17 (a
cookie) is not built: owner decision 5 chose the query string only, with
a cookie only if the owner asks after using it.

**Deviations, with reasons.**
- `LARGE_CITIES` holds the 42 map town names plus seven large cities inside
  a metro the map names once (Mississauga, Brampton, Markham, Vaughan,
  Burnaby, Gatineau, Longueuil) and "Quebec City", "Sudbury". Bare
  "Mississauga" was one of the measured board shapes, and the 42 alone left
  it unknown. A test pins that all 42 are in.
- A bare "CA" is a weak US sign: "Toronto, CA" (Canada's code on some
  boards) is Canada; "<town>, CA" and "Remote - CA" stay US.
- Copies decided Canada-only fold into their own card (` @CA` on
  `dedup_key`). Without it, a Canadian copy could become the best copy of a
  US card and change the US list. The upgrade's re-key keeps the mark; a
  rescore without the opt-in removes it.
- A Canada-only posting's pay reason reads "pays 95,000-115,000 CAD/yr
  (another currency: scored neutral, not compared with your floor)" rather
  than "pay not stated". Home postings' reasons are unchanged.
- Work authorization (step 10) applies to any posting decided in another
  country alone, with or without the opt-in, so a home answer is never
  given for a job somewhere else. 1 posting in the owner's tracker is
  affected.
- `daily.summarize()` takes the profile as an argument; the daily run
  passes the live one.
- The tests are in new files (`test_country_switch_web.py` and others)
  rather than spread over `test_web.py`, `test_today.py` and
  `test_matches_cmd.py`.
- Steps 6-10, 12-13, 15-16 and 18 went in one commit (637aaec), because they
  share the same route and template files.

**Review fixes (2026-12-06, after the reviewer's BLOCK and the preview
check).** Each with a failing test first, one commit each (e8add78 to
2bcbf02), and 34a736a: the full run showed the US baseline's pay pin
(`tests/test_country_baseline.py`) picking up the new "stated" flag, so it
is an attribute rather than a dataclass field and every stored or compared
reading is as before; and the README's test count (now about 2,400).
Full suite after the fixes and both re-reviews: 2,406 tests, OK (29 skipped), no
ResourceWarning; `tools/scan_secrets.py` clean.
- Canada's sign: "CAN" and a province code count only in capitals and only
  at the end of their part (the end, ",", ")", ";", "|", "/" or a postal
  code's first three characters). "Hybrid, on site", "Remote, on call",
  "Remote - can travel", "Remote (can be anywhere)" and "Remote (can
  relocate)" were Canada and lost the US work-authorization answer; they
  are now US or unknown (`tests/test_where.py`). A lower-case code after a
  small town ("Guelph, on") is no longer read as Canada.
  Re-review (83c5b6a): that rule had dropped "Toronto, ON (Remote)",
  "Toronto, ON - Hybrid", "Toronto, ON or Remote" and nine more common
  shapes to unknown. A paren, a dash or "or" after the code now ends it as
  well; all twelve are Canada again, "Toronto, ON or New York, NY" is both
  countries, and "Hybrid, ON site" and "Remote, ON call" stay not-Canada.
  Left as they are: "Remote, ON - call" is read as Canada (a capital code
  then a dash; not seen in the measured shapes), and "Toronto ON" (no
  comma) and "toronto, on" are unknown.
  Second re-review (dccc260): a hyphen straight after the code made
  hyphenated words Canada ("Hybrid, ON-SITE", "Remote, ON-SITE", "Remote,
  ON-site", "Hybrid, ON-site / Remote", "Field, ON-call", "Remote, CAN-do",
  "Remote - CAN-AM region"). A "-" now ends a code only after a space (a
  long dash, a paren and "or" as before); all seven are not Canada, and
  every shape from the round before still is. Accepted leftovers, spaced
  words after a capital code, still read as Canada: "Remote, ON - Call",
  "Hybrid, ON (site)", "Remote, ON or off-site", "Remote, PE - Teacher",
  "Remote, AB - testing", "Remote, NS (night shift)".
- A capital "US" beside a Canadian sign puts a posting in both countries:
  "US, Canada", "Canada, US", "US & Canada", "Remote: US, Canada", "North
  America (US, Canada)", "US or Canada". Alone it decides nothing new.
- Pay from a board's own field (Greenhouse, Ashby, Lever, Recruitee) with
  no currency, on a posting in one country, is in that country's currency,
  opt-in or not: a bare "$" on a Canada-only posting is CAD, never compared
  with the floor nor ranked on; a stated currency stays as stated
  (`tests/test_country_board_pay.py`). The text says so: "(no currency
  given: read as CAD, the posting is in Canada)". A rescore cannot correct
  rows stored before this (it does not keep whether the board stated the
  currency, and it never re-reads a field figure); the next discovery that
  keeps the posting rewrites its pay. Without the opt-in a Canada-only
  posting is still rejected as abroad, so it is not rewritten until the
  opt-in is on.
- Matches: the script returns before wiring the radius slider and the
  "anywhere" box when the view has neither (the Canada view threw a
  TypeError). Checked by running the rendered Canada script in Node with
  the elements absent. The four US Matches golden pages differ from main by
  exactly these three script lines; the other 21 are identical.
- `jsa verify --country US` (the home code) is the same as no flag, and
  never makes a `companies_us.yaml`.
- README: the degree line is back in the Canada paragraph.
- Kept as a recorded deviation, for the owner to hear: the work-authorization
  change applies without the opt-in (see above).
- Also for the owner to hear (reviewer's note): board pay with no currency on
  a Canada-only posting reads as CAD even without the opt-in. Without it
  such a posting is rejected as abroad anyway, so nothing in the US list
  changes.
- The preview server already running in the session serves templates from
  before these fixes, so the Canada page there still shows the old console
  error until it is restarted.

**Not verified here; left for the owner's machine.**
- The browser-pane check (Matches at 375 px and desktop, light and dark, on
  US and on Canada, console errors): `preview_start` was refused by the
  session's permission check. Instead the pages were rendered with the test
  client on the scratch home: `/`, `/?country=US`, `/?country=CA`,
  `/turbo?country=CA`, `/today` and `/pipeline` all returned 200, the switch
  showed both counts, and Canada's map was drawn.
- The preview check on a tracker copy: `JSA_DB=<copy> jsa rescore`, with the
  profile as it is, should report 0 score changes. This was measured above
  with a script; the command itself was not run.
- The owner's checklist (step 14), unchanged: add `also_countries: [CA]`
  under `job_search_preferences` in the profile; run `jsa verify --country
  CA` (expect 22 lines, about 30 s); `jsa backup`; `jsa discover` (or wait
  for the 7:00 run); open `/?country=CA`. Report back the Canada count, the
  run's duration from Today's banner, and any failed feed. To stop, remove
  the line; a `jsa rescore` then also unmarks Canada's card groups.
