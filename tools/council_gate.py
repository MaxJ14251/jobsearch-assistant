"""Is a branch a small fix the council chair may merge on its own?

The owner decided on 2026-12-04 (ADR 0039) that the council may merge small
fixes only, and that "small" is a mechanical check, not the chair's
judgment: an agent can talk itself into calling a big change small. The
limits live in docs/council-rules.md, which only the owner changes.

    python tools/council_gate.py --base main --branch fix/some-bug [--json]

Exit 0: small. Exit 1: not small (the reasons are printed). Exit 2: error.
This decides size only. The votes, the tests and the switches in
docs/council-rules.md are the chair's other conditions.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

RULES = Path("docs/council-rules.md")
STOP_FILE = "COUNCIL-STOP"


class GateError(Exception):
    pass


def git(repo: Path, *args: str) -> str:
    done = subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True, text=True, encoding="utf-8",
    )
    if done.returncode != 0:
        raise GateError(f"git {' '.join(args)}: {done.stderr.strip()}")
    return done.stdout


def read_rules(text: str) -> dict:
    """The gate's limits from docs/council-rules.md's `Key: value` lines."""

    def value(key: str) -> str:
        m = re.search(rf"^{re.escape(key)}:\s*(.+?)\s*$", text, re.M)
        if not m:
            raise GateError(f"docs/council-rules.md has no '{key}:' line")
        return m.group(1)

    try:
        max_lines = int(value("Max lines changed"))
        max_files = int(value("Max files changed"))
    except ValueError as exc:
        raise GateError(f"docs/council-rules.md: {exc}") from exc
    prefixes = [p.strip() for p in value("Branch prefixes").split(",") if p.strip()]

    # The bullet list right under "Protected paths".
    protected: list[str] = []
    m = re.search(r"^Protected paths.*\n((?:\s*\n)?(?:- .+\n?)+)", text, re.M)
    if not m:
        raise GateError("docs/council-rules.md has no 'Protected paths' list")
    for line in m.group(1).splitlines():
        if line.startswith("- "):
            protected.append(line[2:].strip())
    return {
        "max_lines": max_lines,
        "max_files": max_files,
        "prefixes": prefixes,
        "protected": protected,
    }


def is_protected(path: str, protected: list[str]) -> bool:
    for p in protected:
        if p.endswith("/"):
            if path.startswith(p):
                return True
        elif path == p:
            return True
    return False


def check(repo: Path, base: str, branch: str, rules: dict) -> list[str]:
    """Reasons the branch is not small; empty when it is."""
    reasons: list[str] = []
    short = branch.removeprefix("refs/heads/")
    if not any(short.startswith(p) for p in rules["prefixes"]):
        reasons.append(
            f"branch '{short}' doesn't start with {', '.join(rules['prefixes'])}"
        )

    merge_base = git(repo, "merge-base", base, branch).strip()
    if merge_base == git(repo, "rev-parse", branch).strip():
        reasons.append("the branch has no commits ahead of the base")
        return reasons

    # --no-renames: a rename shows as a delete plus an add, and both refuse.
    status = git(repo, "diff", "--no-renames", "--name-status", merge_base, branch)
    numstat = git(repo, "diff", "--no-renames", "--numstat", merge_base, branch)

    files: list[str] = []
    for line in status.splitlines():
        if not line.strip():
            continue
        kind, path = line.split("\t", 1)
        files.append(path)
        if kind.startswith("D"):
            reasons.append(f"deletes {path}")
        if is_protected(path, rules["protected"]):
            reasons.append(f"touches protected path {path}")

    total = 0
    for line in numstat.splitlines():
        if not line.strip():
            continue
        added, removed, path = line.split("\t", 2)
        if added == "-" or removed == "-":
            reasons.append(f"binary file {path}")
            continue
        total += int(added) + int(removed)

    if len(files) > rules["max_files"]:
        reasons.append(f"{len(files)} files changed (limit {rules['max_files']})")
    if total > rules["max_lines"]:
        reasons.append(f"{total} lines changed (limit {rules['max_lines']})")
    return reasons


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--base", default="main")
    ap.add_argument("--branch", default="HEAD")
    ap.add_argument("--repo", default=".", help="any worktree of the repo")
    ap.add_argument("--rules", help="rules file (default: the base's copy)")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    repo = Path(args.repo)

    try:
        # The main checkout holds the stop file: the parent of the shared
        # .git directory, whichever worktree we were started from.
        common = Path(git(repo, "rev-parse", "--path-format=absolute",
                          "--git-common-dir").strip())
        if (common.parent / STOP_FILE).exists():
            raise GateError(f"{STOP_FILE} exists: the owner stopped the council")
        if args.rules:
            text = Path(args.rules).read_text(encoding="utf-8")
        else:
            # The base's copy, so a branch can't loosen its own gate.
            text = git(repo, "show", f"{args.base}:{RULES.as_posix()}")
        rules = read_rules(text)
        reasons = check(repo, args.base, args.branch, rules)
    except GateError as exc:
        if args.json:
            print(json.dumps({"small": False, "error": str(exc)}))
        else:
            print(f"error: {exc}", file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps({"small": not reasons, "reasons": reasons}))
    elif reasons:
        print("NOT SMALL:")
        for r in reasons:
            print(f"  - {r}")
    else:
        print("SMALL: passes every limit in docs/council-rules.md")
    return 0 if not reasons else 1


if __name__ == "__main__":
    sys.exit(main())
