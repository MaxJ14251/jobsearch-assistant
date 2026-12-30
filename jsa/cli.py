"""Command line entry point.

    python -m jsa init                 create the tracker database
    python -m jsa verify [--write]     probe every feed in companies.yaml
    python -m jsa discover [--min 0.35] [--all]
    python -m jsa matches [--limit 20]
"""

from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys
from pathlib import Path

from . import approvals, config, countries, db, discover
from .scoring import text_years, years_label
from .config import DB_PATH, ConfigError, Preferences, load_profile
from .words import plural


def load_regions() -> dict[str, list[str]]:
    """Commute regions come from the profile, not from this file.

    Defined under job_search_preferences.regions as name -> city substrings.
    Returns {} when the profile is missing or defines none, so `--near` simply
    offers no choices rather than failing.
    """
    try:
        return Preferences.from_profile(load_profile()).regions
    except Exception:  # noqa: BLE001 — argparse setup must not hard-fail
        return {}


def region_clause(regions: dict[str, list[str]], region: str) -> str:
    cities = regions.get(region) or []
    if not cities:
        return "1=1"
    # Values come from the user's own profile file, but quote them anyway
    # rather than interpolating raw text into SQL.
    escaped = [c.replace("'", "''") for c in cities]
    return " OR ".join(f"m.location LIKE '%{c}%'" for c in escaped)


def cmd_init(args: argparse.Namespace) -> int:
    """Your folder, ready to fill in (plan 27). Never overwrites anything."""
    from . import config

    home = config.HOME
    print(f"your folder: {home}")
    for folder in (config.PROFILE_PATH.parent, config.OUTPUT_DIR):
        folder.mkdir(parents=True, exist_ok=True)
    for target, source, what in (
            (config.PROFILE_PATH, config.EXAMPLE_PROFILE, "profile, from the example"),
            (config.ENV_PATH, config.ENV_EXAMPLE, ".env, from the template")):
        if target.exists():
            print(f"  kept     {target} (already there; never overwritten)")
        else:
            target.write_bytes(source.read_bytes())
            print(f"  created  {target} ({what})")
    if config.COMPANIES_PATH != config.SEED_COMPANIES:
        existed = config.COMPANIES_PATH.exists()
        config.seed_companies()
        print(f"  {'kept   ' if existed else 'created'}  {config.COMPANIES_PATH}"
              + ("" if existed else " (the shipped companies list)"))
    path = db.init_db()
    print(f"  tracker  {path}")
    print("\nnext: fill in the profile (or `jsa import-resume your_resume.docx`), "
          "add your model key to .env, then `jsa doctor`.")
    return 0


def cmd_backup(args: argparse.Namespace) -> int:
    """A verified copy of the tracker, output/ and the profile (ADR 0025)."""
    from . import backup

    root = Path(args.to) if args.to else backup.default_root(DB_PATH)
    if args.list:
        copies = backup.listing(root)
        if not copies:
            print(f"no copies in {root}")
        for c in copies:
            print(f"  {c.made:%Y-%m-%d %H:%M}  {c.label:<12} "
                  f"{c.bytes / 1_000_000:6.1f} MB  {c.path}")
        return 0
    if args.check:
        check = backup.check_live(DB_PATH)
        print(f"checked {plural(check.submitted_checked, 'sent document')} against "
              "the hashes recorded when they were sent")
        for problem in check.problems:
            print(f"  x {problem}")
        print("ok" if check.ok else "MISMATCH", "-- this command changed nothing.")
        return 0 if check.ok else 1
    if args.to:
        print(f"note: the copy holds your applications, drafts and profile; "
              f"keep {root} as private as the tracker itself.")
    path = backup.make(root, label="manual")
    check = backup.verify(path)
    removed = backup.prune(root, {"manual": args.keep} if args.keep else None)
    print(f"copied to {path}")
    print(f"  {check.tables} tables, {check.rows} rows, {check.files} files, "
          f"{plural(check.submitted_checked, 'sent document')} checked")
    if not check.ok:
        for problem in check.problems:
            print(f"  x {problem}")
        print("NOT verified")
        return 1
    print("  verified")
    if removed:
        print(f"  removed {plural(len(removed), 'older copy', 'older copies')} beyond the ones kept")
    return 0


def cmd_restore(args: argparse.Namespace) -> int:
    """Put a copy back, after copying what is there now (ADR 0025)."""
    from . import backup

    source = Path(args.backup)
    check = backup.verify(source)
    if not check.ok:
        print("refused: that copy does not verify:", file=sys.stderr)
        for problem in check.problems:
            print(f"  x {problem}", file=sys.stderr)
        return 1
    what = "the tracker, output/ and your profile" if args.all else "the tracker"
    print(f"This replaces {what} with the copy in {source}")
    print(f"  ({check.tables} tables, {check.rows} rows). What is there now is "
          "copied first, as a pre-restore backup.")
    if not args.yes:
        answer = input("Type restore to continue: ")
        if answer.strip() != "restore":
            print("nothing changed.")
            return 1
    try:
        safety = backup.restore(source, db_path=DB_PATH, everything=args.all)
    except backup.BackupError as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return 1
    if safety is None:
        print("restored. There was no tracker to copy first.")
    else:
        print(f"restored. The state before this is in {safety}")
    return 0


def cmd_pass(args: argparse.Namespace) -> int:
    """Turbo's left swipe from the command line: the posting leaves the
    matches, with every copy of it. Undo with `jsa unpass`."""
    from . import turbo

    con = db.connect()
    try:
        n = (turbo.unpass if args.undo else turbo.pass_job)(con, args.job_id)
        con.commit()
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    finally:
        con.close()
    if args.undo:
        print(f"job {args.job_id} is back in the matches ({plural(n, 'copy', 'copies')})")
    else:
        print(f"passed job {args.job_id} ({plural(n, 'copy', 'copies')}); undo: jsa unpass {args.job_id}")
    return 0


def cmd_passed(args: argparse.Namespace) -> int:
    from . import turbo

    con = db.connect()
    try:
        rows = turbo.passed(con, args.limit)
    finally:
        con.close()
    if not rows:
        print("nothing passed")
    for r in rows:
        print(f"[{r['job_id']}] {db.local_time(r['passed_at'])}  {r['title']} at {r['company']}")
    return 0


def cmd_daily(args: argparse.Namespace) -> int:
    """Backup, discovery and the inbox in one run (ADR 0028). Exit 1 if any
    step failed, so a scheduler can show it."""
    from . import daily

    if args.schedule_help:
        print(daily.schedule_help(args.at))
        return 0
    skip = tuple(s.strip() for s in (args.skip or "").split(",") if s.strip())
    unknown = [s for s in skip if s not in daily.STEPS]
    if unknown:
        print(f"error: --skip takes {', '.join(daily.STEPS)}; not {', '.join(unknown)}",
              file=sys.stderr)
        return 2
    result = daily.run(skip)
    print(daily.report(result))
    print(f"log: {daily.logs_dir()}")
    return 0 if result.ok else 1


def cmd_answers(args: argparse.Namespace) -> int:
    """Copy-ready answers for one saved job's application form (ADR 0027).
    Submits nothing."""
    from . import answers

    db.upgrade()           # application_answers on an older tracker
    profile = load_profile()
    con = db.connect()
    try:
        job = answers.job_row(con, args.job_id)
        if job is None:
            print(f"error: there is no job {args.job_id}", file=sys.stderr)
            return 1
        written = answers.stored(con, args.job_id)
        if args.regenerate or not written:
            written = answers.write(con, args.job_id, profile)
            con.commit()
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    finally:
        con.close()
    print(f"Answers for #{args.job_id} {job['title']} at {job['company']}"
          " (copy them into the form yourself; nothing is submitted)")
    print()
    for a in answers.fact_answers(profile, job) + written:
        print(f"{a.question}  [{a.source}]")
        print(f"  {a.body}")
        if a.note:
            print(f"  ({a.note})")
        print()
    return 0


def cmd_learned(args: argparse.Namespace) -> int:
    """What your swipes have taught the ranking (ADR 0029). Reads only,
    unless --reset."""
    from . import learning

    db.upgrade()           # settings on an older tracker
    con = db.connect()
    try:
        if args.reset:
            learning.reset(con)
            con.commit()
            print("Learning reset: swipes before now are ignored. Nothing was deleted.")
            return 0
        model = learning.build(con)
    finally:
        con.close()
    if not learning.enabled(_profile_or_none()):
        print("Learning from swipes is off (ranking.learn_from_swipes: false).")
    print(f"{plural(model.signals, 'swipe')}: {model.saves} saved, {model.passes} passed.")
    if not model.active:
        print(f"Learning starts after {learning.MIN_SIGNALS} swipes "
              f"({model.signals} so far). Nothing is nudged yet.")
        return 0
    rows = sorted(((model.contribution(f), f) for f in model.counts),
                  key=lambda t: -abs(t[0]))
    for c, f in rows:
        if c:
            s, p = model.counts[f]
            print(f"  {c:+.3f}  {learning.label(f)}: {s} saved, {p} passed")
    print(f"Each match moves by at most {learning.MAX_NUDGE:.2f}. "
          "Stored scores never change. Reset: jsa learned --reset")
    return 0


def cmd_doctor(args: argparse.Namespace) -> int:
    """Report what will not work yet. Reads only; changes nothing."""
    from . import doctor

    try:
        profile = load_profile()
    except ConfigError:
        profile = None

    con = db.connect() if DB_PATH.exists() else None
    try:
        report = doctor.run(profile, con)
    finally:
        if con is not None:
            con.close()

    if report.blocking:
        print(f"{plural(len(report.blocking), 'thing')} to fix before this works:\n")
        for finding in report.blocking:
            print(f"  x {finding.what}")
            print(f"      {finding.fix}")
            if finding.where:
                print(f"      in {finding.where}")
            print()
    if report.advisory:
        print(f"{plural(len(report.advisory), 'thing')} worth knowing:\n")
        for finding in report.advisory:
            print(f"  - {finding.what}")
            print(f"      {finding.fix}")
            print()
    print("checked: " + ", ".join(report.checked))
    if report.ok:
        print("\nNothing is stopping you. Next: jsa discover, then jsa matches.")
    else:
        print("\nFix the items marked x, then run this again. "
              "This command changed nothing.")
    return 0 if report.ok else 1


