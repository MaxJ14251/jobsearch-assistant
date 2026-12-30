# Sandbox log

Newest at the end. See `docs/sandbox.md` for what each entry holds.

## 2026-12-29
The branch was created from `main`. Nothing has been built yet.

## 2026-12-30: "Have you ever…?", the postings interview you
**Built.** A page (`/questions`) that draws the best open matches as a city at
night: a building is an employer, a window is one requirement line. It asks
"Have you ever …?" questions, picked for how many lines a yes would answer,
and those windows light. Each remembered thing is then written down as one
sentence. Also `jsa demo`: the whole dashboard on a fictional person and 240
fictional postings. No model call anywhere. Decision and figures: ADR 0047.

**Try it.** `python -m jsa demo` (no profile, no key; your files aren't used).
Screenshots: `docs/sandbox/have-you-ever/`.

**Works.** Checked in Chromium at 1280 and 390 px wide, light and dark, by
keyboard and pointer; a reviewer also used 1440 and 1920 px and reduced
motion before the last changes. Full Python suite: 2,995 tests pass. The
extension wasn't changed, so its tests weren't run.

**Rough or unverified.**
- Never run on real postings. On fictional ones the question writers hadn't
  read, 51% of requirement lines have a question. Expect some odd matches.
- Some fully lit windows are still too generous (ADR 0047).
- Not tried on Windows; `jsa demo` was only run on Linux.
- The company names in the demo were invented, not checked against a register.
- Copying a sentence into the profile is by hand, in YAML, because the tool
  never edits the profile.

**Worth bringing to `main`?** Yes, after trying it on a copy of the real
tracker (`JSA_DB=<copy> python -m jsa serve`, then "Have you ever…?") and
judging the first 20 questions. It adds one table and touches no existing
behaviour. `jsa demo` is worth having by itself.

**Runners-up**, from 16 pitches by five agents, two judges:
- *The Resume That Says No*: one offline page the candidate hands over; paste
  any job and it answers with real evidence or "not something I claim". One
  judge's first pick. Held back because with about 11% of lines covered it
  would list gaps; it gets better once this page has been used.
- *Best Take*: record an interview answer in parts and hear the best takes
  joined, in your own voice. The strongest moment, but nobody here can judge
  how the sound edits come out.
- *Seven Seconds*: show a friend your resume for seven seconds, then see only
  what they remembered. Needs a second person.
- *Blind Tasting*: choose between job duties with the titles hidden.
