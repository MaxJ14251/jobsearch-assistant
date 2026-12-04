# Implementation plans

One file per plan, `YYYY-MM-DD-<short-name>.md`, written by the brainstormer
agent from the template in `.claude/agents/brainstormer.md`. `IDEAS.md` is
its ranked backlog. It works on one plan at a time.

A plan's `Status:` line moves only this way:

- `drafting`: the brainstormer is refining it, one pass per run.
- `proposed`: ready for the owner. Nothing new starts while one waits.
- `approved` (with the date in `Approved:`) or `rejected: <reason>`: set by
  the owner's session after the owner says so in chat. Only an approved plan
  is built; a rejection frees the brainstormer for the next idea.
- `built on plan/<name> (<commit>)` or `stopped: <reason>`: set by the
  builder when it finishes. Merging and pushing still wait for the owner.

The repo is public: plans hold categories and counts, never profile,
tracker or inbox contents.
