# ADR 0049: Best take, an answer practised out loud

Status: built on the `sandbox` branch; for the owner to keep or drop
Date: 2026-12-30
Relates to: ADR 0047 (the postings interview you), the interview day sheet and
self-check in `jsa/interview.py`.

## Decision

A page records an interview answer a part at a time, joins the takes the
person picks into one answer in their own voice, and then plays it back with
one part missing, then two, then all, for them to say.

## Why

Everything the app had for interviews is read or typed. Nobody had to say
anything. Knowing an answer and being able to say it are different things.

## What keeps it honest and private

- The only edits are: silence cut, loudness evened, takes joined. No word is
  changed, moved, sped up or tuned. "As recorded" plays the raw takes.
- Nothing is scored or judged. The page shows only what can be measured: how
  long, and the longest pause. It can't hear "um", so it doesn't claim to.
- Recordings live in the browser (IndexedDB). Every route is a GET, so there
  is nowhere to send one. Two buttons delete them.
- Cues are the person's own words from the profile, unchanged; education and
  gap answers are the ones interview prep already uses.
- It is for practice before an interview and has no mode for during one.

## Measured (2026-12-30)

On six takes of a computer's voice with stumbles, long pauses, room noise and
about 10 dB between the loudest and quietest: the chosen three went from 23.4
to 14.0 seconds, with speech in the three parts within 0.1 dB of each other.
`tests/js/besttake.test.mjs` checks, on made signals, that no speech is cut,
joins have no step a click would need, and no join drops to dead silence.

In Chromium with that voice as a pretend microphone, it noticed the end of
each take, kept the takes over a reload, and made no request but GETs.

**Not checked: how it sounds.** Nobody has listened to it, and no person's
voice or real microphone has been through it. That needs the owner's ears.

## Rejected

- **Speech recognition**, to find "um" or check the words. In most browsers it
  sends the voice to a company.
- **A better voice than you have** (tuning, speeding up, a made one). It would
  no longer be you.
