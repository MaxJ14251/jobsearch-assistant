"""`jsa demo`: the dashboard on a fictional person and fictional postings.

Everything is made in a throwaway folder and served from there, on its own
port, by a separate process that is handed only the few system variables it
needs, so no key and no path to your files. Your tracker and profile are
never opened. (Importing jsa reads your .env, as every command does; nothing
from it is passed on.)
"""

from __future__ import annotations

import hashlib
import os
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import threading
import time
import webbrowser
from datetime import datetime, timedelta, timezone
from pathlib import Path

import yaml

from .config import RESOURCES, ROOT

DEMO = RESOURCES / "demo"
PORT = 8799
START = "/questions"
PAGES = {"questions": "/questions", "seven-seconds": "/seven-seconds", "best-take": "/best-take",
         "blind-tasting": "/blind-tasting", "today": "/today"}
# Saved, so Pipeline and Today aren't empty. Never applied: only a person's own
# action records that, on made-up jobs too.
SAVED = 5


def postings() -> list[dict]:
    out = []
    for path in sorted(DEMO.glob("postings_*.yaml")):
        out += yaml.safe_load(path.read_text(encoding="utf-8"))
    return out


def fill(con, profile: dict, now: datetime | None = None) -> int:
    """The fictional postings into a tracker, scored the way discovery does."""
    from . import approvals, db, salary
    from .config import Preferences
    from .scoring import dedup_key, job_track, score_parts

    now = now or datetime.now(timezone.utc)
    prefs = Preferences.from_profile(profile)
    kept = []
    for n, p in enumerate(postings()):
        slug = "".join(c if c.isalnum() else "-" for c in p["company"].lower())
        company = db.upsert_company(con, name=p["company"], slug=slug)
        source = db.upsert_source(con, name=f"{slug}-demo", kind="manual",
                                  url="https://demo.example/", company_id=company)
        job = {"title": p["title"], "location": p["location"], "remote": p["remote"],
               "description": p["description"], "salary_min": p.get("salary_min"),
               "salary_max": p.get("salary_max"),
               "salary_period": "year" if p.get("salary_min") else None}
        if not p.get("salary_min"):
            job.update(salary.columns(salary.extract(p["description"])))
        score, reasons, parts = score_parts(job, prefs)
        if score <= 0:
            continue
        posted = now - timedelta(days=(n * 7) % 24, hours=(n * 5) % 24)
        job_id, _ = db.upsert_job(con, {
            **job, "company_id": company, "source_id": source, "external_id": f"demo-{n}",
            "url": f"https://demo.example/{slug}/{n}",
            "description_hash": hashlib.sha256(p["description"].encode()).hexdigest(),
            "posted_at": posted.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "dedup_key": dedup_key(company, p["title"], p["location"]),
            "track": job_track(p["title"], prefs),
            "match_score": score, "match_reasons": reasons, "match_parts": parts})
        kept.append((score, job_id))
    kept.sort(reverse=True)
    for _, job_id in kept[3:3 + 4 * SAVED:4]:
        approvals.save_application(con, job_id)
    con.commit()
    return len(kept)


def draft_resume(con, profile: dict, output: Path) -> int | None:
    """One resume for the first saved job: the profile's own bullets, chosen
    the way drafting chooses them, with no model. It waits in Review like any
    draft: only a person approves."""
    from . import approvals, render, tailor
    from .listing import coverage
    job = con.execute("SELECT j.*, c.name AS company FROM applications a JOIN jobs j ON j.id = a.job_id "
                      "JOIN companies c ON c.id = j.company_id ORDER BY a.id").fetchall()
    if not job:
        return None
    # The saved job that names the most of this profile shows the most.
    claimed, blocking = tailor.profile_terms(profile)
    job = max(job, key=lambda r: len({t for x in coverage(r["description"], claimed, blocking) for t in x.terms}))
    picked = tailor.select_bullets(profile, job["description"], job["track"], title=job["title"])
    draft = tailor.TailoredDraft(
        job_id=job["id"], summary=" ".join(profile["summaries"][0]["text"].split()),
        bullets=[tailor.DraftBullet(b.id, b.text) for b in picked], model="none (demo)",
        skills=tailor.order_skills(profile, job["description"]))
    path = output / "demo-resume-v1.docx"
    render.render_resume(draft, profile, dict(job), path)
    doc = render.record(con, job_id=job["id"], kind="resume", path=path, draft=draft, prompt_hash="")
    approvals.set_document_pointer(con, con.execute(
        "SELECT id FROM applications WHERE job_id = ?", (job["id"],)).fetchone()[0], "resume", doc)
    approvals.queue(con, "document", doc, f"resume v1 for {job['title']}")
    con.commit()
    return doc


