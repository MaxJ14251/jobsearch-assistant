# Plan: your applications as a spreadsheet file (`jsa export`)
Status: built on plan/export-applications (fe71c96)
Refinement passes: 1
Proposed: 2026-12-14
Approved: 2026-12-14 (owner, by voice in the session: "yes")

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
- Competitors: dropped (pass 1). The night-shift note's only lead was a
  search summary about small trackers advertising export, with no page
  opened; it is not sourced here, so the plan claims nothing about
  competitors. The case is the gap in our own code, above; call it parity
  at most.
- Checked read only, 2026-12-14: of the 86 applications, 28 have an
  applied date, 0 are archived, and 10 belong to a job whose `country` is
  empty. A search of `jsa/web/*.py` and `jsa/web/templates/*.html` finds no
  CSV, export or download-as-attachment code.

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
- An empty value stays empty: a job with no `country` (10 of 86 today)
  gets an empty cell, never a guessed country; a test pins it.
- The full suite passes; `tools/scan_secrets.py` is clean; a CHANGELOG line.

## Steps
1. **Test first**: `tests/test_export.py` on a fictional database, built
   the way `tests/test_outcomes.py` does it (`Tracker.setUp`: a temp file,
   `db.init_db(path)`, `db.connect(path)`, fictional companies, sources,
   jobs and applications inserted). Cases: rows equal applications, the
   fixed header, no private fields (seed `notes`, a contact and a draft
   with marker strings and assert none appear), an empty country stays
   empty, tracker unchanged (file hash before and after).
2. **`jsa/export.py`**: `rows(con) -> list[dict]` built from `applications`
   joined to `jobs` and `companies`, plus `outcomes.all_outcomes(con)`
   (`jsa/outcomes.py:141`, the `Outcome` fields at line 49) for the
   point reached, closed and quiet; `write(con, path)` with
   `csv.DictWriter`, `encoding="utf-8-sig"`. Columns (fixed): application
   id, job id, company, title, country, location, stage (`status`), saved,
   applied, last activity, next action due, applied via, reached
   (`point`), closed, quiet, archived, posting URL. Not
   `applications.next_action` (free text the owner may have typed), not
   `notes`, not `referral_contact_id`, `resume_doc_id` or `cover_doc_id`.
   `outcomes.py` only reads (no INSERT, UPDATE or commit, checked), so it is
   safe on a read-only connection.
3. **CLI**: `p_exp = sub.add_parser("export", ...)` next to `outcomes` in
   `jsa/cli.py` (line 2059 today), `cmd_export` opening the tracker read
   only. `db.connect` (`jsa/db.py:48`) opens read-write, as `cmd_outcomes`
   uses it; `cmd_export` instead opens
   `sqlite3.connect(f"file:{path}?mode=ro", uri=True)` with
   `row_factory = sqlite3.Row`, so it cannot write, and writes to
   `output/` (`--to <path>` optional). Prints "Nothing here changed
   anything." like `cmd_outcomes`.
4. **Pipeline link**: inside `register(app, ctx)` in
   `jsa/web/routes_pipeline.py` (the `/pipeline` route is at line 47), add
   `@app.get("/pipeline/export.csv")` returning a FastAPI `Response` with
   `media_type="text/csv"` and `Content-Disposition: attachment`, built by
   the same `export.rows` and CSV writer into memory. One plain link on
   `jsa/web/templates/pipeline.html`. GET only; it writes no file on disk
   when served from the page. Route test with `fastapi.testclient`, the
   way `tests/golden_pages.py` uses it.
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
- 2026-12-14: pass 1. Dropped the unsourced competitor lead. Confirmed
  `cmd_backup` (cli.py:75), `cmd_outcomes` (cli.py:1592), the `outcomes`
  parser (cli.py:2059), `Outcome` (outcomes.py:49), `all_outcomes`
  (outcomes.py:141), `db.connect` (db.py:48, read-write, so the export
  opens its own read-only URI connection), `register` and `/pipeline` in
  routes_pipeline.py, `output/` ignored (.gitignore:47), no CSV or export
  code in the web layer. Test fixture: `tests/test_outcomes.py`'s
  `Tracker.setUp`; route tests: `fastapi.testclient` as in
  `tests/golden_pages.py`. Measured read only: 28 of 86 applied, 0
  archived, 10 with an empty job country (new check: empty stays empty).
  Left `next_action` free text out of the columns. Meets the readiness
  bar: set to proposed.

## Owner's answers (2026-12-14)
- Approved, with the recommendations: the posting URL and location are in;
  `applications.notes` is out (no `--with-notes` flag now).

## Build notes (2026-12-14)
- Steps 1-5 done: `tests/test_export.py` (17 tests, fictional tracker),
  `jsa/export.py`, `jsa export [--to PATH]` in `jsa/cli.py`,
  `GET /pipeline/export.csv` plus one link on Pipeline, CHANGELOG line and a
  dated README note. Owner's answers applied: posting URL and location in;
  no notes and no `--with-notes`.
- Deviations, small and inside the goal: a cell starting with `=`, `+`,
  `-`, `@`, tab or CR gets a leading `'` so a spreadsheet keeps it as text
  (titles and company names come from job boards); 0 cells on the real
  tracker needed it. The route's connection runs `PRAGMA query_only = ON`
  (the app's own connect is read-write). `reached`, `closed` and `quiet`
  are empty for an application that never went out, as `outcomes` reports
  nothing for it. A missing tracker prints a message and exits 1 (mode=ro
  never creates the file).
- Measured on the real tracker, read only and in memory (no file written):
  86 rows for 86 applications, 10 empty countries (as in the plan), 28
  with an applied day; reached: 19 applied, 9 heard back, 58 empty; file
  hash unchanged.
- Browser pane, on a fictional scratch home (tests/golden_pages.build, a
  scratch JSA_HOME and JSA_DB, never the real tracker): the link shows at
  375 px (light) and 1280 px (dark), no horizontal overflow; it serves 200,
  text/csv, `attachment; filename="applications-<date>.csv"`, a BOM, a
  header and 5 rows for 5 applications.
- Full suite: 2921 tests OK (29 skipped); `tools/scan_secrets.py` clean.
- Left: nothing in the plan. Not checked: opening the file in Excel itself
  (the BOM, header and ISO dates are tested; the program was not run).
- Review fix (fe71c96): `--to` the tracker emptied it (the file was
  opened before reading). `jsa export` now refuses, touching nothing, a
  target that is the tracker or its -wal/-shm/-journal file, or ends in
  .db, .sqlite or .sqlite3; the CSV text is built before the file opens.
  3 new tests (20 in test_export); full suite 2924 OK (29 skipped); scan
  clean.