def cmd_import_resume(args: argparse.Namespace) -> int:
    """Resume (.docx or PDF) -> a DRAFT profile, plus what it would match. Never
    writes master_profile.yaml (ADR 0022)."""
    from . import config
    from . import resume_import as ri

    live = config.PROFILE_PATH
    out = Path(args.out) if args.out else live.with_name(ri.DRAFT_NAME)
    con = db.connect() if DB_PATH.exists() else None
    try:
        report = ri.run(Path(args.file), out=out, live=live, force=args.force,
                        con=con)
    except ri.DraftRefused as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return 2
    finally:
        if con is not None:
            con.close()

    v = report.verified
    print(f"wrote {report.draft_path}")
    if report.warning:
        print(f"warning: {report.warning}", file=sys.stderr)
    print(f"  imported {plural(len(v.experience), 'job')}, "
          f"{plural(len(v.projects), 'project')}, {plural(v.bullet_count, 'bullet')}, "
          f"{plural(len(v.certifications), 'certification')}, "
          f"{plural(len(v.education), 'school')}, {plural(len(v.skills), 'skill')}")
    if v.dropped:
        print(f"  dropped {plural(len(v.dropped), 'item')} the model did not "
              "copy exactly (nothing is reworded into your profile):")
        for d in v.dropped:
            print(f"    - {d.where}: {d.what[:70]!r} -- {d.why}")
    if report.blocking:
        print(f"\nfill these in, in the draft ({len(report.blocking)}):")
        for finding in report.blocking:
            print(f"  x {finding.what}")
            print(f"      {finding.fix}")
    print("\nwhat the draft would match:")
    if report.no_preview:
        print(f"  no preview yet: {report.no_preview}")
    else:
        print("  (from jobs already in your tracker, which were found "
              "using your current profile;\n   run `jsa discover` after "
              "adopting for a full search)")
        for m in report.matches:
            print(f"  {m.score:.2f}  #{m.job_id} {m.company} -- {m.title}")
        if not report.matches:
            print("  nothing in the tracker scores above 0 for this draft.")

    print("\nnext:")
    print(f"  1. review {report.draft_path} (TODOs and `# suggested: check` lines)")
    print(f"  2. copy it to {live}")
    print("  3. jsa doctor")
    print("  4. jsa discover")
    return 0


def cmd_verify(args: argparse.Namespace) -> int:
    # `--country CA`: only that country's employer list (ADR 0040), the one
    # discovery reads when the profile also follows it. No tracker either way.
    # The working country's own code is its home list, as with no flag: it
    # never makes a companies_us.yaml.
    code = countries.canonical(getattr(args, "country", None))
    if code == countries.active().CODE:
        code = ""
    path = config.companies_path()
    entries = None
    if code:
        if code not in countries.PACKS:
            print(f"error: --country {code}: use one of {', '.join(countries.codes())}",
                  file=sys.stderr)
            return 1
        path = config.followed_companies_path(code)
        entries = config.load_sources(path)
    reports = discover.verify_sources(entries)
    width = max(len(r.company) for r in reports)
    working = []
    for r in reports:
        flag = "ok " if r.status == "ok" else "   "
        print(f"{flag} {r.company:<{width}}  {r.kind:<10} {r.fetched:>4} jobs  {r.status}")
        if r.status == "ok" and r.fetched > 0:
            working.append(r.company)

    print(f"\n{len(working)}/{len(reports)} feeds returned listings.")

    if args.write:
        try:
            turned_on, kept = discover.record_verified(path, reports)
        except ValueError as exc:
            print(f"not written: {exc}", file=sys.stderr)
            return 1
        print(f"{path.name}: {len(turned_on)} newly verified"
              + (f" ({', '.join(turned_on)})" if turned_on else "")
              + "; nothing else in the file changed")
        for company in kept:
            print(f"  {company} failed this run and was left verified: run it again, "
                  "or set `verified: false` by hand if it stays broken")
    else:
        print(f"re-run with --write to record these results in {path.name}")
    return 0


def cmd_discover(args: argparse.Namespace) -> int:
    if not DB_PATH.exists():
        print(f"no tracker at {DB_PATH} — run `python -m jsa init` first", file=sys.stderr)
        return 1
    reports = discover.discover(min_score=args.min, only_verified=not args.all)
    width = max(len(r.company) for r in reports)
    total_new = 0
    for r in reports:
        dupes = f"  dup {r.duplicate:>3}" if r.duplicate else ""
        print(
            f"  {r.company:<{width}}  fetched {r.fetched:>4}  kept {r.kept:>3}  "
            f"new {r.new:>3}  filtered {r.rejected:>4}{dupes}  {r.status}"
        )
        total_new += r.new
    print(f"\n{plural(total_new, 'new listing')} above score {args.min}. "
          f"See them with `python -m jsa matches`.")

    # A transient failure on one large feed can halve the result set, and the
    # FAIL line scrolls past unnoticed among 45 sources. Repeat them at the end
    # with the listings they would have contributed, so a short run is
    # obviously a short run rather than a quiet one.
    failed = [r for r in reports if r.status.startswith("FAIL")]
    if failed:
        print(f"\n!! {plural(len(failed), 'feed')} FAILED this run — results are incomplete:")
        for r in failed:
            print(f"     {r.company}: {r.status}")
        print("   Re-run `discover`, or `verify` to check whether the feed moved.")
        return 1
    return 0


def cmd_rescore(args: argparse.Namespace) -> int:
    """Re-read pay and re-score stored listings, without polling any feed."""
    if not DB_PATH.exists():
        print(f"no tracker at {DB_PATH} - run `python -m jsa init` first", file=sys.stderr)
        return 1
    prefs = Preferences.from_profile(load_profile())
    db.upgrade()           # jobs.match_parts on an older tracker
    con = db.connect()
    try:
        report = discover.rescore(con, prefs)
        con.commit()
    finally:
        con.close()
    print(f"rescored {plural(report.jobs, 'listing')}: pay found in {report.with_pay}, "
          f"score changed for {report.changed}")
    if report.rejected_by_floor:
        print(f"  {report.rejected_by_floor} now score 0: pay below your floor")
    return 0


def _profile_or_none():
    try:
        return load_profile()
    except ConfigError:
        return None


def cmd_matches(args: argparse.Namespace) -> int:
    from .enrich import stack_tags
    from . import degree
    # One large board (SpaceX posts 2,300 reqs) otherwise fills the whole page
    # and buries every other company. Cap per company, then take the top N.
    clauses = []
    if args.near:
        clauses.append(f"({region_clause(load_regions(), args.near)})")
    if args.remote:
        clauses.append("m.remote = 'remote'")
    if args.track:
        clauses.append(f"m.track = '{args.track}'")
    search = (getattr(args, "search", None) or "").strip()
    if search:
        # The dashboard's search box, same rules (Plan 7).
        clauses.append("title_matches(m.title, :q) = 1")
    # The home country's view (ADR 0040): with no other country followed,
    # no condition at all.
    from .where import home_clause
    home_view, home_params = home_clause(_profile_or_none())
    if home_view != "1=1":
        clauses.append(home_view)
    where = " AND ".join(clauses) or "1=1"

    sql = f"""
        WITH capped AS (
            SELECT m.*,
                   ROW_NUMBER() OVER (
                       PARTITION BY m.company ORDER BY m.match_score DESC
                   ) AS company_rank
              FROM v_new_matches m
             WHERE {where}
        )
        SELECT * FROM capped
         WHERE company_rank <= :per_company
         ORDER BY match_score DESC
    """

    con = db.connect()
    if search:
        from .scoring import title_matches
        con.create_function("title_matches", 2, title_matches, deterministic=True)
    try:
        rows = [dict(r) for r in con.execute(
            sql, {**home_params, "per_company": args.per_company, "q": search}).fetchall()]
        # The same nudge as the dashboard (plan 19); a no-op when off or
        # under the threshold. The limit comes after it.
        from . import learning
        try:
            rows = learning.rank(con, rows, _profile_or_none())[:args.limit]
        except sqlite3.OperationalError:
            rows = rows[:args.limit]
        # The text's years where enrichment has none (display only).
        found = text_years(con, [r["job_id"] for r in rows if r["years_required"] is None])
        for r in rows:
            r["text_years"] = found.get(r["job_id"])
    finally:
        con.close()

    if not rows:
        print("no unreviewed matches")
        return 0

    con = db.connect()
    try:
        from .web import source_credits
        credits = source_credits(con, [row["job_id"] for row in rows])
    finally:
        con.close()
    for row in rows:
        score = row["match_score"] or 0.0
        variants = row["variant_count"] or 1
        extra = f"  (+{variants - 1} more location{'s' if variants > 2 else ''})" if variants > 1 else ""
        tag = "  [sales track]" if row["track"] == "sales" else ""
        # The job number is what `save`, `tailor` and `applied` take.
        print(f"\n[{score:.2f}] #{row['job_id']} {row['company']} — {row['title']}{extra}{tag}")
        print(f"       {row['location'] or 'location not stated'} ({row['remote']})")
        print(f"       {row['url']}")
        if credits.get(row["job_id"]):
            # Adzuna's terms: name it, and its site, wherever a listing shows.
            name, link = credits[row["job_id"]]
            print(f"       listing from {name}, {link}")
        flags = []
        # From the posting's text (ADR 0032), not the model's degree_required.
        dflag = degree.flag(row.get("degree_level"))
        if dflag:
            flags.append(dflag[0])
        if row["clearance_required"] == 1:
            flags.append("CLEARANCE REQUIRED")
        ylabel = years_label(row["years_required"], row.get("text_years"))
        if ylabel:
            flags.append(ylabel)
        if flags:
            print(f"       ⚑ {'  |  '.join(flags)}")
        stack = stack_tags(json.loads(row["tech_stack"] or "[]"))
        if stack:
            print(f"       stack: {', '.join(stack)}")
        if row["enrichment_note"]:
            print(f"       note: {row['enrichment_note']}")
        for reason in json.loads(row["match_reasons"] or "[]"):
            print(f"       · {reason}")
        for reason in row.get("reasons") or []:          # learned (plan 19)
            print(f"       · {reason}")
    print(f"\n{plural(len(rows), 'match', 'matches')}. Save one by its number: jsa save <#>")
    return 0


