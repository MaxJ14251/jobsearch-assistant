# Implementation plans

One file per plan, `YYYY-MM-DD-<short-name>.md`, written by the brainstormer
agent from the template in `.claude/agents/brainstormer.md`.

A plan's `Status:` line moves only this way:

- `proposed`: written, waiting for the owner.
- `approved`: set by the owner's session after the owner approves it in chat,
  with the date in `Approved:`. Only then does the builder start.
- `built on plan/<name> (<commit>)` or `stopped: <reason>`: set by the
  builder when it finishes. Merging and pushing still wait for the owner.

The repo is public: plans hold categories and counts, never profile,
tracker or inbox contents.
