# Plan: The pre-commit hook finds Python in a worktree
Status: proposed
Refinement passes: 0
Proposed: 2026-12-04 (the owner asked for this one directly, to be the council's first review)
Approved:

## Goal
A commit made from a git worktree (the builder's `.claude/worktrees/...`,
the council's branches) runs the personal-data scan with the project's
Python and commits when the scan is clean, instead of being refused
because no Python was found.

## Why
Seen 2026-12-04 committing the council on `council/chain-of-command` from
`.claude/worktrees/council`: the commit was refused with the scanner's
exit 49 and Windows' "Python was not found ... Microsoft Store" message.
Nothing was committed until the hook was handed a Python by hand.

The cause, read in `.githooks/pre-commit`: it looks for
`.venv/Scripts/python.exe` and `.venv/bin/python` relative to the current
folder, then `python3` and `python` on PATH. A worktree has no `.venv`
(it lives in the main checkout only), and on this machine `python3` on
PATH is the Windows Store stub (an App Execution Alias), which exits 49
without running anything. So every builder or council commit from a
worktree is refused, or depends on luck in PATH order.

## Done when
- A test in `tests/test_release.py` fails before the change and passes
  after: from a worktree of a throwaway repo with no `.venv` of its own,
  the hook uses the main checkout's `.venv` Python.
- `test_pre_commit_hook_prefers_the_venv_python` still passes.
- The hook never picks a Python under a `WindowsApps` folder.
- If no Python is found at all, the hook still refuses the commit (exit 1)
  with a message naming what it looked for. Failing open is not allowed:
  the scan is the repo's privacy guard.
- A real commit from a worktree in this repo succeeds with no help, and
  the scan's "clean" line shows in its output.
- Full suite passes; `tools/scan_secrets.py` clean.

## Steps
1. Test first: in `tests/test_release.py`, build a throwaway repo with a
   fake `.venv` Python (a tiny script that records it was called and runs
   the real interpreter), add a worktree, and run the hook from the
   worktree with a PATH that holds no Python. Expect the fake to be called.
2. In `.githooks/pre-commit`, after the current folder's `.venv`, try the
   main checkout's: its root is the parent of
   `git rev-parse --path-format=absolute --git-common-dir`. Skip any
   candidate whose path contains `WindowsApps`.
3. When nothing is found, print the places tried and exit 1.
4. CHANGELOG line under Unreleased (contributor-facing).

## Out of scope
- Creating a `.venv` in worktrees, or symlinking one.
- Changing what the scanner checks.
- `--no-verify` anywhere, ever.

## Paid model calls
None.

## Owner decisions
None.

## Risks and undo
- A hook that runs the wrong Python could pass a commit unscanned: the
  "never fail open" condition and its test guard that.
- `.githooks/` is a protected path in `docs/council-rules.md`, so this is
  not a small fix by the gate's rules: merging it waits for the owner.
- Undo: revert the commit.

## Refinement log
- 2026-12-04: written by the owner's session at the owner's request, as
  the council's first plan to review; not drafted by the brainstormer.

## Council 2026-12-04
Not unanimous: 4 YES, 1 NO (qa-security veto). Status stays `proposed`;
`Council approves plans` is off in any case. The owner decides.

Votes:
- tech-lead: VOTE: YES - four files, fail-closed, meets the amended "Done when".
- explorer: VOTE: YES - large blast radius, but it reaches worktree runs only; no caller breaks.
- red-team: VOTE: YES - no open blockers; the remaining risks are minors.
- builder: VOTE: YES - clear and buildable, about 3 to 4 hours across 4 files.
- qa-security: VOTE: NO - (1) a linked worktree whose main profile can't be
  resolved still prints clean with 0 values checked (fail open); (2) running
  the realpath-resolved venv Python on POSIX drops the venv and PyYAML. Fix
  both and add the missing tests, and the vote changes to YES.

Size: major (`.githooks/` and `tools/scan_secrets.py` are protected paths;
over 50 lines).

### Final Design (tech-lead, after the red team's critique)
1. Tests first. They fail on the current code.
2. Hook: find the main checkout in a subshell with `GIT_DIR`,
   `GIT_WORK_TREE` and `GIT_INDEX_FILE` unset:
   `common=$(cd "$(git rev-parse --git-common-dir)" && pwd -P)`,
   `main=$(dirname "$common")`, used only if `$main/tools/scan_secrets.py`
   exists. No `--path-format=absolute`. Quote every path.
3. Hook candidates, in order: `./.venv/Scripts/python.exe`,
   `./.venv/bin/python`, `$main/.venv/Scripts/python.exe`,
   `$main/.venv/bin/python`, then `python3` and `python` from PATH. Reject
   a candidate whose lowercased path contains `windowsapps`, or one that
   fails `-c "import sys"`.
4. No Python found: list the places tried on stderr and exit 1. The scanner
   call is unchanged and keeps `GIT_INDEX_FILE`.
5. Scanner: `personal_values()` falls back to the main checkout's profile
   only when `ROOT/.git` is a file and the folder above the common dir holds
   `tools/scan_secrets.py` and `.git`. The clean line adds a count only:
   `(personal values checked: N)`.
6. CHANGELOG line under Unreleased.

Files: `.githooks/pre-commit`, `tools/scan_secrets.py`,
`tests/test_release.py`, `CHANGELOG.md`.

Amendments the Design makes to this plan:
- Out of scope becomes "changing which values the scanner checks".
- Steps name the scanner and drop `--path-format`.
- Done when gains "a worktree scan reads the main checkout's profile, N > 0".
- Risks gain "a main venv without PyYAML makes the scanner exit 2, and the
  commit is refused (fails closed)".

### What it would take to turn the NO into YES (qa-security)
- A linked worktree (`.git` is a file) whose main profile can't be resolved
  exits 2 (`ScannerUnavailable`), not clean. The fresh-clone path applies
  only when `.git` is a directory or absent.
- Use the resolved path only for the `windowsapps` match; run the candidate
  path as found.
- The Python-side lookup must not call git under an inherited `GIT_DIR` or
  `GIT_INDEX_FILE`. For example, parse the `.git` file's `gitdir:` line,
  relative paths included.
- Tests to add: an unresolvable main profile exits 2; the venv Python runs
  unresolved; `commit <path>` from a worktree; a path with a space; N > 0
  from a worktree; a warning when N = 0; a `.git` file pointing elsewhere
  reads no foreign profile; a fake `python3` that exits 49 is skipped; and
  `tests/test_history_scan.py` gives the same result in a worktree and in
  the main checkout.
- Fixtures: build the fictional email at runtime, from parts, in a temp dir,
  not on an `example.com`-style placeholder.
- Label N as including derived fragments.

### Open majors and dissent
- Dissent: qa-security's two fail-open findings above.
- Debt (explorer): the main-checkout lookup exists twice, in sh and in
  Python. The `windowsapps` test runs on POSIX only; on Windows the probe
  and the real worktree commit cover it.
- Disputed minor, kept on record: the red team suggested the hook pass the
  profile path in an env var. The tech lead kept the lookup in the scanner,
  because the builder also runs the scanner by hand in worktrees. The red
  team accepted that.
- Note: a hook that uses the main checkout's venv runs code from outside
  the worktree under review. The council finds that acceptable; it should
  be stated.

Council recommendation: revise first, then approve. Fold qa-security's
fail-closed changes and tests into the Design. Once those are in, every
member's conditions are met.
