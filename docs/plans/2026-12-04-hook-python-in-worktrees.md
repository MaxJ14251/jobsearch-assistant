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
