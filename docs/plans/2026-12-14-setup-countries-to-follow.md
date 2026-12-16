# Plan: "Countries to follow" in setup
Status: built on plan/setup-countries-to-follow (d6707de)
Refinement passes: 0
Proposed: 2026-12-14
Approved: 2026-12-14 (owner, by voice in the session: "yes")

Written by the session at the owner's request (2026-12-14: a new user
should be able to add countries without editing the profile by hand).

## Goal
The dashboard's setup page asks one more question: which other countries
to follow, with one tick box per country pack. The ticks are saved into
the draft profile as `job_search_preferences.also_countries`, the same key
a person can type by hand today (ADR 0040). Nothing else about setup
changes.

## Why
- Checked in the code, 2026-12-14: `also_countries` is read in
  `jsa/config.py` (`parse_also_countries`, line 328) and used by discovery
  (`jsa/discover.py:292`), the Matches country switch
  (`jsa/web/routes_matches.py:78`) and Today's "elsewhere" lines
  (`jsa/web/routes_today.py:203`). Nothing in `jsa/web/` or
  `jsa/web/templates/setup.html` writes it. The only way to set it is to
  edit the YAML, as the README describes (line 1388).
- Seven packs ship (US, CA, GB, IE, DE, NL, AU: `jsa/countries/__init__.py`),
  so a new user who does not read the README never sees six of them.

## Done when
- The setup form shows a "Countries to follow (besides your home country)"
  group: one checkbox per pack in `countries.codes()` except the home one,
  labelled with the pack's `NAME`, ticked for codes already in the draft.
- Saving writes `also_countries` as a list of codes into the draft through
  `setup.set_preferences`; no ticks writes an empty list (or removes the
  key), and the rest of the draft stays byte-identical (the existing
  set_preferences test pattern).
- `setup.validate` accepts only codes in `countries.codes()`, drops the
  home country, and rejects anything else with a field error; a test pins
  it (including a forged value in the POST).
- Setup still writes only the draft, never the live profile
  (`set_preferences` already refuses `config.PROFILE_PATH`; a test still
  holds).
- `jsa/resources/master_profile.example.yaml` and
  `profile/master_profile.example.yaml` gain a commented
  `# also_countries: [CA, GB]` line with one sentence on what it does.
- Checked in the browser pane at phone and desktop widths on a scratch
  home (`JSA_HOME`), never the real profile.
- Full suite passes; `tools/scan_secrets.py` clean; a CHANGELOG line.

## Steps
1. **Tests first** (`tests/test_setup_countries.py`, scratch `JSA_HOME`,
   fictional draft): form shows one box per non-home pack; ticks round-trip
   into the draft; unknown code rejected; home code dropped; the rest of
   the draft unchanged; the live profile untouched.
2. `jsa/setup.py`: `validate` reads the repeated `also_countries` form
   field; `set_preferences` already merges the key. Note the route builds
   `form` as a flat dict (`routes_setup.py:115`), so repeated checkboxes
   need `form.getlist("also_countries")`: change only that read.
3. `jsa/web/routes_setup.py` `setup_form_values`: pass the pack list and
   the draft's current codes. `setup.html`: a fieldset of checkboxes after
   "Other cities", labels from `countries.get(code).NAME`, set with
   autoescaped Jinja (no `|safe`).
4. Example profiles: the commented line. README: one sentence that setup
   can now set it.
5. CHANGELOG.

## Out of scope
- Changing the home country from setup.
- Any change to discovery, scoring or the country switch.
- Editing the owner's live profile (that is the owner's own call).

## Paid model calls
None.

## Owner decisions
None open.

## Risks and undo
- Writes only the draft profile in setup's existing path; the live profile
  is written only by the existing "adopt" step the person presses.
- Following more countries means discovery reads more employer boards;
  that is the existing behaviour of `also_countries`, unchanged here.
- Undo: remove the fieldset and the form read; no data migration.

## Refinement log
- 2026-12-14: drafted by the session (pass 0). Code read: `jsa/setup.py`
  (`set_preferences` line 82, `validate` line 111),
  `jsa/web/routes_setup.py`, `jsa/web/templates/setup.html`,
  `jsa/countries/__init__.py`, `jsa/config.py:328`.

## Build notes
- 2026-12-14, builder. Branched from `main` at bb2abb4 (the worktree
  started at c4e6c2d, before this plan was committed).
- Steps 1-3 (669a96b): `tests/test_setup_countries.py` (10 tests, written
  first: 5 failures and 5 errors before the code). `setup.validate` takes
  an optional `home_country` (the draft's own `country`, else the working
  one) and reads `also_countries` as a list or a single string; unknown
  codes are a field error, the home code is dropped, the saved list is in
  `countries.codes()` order, and no ticks saves `[]`. The route reads the
  boxes with `form.getlist`; `setup.html` has a fieldset after "Other
  cities", autoescaped, no `|safe`.
- Step 4-5 (09f2e4c): the example profile's commented line is now
  `# also_countries: [CA, GB]` with one sentence pointing at setup and the
  list of codes; README one sentence; CHANGELOG line.
- Deviations: (1) `profile/master_profile.example.yaml` is not in the repo
  (only `jsa/resources/master_profile.example.yaml` is tracked), so only
  that one changed. (2) The boxes are listed by country name, not code:
  the browser check showed "United Kingdom" (GB) between Germany and
  Ireland (52ecc60). (3) `tests/test_also_countries.py` pinned the old
  `[CA]` text of the example line; updated to the plan's `[CA, GB]`
  (d6707de).
- Browser check: a dashboard served from this worktree on a scratch
  `JSA_HOME` (port 8781, fictional values), never the real profile or
  tracker. Desktop width: six boxes shown, none ticked on a fresh draft.
  Ticking Canada and the United Kingdom with the example's stand-in city
  still there gave "Nothing was saved" and kept both ticks; with a
  fictional city, "Saved to the draft." and the draft held
  `also_countries: [CA, GB]`. Phone width (375 px), light and dark: the
  boxes wrap onto two lines, no sideways scroll.
- Full suite: 2,940 tests, OK (29 skipped). `tools/scan_secrets.py`: clean.
  README's "about 2,850 tests" is within the 5% the doc test allows.
- Left for the owner: nothing in this plan. The owner's live profile is
  untouched; following more countries there is still the owner's call.
