# ADR 0039 — An engineering council that debates, votes, and merges small fixes only

Status: accepted 2026-12-04 (the owner's decision; built on `council/chain-of-command`)
Date: 2026-12-04
Relates to: the plan pipeline (`docs/plans/README.md`), the exec (`.claude/agents/exec.md`),
`docs/exec-budget.md` (the same pattern: a file only the owner changes).

## Context

The owner wants the project's agents to work mostly on their own, with a
chain of command: the owner (veto and override), a project manager who
chairs a council, a tech lead, an explorer, the builder, and QA and
security with a veto. Every plan gets a red-team debate before it is
built. Until now every plan waited for the owner's approval in chat, and
every merge and push for the owner's word.

## Decision

- **Roles.** `council-chair` (Opus) runs as the top-level session and calls
  `tech-lead` (Opus), `red-team` (Sonnet), `explorer` (Haiku),
  `qa-security` (Sonnet) and `builder` (Sonnet).
- **Debate.** The tech lead's design is the Blue side; the red team attacks
  it, labelling each issue blocker, major or minor; the tech lead revises,
  at most two rounds. There is no separate Blue agent: proposing the design
  is the tech lead's job. The debate isn't repeated before the builder
  starts; the red team returns only if the builder departs from the design.
- **Vote.** Unanimous, and an answer without a `VOTE:` line counts as NO.
  QA's NO is a veto. A deadlock goes to the owner after two rounds.
- **What the council may do** is set by three switches in
  `docs/council-rules.md`, all off until the owner turns them on: approve
  a plan (never one with paid model calls or open owner decisions), push a
  review branch with a draft pull request (never `main`), and merge a
  small fix into `main` and push it.
- **"Small" is mechanical**, decided by `tools/council_gate.py` from the
  rules file on the base branch (so a branch can't loosen its own gate):
  at most 50 lines and 3 files, a `fix/`, `tests/` or `docs/` branch, no
  protected path, no deleted, renamed or binary file. Anything else is
  major and waits for the owner. The owner chose this over letting the
  chair judge size.
- **Enforcement by hooks, not only instructions.** `tools/council_guard.py`
  limits `qa-security` to writing under `tests/` and to running tests,
  scanners and read-only git. A file named `COUNCIL-STOP` in the main
  checkout stops the chair and makes a project hook refuse `git merge`,
  `git push` and `gh pr merge` in every session until the owner deletes it.
- **Read-only debaters** get a tool allowlist (`Read, Grep, Glob`), not a
  denylist: a denylist would have left them every connector in the session.

## Why not more

- A council of models is less independent than it looks: the voters share
  training and miss things together. So a passing vote is never the only
  gate: the full test suite, the scanner and QA's review of the actual diff
  are conditions too, and anything above the small-fix limits goes to the
  owner.
- Two Opus agents per review use the owner's plan quickly. The chair stops
  at `Max council runs a day` (3).

## Consequences

- `.claude/settings.json` is now shared (gitignore exception) for the stop
  hook. It runs a short Python check before each shell command; it only
  refuses anything while `COUNCIL-STOP` exists.
- Agent-file hooks run only after the workspace trust dialog is accepted.
- If Python is missing, the hooks fail open (Claude Code treats an error
  that is not exit 2 as non-blocking). The chair's own rules still hold.
