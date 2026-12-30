# Research: skills gaps that repeat across many postings
Date read: 2026-12-30. Night-shift note; the local brainstormer decides what
to do with it. No plan or IDEAS.md edited. Counts only; no profile values.

## What I checked and what I did not
- Checked (pages read 2026-12-30; vendor pages, so marketing):
  - https://www.jobscan.co/ : "matches hard skills, soft skills, and keywords
    from the job listing to your resume" and produces a report of missing
    skills for ONE posting. Match rate weights hard skills first, then
    education (only if the posting asks), job title, soft skills. Lists
    tracker, Auto Apply ("review each application before it's sent"),
    cover letters and interview practice. The page gives no prices; its
    pricing link redirected to an app page I did not read.
  - https://resumeworded.com/ : its Smart Target "shows your relevancy
    score, every keyword you match, and every one you are missing", and adds
    missing keywords only where they are "true of you". Free to start; no
    prices on the page. The page does not mention skills gaps as such.
  - https://www.teal.com/resume-builder : returned a domain-for-sale page, so
    nothing was learned about Teal. Not used.
- Not checked: whether any competitor totals gaps across many saved jobs
  (neither page above says so; absence on a landing page is not proof). User
  reviews, changelogs and pricing were not read. Teal, Huntr and Careerflow
  were not read this night.

## What the competitors do (from the two pages)
- The gap report is per posting: one resume against one job description.
- Resume Worded's "true of you" wording is the honest version of keyword
  advice. Auto Apply on Jobscan crosses this project's line; the "review
  each application first" wording does not change that the product's goal is
  sending for you. Not proposed.

## What this app already does (read in the code and plans, 2026-12-30)
- Per job: the requirement-coverage plan (2026-12-08, built on
  plan/requirement-coverage) marks each requirement line "named in your
  profile" or "not found in your profile" on the job page. No score, no
  wording suggested.
- Per draft: `keywords_missing` is stored with every resume draft
  (`jsa/tailor.py`, `jsa/render.py`, shown at `jsa/web/routes_job.py`).
- Per match: `jsa/scoring.py` reports "no overlap with your keyword bank".
- Not found: any view that totals the "not found" lines over all the open
  strong matches. I searched `jsa/` for a roll-up and found none. The owner
  sees one posting at a time, so a term missing from 40 postings looks the
  same as one missing from 1.

## Gap
- The decision the owner actually faces is not "is X on this resume" but "is
  X worth adding to my profile (if I do have it), or worth learning (if I
  don't), or ignoring". That needs counts across postings. No tracker
  access here, so I have no counts; the measure below is for the local run.
- Two different fixes hide behind one gap: (a) the owner has the skill but
  never wrote it in the profile; (b) the owner does not have it. Only the
  owner can tell which. The tool must not guess, and must never add a term
  to the profile or a draft.

## The line
- Read-only list and counts. Nothing edits `profile/master_profile.yaml`
  (goal rule). No wording is proposed for the resume. No "learn this" advice
  beyond "named in N postings". No model call needed: the per-line matcher
  from the requirement-coverage plan already runs without one.
- Do not call a term a "skill you lack"; say "not found in your profile".

## Candidate ideas
1. **"Asked for often, not in your profile": a ranked list from your open
   strong matches.** A page or `jsa gaps` command: for open matches at 0.8
   or above, take the requirement lines the coverage matcher marks "not
   found", reduce them to short terms with the existing stem code, and list
   the terms by how many postings name them, each with the count and a link
   to those postings. The owner decides what each term means; nothing is
   written anywhere.
   - Why: both vendor pages show gaps per posting only (checked, two
     pages); the app is the same today (searched `jsa/`). Reading 150
     postings one by one to see a pattern is the job this removes.
   - Beats the competition: unverified as a gap; at least it is not on the
     two pages read. Honest alternative to keyword stuffing: it informs the
     owner's profile decision and writes nothing.
   - Size: small to medium. `jsa/listing.py` (lines, stems), the coverage
     matcher, one route and template or a CLI print, tests with fictional
     postings. No paid calls.
   - Measure (local, read only): how many distinct terms appear in 5 or more
     postings; share of strong matches containing at least one such term.
     If fewer than about 5 terms reach 5 postings, the list is noise and
     the idea should be dropped.
   - Risks: loose stems give false "gaps" (the coverage plan measured that
     two shared stems is often a coincidence); show the matching lines, not
     only the term. Owner decision: whether the list also looks at postings
     not yet strong.
2. **Mark a term "I have this, add it" as a note for the owner, not an
   edit.** From the list in idea 1, a button that copies the term into a
   "profile to-do" the owner reads, so they edit the profile themselves.
   - Size: small; depends on 1; one small table or a file under `output/`.
     No paid calls.
   - Measure: count of terms the owner marks; how many then appear in the
     profile after their next edit.
   - Risks: must never write to the profile; must not reach a prompt as a
     claim. Only worth building if idea 1 shows a useful list.
3. **Weekly count of the same list in the weekly plan** ("3 terms rose past
   5 postings this week"). Size: small, after 1. Waits for one month of
   history to mean anything. No paid calls.

## Dropped
- Auto-optimise the resume to the posting's keywords: Resume Worded's "true
  of you" limit is the only honest form, and this app already gates
  drafting on the profile.
- A match "percent" like Jobscan's 75%: the project avoids scores that look
  more exact than they are (requirement-coverage plan, "no score").
