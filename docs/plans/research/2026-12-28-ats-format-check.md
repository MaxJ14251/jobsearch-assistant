# Research: ATS-safe formatting checks on a resume file
Date read: 2026-12-28. Night-shift note; the local brainstormer decides what
to do with it. No plan or IDEAS.md edited. Counts only; no profile values.

## What I checked and what I did not
- Checked (pages read, 2026-12-28; vendor pages, so marketing, not neutral):
  - https://www.jobscan.co/blog/ats-resume/ : says a parser "cannot handle a
    two column layout"; advises a single column, standard headings (Work
    Experience, Education), no tables, text boxes or graphics, and a .docx or
    text-based PDF. Its scanner shows three result areas: formatting check,
    keyword match, ATS compatibility. Its "good match" line is 75% or higher.
    It does not list which formatting issues the checker flags.
  - https://www.jobscan.co/blog/ats-formatting-mistakes/ : names five
    mistakes: content in headers, footers and text boxes ("many ATS scrapers
    ignore" it); tables to align dates; columns that "scramble the reading
    order"; graphics such as skill bars; custom fonts and icons that parse as
    gibberish. Also: inconsistent or incomplete dates, creative section
    headings. Recommends PDF as safest unless the posting asks for .doc.
- Not checked: whether any ATS really behaves this way. These are the
  vendor's claims; I have no test of a real ATS. Rezi, Teal and Resume Worded
  pages were not opened this night. Earlier note
  2026-12-06-resume-tailoring.md covers match scores, not format checks.

## What the competitors do
- A free-form upload is scanned and the person gets a pass/fail list of
  format problems next to a keyword score. The format list is cheap to
  produce (no model needed); the keyword score is what they charge for.
- The person's own file is the thing checked, so it also catches damage the
  person did while hand-editing a template.

## Gap in this app
- `jsa/render.py` already writes one column, no tables, no text boxes, no
  header/footer content, real list paragraphs and parseable dates (module
  docstring). The proof lives only in `tests/test_render.py`
  (`test_no_layout_tables_or_images`, `test_no_content_hidden_in_headers_or_footers`,
  `test_bullets_are_real_list_paragraphs`, 3 tests), which run on a fictional
  fixture, not on the file the owner actually sends.
- The owner may open the approved .docx, edit it by hand, or attach a
  different resume for a posting that wants one. Nothing then checks that
  file. A checked 0 of N hand-edited files today (no runtime check exists;
  I grepped `jsa/` for a linter and found none).
- No model call is needed: python-docx can count tables, drawings, text
  boxes, header/footer text, section columns and heading names.

## The line
- The check reads a file the person points at and prints findings. It never
  edits the file, never submits, never moves a stage.
- It must not claim "passes ATS". It can say "none of the five known
  problems found" and name the source. Honest wording only.
- It does not score keywords against a posting with a model (that would be
  paid); the existing keyword-gap record stays as it is.

## Candidate ideas
1. **`jsa check-file <docx>`: a free format check on any resume file.**
   Reports, as counts: tables, images/drawings, text boxes, header/footer
   paragraphs with text, multi-column sections, headings not in a standard
   list, dates that don't parse. Reuse the logic the three render tests
   already assert, moved into `jsa/render.py` as a function the tests call.
   - Why: Jobscan's two pages agree on the same short list; the app already
     builds to it but cannot show it on a hand-edited file.
   - Beats the competition: parity on the format list, ahead on privacy
     (local file, nothing uploaded, no account).
   - Size: small. `jsa/render.py`, `jsa/cli.py`, one test file with
     fictional docx fixtures (one clean, one per problem). No paid calls.
   - Measure: findings on the approved drafts that exist (expect 0 of N);
     on a deliberately broken fixture (expect each problem found once).
   - Risks: false comfort; wording above guards it.
2. **Show the check result on the approval screen** for a draft, as one line
   ("format: none of 5 known problems found"). Size: small; depends on 1.
   Measure: share of approved drafts showing the line. No paid calls.
3. **Plain-text paste copy** for forms that want text: a text file made from
   the approved draft, for the extension's "paste resume" fields.
   Research needed first: does the extension already offer one (not checked
   this night)? Size: small to medium. No paid calls.
