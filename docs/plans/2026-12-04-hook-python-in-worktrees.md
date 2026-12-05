# Plan: The pre-commit hook finds Python in a worktree
Status: built on plan/hook-python-in-worktrees (bf79a73)
Refinement passes: 0
Proposed: 2026-12-04 (the owner asked for this one directly, to be the council's first review)
Approved: 2026-12-04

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
- A worktree scan reads the main checkout's profile, N > 0.
- A real `git worktree add` commit on this Windows machine succeeds with no
  help and N > 0, and the scan's "clean" line shows in its output
  (mandatory; verified 2026-12-04 after the merge, see Build notes).
- Full suite passes; `tools/scan_secrets.py` clean.

## Steps
1. Test first: in `tests/test_release.py`, build a throwaway repo with a
   fake `.venv` Python (a tiny script that records it was called and runs
   the real interpreter), add a worktree, and run the hook from the
   worktree with a PATH that holds no Python. Expect the fake to be called.
2. In `.githooks/pre-commit`, after the current folder's `.venv`, try the
   main checkout's: its root is the parent of `git rev-parse
   --git-common-dir` (resolved with `pwd -P`, git's variables unset, used
   only if it holds `tools/scan_secrets.py`). Skip any candidate whose
   resolved path contains `WindowsApps`, or that cannot run.
3. When nothing is found, print the places tried and exit 1.
4. In `tools/scan_secrets.py`, a `profile_path()` that makes no git call:
   in a linked worktree (`.git` is a file) it parses the `gitdir:` line and
   checks `commondir`, the back-link, the `.git` folder and the scanner,
   reading the main checkout's profile; any failure exits 2. The clean line
   ends with `(personal values and fragments checked: N)`.
5. CHANGELOG line under Unreleased (contributor-facing).

## Out of scope
- Creating a `.venv` in worktrees, or symlinking one.
- Changing which values the scanner checks.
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
- A main venv without PyYAML makes the scanner exit 2, and the commit is
  refused (fails closed).
- A main checkout with a separate git dir, or a submodule, makes its
  worktrees exit 2 (fails closed).
- In a worktree, `tests/test_history_scan.py` and `scan_history` now scan
  with the real profile values, as the main checkout already does.
- The hook runs the main checkout's venv interpreter, which is gitignored
  and the owner's own.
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

### Revision 2 (2026-12-04)
The owner said "revise and revote". The tech lead folded in qa-security's
conditions. This is round 2 of `Max revision rounds`; no further rounds.

Unanimous: 5 YES. Status stays `proposed` because `Council approves plans`
is off. The owner decides.

Votes:
- tech-lead: VOTE: YES - meets every qa-security condition and fails
  closed; four files.
- red-team: VOTE: YES - the revision adds no fail-open path, guard break or
  rule break.
- qa-security: VOTE: YES - all seven conditions met; the earlier NO is
  withdrawn.
- explorer: VOTE: YES - the large blast radius is confined to `.git`-file
  checkouts. No CI, fresh-clone or existing test path newly fails.
- builder: VOTE: YES - clear and buildable in about 5 to 7 hours.

#### Revised Design (supersedes the Final Design above)
1. **Tests first.** They fail on the current code.
2. **Hook, main checkout.** In a subshell with `GIT_DIR`, `GIT_WORK_TREE`
   and `GIT_INDEX_FILE` unset:
   `common=$(cd "$(git rev-parse --git-common-dir)" && pwd -P)` and
   `main=$(dirname "$common")`. Use `$main` only if
   `"$main/tools/scan_secrets.py"` exists. If `rev-parse` fails, `$main`
   stays empty and its candidates are skipped. Quote every path.
3. **Hook, candidates in order:**
   - `./.venv/Scripts/python.exe`
   - `./.venv/bin/python`
   - `"$main/.venv/Scripts/python.exe"`
   - `"$main/.venv/bin/python"`
   - `python3`, then `python`, from PATH

   For the `windowsapps` check only, resolve the path (`realpath`, else
   `readlink -f`, else as found), lowercase it and turn `\` into `/`. The
   candidate then runs as found, never resolved, so a venv keeps its own
   packages. It must also pass `"$c" -c "import sys"`.
4. **Hook, nothing found.** List the places tried on stderr and exit 1.
   The scanner call is unchanged and keeps git's `GIT_INDEX_FILE`, so
   `git commit <path>` scans the temporary index.
5. **Scanner: a new `profile_path()` that makes no git call.**
   - If `ROOT/.git` is a directory or absent, use the profile under `ROOT`,
     as today.
   - If `ROOT/.git` is a file, parse its `gitdir:` line, with a relative
     path resolved against `ROOT`. All of these must hold:
     - the gitdir has a `commondir` file;
     - the gitdir's back-link resolves to `ROOT/.git`, compared as
       normalized paths (resolve plus normcase) so that Windows slashes and
       drive-letter case don't matter;
     - the common dir is a `.git` directory;
     - `tools/scan_secrets.py` exists in the main checkout.
   - If any of those fails, raise `ScannerUnavailable` (exit 2). No foreign
     profile is ever opened.
   - If the main checkout resolves but has no profile, return empty lists.
   - `personal_values()` keeps its signature.
6. **Clean line.** It reads `(personal values and fragments checked: N)`,
   a count only. If a profile was read and N = 0, print a stderr warning
   and exit 0.
7. **CHANGELOG** line under Unreleased.

**Trust note.** The hook runs the main checkout's venv interpreter, which
is code from outside the worktree under review. That is acceptable for
three reasons:
- `.venv/` is gitignored, so no branch can change it.
- It is the owner's own interpreter, the one every main-checkout commit
  already uses.
- The scanning code is still the branch's own protected
  `tools/scan_secrets.py`.

**Files:** `.githooks/pre-commit`, `tools/scan_secrets.py`,
`tests/test_release.py`, `CHANGELOG.md`. Size: major. Estimate: about 55
lines of hook, 60 of scanner and 260 of tests.

**Tests.** Every test uses a temporary repo under a path that contains a
space, with the commit made from a worktree.
1. A worktree uses the main checkout's venv. Assert `sys.prefix` is that
   venv and differs from `sys.base_prefix`, which proves the interpreter
   ran unresolved.
2. No Python anywhere: exit 1, HEAD unchanged. Also check that a failed
   `rev-parse` doesn't turn `$main` into `/`.
3. A `python3` shim that exits 49 is skipped.
4. A working shim inside a `WindowsApps` folder is never called.
5. `git commit <path>` from a worktree is blocked by the fictional email.
6. With a real `git worktree add` and a main profile: N > 0, asserted in
   the same test that blocks the email.
7. A `.git` file whose gitdir is missing exits 2.
8. A `.git` file pointing at a foreign gitdir exits 2, and none of the
   foreign profile's values appear in the output.
9. A profile that holds only placeholders gives N = 0, the warning, and
   exit 0.
10. A plain `ROOT` with no `.git` and no profile returns empty lists.
11. `personal_values()` gives the same result in a worktree and in its
    main checkout. The patch covers whatever `profile_path()` derives
    from `ROOT`.
12. The existing string test is unchanged.

**Fixtures.** The fictional email is built at runtime from parts, on a
non-placeholder domain. It is written only to the temp dir.

**Plan amendments (in addition to the round-1 list):**
- Done when: a real `git worktree add` commit on this Windows machine
  succeeds with N > 0. This item is mandatory, because it is the only
  Windows check of the back-link comparison and of the `windowsapps` skip.
- Risks:
  - A main checkout that uses a separate git dir makes its worktrees exit
    2. This fails closed.
  - In a worktree, `tests/test_history_scan.py` and `scan_history` now
    scan with the real profile values, as they already do in the main
    checkout.

#### Remaining notes (no dissent)
- **Unmeasured, for the builder to measure first.** Whether shim tests 3
  and 4 run on Git for Windows. If they don't, make them POSIX-only and
  rely on the mandatory real worktree commit. That fallback needs the
  owner's OK.
- **Windows behaviour to confirm** (builder):
  - `sys.prefix` differs from `sys.base_prefix` in a `venv --without-pip`;
  - exit 2 reaches the hook as "scanner exit 2".
- **Debt** (explorer): finding the main checkout is written twice, once in
  sh and once in Python.
- **Disputed minor, carried from round 1:** an env var for the profile
  path instead of the lookup. The red team accepted the dispute.

Council recommendation: approve. Every member's conditions are met.

## Build notes
Built on `plan/hook-python-in-worktrees` from `main` (ba821e4), following
Revision 2.

Steps done: the 12 tests first (11 new in `TestHookInWorktrees` in
`tests/test_release.py`, plus the unchanged string test); 10 of the 11 failed
on the old code, and the 11th (a failed lookup must not become `/`) was
tightened to also expect the "Tried" listing, so it failed too. Then the
hook, the scanner (`_main_checkout`, `profile_path`, the count line and the
N = 0 warning) and the CHANGELOG line. Files: `.githooks/pre-commit`,
`tools/scan_secrets.py`, `tests/test_release.py`, `CHANGELOG.md`.

Measured on this Windows machine (Git for Windows 2.55):
- `sys.prefix` differs from `sys.base_prefix` in a `venv --without-pip`:
  yes (test 1 asserts it on a copy of one).
- `#!/bin/sh` shims run under Git for Windows: yes (a shim that exits 49
  was called and skipped; a shim under a `WindowsApps` folder was never
  called). So shim tests 3 and 4 are not POSIX-only and no owner OK was
  needed.
