"""`jsa demo`: the dashboard on a fictional person and fictional postings.

Everything is made in a throwaway folder and served from there, on its own
port, by a separate process whose environment holds no key and no path to
your files. Your tracker, profile and .env are never opened.
"""

from __future__ import annotations

import hashlib
import os
import shutil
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
# Titles saved or applied to, so Pipeline and Today aren't empty.
STAGES = ("saved", "saved", "applied", "applied", "phone_screen")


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
    for (_, job_id), stage in zip(kept[3:3 + 4 * len(STAGES):4], STAGES):
        approvals.save_application(con, job_id)
        if stage != "saved":
            approvals.set_stage(con, job_id, "applied")
        if stage == "phone_screen":
            approvals.set_stage(con, job_id, stage)
    con.commit()
    return len(kept)


def make_home(folder: Path) -> int:
    """A scratch JSA_HOME: the fictional profile and a filled tracker."""
    from . import db
    (folder / "profile").mkdir(parents=True, exist_ok=True)
    (folder / "output").mkdir(exist_ok=True)
    shutil.copy(DEMO / "profile.yaml", folder / "profile" / "master_profile.yaml")
    db.init_db(folder / "jobsearch.db")
    con = db.connect(folder / "jobsearch.db")
    try:
        return fill(con, yaml.safe_load((DEMO / "profile.yaml").read_text(encoding="utf-8")))
    finally:
        con.close()


def clean_env(home: Path) -> dict[str, str]:
    """This environment without any key or path of the app's own."""
    drop = ("JSA_", "NVIDIA_", "MUSE_", "USAJOBS_", "ADZUNA_", "REED_", "GMAIL_", "IMAP_")
    env = {k: v for k, v in os.environ.items()
           if not k.upper().startswith(drop) and "API_KEY" not in k.upper()}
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


def run(port: int = PORT, open_browser: bool = True) -> int:
    port = free_port(port)
    # ignore_cleanup_errors: on Windows the tracker may still be held for a
    # moment after the server stops.
    with tempfile.TemporaryDirectory(prefix="jsa-demo-", ignore_cleanup_errors=True) as tmp:
        count = make_home(Path(tmp))
        url = f"http://127.0.0.1:{port}{START}"
        print(f"{count} fictional postings, one fictional person. Your own files are not used.\n"
              f"Open {url}  (ctrl-c to stop; the demo's folder is then removed)", flush=True)
        if open_browser:
            threading.Thread(target=_open_when_up, args=(url, port), daemon=True).start()
        child = subprocess.Popen([sys.executable, "-m", "jsa", "serve", "--port", str(port)],
                                 env=clean_env(Path(tmp)), cwd=tmp)
        try:
            return child.wait()
        except KeyboardInterrupt:
            child.terminate()
            child.wait()
            return 0