def cmd_enrich(args: argparse.Namespace) -> int:
    from . import enrich, llm

    if not DB_PATH.exists():
        print(f"no tracker at {DB_PATH} — run `python -m jsa init` first", file=sys.stderr)
        return 1
    try:
        llm.api_key()
    except llm.LLMError as exc:
        print(exc, file=sys.stderr)
        return 2

    if args.job:
        print(f"re-enriching {'job' if len(args.job) == 1 else 'jobs'} {', '.join(map(str, args.job))}...")
    else:
        print(f"enriching up to {plural(args.limit, 'listing')} scoring >= {args.min}"
              f"{' (forced re-run)' if args.force else ''}...")
    from . import ledger
    started = ledger.stamp()
    report = enrich.run(min_score=args.min, limit=args.limit,
                        force=args.force, workers=args.workers,
                        job_ids=args.job or None)

    if not report.attempted:
        if args.job:
            print("no such posting, or it has no description to read: "
                  f"{', '.join(map(str, args.job))}", file=sys.stderr)
            return 1
        print("nothing pending — everything above that score is already enriched.")
        return 0

    print(f"\n  attempted           : {report.attempted}")
    print(f"  enriched            : {report.succeeded}")
    print(f"  failed              : {report.failed}")
    for e in report.errors:
        print(f"      {e}")
    if report.succeeded:
        # The model's reading: unreliable on "or equivalent experience"
        # (ADR 0032); cards show the reading from the posting's text instead.
        print(f"\n  model: degree needed: {report.degree_required}"
              f"  ({100*report.degree_required/report.succeeded:.0f}%)")
        print(f"  require a clearance : {report.clearance_required}")
        print("\nThese are flagged, not filtered — a degree line is often boilerplate.")
        print("See them with `python -m jsa matches`.")
    spent = ledger.since(started, purpose="enrich")
    if spent.calls:
        print(f"\n  {spent.line()}")
    return 0 if report.succeeded or not report.failed else 1


def cmd_serve(args: argparse.Namespace) -> int:
    from . import web

    if not DB_PATH.exists():
        # A newcomer opens the dashboard first now (plan 20): /setup.
        db.init_db()
        print(f"created a new tracker at {DB_PATH}")
    web.serve(host=args.host, port=args.port)
    return 0


def cmd_demo(args: argparse.Namespace) -> int:
    from . import demo
    return demo.run(port=args.port, open_browser=not args.no_open, page=args.page)


def cmd_env(args: argparse.Namespace) -> int:
    """Report config state without ever printing a secret."""
    from .config import ENV_PATH
    from . import llm

    print(f".env file:  {ENV_PATH}")
    print(f"            {'exists' if ENV_PATH.exists() else 'NOT FOUND'}")

    name = llm.key_env()
    key = os.environ.get(name, "")
    if not key:
        print(f"\n{llm.API_KEY_ENV} / {llm.GENERIC_KEY_ENV}: NOT SET")
        print(f"  Put one in {ENV_PATH.name}, or set it in your shell.")
        return 1
    if key.startswith("<"):
        print(f"\n{name}: still the placeholder — replace "
              f"<paste-your-nvapi-key-here> with the real key.")
        return 1

    # Show only enough to tell two keys apart. Never the whole value.
    masked = f"{key[:9]}...{key[-4:]}" if len(key) > 16 else "(short)"
    if llm.is_nvidia():
        shape = "looks like an nvapi key" if key.startswith("nvapi-") else "UNEXPECTED FORMAT"
    else:
        shape = "for " + llm.provider_host()
    print(f"\n{name}: set  [{masked}]  {len(key)} chars, {shape}")
    print(f"base URL:   {llm.base_url()}")
    print(f"drafting:   {', '.join(llm.drafting_models())}")
    print(f"enrichment: {', '.join(llm.enrich_models())}")
    print("\nCheck it works with: python -m jsa models")
    return 0


def cmd_models(args: argparse.Namespace) -> int:
    from . import llm

    print(f"provider: {llm.provider_host()}")
    try:
        results = llm.probe_models()
    except llm.LLMError as exc:
        print(exc, file=sys.stderr)
        return 2

    working = [m for m, ok, _ in results if ok]
    for model, ok, detail in results:
        print(f"  {'ok  ' if ok else '--  '} {model:<44} {detail[:60]}")
    print(f"\n{len(working)}/{len(results)} callable on this account.")
    if not working:
        print("No models available — check the key, or the account's model access.")
        return 1
    print(f"Chain will use: {working[0]}")
    return 0


def cmd_tags(args: argparse.Namespace) -> int:
    """Report which of your tags match real postings. Never edits the profile."""
    from .tailor import tag_report, tag_weights, vocabulary

    profile = load_profile()
    con = db.connect()
    try:
        corpus_size = con.execute(
            "SELECT COUNT(*) FROM jobs WHERE description IS NOT NULL"
        ).fetchone()[0]
        weights = tag_weights(con, vocabulary(profile))
    finally:
        con.close()
    if not weights:
        print("not enough postings to measure tags yet -- run `jsa discover` first")
        return 0

    rows = tag_report(profile, weights, corpus_size)
    dead = [r for r in rows if r["dead"]]
    print(f"{len(rows)} tags measured against {corpus_size} postings\n")
    for row in rows:
        reach = row["postings"]
        shown = f"{reach:>4}" if reach >= 0 else "85%+"
        mark = "DEAD" if row["dead"] else "    "
        line = f"  {mark} {shown}  {row['tag']:<22} {', '.join(row['bullets'])}"
        if row["revived_by"]:
            parts = ", ".join(f"{w} ({n})" for w, n in row["revived_by"])
            line += f"\n                 matched instead through: {parts}"
        print(line)

    still_dead = [r["tag"] for r in dead if not r["revived_by"]]
    print(f"\n{len(dead)} dead as written; {len(still_dead)} still unmatched "
          "after component fallback.")
    if still_dead:
        print("No posting uses these words. Consider rewording them in "
              "profile/master_profile.yaml in the language postings use:")
        for tag in still_dead:
            print(f"  - {tag}")
    return 0


# --- tailoring ---------------------------------------------------------------
# See docs/decisions/0003-application-lifecycle.md. The document is the unit
# that gets approved, per version, so every redraft is a new row, a new file
# and a new pending decision.

KIND_ARG = {"resume": "resume", "cover-letter": "cover_letter"}


def cmd_tailor(args: argparse.Namespace) -> int:
    from .drafting import DraftError, draft_document

    kind = KIND_ARG[args.kind]
    db.upgrade()           # documents.coach_findings on an older tracker
    con = db.connect()
    try:
        result = draft_document(con, args.job_id, kind, force=args.force,
                                profile=load_profile())
    except DraftError as exc:
        # A refusal is a guard firing. That is the system working, not a crash.
        print(f"{'refused' if exc.refused else 'error'}: {exc}", file=sys.stderr)
        return 1
    finally:
        con.close()

    # Silent truncation is how a draft ends up ignoring a requirement that was
    # stated in the part the model never saw. Since n14 this fires on 0.3% of
    # postings rather than 92% of them, which is what makes it worth reading.
    if result.description_note:
        print(f"note: {result.description_note}", file=sys.stderr)
    if result.thin_note:
        print(f"warning: {result.thin_note}", file=sys.stderr)
    print(f"wrote {result.path}")
    print(f"  document {result.document_id} v{result.version}  model {result.model}")
    # Printed so a misclassified title is visible on every run. ADR 0005.
    print(f"  role     {result.role}")
    print(f"  bullets  {', '.join(result.bullet_ids)}")
    if result.last_wrong_bullets:
        print(f"  was      {', '.join(result.last_wrong_bullets)}  "
              f"(v{result.version - 1}, rejected as wrong bullets)")
    if result.gaps:
        print(f"  gaps     {', '.join(result.gaps)}")
    if result.note:
        # A letter that fell back to composed sentences says so, here and on
        # the review page. Never let a template read as drafted prose.
        print(f"  letter   {result.note}")
    for bullet_id, why in result.revert_reasons.items():
        # The rewrite said something the profile does not, so the profile's own
        # words were used instead. Said out loud, never silently.
        print(f"  reverted {bullet_id}: {why}")
    if result.superseded:
        # Closed by the tool, not by you. Said plainly so the queue shrinking
        # is never mistaken for someone having decided something.
        ids = ", ".join(str(i) for i in result.superseded)
        print(f"  closed   {'approval' if len(result.superseded) == 1 else 'approvals'} {ids} — superseded by v{result.version}")
    if result.prior_feedback:
        # The point of the whole exercise. This was written, stored, shown on a
        # page nobody had open, and read by nothing at the moment it mattered.
        print("  you rejected earlier versions of this document:")
        for version, note in result.prior_feedback:
            print(f"    v{version}: {note}")
        print("  (read as a person, not fed to the model — this tool does not "
              "tune itself on your notes)")
    print(f"  approve  jsa approve {result.approval_id}")
    print_report(result.coach)
    return 0


def print_report(findings) -> None:
    """The resume report (ADR 0023): advice for the profile, never a gate."""
    if not findings:
        return
    print()
    print(f"resume report ({len(findings)}; advice for your profile, not a gate):")
    for f in findings:
        print(f"  - {f.line()}")


def cmd_coach(args: argparse.Namespace) -> int:
    """The resume report on the profile alone. Reads only."""
    from . import coach

    findings = coach.review(load_profile())
    if findings:
        print_report(findings)
    else:
        print("resume report: nothing to suggest.")
    return 1 if (args.strict and findings) else 0


# --- contacts and outreach ---------------------------------------------------
# See docs/decisions/0004-outreach.md. Nothing here transmits anything. The
# command that records a send is called mark-sent precisely so no reader can
# mistake it for one that sends.