- The scanner's exit 2 reaches the hook as "scanner exit 2": yes (test 7).
- The back-link comparison (resolve plus normcase) was proven by a real
  `git worktree add` under a path containing a space (tests 1, 5, 6, 11).
- Scanner run from this worktree: clean, N = 16 (was 0 values read before).
- The new hook run directly from this worktree, with a PATH that holds no
  Python, against the staged change: clean, N = 16, exit 0.

Deviations: none from the Design. Two small additions: the hook's "Tried"
message ends with a hint, and test 2's second part asserts "Tried" too.

Verified 2026-12-04 after the merge (3ef5b94): a commit from a fresh
`git worktree add` with no `.venv` of its own, with the Windows Store
stub as `python3` on PATH and no help, succeeded; its clean line showed
"personal values and fragments checked: 16". The throwaway worktree,
branch and commit were discarded.

Before the merge, this item was left pending: "a real commit from a worktree succeeds
with no help, N > 0". `core.hooksPath` is the absolute path of the main
checkout's `.githooks`, so worktree commits keep running the old hook until
this lands in main. The commits on this branch were made with a `python3`
shim (outside the repo) on PATH that runs the main venv; the scanner's clean
line showed in each, and `--no-verify` was never used.

### Verified by qa-security from this worktree
- Full suite: 2290 tests, 0 failures, 0 errors, 29 skipped.
- `tests/test_release.py`: 55 OK.
- `tests/test_history_scan.py`: 26 OK in the worktree.
- `tools/scan_secrets.py` over the whole tree: clean, N = 16.

### Minor deviations
- N also counts the short-employer fragments (`LIFE_SHORT`), beyond what the
  Design stated.
- Test 8 does not cover the submodule-style case (no `commondir`) or a
  relative `gitdir:` line. The code fails closed for both.
