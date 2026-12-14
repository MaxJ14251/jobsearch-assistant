# Plan: your applications as a spreadsheet file (`jsa export`)
Status: drafting
Refinement passes: 0
Proposed: (the date it becomes proposed)
Approved: (left empty; only the owner's session fills it in)

From night-shift note 2026-12-14-data-export-ownership.md.

## Goal
The owner runs `jsa export` (or presses "Download as a spreadsheet" on
Pipeline) and gets one CSV file in `output/` that opens in any spreadsheet:
one row per application, with the company, the role, the country, the
stage, the dates saved, applied and last heard, the follow-up due date, how
it was sent, and what happened (applied, heard back, interview, offer;
closed or quiet). No profile text, no drafts, no contact names, no notes,
no pay floor. It only reads the tracker; it changes nothing.

## Why
- Checked in the code, 2026-12-14: no command or page writes the
  applications to a file a person can open without SQLite tools. `jsa
  backup` and `jsa restore` (`cmd_backup`, `jsa/cli.py:75`) copy the
  SQLite file; `jsa outcomes` (`cmd_outcomes`, `jsa/cli.py:1592`) prints a
  report to the terminal; a search of `jsa/cli.py`, `jsa/web/*.py` and the
  templates finds no CSV writer and no "export".
- The tracker holds 86 applications and 265 application events (read only,
  2026-12-14), so there is a real history to take out: to look at in a
  spreadsheet, to share a month of counts with a career coach, or to keep
  outside the tool.
- Competitors: the night-shift note found, by search summary only (no page
  opened), small trackers advertising "export" and "data stays on your
  device". Unverified; a lead, not evidence. To source or drop in a
  refinement pass. The plan does not rest on it: the gap is in our own code.

## Done when
- `jsa export` writes `output/applications-<date>.csv` and prints the path
  and the row count; the row count equals `SELECT COUNT(*) FROM
  applications` on the same database (archived rows included, with an
  "archived" column), checked by a test on a fictional database.
- A test proves the file holds none of: the profile's identity fields, the
  pay floor, `applications.notes`, contact names, draft text, inbox text.
  The column list is fixed in code and the test pins it.
- A test proves the tracker is unchanged afterwards (same row counts and
  the same `PRAGMA data_version` or file hash before and after).
- The file opens in a spreadsheet: UTF-8 with a BOM (so Excel reads
  accented company names), one header row, ISO dates (YYYY-MM-DD).
- Pipeline has a "Download as a spreadsheet" link that serves the same CSV
  (same function), checked by a route test and in the browser pane at
  phone and desktop widths.
- The full suite passes; `tools/scan_secrets.py` is clean; a CHANGELOG line.

## Steps
1. **Test first**: `tests/test_export.py` on a fictional database (the
   existing fixtures in `tests/` that build a tracker): rows equal
   applications, the fixed header, no private fields, tracker unchanged.
2. **`jsa/export.py`**: `rows(con) -> list[dict]` built from `applications`
   joined to `jobs` and `companies`, plus `outcomes.all_outcomes(con)`
   (`jsa/outcomes.py:141`, the `Outcome` fields at line 49) for the
   point reached, closed and quiet; `write(con, path)` with
   `csv.DictWriter`, `encoding="utf-8-sig"`. Columns (fixed): application
   id, job id, company, title, country, location, stage (`status`), saved,
   applied, last activity, next action due, applied via, reached
   (`point`), closed, quiet, archived, posting URL.
3. **CLI**: `p_exp = sub.add_parser("export", ...)` next to `outcomes` in
   `jsa/cli.py`, `cmd_export` opening the tracker read only and writing to
   `output/` (`--to <path>` optional). Prints "Nothing here changed
   anything." like `cmd_outcomes`.
4. **Pipeline link**: a GET route in `jsa/web/routes_pipeline.py` returning
   the CSV as a download (`Content-Disposition: attachment`), and one link
   on `jsa/web/templates/pipeline.html`. GET only; it writes no file on
   disk when served from the page.
5. CHANGELOG line; a dated note in the README's command list.

## Out of scope
- Importing a CSV back, or editing anything from the file.
- Profile, resume or letter text; contacts and outreach; inbox replies;
  model-call logs; any column not in the fixed list.
- Uploading or sending the file anywhere. It stays on the machine.
- A JSON or Excel format (CSV only).

## Paid model calls
None.

## Owner decisions
- The column list in step 2: is the posting URL and the location in or
  out? (Recommendation: in; both are public posting data, not the owner's.)
- Include `applications.notes`? (Recommendation: out by default; an
  `--with-notes` flag could come later if asked.)

## Risks and undo
- The file holds the owner's job history, so it must never land in the
  repo: `output/` is git-ignored (checked 2026-12-14, `.gitignore:47`).
  The route must not write into the repo tree outside `output/`.
- Read only: nothing changes the tracker, so nothing in US results can
  break. Undo: remove the command, the route and the link; no migration.

## Refinement log
- 2026-12-14: drafted (pass 0). Code read: `cmd_backup`, `cmd_outcomes`,
  `jsa/outcomes.py` (`Outcome`, `all_outcomes`), the `applications`
  columns, `.gitignore`. Counts read only: 86 applications, 265 events.
  To do next pass: source or drop the competitor lead; confirm the test
  fixtures to reuse; confirm how Pipeline links and routes are laid out;
  check whether the `jobs.country` value is set on every applied job.