def cmd_contact_add(args: argparse.Namespace) -> int:
    from . import outreach as out
    con = db.connect()
    try:
        company_id = None
        if args.company:
            row = con.execute(
                "SELECT id FROM companies WHERE name = ? COLLATE NOCASE "
                "OR slug = ? COLLATE NOCASE", (args.company, args.company),
            ).fetchone()
            if row is None:
                print(f"error: no company matching {args.company!r}. "
                      "Use a name or slug already in the tracker.",
                      file=sys.stderr)
                return 1
            company_id = int(row["id"])
        contact_id = out.add_contact(
            con, name=args.name, company_id=company_id, title=args.title,
            linkedin_url=args.linkedin, email=args.email,
            relationship=args.relationship, notes=args.notes,
        )
        con.commit()
    except Exception as exc:  # noqa: BLE001 - surfaced, not swallowed
        print(f"error: {exc}", file=sys.stderr)
        return 1
    finally:
        con.close()
    print(f"contact {contact_id}: {args.name}")
    return 0


def cmd_contacts(args: argparse.Namespace) -> int:
    con = db.connect()
    try:
        rows = con.execute(
            "SELECT c.*, co.name AS company FROM contacts c "
            "LEFT JOIN companies co ON co.id = c.company_id "
            "WHERE c.archived_at IS NULL ORDER BY c.id"
        ).fetchall()
    finally:
        con.close()
    if not rows:
        print("no contacts yet")
        return 0
    for row in rows:
        print(f"[{row['id']}] {row['name']}  {row['title'] or '-'}  "
              f"@ {row['company'] or '-'}  ({row['relationship'] or 'cold'})")
    return 0


def cmd_outreach_draft(args: argparse.Namespace) -> int:
    from . import outreach as out
    from .tailor import FabricationError
    con = db.connect()
    try:
        profile = load_profile()
        result = out.draft(
            con, profile, contact_id=args.contact, channel=args.channel,
            purpose=args.purpose, job_id=args.job,
        )
        outreach_id = con.execute(
            "SELECT MAX(id) FROM outreach WHERE contact_id = ?", (args.contact,)
        ).fetchone()[0]
        con.commit()
    except FabricationError as exc:
        con.commit()                      # the contact's refusal count, nothing else
        print(f"refused: {exc}", file=sys.stderr)
        return 1
    except out.OutreachError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    finally:
        con.close()
    if result.thin_note:
        print(f"warning: {result.thin_note}", file=sys.stderr)
    print(f"outreach {outreach_id} drafted ({args.channel}, {args.purpose}, "
          f"{len(result.body)} chars)")
    print("  NOT SENT. This tool never transmits. Read it, approve it, then")
    print("  send it yourself and record that with mark-sent.")
    print(f"  read:     jsa outreach show {outreach_id}")
    return 0


def cmd_outreach_show(args: argparse.Namespace) -> int:
    con = db.connect()
    try:
        row = con.execute(
            "SELECT o.*, c.name AS contact FROM outreach o "
            "JOIN contacts c ON c.id = o.contact_id WHERE o.id = ?",
            (args.outreach_id,),
        ).fetchone()
        approval = con.execute(
            "SELECT id, decision FROM approvals WHERE subject_type = 'outreach' "
            "AND subject_id = ? ORDER BY id DESC LIMIT 1", (args.outreach_id,),
        ).fetchone()
    finally:
        con.close()
    if row is None:
        print(f"error: no outreach with id {args.outreach_id}", file=sys.stderr)
        return 1
    print(f"to {row['contact']} via {row['channel']} "
          f"({row['purpose']}, {row['status']}, {len(row['draft_body'])} chars)")
    print()
    print(row["draft_body"])
    print()
    if approval and approval["decision"] == "pending":
        print(f"approve:  jsa approve {approval['id']}")
    return 0


def cmd_outreach_mark_sent(args: argparse.Namespace) -> int:
    from . import outreach as out
    con = db.connect()
    try:
        out.mark_sent(con, args.outreach_id)
        con.commit()
    except out.OutreachError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    finally:
        con.close()
    print(f"recorded: you sent outreach {args.outreach_id}")
    return 0


# --- interview prep ----------------------------------------------------------


def cmd_prep(args: argparse.Namespace) -> int:
    from . import prep as prep_mod
    from .tailor import UndecidedPreferenceError, require_decided_preferences

    con = db.connect()
    try:
        row = con.execute(
            "SELECT a.id, j.title, j.description, c.name AS company "
            "FROM applications a JOIN jobs j ON j.id = a.job_id "
            "JOIN companies c ON c.id = j.company_id WHERE a.id = ?",
            (args.application_id,),
        ).fetchone()
        if row is None:
            print(f"error: no application with id {args.application_id}. "
                  "Run `jsa review` or `jsa save <job_id>` first.", file=sys.stderr)
            return 1

        profile = load_profile()
        require_decided_preferences(profile)
        description = row["description"] or ""
        result = prep_mod.generate(
            con, args.application_id, round=args.round, profile=profile)
        prep_id = con.execute(
            "SELECT MAX(id) FROM interview_prep WHERE application_id = ?",
            (args.application_id,),
        ).fetchone()[0]
        con.commit()
    except prep_mod.DegreeClaimError as exc:
        # The guard fired. That is the system working, not a crash.
        print(f"refused: {exc}", file=sys.stderr)
        return 1
    except UndecidedPreferenceError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    finally:
        con.close()

    from . import posting
    said = posting.note(posting.visible(description))
    if said:
        print(f"note: {said}", file=sys.stderr)
    if result.thin_note:
        print(f"warning: {result.thin_note}", file=sys.stderr)
    print(f"prep {prep_id} for application {args.application_id} "
          f"({row['title']} at {row['company']}, {args.round})")
    print(f"  {plural(len(result.questions), 'question')}  model {result.model}")
    print(f"  drilled from {result.drilled_from}")
    for question in result.questions[:2]:
        # The two standard drills lead the list; they are the ones that come up
        # in every screen, so they are the ones worth seeing without opening
        # anything.
        print(f"  - {question.question}")
    print(f"  read it:  jsa prep-show {prep_id}")
    return 0


def cmd_prep_show(args: argparse.Namespace) -> int:
    import json as _json
    con = db.connect()
    try:
        row = con.execute(
            "SELECT * FROM interview_prep WHERE id = ?", (args.prep_id,)
        ).fetchone()
    finally:
        con.close()
    if row is None:
        print(f"error: no prep with id {args.prep_id}", file=sys.stderr)
        return 1
    if row["company_brief"]:
        print("COMPANY BRIEF")
        print(f"  {row['company_brief']}")
        print()
    for i, q in enumerate(_json.loads(row["questions"] or "[]"), 1):
        print(f"{i}. {q.get('question', '')}")
        if q.get("why"):
            print(f"   why: {q['why']}")
        if q.get("answer_notes"):
            print(f"   say: {q['answer_notes']}")
        print()
    return 0


# --- application lifecycle and approval -------------------------------------
# See docs/decisions/0003-application-lifecycle.md. These commands, and the web
# routes that call the same approvals functions, are the only ways a decision
# reaches decided_by='human'.


def _job_line(con, job_id: int) -> str:
    row = con.execute(
        "SELECT j.title, c.name FROM jobs j "
        "LEFT JOIN companies c ON c.id = j.company_id WHERE j.id = ?",
        (int(job_id),),
    ).fetchone()
    if row is None:
        return f"job {job_id}"
    return f"{row['title']} at {row['name'] or 'unknown company'}"


