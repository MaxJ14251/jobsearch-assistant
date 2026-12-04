# Implementation plans

One file per plan, `YYYY-MM-DD-<short-name>.md`, written by the brainstormer
agent from the template in `.claude/agents/brainstormer.md`. `IDEAS.md` is
its ranked backlog. It works on one plan at a time.

A plan's `Status:` line moves only this way:

- `drafting`: the brainstormer is refining it, one pass per run.
- `proposed`: ready for the owner. Nothing new starts while one waits.
- `approved` (with the date in `Approved:`) or `rejected: <reason>`: set by
  the owner's session after the owner says so in chat, or `approved` with
  `Approved: <date> (council)` by the council chair when the owner has
  switched that on in `docs/council-rules.md` (ADR 0039). The council
  writes its votes into a `## Council <date>` section either way. Only an approved plan
  is built; a rejection frees the brainstormer for the next idea.
- `built on plan/<name> (<commit>)` or `stopped: <reason>`: set by the
  builder when it finishes. Merging and pushing still wait for the owner,
  except a small fix the council may merge under `docs/council-rules.md`.

The repo is public: plans hold categories and counts, never profile,
tracker or inbox contents.
