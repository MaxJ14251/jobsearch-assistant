# Research: privacy and permissions of job-autofill extensions
Date read: 2026-12-16. Night-shift note; the local brainstormer decides what
to do with it. No plan or IDEAS.md edited.

## What I could and could not check
- Checked: one web search (2026-12-16). I tried to open two Firefox add-on
  pages (Formhand privacy page, WorkHunt.ai listing); both returned only a
  "required part of this site couldn't load" error. So every competitor claim
  below is a search-result summary of store listings: SECOND-HAND, and the
  text is the developers' own description of their products.
- Checked in this repo: `extension/manifest.json`, `extension/background.js`,
  `extension/README.md` (line ~101), ADR 0031.
- Not checked: any independent audit, any user review text, any tracker
  numbers (none here), how any competitor behaves in a real browser.

## What the store listings say (second-hand, read 2026-12-16)
- Some autofill extensions ask for access to every website. One Chrome
  listing says its broad host permission is needed "to detect forms and
  auto-fill them" and shows the browser warning "Read and change all your
  data on the websites you visit". Another developer says application forms
  "can live on any ATS domain", so it needs all sites.
  Source (a result, not opened): https://chrome.google.com/webstore/detail/autofill-job-application/kbgfilncepjeoodogmebahnloidgaibg
- Others limit themselves. One Firefox add-on says it holds host permissions
  for exactly four job-board domains and declares "no data collection".
  The summary did not name which listing; Formhand and others were in the results, so I do not attribute it.
- Declared data collection differs between similar tools. One Firefox
  listing declares authentication information, browsing activity, personal
  information and website content; another says it needs no data collection.
  Again the summary did not say which listings; no attribution.
- "Local only" is common as a claim, but AI-based tools may send data out:
  one policy says data goes to Google Gemini under the user's own API key.
  So "stored on your device" and "nothing leaves your device" are different
  claims.
- The search found no independent audit or news review, and many listings have
  few or no ratings. Treat all of the above as marketing text, not as findings.

## What this app already does (checked in code)
- `manifest.json` asks for one permission, `storage`, and host access to
  `http://127.0.0.1/*` plus Greenhouse, Lever and Ashby board hosts only.
  Content scripts match the same three ATS hosts. No "all websites" access.
- `background.js` header says it talks to one place, the owner's own
  dashboard on 127.0.0.1, with a pairing key. The profile never goes to a
  remote server from the extension.
- ADR 0031: it fills only on request, never submits (a test reads the files
  and fails on `submit()` or synthetic clicks).
- So on the narrow-permissions point the app is at the good end of what the
  listings show, and the AI-tool caveat (data sent to a model provider) does
  not apply to the extension: it has no model calls.

## The gap I found
- The narrow permission set is not visible to the owner except by reading
  `manifest.json` or `extension/README.md`. A competitor "wins" with a short
  plain-language privacy statement in its store listing; this app has none in
  the options page. I found no "what this extension can see" text in
  `extension/options.html` (grep for permission/host/127 found nothing).
- Caveat: the owner is the only user and loads it unpacked, so the value of
  this is mainly a check on honesty if the project is ever published
  (ADR 0008), and a guard against permissions creeping wider later.

## Candidate ideas
1. **"What this extension can see" box on the options page**
   - Idea: the options page lists, in plain words, the sites it runs on, that
     it talks only to 127.0.0.1, and that it never submits. Generated from
     `manifest.json` so it cannot drift.
   - Why: competitors state this in listings; ours is correct but invisible.
     Evidence is a competitor-text gap only (second-hand), not an owner pain.
   - Size: small. `extension/options.html`, `options.js`, one Node test that
     compares the text to the manifest. No paid calls.
   - Measure: test passes; shown hosts equal manifest hosts.
   - Risk: low. Must not claim more than the code does ("never submits" is
     already test-enforced).
2. **Permission-creep test** (guard, not a feature)
   - Idea: a test that fails if `manifest.json` ever gains `<all_urls>`,
     `*://*/*`, or any permission beyond `storage`, without an ADR note.
   - Why: the competitor pattern is broad access "to detect forms anywhere";
     a future "support more ATS sites" change could drift that way.
   - Size: small. One test in `tests/test_extension.py`. No paid calls.
   - Risk: none; it only blocks a silent widening. The owner decides to
     change it on purpose.
- Dropped: copying competitors' "all sites" access to fill more ATS vendors.
  Adding a named host per vendor is the honest way; broad access is not.