def cmd_add(args: argparse.Namespace) -> int:
    """Bring in one job discovery did not find. Reads a public posting; sends nothing."""
    from . import intake

    if bool(args.url) == bool(args.paste):
        print("error: give a link, or --paste with --company and --title.",
              file=sys.stderr)
        return 1
    try:
        prefs = Preferences.from_profile(load_profile())
    except ConfigError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    # Writes a job row, so bring an older tracker up to the schema first,
    # as discovery does (description_origin, ADR 0020).
    db.upgrade()
    con = db.connect()
    try:
        if args.url:
            added = intake.add_link(con, args.url, prefs, company=args.company)
        else:
            if args.file:
                text = Path(args.file).read_text(encoding="utf-8")
            else:
                print("Paste the posting, then press Ctrl+Z and Enter "
                      "(Ctrl+D on macOS/Linux):", file=sys.stderr)
                text = sys.stdin.read()
            added = intake.add_pasted(
                con, company=args.company or "", title=args.title or "",
                text=text, prefs=prefs, url=args.link or "",
                location=args.location or "")
        con.commit()
        if not args.no_enrich:
            added.enriched = intake.enrich(con, added.job_id)
            con.commit()
    except (intake.IntakeError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    finally:
        con.close()

    state = "added" if added.new else "already in your tracker"
    print(f"{state}: job {added.job_id} -- {added.title} at {added.company}")
    print(f"  score {added.score:.2f}")
    for reason in added.reasons[:4]:
        print(f"    · {reason}")
    if added.enriched:
        print(f"  {added.enriched}")
    for warning in added.warnings:
        print(f"  note: {warning}")
    print()
    if added.status:
        print(f"  you are tracking this one already: {added.status.replace('_', ' ')}")
        print(f"next:  open it on the dashboard: /job/{added.job_id}")
    else:
        print(f"next:  jsa save {added.job_id}   then   jsa tailor {added.job_id}")
        print(f"       or open it on the dashboard: /job/{added.job_id}")
    return 0


def cmd_find(args: argparse.Namespace) -> int:
    """Look for a LinkedIn or Indeed listing on the employer's own board.
    Reads the tracker and public boards; never LinkedIn or Indeed (ADR 0030)."""
    from . import find

    if not db.DB_PATH.exists():
        print("error: no tracker yet. Run `jsa discover` first.", file=sys.stderr)
        return 1
    con = db.connect()
    try:
        report = find.find(con, args.company, args.title, args.city or "",
                           link=args.link or "", live=not args.offline)
    except find.FindError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    finally:
        con.close()
    for line in find_lines(report):
        print(line)
    return 0


def find_lines(report) -> list[str]:
    where = f", {report.city}" if report.city else ""
    out = [f"Looking for {report.title!r} at {report.company}{where}.", ""]
    if report.candidates:
        out.append("Companies that name could be:" if len(report.candidates) > 1
                   else "Company:")
        for cand in report.candidates:
            boards = ", ".join(e["kind"] for e in cand.entries)
            out.append(f"  {cand.name} ({cand.why}"
                       + (f"; board: {boards}" if boards else "") + ")")
        if len(report.candidates) > 1:
            out.append("  More than one matches, so all were searched. Check "
                       "which one is the employer.")
    else:
        out.append("No company in your tracker or companies.yaml has that name.")
    out.append("")

    def hit_lines(hits):
        for h in hits:
            ref = f"#{h.job_id} " if h.job_id else ""
            state = f" · {h.status.replace('_', ' ')}" if h.status else ""
            out.append(f"  {ref}{h.title} -- {h.company}"
                       + (f" · {h.location}" if h.location else "") + state)
            out.append(f"      {h.reason}")
            if h.url:
                out.append(f"      {h.url}")
            if h.add_url:
                out.append(f"      store it: jsa add {h.add_url}"
                           + (f' --company "{report.company}"' if h.where == "guess" else ""))

    if report.same:
        out.append("SAME JOB on the employer's own board:")
        hit_lines(report.same)
        out.append("")
    if report.possible:
        out.append("POSSIBLE MATCHES (check them):")
        hit_lines(report.possible)
        out.append("")
    if report.verdict == "not_found":
        out += ["Not found on the employer's own board. Apply on the listing site;",
                "to track it, paste the posting with `jsa add --paste`, then use the",
                "job page's apply-by-hand checklist.", ""]
    for board in report.boards:
        if board.yaml:
            out += [f"A guessed {board.kind.title()} board answered: {board.confirm}",
                    f"  If it is theirs, add this to {config.companies_path()} and run "
                    "`jsa verify`:", ""]
            out += ["  " + line for line in board.yaml.splitlines()]
            out.append("")
    for note in report.notes:
        out.append(f"note: {note}")
    out.append("Nothing was saved. LinkedIn and Indeed were not opened.")
    return out


def cmd_fill(args: argparse.Namespace) -> int:
    """Paste the real posting into a job whose feed carried a stub (ADR 0020).

    The job keeps its number, application and drafts. Sends nothing.
    """
    from . import intake

    try:
        prefs = Preferences.from_profile(load_profile())
    except ConfigError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    # Writes a job row, so bring an older tracker up to the schema first,
    # as discovery does (description_origin, ADR 0020).
    db.upgrade()
    con = db.connect()
    try:
        before = con.execute("SELECT match_score FROM jobs WHERE id = ?",
                             (args.job_id,)).fetchone()
        if args.file:
            text = Path(args.file).read_text(encoding="utf-8")
        else:
            print("Paste the posting, then press Ctrl+Z and Enter "
                  "(Ctrl+D on macOS/Linux):", file=sys.stderr)
            text = sys.stdin.read()
        added = intake.fill(con, args.job_id, text, prefs, location=args.location)
        con.commit()
        if not args.no_enrich:
            added.enriched = intake.enrich(con, added.job_id)
            con.commit()
    except (intake.IntakeError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    finally:
        con.close()

    old = (before["match_score"] or 0.0) if before else 0.0
    print(f"filled: job {added.job_id} -- {added.title} at {added.company}")
    print(f"  score {old:.2f} -> {added.score:.2f}")
    for reason in added.reasons[:4]:
        print(f"    · {reason}")
    if added.enriched:
        print(f"  {added.enriched}")
    for warning in added.warnings:
        print(f"  note: {warning}")
    print("  discovery will not overwrite this text.")
    if added.status:
        print(f"next:  jsa tailor {added.job_id} --force   (a new draft against the full posting)")
    else:
        print(f"next:  jsa save {added.job_id}   then   jsa tailor {added.job_id}")
    return 0


def cmd_save(args: argparse.Namespace) -> int:
    con = db.connect()
    try:
        application_id, created = approvals.save_application(
            con, args.job_id, note=args.note)
        con.commit()
        line = _job_line(con, args.job_id)
    except approvals.ApprovalError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    finally:
        con.close()
    verb = "saved" if created else "already saved"
    print(f"{verb}: application {application_id} -- {line}")
    return 0


def _print_document(con, document_id: int) -> None:
    """Read one drafted document here, rather than hunting for the .docx.

    A cover letter is prose, so it is printed whole, with how it was produced
    and anything the checks in jsa/letter.py flagged. ADR 0007.
    """
    from . import render, review
    from .config import OUTPUT_DIR

    row = con.execute("SELECT * FROM documents WHERE id = ?",
                      (document_id,)).fetchone()
    if row is None:
        return
    path = review.safe_document_path(row["path"], OUTPUT_DIR)
    if path is None:
        print("     (the file is missing from output/)")
        return
    print(f"     {row['kind']} v{row['version']}  {path.name}")
    if row["note"]:
        print(f"     letter: {row['note']}")
    elif row["kind"] == "cover_letter":
        print("     letter: model prose, every word traced to your profile")
    text = render.extract_text(path)
    body = text[text.index("Dear"):] if "Dear" in text else text
    for line in body.splitlines():
        print(f"       {line}")


def cmd_review(args: argparse.Namespace) -> int:
    con = db.connect()
    try:
        items = approvals.pending(con)
        if args.approval_id:
            items = [i for i in items if i.approval_id == args.approval_id]
            if not items:
                print(f"no pending approval with id {args.approval_id}",
                      file=sys.stderr)
                return 1
        if not items:
            print("nothing awaiting approval")
            return 0
        for item in items:
            print(f"[{item.approval_id}] {item.subject_type} {item.subject_id}"
                  f"  requested {db.local_time(item.requested_at)}")
            print(f"     {item.summary}")
            if args.approval_id and item.subject_type == "document":
                _print_document(con, item.subject_id)
            if args.approval_id:
                print(f"     approve:  jsa approve {item.approval_id}")
                print(f"     reject :  jsa reject {item.approval_id} "
                      '--feedback "what to change"')
    finally:
        con.close()
    return 0


def cmd_approve(args: argparse.Namespace) -> int:
    con = db.connect()
    try:
        approvals.approve(con, args.approval_id, args.note)
        con.commit()
    except approvals.ApprovalError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    finally:
        con.close()
    print(f"approved {args.approval_id}")
    return 0


def cmd_reject(args: argparse.Namespace) -> int:
    db.upgrade()           # approvals.reason on an older tracker
    con = db.connect()
    try:
        approvals.reject(con, args.approval_id, args.feedback,
                         getattr(args, "reason", None))
        con.commit()
    except approvals.ApprovalError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    finally:
        con.close()
    print(f"rejected {args.approval_id}")
    return 0


def cmd_inbox(args: argparse.Namespace) -> int:
    """Replies to your applications, read from your mailbox read-only (ADR 0021).

    Suggests stage changes; you confirm or dismiss each. Never sends, never
    changes the mailbox, and no mail text goes to a model.
    """
    from . import inbox

    action = getattr(args, "action", None) or "list"
    db.upgrade()           # an older tracker has no inbox_replies table yet
    con = db.connect()
    try:
        if action == "confirm":
            from . import prep
            try:
                done = inbox.confirm(con, args.reply_id, stage=args.stage,
                                     back=getattr(args, "back", False))
            except inbox.MovesBack as exc:
                print(f"{exc}: add --back.", file=sys.stderr)
                return 1
            con.commit()
            if done.previous == done.stage:
                print(f"noted: job {done.job_id} was already {done.stage}; nothing moved")
            else:
                print(f"{done.previous} -> {done.stage}: job {done.job_id} (confirmed by you)")
            hint = prep.suggestion(con, done.application_id, done.stage)
            if hint:
                print(f"  {hint}")
            return 0
        if action == "ack":
            if args.reply_id is None:
                n = inbox.acknowledge_receipts(con)
                con.commit()
                print(f"noted {plural(n, 'receipt')}; no stage moved")
            else:
                inbox.acknowledge(con, args.reply_id)
                con.commit()
                print(f"noted reply {args.reply_id}; no stage moved")
            return 0
        if action == "dismiss":
            ids = args.reply_id
            for reply_id in ids:      # all or none: a wrong number stops before any change
                if not con.execute("SELECT 1 FROM inbox_replies WHERE id = ? AND "
                                   "state = 'pending'", (reply_id,)).fetchone():
                    raise inbox.InboxError(f"there is no pending reply {reply_id}")
            for reply_id in ids:
                inbox.dismiss(con, reply_id)
            con.commit()
            print(f"dismissed {plural(len(ids), 'reply', 'replies')}: "
                  + ", ".join(map(str, ids)))
            return 0
        if not args.no_fetch:
            report = inbox.fetch(con)
            print(f"checked {report.user}: {plural(report.searched, 'message')} looked at, "
                  f"{plural(report.stored, 'new reply', 'new replies')} about your applications"
                  + (f", {report.ambiguous} unclear which one" if report.ambiguous else ""))
        rows = inbox.pending(con)
    except inbox.InboxError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    except approvals.ApprovalError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    except OSError as exc:
        # A network error was a traceback here (plan 18); imaplib raises
        # OSError subclasses (timeouts, refused, DNS).
        print(f"error: Couldn't reach the mail server: {exc}", file=sys.stderr)
        return 1
    finally:
        con.close()
    if not rows:
        print("nothing waiting on you.")
        return 0
    for r in rows:
        who = (f"{r['company']} -- {r['title']} (job {r['job_id']}, {r['status']})"
               if r["application_id"] else "unclear which application")
        print(f"\n[{r['id']}] {who}")
        print(f"     {(r['received_at'] or '')[:10]}  {r['sender_domain']}  {r['subject']}")
        if r["suggested_stage"]:
            print(f"     looks like: {r['kind']} -> suggest {r['suggested_stage']}   "
                  f"confirm: jsa inbox confirm {r['id']}")
        else:
            print(f"     looks like: {r['kind']} (nothing to change)")
        print(f"     dismiss: jsa inbox dismiss {r['id']}")
    print("\nNothing moves until you confirm.")
    return 0


def cmd_status(args: argparse.Namespace) -> int:
    """Move an application to a later stage. Always a human saying so."""
    con = db.connect()
    from . import prep
    try:
        application_id, previous = approvals.set_stage(
            con, args.job_id, args.stage, note=args.note)
        con.commit()
        line = _job_line(con, args.job_id)
        hint = prep.suggestion(con, application_id, args.stage)
    except approvals.ApprovalError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    finally:
        con.close()
    print(f"{previous} -> {args.stage}: application {application_id} -- {line}")
    if hint:
        print(f"  {hint}")
    if args.stage in approvals.CLOSED:
        print("  it leaves the live pipeline; its history stays.")
    return 0


def cmd_next(args: argparse.Namespace) -> int:
    """Record what you intend to do next for a job, and when."""
    con = db.connect()
    try:
        application_id = approvals.set_next_action(
            con, args.job_id, args.action, due=args.due)
        con.commit()
        line = _job_line(con, args.job_id)
    except approvals.ApprovalError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    finally:
        con.close()
    when = f" by {args.due}" if args.due else ""
    print(f"next for application {application_id}{when}: {args.action}")
    print(f"  {line}")
    return 0


def cmd_due(args: argparse.Namespace) -> int:
    """What needs attention. A report; it changes nothing."""
    con = db.connect()
    try:
        items = approvals.due_items(con, days=args.days)
    finally:
        con.close()
    if not items:
        print(f"nothing due in the next {plural(args.days, 'day')}")
        return 0
    for item in items:
        if item.days_out is None:
            when = f"no date, quiet {item.quiet_days} days"
        elif item.days_out < 0:
            when = f"OVERDUE by {plural(-item.days_out, 'day')}"
        elif item.days_out == 0:
            when = "due today"
        else:
            when = f"due in {plural(item.days_out, 'day')}"
        print(f"[{item.job_id}] {when}  ({item.status})")
        print(f"     {item.title} at {item.company}")
        print(f"     {item.next_action or 'no next action set — decide one, or let it go'}")
    print(f"\n{plural(len(items), 'item')}. Nothing here changed anything.")
    return 0


def cmd_companies(args: argparse.Namespace) -> int:
    """What each company's postings ask for in education (plan 32). Reads
    only, after bringing the tracker up to date so the readings exist."""
    from . import companies
    from .degree import CAVEAT

    if not DB_PATH.exists():
        print("no tracker yet: run `jsa init`, then `jsa discover`.")
        return 0
    # The path is passed, not left to the defaults, which are fixed when db.py
    # loads: a test that patched DB_PATH once upgraded the real tracker.
    db.upgrade(DB_PATH)
    con = db.connect(DB_PATH)
    try:
        profiles = companies.all_profiles(con, minimum=args.min, sort=args.sort)
    finally:
        con.close()
    if not profiles:
        print(f"No company has {args.min} open postings in your tracker yet.")
        return 0
    width = max(len(p.company) for p in profiles)
    print(f"{'company':<{width}}  {'postings':>8}  {'open':>5}  {'BA req':>6}  "
          f"{'grad':>5}  {'certs':>5}")
    pct = lambda v: "  -" if v is None else f"{round(100 * v):>3}%"
    for p in profiles:
        print(f"{p.company:<{width}}  {p.n:>8}  {pct(p.open_share):>5}  "
              f"{pct(p.share('bachelors')):>6}  "
              f"{pct(p.share('masters_preferred', 'masters')):>5}  {pct(p.certs_share):>5}")
    print()
    print("open: no degree named, an associate's, or experience accepted instead "
          "of a bachelor's.")
    print("From the postings in your tracker (the ones that matched your search), "
          "read from their text.")
    print(CAVEAT)
    return 0


def cmd_usage(args: argparse.Namespace) -> int:
    """What the model calls cost, from the ledger (plan 26). Counts only."""
    from . import ledger

    if not DB_PATH.exists():
        print("no tracker yet, so no model calls recorded.")
        return 0
    con = db.connect()
    try:
        result = ledger.usage(con, days=args.days, by=args.by)
        used_today = ledger.used_today(con)
    finally:
        con.close()
    # The cap's own count, so the exec and the owner read the same number;
    # "unknown" when the tracker can't be read, never 0 (2026-12-03).
    shown = "unknown" if used_today is None else used_today
    cap_line = (f"Today: {shown} of {ledger.daily_cap()} model calls "
                "(the daily cap, your local day; each call is checked first).")
    span = "today" if args.days == 1 else f"the last {args.days} days"
    if not result.total.calls:
        print(f"No model calls in {span}.")
        print(cap_line)
        return 0
    priced = result.price_in is not None and result.price_out is not None
    width = max(len(r.group) for r in result.rows + [ledger.Spent(group=args.by)])
    head = (f"{args.by:<{width}}  {'calls':>6}  {'failed':>6}  {'fallback':>8}  "
            f"{'tokens in':>10}  {'tokens out':>10}" + ("  est. cost" if priced else ""))
    print(f"Model calls in {span}, by {args.by}:\n")
    print(head)
    for row in result.rows + [ledger.Spent(**{**result.total.__dict__, "group": "total"})]:
        cost = result.cost(row)
        print(f"{row.group:<{width}}  {row.calls:>6}  {row.failed:>6}  {row.fell_back:>8}  "
              f"{row.tokens_in:>10,}  {row.tokens_out:>10,}"
              + (f"  ${cost:>8.2f}" if priced and cost is not None else ""))
    if result.no_token_counts:
        print("\nYour provider doesn't report token counts; only calls are counted.")
    if priced:
        print("\nThe cost is an estimate from the prices in .env "
              f"({ledger.PRICE_IN_ENV}, {ledger.PRICE_OUT_ENV}), per million tokens.")
    else:
        print(f"\nSet {ledger.PRICE_IN_ENV} and {ledger.PRICE_OUT_ENV} in .env "
              "(per million tokens) to see an estimated cost.")
    print(cap_line)
    print("Only counts are kept: no prompt or reply text is ever stored.")
    return 0


def cmd_outcomes(args: argparse.Namespace) -> int:
    """What happened to each application. A report; it changes nothing."""
    from . import outcomes

    con = db.connect()
    try:
        if args.by:
            rows = outcomes.table(con, args.by)
        else:
            happened = outcomes.all_outcomes(con)
    finally:
        con.close()
    if args.by:
        if args.by == "source_kind":
            print("(the source that found each job first; later finds aren't recorded)")
        elif args.by == "referral":
            print("(referred: you chose \"Referred by\" on the job page; cold: you didn't)")
        head = "  ".join(f"{p.replace('_', ' '):>10}" for p in outcomes.POINTS)
        print(f"{'group':<30} {'n':>3}  {head}  closed  quiet  heard back+")
        for r in rows:
            counts = "  ".join(f"{r.counts[p]:>10}" for p in outcomes.POINTS)
            rate = (f"{r.rate:.0%}" if r.rate is not None
                    else f"too few to compare (<{outcomes.MIN_FOR_RATE})")
            print(f"{r.group:<30} {r.n:>3}  {counts}  {r.closed:>6}  {r.quiet:>5}  {rate}")
        if not rows:
            print("no applications have gone out yet")
    else:
        for o in happened:
            flags = (", closed" if o.closed else "") + (", quiet" if o.quiet else "")
            since = (f"  applied {plural(o.days_since_applied, 'day')} ago"
                     if o.days_since_applied is not None else "")
            print(f"[{o.job_id}] {o.point.replace('_', ' ')}{flags}{since}")
            print(f"     {o.title} at {o.company}")
        print()
        print(outcomes.summary(happened))
    print("Nothing here changed anything.")
    return 0


def cmd_export(args: argparse.Namespace) -> int:
    """Your applications as a CSV a spreadsheet opens. It changes nothing:
    the tracker is opened read only (plan 2026-12-14-export-applications)."""
    from . import export

    target = Path(args.to) if args.to else config.OUTPUT_DIR / export.filename()
    # Checked before anything is opened: a database target is never written.
    why = export.refused_target(target, config.DB_PATH)
    if why:
        print(f"Not written: {why}. Choose a .csv path; nothing was changed.")
        return 1
    try:
        con = export.connect_read_only(config.DB_PATH)
    except sqlite3.OperationalError:
        print(f"No tracker at {config.DB_PATH}; run `jsa init` first.")
        return 1
    try:
        n = export.write(con, target)
    finally:
        con.close()
    print(f"Wrote {plural(n, 'application')} to {target}")
    print("One row each, archived ones included. No notes, contacts, drafts, "
          "inbox text or profile details.")
    print("Nothing here changed anything.")
    return 0


# One value for the CLI and the dashboard; it lives with the lifecycle.
FOLLOW_UP_DAYS = approvals.FOLLOW_UP_DAYS


def _shown_path(path: str) -> str:
    """Relative to your folder when it is inside it; the paths are long enough."""
    from .config import HOME
    try:
        return str(Path(path).resolve().relative_to(HOME.resolve()))
    except ValueError:
        return path


def detected_channel(con, job_id: int) -> str:
    """Where the job's own link points (plan 22): linkedin, indeed, employer, other."""
    row = con.execute("SELECT j.url, c.name, c.careers_url FROM jobs j "
                      "JOIN companies c ON c.id = j.company_id WHERE j.id = ?",
                      (job_id,)).fetchone()
    if row is None:
        return "other"
    return approvals.channel(row["url"], row["name"], row["careers_url"])


def cmd_applied(args: argparse.Namespace) -> int:
    """Record that YOU submitted it, and exactly what you sent. Sends nothing."""
    cover = approvals.NOT_SENT if args.no_cover else args.cover
    con = db.connect()
    try:
        before = con.execute("SELECT applied_at FROM applications WHERE job_id = ?",
                             (args.job_id,)).fetchone()
        adding = bool(before and before["applied_at"])
        via = None if adding else (args.via or detected_channel(con, args.job_id))
        application_id, all_approved = approvals.mark_applied(
            con, args.job_id, when=args.date, resume=args.resume, cover=cover, via=via)
        line = _job_line(con, args.job_id)
        sent = approvals.submitted(con, application_id)
        edited = [s for s in sent if approvals.changed_since_approval(con, s)]
        left_out = approvals.unsent_drafts(con, args.job_id, sent)
        app_row = con.execute(
            "SELECT applied_at, next_action FROM applications WHERE id = ?",
            (application_id,)).fetchone()
        # The record is written once, so it can be looked at first.
        if args.check:
            con.rollback()
        else:
            con.commit()
    except approvals.ApprovalError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    finally:
        con.close()
    verb = "added to what was sent" if adding else "marked applied"
    if args.check:
        verb = "CHECK ONLY, nothing written. Would record"
    print(f"{verb}: application {application_id} -- {line}")
    print(f"  applied {db.local_time(app_row['applied_at'])} (your local time)"
          + (f" via {approvals.VIA_LABELS[via]}" if via else ""))
    if via and not args.via:
        print(f"  (the channel was read from the job's link; --via "
              f"{'|'.join(approvals.VIA)} says otherwise)")
    if not sent:
        # Not a refusal. The tracker records what happened; see ADR 0003 #4.
        print("  recorded as sent: nothing. No approved document on file, and "
              "none named.")
    else:
        print("  recorded as sent (fixed now; later drafts will not change it):"
              if not args.check else "  as sent:")
        for item in sent:
            print(f"    {item.describe()}")
            if item.path:
                print(f"      {_shown_path(item.path)}")
            if not item.sha256:
                print("      the file was not on disk, so its contents could "
                      "not be recorded")
    for item in edited:
        print(f"  warning: doc {item.document_id} was changed on disk after you "
              "approved it. What you sent is recorded; the approval covers the "
              "earlier file.")
    for row in left_out:
        label = row["kind"].replace("_", " ")
        flag = "--resume" if row["kind"] == "resume" else "--cover"
        how = (f"add {flag} {row['id']} when you record it" if args.check
               else f"add it:\n      jsa applied {args.job_id} {flag} {row['id']}")
        print(f"  not recorded: {label} doc {row['id']} v{row['version']} is not "
              f"approved, so it was not assumed sent. If it went out, {how}")
    if sent and not all_approved:
        print("  note: something recorded as sent was not approved.")
    if args.check:
        print("  run it again without --check to record this.")
    elif not adding and not app_row["next_action"]:
        # Without one, `jsa due` has nothing to show until three weeks of
        # silence. Suggested, never set: an intention is yours to state.
        from datetime import timedelta
        applied_on = db.local_date(app_row["applied_at"])
        follow_up = ((applied_on + timedelta(days=FOLLOW_UP_DAYS)).isoformat()
                     if applied_on else "YYYY-MM-DD")
        print()
        print("next: nothing will remind you about this until it has been "
              f"quiet for {approvals.QUIET_DAYS} days.")
        print("  To be reminded sooner, set a follow-up:")
        print(f'    jsa next {args.job_id} "follow up if no reply" --due {follow_up}')
        print(f"  When they reply:  jsa status {args.job_id} phone_screen  "
              "(or rejected, technical, ...)")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="jsa", description=__doc__)
    parser.add_argument(
        "-v", "--verbose", action="store_true",
        help="log per-call model, token and latency detail to stderr")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser(
        "init", help="set up your folder: profile, .env and tracker (never overwrites)"
    ).set_defaults(func=cmd_init)

    sub.add_parser(
        "doctor", help="what will not work yet in your profile and tracker"
    ).set_defaults(func=cmd_doctor)

    p_learn = sub.add_parser("learned", help="what your swipes have taught the ranking")
    p_learn.add_argument("--reset", action="store_true",
                         help="ignore every swipe so far (nothing is deleted)")
    p_learn.set_defaults(func=cmd_learned)

    p_ans = sub.add_parser("answers", help="copy-ready answers for a saved job's form")
    p_ans.add_argument("job_id", type=int)
    p_ans.add_argument("--regenerate", action="store_true",
                       help="draft the written answers again (one model call)")
    p_ans.set_defaults(func=cmd_answers)

    p_daily = sub.add_parser(
        "daily", help="backup, discovery and the inbox in one run, and what's new")
    p_daily.add_argument("--skip", help="comma-separated: backup, discover, inbox")
    p_daily.add_argument("--schedule-help", action="store_true",
                         help="print the command to schedule it yourself; runs nothing")
    p_daily.add_argument("--at", default="07:00", help="time for --schedule-help (HH:MM)")
    p_daily.set_defaults(func=cmd_daily)

    p_pass = sub.add_parser("pass", help="not interested: the posting leaves the matches")
    p_pass.add_argument("job_id", type=int)
    p_pass.set_defaults(func=cmd_pass, undo=False)
    p_unpass = sub.add_parser("unpass", help="undo a pass")
    p_unpass.add_argument("job_id", type=int)
    p_unpass.set_defaults(func=cmd_pass, undo=True)
    p_passed = sub.add_parser("passed", help="postings you passed, newest first")
    p_passed.add_argument("--limit", type=int, default=50)
    p_passed.set_defaults(func=cmd_passed)

    p_back = sub.add_parser(
        "backup", help="a verified copy of the tracker, drafts and profile")
    p_back.add_argument("--to", help="another folder (default: backups/ beside the tracker)")
    p_back.add_argument("--keep", type=int, help="manual copies to keep (default 10)")
    p_back.add_argument("--list", action="store_true", help="list the copies")
    p_back.add_argument("--check", action="store_true",
                        help="check the sent documents against their recorded hashes")
    p_back.set_defaults(func=cmd_backup)

    p_rest = sub.add_parser("restore", help="put a backup back (copies the current state first)")
    p_rest.add_argument("backup", help="the copy's folder, from `jsa backup --list`")
    p_rest.add_argument("--all", action="store_true",
                        help="also restore output/ and the profile")
    p_rest.add_argument("--yes", action="store_true", help="skip the typed confirmation")
    p_rest.set_defaults(func=cmd_restore)

    p_imp = sub.add_parser(
        "import-resume", help="turn your resume (.docx or PDF) into a draft profile")
    p_imp.add_argument("file", help="your resume: .docx, or a PDF with a text layer")
    p_imp.add_argument("--out", help="where to write the draft "
                       "(default profile/master_profile.draft.yaml)")
    p_imp.add_argument("--force", action="store_true",
                       help="replace an existing draft (never the live profile)")
    p_imp.set_defaults(func=cmd_import_resume)

    p_verify = sub.add_parser("verify", help="probe every feed in companies.yaml")
    p_verify.add_argument(
        "--write", action="store_true", help="record results back into companies.yaml"
    )
    p_verify.add_argument(
        "--country", help="probe only this country's employer list (e.g. CA, "
                          "GB or UK), "
                          "the one read when your profile also follows it; "
                          "your home country's code is the same as no flag")
    p_verify.set_defaults(func=cmd_verify)

    p_disc = sub.add_parser("discover", help="poll feeds and score listings")
    p_disc.add_argument("--min", type=float, default=0.35, help="minimum match score")
    p_disc.add_argument(
        "--all", action="store_true", help="include feeds not yet verified"
    )
    p_disc.set_defaults(func=cmd_discover)

    p_resc = sub.add_parser(
        "rescore", help="re-read pay and re-score stored listings (no network)")
    p_resc.set_defaults(func=cmd_rescore)

    p_match = sub.add_parser("matches", help="show unreviewed matches")
    p_match.add_argument("--limit", type=int, default=20)
    p_match.add_argument(
        "--per-company",
        type=int,
        default=3,
        help="max rows per company, so one large board can't fill the page",
    )
    _regions = load_regions()
    p_match.add_argument(
        "--near",
        choices=sorted(_regions) or None,
        metavar="REGION",
        help=(
            "only roles within commuting range of a region defined in your "
            "profile under job_search_preferences.regions"
            + (f" (available: {', '.join(sorted(_regions))})" if _regions else
               " (none defined yet)")
        ),
    )
    p_match.add_argument(
        "--remote", action="store_true", help="only fully remote roles"
    )
    p_match.add_argument(
        "--track",
        choices=["engineering", "sales"],
        help="engineering (tier 1) or sales (tier 2, ranked below by default)",
    )
    p_match.add_argument(
        "--search",
        help='roles by title, e.g. "support engineer, data analyst": commas mean '
             "or, each word must start a word in the title",
    )
    p_match.set_defaults(func=cmd_matches)

    p_enrich = sub.add_parser(
        "enrich", help="use an LLM to extract degree/clearance/stack facts")
    p_enrich.add_argument("--min", type=float, default=0.5,
                          help="only enrich listings scoring at least this")
    p_enrich.add_argument("--limit", type=int, default=200)
    p_enrich.add_argument("--workers", type=int, default=4)
    p_enrich.add_argument("--force", action="store_true",
                          help="re-enrich even if already done")
    p_enrich.add_argument("--job", type=int, action="append", metavar="ID",
                          help="redo just this posting, whatever its score; "
                               "repeatable. For a fact you know is wrong")
    p_enrich.set_defaults(func=cmd_enrich)

    p_serve = sub.add_parser("serve", help="local review dashboard")
    p_serve.add_argument("--host", default="127.0.0.1")
    p_serve.add_argument("--port", type=int, default=8765)
    p_serve.set_defaults(func=cmd_serve)

    p_demo = sub.add_parser("demo", help="try the dashboard on a fictional person and postings")
    p_demo.add_argument("page", nargs="?", default="questions",
                        choices=("questions", "seven-seconds", "best-take", "blind-tasting", "today"), help="the page to open")
    p_demo.add_argument("--port", type=int, default=8799)
    p_demo.add_argument("--no-open", action="store_true", help="don't open a browser")
    p_demo.set_defaults(func=cmd_demo)

    p_cadd = sub.add_parser("contact-add", help="record a person to reach out to")
    p_cadd.add_argument("--name", required=True)
    p_cadd.add_argument("--company", help="company name or slug already in the tracker")
    p_cadd.add_argument("--title")
    p_cadd.add_argument("--linkedin")
    p_cadd.add_argument("--email")
    p_cadd.add_argument(
        "--relationship", default="cold",
        choices=["cold", "warm", "alum", "referral", "recruiter", "friend"])
    p_cadd.add_argument("--notes")
    p_cadd.set_defaults(func=cmd_contact_add)

    sub.add_parser("contacts", help="list your contacts").set_defaults(
        func=cmd_contacts)

    p_odraft = sub.add_parser("outreach-draft", help="draft a message (never sends)")
    p_odraft.add_argument("--contact", type=int, required=True)
    p_odraft.add_argument("--job", type=int)
    p_odraft.add_argument(
        "--channel", default="linkedin_connect",
        choices=["linkedin_connect", "linkedin_dm", "email", "other"])
    p_odraft.add_argument(
        "--purpose", default="referral_ask",
        choices=["referral_ask", "informational", "follow_up", "thank_you"])
    p_odraft.set_defaults(func=cmd_outreach_draft)

    p_oshow = sub.add_parser("outreach-show", help="read a drafted message")
    p_oshow.add_argument("outreach_id", type=int)
    p_oshow.set_defaults(func=cmd_outreach_show)

    p_osent = sub.add_parser(
        "outreach-mark-sent",
        help="record that YOU sent it; this tool never transmits")
    p_osent.add_argument("outreach_id", type=int)
    p_osent.set_defaults(func=cmd_outreach_mark_sent)

    p_prep = sub.add_parser("prep", help="generate interview prep for an application")
    p_prep.add_argument("application_id", type=int)
    p_prep.add_argument(
        "--round", default="phone_screen",
        choices=["phone_screen", "technical", "system_design", "behavioral",
                 "onsite", "final"])
    p_prep.set_defaults(func=cmd_prep)

    p_pshow = sub.add_parser("prep-show", help="print a generated prep in full")
    p_pshow.add_argument("prep_id", type=int)
    p_pshow.set_defaults(func=cmd_prep_show)

    sub.add_parser(
        "tags", help="which of your profile tags match real postings"
    ).set_defaults(func=cmd_tags)

    p_tail = sub.add_parser("tailor", help="draft a resume or cover letter")
    p_tail.add_argument("job_id", type=int)
    p_tail.add_argument("--kind", choices=sorted(KIND_ARG), default="resume")
    p_tail.add_argument(
        "--force", action="store_true",
        help="draft a new version when one already exists")
    p_tail.set_defaults(func=cmd_tailor)

    p_coach = sub.add_parser(
        "coach", help="what your profile could add, for stronger resumes")
    p_coach.add_argument("--strict", action="store_true",
                         help="exit 1 when there is any finding")
    p_coach.set_defaults(func=cmd_coach)

    p_add = sub.add_parser(
        "add", help="add one job from a link, or from pasted text")
    p_add.add_argument("url", nargs="?",
                       help="a Greenhouse, Lever, Ashby, Workday or Recruitee posting link")
    p_add.add_argument("--company", help="the company's name")
    p_add.add_argument("--paste", action="store_true",
                       help="add a posting you copy in by hand (any site)")
    p_add.add_argument("--title", help="with --paste: the job title")
    p_add.add_argument("--link", help="with --paste: where the posting lives")
    p_add.add_argument("--location", help="with --paste: where the job is")
    p_add.add_argument("--file", help="with --paste: read the text from a file")
    p_add.add_argument("--no-enrich", action="store_true",
                       help="skip the model call that reads degree/clearance/years")
    p_add.set_defaults(func=cmd_add)

    p_find = sub.add_parser(
        "find", help="look for a LinkedIn or Indeed listing on the employer's own board")
    p_find.add_argument("company", help="the company, as the listing names it")
    p_find.add_argument("title", help="the job title, as the listing shows it")
    p_find.add_argument("--city", help="the city the listing names, or 'Remote'")
    p_find.add_argument("--link", help="the listing's link: kept as text, never opened")
    p_find.add_argument("--offline", action="store_true",
                        help="search the tracker only; request no board")
    p_find.set_defaults(func=cmd_find)

    p_fill = sub.add_parser(
        "fill", help="paste the real posting into a job that only has a stub")
    p_fill.add_argument("job_id", type=int)
    p_fill.add_argument("--file", help="read the text from a file")
    p_fill.add_argument("--location",
                        help="where the job is, e.g. 'Austin, TX' or "
                             f"'{countries.active().REMOTE_LABEL}'; replaces the stub's")
    p_fill.add_argument("--no-enrich", action="store_true",
                        help="skip the model call that reads degree/clearance/years")
    p_fill.set_defaults(func=cmd_fill)

    p_save = sub.add_parser("save", help="track a match as an application")
    p_save.add_argument("job_id", type=int)
    p_save.add_argument("--note")
    p_save.set_defaults(func=cmd_save)

    p_rev = sub.add_parser("review", help="list what is awaiting your decision")
    p_rev.add_argument("approval_id", type=int, nargs="?")
    p_rev.set_defaults(func=cmd_review)

    p_app = sub.add_parser("approve", help="record YOUR approval")
    p_app.add_argument("approval_id", type=int)
    p_app.add_argument("--note")
    p_app.set_defaults(func=cmd_approve)

    p_rej = sub.add_parser("reject", help="record YOUR rejection, with feedback")
    p_rej.add_argument("approval_id", type=int)
    p_rej.add_argument(
        "--feedback", required=True,
        help="what to change; kept as the record of why")
    p_rej.add_argument(
        "--reason", choices=approvals.REJECT_REASONS,
        help="optional: what kind of problem it was (you pick it; ADR 0024)")
    p_rej.set_defaults(func=cmd_reject)

    p_stage = sub.add_parser(
        "status", help="move an application to a later stage (you, not the tool)")
    p_stage.add_argument("job_id", type=int)
    p_stage.add_argument("stage", choices=list(approvals.STAGES), metavar="STAGE",
                         help="one of: " + ", ".join(approvals.STAGES))
    p_stage.add_argument("--note", help="what happened, kept in the trail")
    p_stage.set_defaults(func=cmd_status)

    p_inbox = sub.add_parser(
        "inbox", help="replies to your applications, from your mailbox (read-only)")
    p_inbox.add_argument("--no-fetch", action="store_true",
                         help="list what is already waiting; do not read the mailbox")
    inbox_sub = p_inbox.add_subparsers(dest="action")
    p_ic = inbox_sub.add_parser("confirm", help="move the application as suggested")
    p_ic.add_argument("reply_id", type=int)
    p_ic.add_argument("--stage", choices=list(approvals.STAGES), metavar="STAGE",
                      help="a different stage than the one suggested")
    p_ic.add_argument("--back", action="store_true",
                      help="yes, move it back before applied")
    p_ia = inbox_sub.add_parser(
        "ack", help="note a reply that moves nothing (a 'thank you for applying'); "
                    "with no number, every pending receipt")
    p_ia.add_argument("reply_id", type=int, nargs="?")
    p_id = inbox_sub.add_parser("dismiss", help="ignore these replies")
    p_id.add_argument("reply_id", type=int, nargs="+")
    p_inbox.set_defaults(func=cmd_inbox)

    p_next = sub.add_parser("next", help="set the next action for a job")
    p_next.add_argument("job_id", type=int)
    p_next.add_argument("action", help='e.g. "follow up with the recruiter"')
    p_next.add_argument("--due", help="YYYY-MM-DD")
    p_next.set_defaults(func=cmd_next)

    p_due = sub.add_parser("due", help="what is due, overdue, or gone quiet")
    p_due.add_argument("--days", type=int, default=7,
                       help="how far ahead to look (default 7)")
    p_due.set_defaults(func=cmd_due)

    p_co = sub.add_parser("companies", help="what each company's postings ask for in "
                          "education")
    p_co.add_argument("--sort", choices=["open", "certs"], default="open",
                      help="by share open to equivalent experience (default), or naming "
                           "a certification")
    p_co.add_argument("--min", type=int, default=10,
                      help="only companies with at least this many open postings")
    p_co.set_defaults(func=cmd_companies)

    p_use = sub.add_parser("usage", help="how many model calls, and their tokens")
    p_use.add_argument("--days", type=int, default=7, help="how far back (default 7)")
    p_use.add_argument("--by", choices=["purpose", "model", "day"], default="purpose")
    p_use.set_defaults(func=cmd_usage)

    p_out = sub.add_parser("outcomes", help="what happened to each application")
    p_out.add_argument("--by", choices=["source_kind", "role_kind", "cover_letter",
                                        "redrafted", "speed", "via", "age", "referral"],
                       help="plain counts per group instead of the list")
    p_out.set_defaults(func=cmd_outcomes)

    p_exp = sub.add_parser("export", help="your applications as a spreadsheet file (CSV)")
    p_exp.add_argument("--to", metavar="PATH",
                       help="where to write it (default: output/applications-<date>.csv)")
    p_exp.set_defaults(func=cmd_export)

    p_done = sub.add_parser("applied", help="record that YOU submitted it")
    p_done.add_argument("job_id", type=int)
    p_done.add_argument("--date", help="ISO timestamp; defaults to now")
    p_done.add_argument(
        "--resume", type=int, metavar="DOC",
        help="the resume document you sent (default: the newest you approved)")
    p_cover = p_done.add_mutually_exclusive_group()
    p_cover.add_argument(
        "--cover", type=int, metavar="DOC",
        help="the cover letter you sent (default: the newest you approved)")
    p_cover.add_argument(
        "--no-cover", action="store_true", help="you sent no cover letter")
    p_done.add_argument(
        "--via", choices=approvals.VIA,
        help="where you applied (default: read from the job's link)")
    p_done.add_argument(
        "--check", action="store_true",
        help="show what would be recorded, and write nothing")
    p_done.set_defaults(func=cmd_applied)

    sub.add_parser(
        "env", help="show where config and the API key are coming from"
    ).set_defaults(func=cmd_env)

    sub.add_parser(
        "models", help="check which LLM models this account can actually call"
    ).set_defaults(func=cmd_models)

    args = parser.parse_args(argv)
    # Windows pipes and redirects default to cp1252, which cannot encode "⚑" or
    # the en dash in a pay range: `jsa matches > file.txt` crashed mid-list.
    # Degrade the character, never the command.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")
    from .log import configure
    configure(getattr(args, "verbose", False))
    from . import ledger, llm
    from .llm import LLMError

    previous = ledger.install()            # count every model call (plan 26)
    try:
        return args.func(args)
    except ConfigError as exc:
        print(f"config error: {exc}", file=sys.stderr)
        return 2
    except LLMError as exc:
        # A missing key is a setup step, not a crash. Walking the README with
        # no key printed a twenty-line traceback with the useful sentence at
        # the bottom, which reads as a broken tool.
        print(f"error: {exc}", file=sys.stderr)
        return 2
    finally:
        llm.recorder = previous


if __name__ == "__main__":
    raise SystemExit(main())
