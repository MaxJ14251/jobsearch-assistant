# Research: contacts and networking in job trackers (Huntr, Teal)
Date read: 2026-12-24. Night-shift note; the local brainstormer decides what
to do with it. No plan or IDEAS.md edited. Counts only; no profile values.

## What I checked and what I did not
- Checked (page read, 2026-12-24): https://huntr.co/product/job-tracker
  (vendor page, so marketing). It lists a Contact Tracker for "all your
  networking contacts", including recruiters and senior leaders. It names no
  referral feature and no dedicated follow-up reminder; the closest thing is
  interview logging with dates and times. Its FAQ says the free plan can
  "store contacts and documents". Huntr Pro is listed at $30/month, and the
  page does not say which Pro features are paid.
- Search summary only, pages NOT opened (leads, not findings):
  - Teal's CRM page, https://tealhq.com/tool/job-search-crm, says contacts sit
    next to jobs and interviews. I tried to open it and got HTTP 403.
  - A comparison blog, https://www.lilachbullock.com/huntr-vs-teal/, describes
    Huntr's Contact Tracker with private notes and scheduled follow-ups. The
    author notes paid placements, so it is not neutral.
  - Teal's Trustpilot score (about 4.0 from 107 reviews):
    https://www.trustpilot.com/review/tealhq.com?page=3. The search excerpts
    showed no complaint about contacts.
- Not checked: Careerflow's networking features (only Huntr's own blog
  mentions it, which is a rival's view), any contact-related changelog, and
  any independent review of referral features. The search found none.
- Checked in this repo (2026-12-24): `jsa/resources/schema.sql`. `contacts`
  holds name, title, link, email, a relationship type, notes, and a count of
  refused drafts. It has no "last contacted" or "follow up on" date.
  `outreach` rows have `sent_at`, `status` (drafted, approved, sent,
  replied, declined, discarded) and `reply_summary`. `applications` has
  `referral_contact_id` and `next_action_due`. Warm paths is built
  (plan 2026-12-04-warm-paths, CHANGELOG lines on "Referred by" and
  contacts per company). The only due date in the schema belongs to the
  application, not to a contact. I did not read the web templates to see
  whether a sent outreach row feeds any reminder.

## What the tools do (from the pages above)
- Both Huntr and Teal keep contacts on the same board as jobs. Huntr lets
  you keep notes per contact. Neither page I could read promises that the
  tool finds a referrer for you; the person types the contacts in.
- A rival blog (not neutral) says Huntr schedules follow-ups per contact.
  Unverified.

## What users complain about
Nothing sourced. I found no public review that criticises contact features
in either tool, and no independent review of referral outreach at all. So
this note claims no competitor gap; it claims a gap in our own code.

## The line
Some tools in this space automate connection requests or messages. I did not
read any page about that this time, and it is not an option here. The honest
alternative is what the app already does: the person types the contact in,
drafts stay in Review, and the person sends by hand.

## The gap in our own code
A sent outreach message has no follow-up date. If a contact was messaged
and never replied, nothing on Today says "it has been N days". Application
follow-ups exist (`next_action_due`, the follow-up-answers plan), but the
person who might refer you is a separate thread. Assumption, not measured
here: the owner's tracker held 0 contacts and 0 outreach rows on 2026-12-04
(from the warm-paths plan), so this only matters if contacts get used. I did
not read the tracker tonight (no tracker in the cloud).

## Candidate ideas (shortlist format)

1. **Quiet-contact nudge.**
   - Idea: on Today, a short line when an outreach message was marked sent
     N days ago with no reply recorded, with a "set a follow-up" press, the
     same as the one jobs have. The person presses; nothing drafts or sends.
   - Why it matters: our schema has `sent_at` and `status` but no due date
     for a contact thread. Competitor evidence is weak (one non-neutral blog).
   - Beats competition: parity at best, unverified.
   - Size: small. Touches `outreach`, the Today page, tests. No paid calls.
   - Measure: count of sent outreach rows older than 7 days with no reply
     and no follow-up set, before and after.
   - Risks: worthless while contacts stay at zero. Wait for real use.

2. **Contact "last touched" shown on the job page.**
   - Idea: where the job page lists contacts at the company, show the date
     of the latest outreach row per contact, so the person sees who is cold.
   - Why: data exists in `outreach`; it is collected but not summarised
     (code check above; templates not read).
   - Beats competition: parity.
   - Size: small. No paid calls.
   - Measure: share of contact lines that show a date.
   - Risks: none beyond clutter. Check the templates first; it may exist.

3. **Honest drop: referral finder.**
   - Idea to avoid: tools that suggest "who you know at this company" from a
     social network. That needs a refused site or a scrape. Alternative is
     idea 2 on contacts the owner typed in.
   - Size: not proposed.
