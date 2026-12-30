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

## 2026-12-30, later: Seven seconds, a resume tested on a real person
**Built.** A page (`/seven-seconds`) that shows a resume to someone for seven
seconds, goes dark, asks what they remember, and lights only those lines.
Beside it: what the job asks for that is on the page and wasn't mentioned.
With several readers, what each would say you do, side by side, and how many
kept each line. "Try it higher up" moves a line on the test page only. Four
fictional strangers to try cold. No model call. Decision and figures: ADR 0048.
`main` was merged into `sandbox` first, taking its versions.

**Try it.** `python -m jsa demo seven-seconds`. Screenshots:
`docs/sandbox/seven-seconds/`.

**Works.** Checked in Chromium at 1366, 1280 and 390 px wide, light and dark,
with the look, the reveal, three readers and placing by hand. Two fresh
reviewers used it; what they found was fixed, but they haven't seen the fixes.
The extension wasn't changed, so its tests weren't run.

**Rough or unverified.**
- No real person has been timed. Every recall it was tuned and measured on was
  written by an agent. On the held set it placed 59 of 100 rightly by itself
  and asked about 23 more; the rest need placing by hand.
- The demo person's resume is short, so it shows little that was missed.
- Not tried on Windows.

**Worth bringing to `main`?** Yes, once you've tried it on two or three people.
It adds one table and changes no existing behaviour.

## 2026-12-30, evening: Best take, an answer practiced out loud
**Built.** A page (`/best-take`) for saying an interview answer in short
parts. It cuts the silence, joins the takes you pick and plays one answer in
your own voice. Practice then goes quiet for one part, two, then all of it,
at your pace, and ends with your first try beside the one you just did alone.
Questions come from the profile, the posting's own requirement lines, the
"Have you ever...?" answers and a few everyone is asked. Decision and figures:
ADR 0049.

**Try it.** `python -m jsa demo best-take`, then "Hear an example" (no
microphone needed). Screenshots: `docs/sandbox/best-take/`.

**Works.** Checked in Chromium with a computer's voice as a pretend
microphone, at 1280 and 390 px, light and dark: recording, a thinking pause,
retakes, undo, a second tab, reload, joining, all practice rounds and the
ending. No request but GETs. Full Python suite and the audio tests (Node)
pass. Two fresh reviewers used the first version; it was largely rebuilt from
what they found, and they haven't seen the result.

**Rough or unverified.**
- **Nobody has listened to it.** No person's voice and no real microphone has
  been through it. The joins are measured, not heard.
- Chrome and Edge only as far as is known; Firefox and Safari weren't tried.
- It can't hear "um" or a wrong word. You choose the takes.

**Worth bringing to `main`?** Listen first. If the joined answer sounds like
you, yes: it adds no table and changes nothing else.

## 2026-12-30, night: Blind tasting, the work first and the label after
**Built.** A page (`/blind-tasting`) that deals five pairs of your own open
matches with the labels covered. You choose by the work, then again by title,
company, place and pay alone. Then the covers come off the pairs where you
chose differently. One pair comes round twice, to show how steady a choice is.
Decision and figures: ADR 0050.

**Try it.** `python -m jsa demo blind-tasting`. A minute or two, no key, no
profile. Screenshots: `docs/sandbox/blind-tasting/`.

**Works.** Played through in Chromium at 1280 and 390 px, light and dark, by
mouse and by keys, with refreshes, double taps and skips. Nothing is stored
and every request is a GET. Two fresh reviewers used the first version; what
they found was fixed (it blamed the label for a coin-flip pair, a refresh lost
the round, it claimed too much), but they haven't seen the fixes.

**Rough or unverified.**
- On 95 real postings it wasn't tuned on, about 7% of the lines shown weren't
  really duties and 4% hinted at the job. It was tightened after, not measured
  again.
- English postings only: others are never dealt.
- No real person has played it with their own matches. Not tried on Windows.
- Five pairs is a small sample, and the page says so.
- The menu now has fourteen entries and fills the top of a phone screen.

**Worth bringing to `main`?** Yes, after one round on your real matches. It
adds no table and changes nothing else.