def make_home(folder: Path) -> int:
    """A scratch JSA_HOME: the fictional profile and a filled tracker."""
    from . import db
    (folder / "profile").mkdir(parents=True, exist_ok=True)
    (folder / "output").mkdir(exist_ok=True)
    shutil.copy(DEMO / "profile.yaml", folder / "profile" / "master_profile.yaml")
    db.init_db(folder / "jobsearch.db")
    con = db.connect(folder / "jobsearch.db")
    try:
        profile = yaml.safe_load((DEMO / "profile.yaml").read_text(encoding="utf-8"))
        count = fill(con, profile)
        draft_resume(con, profile, folder / "output")
        return count
    finally:
        con.close()


def clean_env(home: Path) -> dict[str, str]:
    """Only what a Python process needs to start: an allowlist, so a key can't
    slip through under a name nobody thought of."""
    keep = {"PATH", "HOME", "USERPROFILE", "SYSTEMROOT", "WINDIR", "COMSPEC", "PATHEXT", "TEMP", "TMP",
            "TMPDIR", "LANG", "LC_ALL", "LC_CTYPE", "TZ", "APPDATA", "LOCALAPPDATA", "PYTHONPATH",
            "PYTHONIOENCODING", "PYTHONUTF8", "VIRTUAL_ENV", "NUMBER_OF_PROCESSORS"}
    env = {k: v for k, v in os.environ.items() if k.upper() in keep}
    env["JSA_HOME"] = str(home)
    env["PYTHONPATH"] = os.pathsep.join(
        x for x in (str(ROOT), env.get("PYTHONPATH", "")) if x)
    return env


def free_port(wanted: int) -> int:
    for port in range(wanted, wanted + 20):
        with socket.socket() as s:
            try:
                s.bind(("127.0.0.1", port))
                return port
            except OSError:
                continue
    raise OSError(f"no free port from {wanted} to {wanted + 19}")


def _open_when_up(url: str, port: int) -> None:
    for _ in range(100):
        try:
            socket.create_connection(("127.0.0.1", port), 0.2).close()
        except OSError:
            time.sleep(0.2)
            continue
        webbrowser.open(url)
        return


def run(port: int = PORT, open_browser: bool = True, page: str = "questions") -> int:
    port = free_port(port)
    # ignore_cleanup_errors: on Windows the tracker may still be held for a
    # moment after the server stops.
    with tempfile.TemporaryDirectory(prefix="jsa-demo-", ignore_cleanup_errors=True) as tmp:
        count = make_home(Path(tmp))
        url = f"http://127.0.0.1:{port}{PAGES.get(page, START)}"
        print(f"{count} fictional postings, one fictional person. Your own files are not used.\n"
              f"Open {url}  (ctrl-c to stop; the demo's folder is then removed)", flush=True)
        if open_browser:
            threading.Thread(target=_open_when_up, args=(url, port), daemon=True).start()
        # A closed terminal or a plain kill stops the server too.
        def stop(*_):
            raise KeyboardInterrupt
        for name in ("SIGTERM", "SIGBREAK", "SIGHUP"):
            if hasattr(signal, name) and threading.current_thread() is threading.main_thread():
                signal.signal(getattr(signal, name), stop)
        child = subprocess.Popen([sys.executable, "-m", "jsa", "serve", "--port", str(port)],
                                 env=clean_env(Path(tmp)), cwd=tmp)
        try:
            return child.wait()
        except KeyboardInterrupt:
            return 0
        finally:
            if child.poll() is None:
                child.terminate()
            child.wait()
