"""PreToolUse hook for the agent council (ADR 0039).

Claude Code runs this before a tool call and passes the call as JSON on
stdin. Exit 2 blocks the call, and stderr tells the agent why. Exit 0
lets it through.

    council_guard.py qa     the qa-security agent's limits (its frontmatter):
                            Write/Edit only under tests/; Bash only the test
                            suite, the scanners and read-only git.
    council_guard.py stop   every session (.claude/settings.json): while
                            COUNCIL-STOP exists in the main checkout, no
                            git merge, git push or gh pr merge.

Stdlib only: the hook may run outside the project's venv.
"""

from __future__ import annotations

import json
import os
import re
import shlex
import subprocess
import sys
from pathlib import Path

STOP_FILE = "COUNCIL-STOP"

# One command per call: anything that chains, pipes, redirects or
# substitutes could hide a second command behind an allowed first word.
SHELL_META = re.compile(r"[;&|<>`\n\r]|\$\(")

READ_ONLY_GIT = {"diff", "log", "show", "status", "rev-parse", "merge-base",
                 "ls-files"}
SCANNERS = {"tools/scan_secrets.py", "tools/scan_history.py"}


def block(reason: str) -> int:
    print(f"council guard: {reason}", file=sys.stderr)
    return 2


def _repo_root(start: Path) -> Path | None:
    for d in [start, *start.parents]:
        if (d / ".git").exists():
            return d
    return None


def qa_path_ok(file_path: str, cwd: str) -> bool:
    """True when the file is under tests/ of the worktree it belongs to."""
    p = Path(file_path)
    if not p.is_absolute():
        p = Path(cwd) / p
    p = Path(os.path.normpath(p))
    root = _repo_root(p.parent)
    if root is None:
        return False
    rel = p.relative_to(root).parts
    return len(rel) >= 2 and rel[0] == "tests" and ".." not in rel


def qa_command_ok(command: str) -> tuple[bool, str]:
    if SHELL_META.search(command):
        return False, "one command at a time: no ; & | < > ` or $( )"
    try:
        words = shlex.split(command)
    except ValueError as exc:
        return False, f"can't parse the command ({exc})"
    if not words:
        return False, "empty command"
    exe = Path(words[0].replace("\\", "/")).name.lower()
    rest = words[1:]
    if exe.endswith(("python", "python.exe", "python3", "python3.exe")):
        if rest[:2] == ["-m", "unittest"]:
            return True, ""
        if rest and rest[0].replace("\\", "/") in SCANNERS:
            return True, ""
        if rest and any(rest[0].replace("\\", "/").endswith("/" + s)
                        for s in SCANNERS):
            return True, ""
        return False, "python may run only -m unittest or the scanners"
    if exe in {"node", "node.exe"}:
        if rest[:1] == ["--test"]:
            return True, ""
        return False, "node may run only --test"
    if exe in {"git", "git.exe"}:
        # `-c key=value` can make git run a program (core.fsmonitor,
        # core.pager, diff.external), so it is refused outright. Skip
        # `-C <dir>` and flags like --no-pager before the subcommand.
        if "-c" in rest or any(w.startswith("--config") for w in rest):
            return False, "git -c / --config is not allowed"
        i = 0
        while i < len(rest) and rest[i].startswith("-"):
            i += 2 if rest[i] == "-C" else 1
        sub = rest[i] if i < len(rest) else ""
        if sub in READ_ONLY_GIT:
            if sub == "diff" and "--output" in " ".join(rest):
                return False, "git diff --output writes a file"
            return True, ""
        return False, f"git {sub or '(none)'} is not read-only"
    return False, f"'{exe}' is not a test, scanner or read-only git command"


def guard_qa(call: dict) -> int:
    tool = call.get("tool_name", "")
    tin = call.get("tool_input") or {}
    cwd = call.get("cwd") or os.getcwd()
    if tool in {"Write", "Edit"}:
        path = tin.get("file_path", "")
        if not qa_path_ok(path, cwd):
            return block(f"qa-security writes only under tests/ (not {path})")
        return 0
    if tool == "Bash":
        ok, why = qa_command_ok(tin.get("command", ""))
        return 0 if ok else block(why)
    return 0


def _main_checkout(cwd: str) -> Path | None:
    try:
        out = subprocess.run(
            ["git", "-C", cwd, "rev-parse", "--path-format=absolute",
             "--git-common-dir"],
            capture_output=True, text=True, timeout=10,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if out.returncode != 0:
        return None
    return Path(out.stdout.strip()).parent


MERGE_OR_PUSH = re.compile(r"\bgit\b.*\b(merge|push)\b|\bgh\s+pr\s+merge\b")


def guard_stop(call: dict) -> int:
    if call.get("tool_name") != "Bash":
        return 0
    command = (call.get("tool_input") or {}).get("command", "")
    if not MERGE_OR_PUSH.search(command):
        return 0
    cwd = call.get("cwd") or os.getcwd()
    roots = {Path(os.environ["CLAUDE_PROJECT_DIR"])} if os.environ.get(
        "CLAUDE_PROJECT_DIR") else set()
    main = _main_checkout(cwd)
    if main:
        roots.add(main)
    if any((r / STOP_FILE).exists() for r in roots):
        return block(f"{STOP_FILE} exists, so merging and pushing are stopped. "
                     "The owner deletes the file to resume.")
    return 0


def main(argv: list[str]) -> int:
    if len(argv) != 2 or argv[1] not in {"qa", "stop"}:
        print("usage: council_guard.py qa|stop", file=sys.stderr)
        return 1
    try:
        call = json.load(sys.stdin)
    except ValueError:
        return block("couldn't read the tool call")
    return guard_qa(call) if argv[1] == "qa" else guard_stop(call)


if __name__ == "__main__":
    sys.exit(main(sys.argv))
