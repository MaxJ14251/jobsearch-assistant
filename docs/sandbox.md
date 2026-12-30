# The sandbox branch

The owner asked for this on 2026-12-29: a branch where the agents work on
their own and create whatever they want. This file applies only on the
`sandbox` branch, and on branches made from it named `sandbox/<name>`. On
those branches it replaces the plan and approval steps in `CLAUDE.md`, the
builder's "start only if approved" rule and the brainstormer's "builds
nothing" rule. Nothing here applies on `main` or any other branch.

## What agents may do here without asking
- Pick what to build. No plan, council vote or owner approval is needed.
- Add, change or remove any code, page, test, data file, document or
  dependency. Redesign or replace whole parts of the app.
- Create new agents, and change how the existing ones work.
- Run several agents at once, each on its own `sandbox/<name>` branch, and
  merge those into `sandbox`.
- Install packages in the sandbox's own `.venv`, and run the app on made-up
  data with `JSA_HOME=<scratch dir>`.
- Leave experiments unfinished or broken, as long as the log says so.
- Commit as often as they like.

## What stays the same
Freedom to build is not access to the owner's real life or accounts. The
rest of `docs/goal-rules.md` holds, in particular:
- Nothing is sent or submitted, and no feature is built that does so.
- No real tracker, profile, inbox, documents or `.env`. Fictional data only.
- The repo is public: no personal values in any file or commit.
- No paid model calls. Tests mock the model.
- Never read the refused sites, and never evade bot detection.
- Never touch `main` or anyone else's branch. Never force-push, rewrite
  history or delete a branch.
- Pushing needs the owner's word. A schedule the owner set up to push
  `sandbox` counts for that branch only.
- `COUNCIL-STOP`, the hook that enforces it, the scanners and this file stay
  as they are.

## Every working session
1. Read this file and the end of `docs/sandbox-log.md`.
2. Build something. Prefer finishing one useful thing to starting three.
3. Run the tests for what changed, and `tools/scan_secrets.py` before every
   commit. Say in the log if the full suite was not run or fails.
4. Add a log entry: the date, what was built, how to try it, what works,
   what is broken, and whether it is worth bringing to `main`.

## Getting something into `main`
`sandbox` is never merged whole. When the owner likes something, it becomes
an ordinary plan on `main`, rebuilt or copied onto its own `plan/<name>`
branch, and reviewed like any other change.
