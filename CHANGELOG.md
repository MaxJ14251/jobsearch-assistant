# Changelog

Every user-visible change gets a line here (see CONTRIBUTING). The format
follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the
version number lives in one place, `jsa/__init__.py`.

## [Unreleased]

### Added

- **Blind tasting.** Choose between your own matches by the work alone, then
  again by the label alone (title, company, place, pay), and see where you
  chose differently. Nothing is saved or scored. `jsa demo blind-tasting`
  tries it on fictional jobs.
- **Best take.** Say an interview answer in short parts; the page cuts the
  silence, joins your best takes and plays back one answer in your own voice,
  then takes the tape away a part at a time. Recordings never leave the
  browser and nothing is scored. `jsa demo best-take` plays an example.
- **Seven seconds.** Show a drafted resume to someone for seven seconds, let
  them type what they remember, and see only those lines light back up, beside
  what the job asks for that they didn't mention. No model, no score, no
  reader's name; the document is never changed. `jsa demo seven-seconds` opens
  it on fictional resumes.
- **When unstated pay is unusual.** A posting with no pay whose location is
  clearly in a place whose law asks for pay in job postings (California,
  Washington, New York State, Massachusetts; British Columbia for a
  Canadian profile) now reads "pay not stated (scored neutral); postings
  here usually must state it" on the match card and in `jsa matches`.
  Remote, mixed and vague locations keep today's words, as does a posting
  with too little saved text to tell. No score changes. Postings already
  stored get the words at the next `jsa rescore`.
- **Two places at the top of your resume.** `show_as` under
  `identity.location` in the profile is printed on resumes and letters in
  place of the city and state ("Springfield, IL / Dover, DE"). Forms the
  extension fills still get the one real city and state.
- **Have you ever…?** Your best open matches drawn as a city at
  night, one window for each thing an employer asks for. The page asks plain
  "Have you ever …?" questions, picked for how many windows a yes would
  light, and helps you write down what you remembered as one true sentence
  each. No model call. It never changes your profile, a resume, a score or a
  stage. `jsa demo` shows it, and the rest of the dashboard, on a fictional
  person and fictional postings.
- **Pick the countries to follow in setup.** The setup page has a
  "Countries to follow" group, one tick box per country the tool covers
  besides your home one. Saving writes `also_countries` into the draft
  profile, the same line you could type by hand; nothing else changes.
- **Your applications as a spreadsheet.** `jsa export` writes
  `output/applications-<date>.csv`, one row per application (archived ones
  included), and Pipeline's "Download as a spreadsheet" link serves the
  same file. Company, role, country, location, stage, dates, follow-up,
  how you sent it and what happened; no notes, contacts, drafts, inbox
  text or profile details. It only reads the tracker.
- **Replies reads wrapped lines and spots assessments.** `jsa inbox` reads
  a rejection, offer, interview or receipt phrase even when the mail breaks
  the line in the middle of it, and the Replies page shows an invitation to
  an assessment, coding challenge or take-home as "assessment". It
  suggests no stage; you still confirm or dismiss every reply.
- **Matches and Turbo cards say more about the posting.** A posting with
  almost no description (the same rule drafting and prep warn by) carries
  "short posting: the score has little to go on", and a saved job whose
  posting was taken down or dropped off its feed carries the same flag
  Pipeline shows. Display only: nothing is hidden or reordered.
- **Interview day sheet.** At phone screen, technical or onsite, the job
  page links one printable page: the posting's qualifications lines as
  written (else its start), pay and years, your bullets that name a term
  the posting names (from the resume you sent, else the whole profile, and
  it says which), the standard drills, six questions to ask, and the stage
  history. No model call, nothing stored. Without a degree in your profile,
  a bullet that reads as one is left off and counted, by the same deny list
  interview prep uses.
- **Check a practice answer.** From the day sheet, the job page or
  `/self-check`: type or paste an answer and it flags degree wording, the
  profile bullets it relies on, words, numbers and terms your profile
  doesn't back (do-not-claim and unverified terms by name, and "completed"
  next to anything not recorded as issued), and its length at 150 words a
  minute. On this computer, no model call; the answer is not saved. It
  never rewrites the answer or suggests wording.
- **"Fillable" or "fill by hand" on saved Pipeline cards.** Saved, drafting
  and ready cards say "fillable (Greenhouse)", "(Lever)" or "(Ashby)", or
  "fill by hand (Workday)" / "(other)", read from the form's address. Workday
  fill itself is not built: 7 of 53 queued applications are on Workday
  (ADR 0042).
- **The extension says when it filled nothing.** On a form where no field
  was recognized, or none could be filled, the panel says "Nothing filled"
  with the count of fields it saw, instead of "Filled 0 fields", and no
  "record it as applied?" question follows a fill that never happened.
- **Points per reason on the match card.** Beside each reason, what it
  added to the score and the most it can add ("title +0.36 of 0.41",
  "pay +0.05 of 0.10"); the shown parts sum to the shown score. The ceilings
  are the real weights in the final score (90% of 0.45 for the title, and
  so on), shown to two places. Stored with the score in a new column, so no score moved
  (rescoring a copy of the tracker changed 0 scores in the US, Canada and
  UK packs). Postings scored before this show their reasons only, as
  before, until `jsa rescore` (no network, no model) fills them in.
- **Australia** (`country: AU`, or `also_countries: [AU]`; ADR 0046).
  Australian postings are placed on the ABS's Urban Centres and Localities
  ("Sydney NSW 2000", "AU: Melbourne" and "Sydney, Australia HQ" too) and a
  home postcode on its Postal Area, measured in kilometres, and shown in
  their own view on Matches. A bare "$" is the Australian dollar; "+ super"
  figures are base pay and a figure "incl. super" is kept and labelled.
  "Perth, WA" and "Darwin, NT" are Australia's; "Seattle, WA", "Esperance,
  WA" and "Victoria" alone are not. The right-to-work question is answered
  only from `authorized_to_work_au`. `companies_au.yaml` lists 16 employers'
  boards (13 on), and Adzuna's Australian API is searched for an Australian
  home. Nothing changes for a profile that does not name AU (0 tracker rows
  measured). "Zealand" is no longer read as a Dutch province, so "Australia/
  New Zealand" is Australia's, not the Netherlands'.
- **The Netherlands** (`country: NL`, or `also_countries: [NL]`; ADR 0045).
  Dutch postings are placed on the BAG's woonplaatsen ("Den Haag", "The
  Hague" and "'s-Gravenhage" are one place) and a home postcode on its CBS
  area, measured in kilometres, and shown in their own view on Matches. Pay
  is read in euros written either way, including "€4.000,-" and "EUR 84.000"
  before the figure, and a month's pay is shown as a year's, saying so.
  Title markers such as "(m/v/x)" are read past, and a card says "Written in
  Dutch" without changing its score. The right-to-work question is answered
  only from `authorized_to_work_nl`. `companies_nl.yaml` lists 9 employers'
  boards (5 on), and Adzuna's Dutch API is searched for a Dutch home.
  Nothing changes for a profile that does not name NL, except 2 tracker
  postings: "The Hague", now known to be in the Netherlands, and "Delft, NL",
  no longer read as Newfoundland and so out of the Canada view.
- **Germany** (`country: DE`, or `also_countries: [DE]`; ADR 0044). German
  postings are placed on the BKG's municipalities ("München", "Muenchen" and
  "Munich" are one place; "Frankfurt" is Frankfurt am Main), measured in
  kilometres, and shown in their own view on Matches. Pay is read in euros
  written either way ("€60,000", "60.000 € brutto pro Jahr"), and a month's
  pay is shown as a year's, saying so. Title markers such as "(m/w/d)" are
  read past, and a card says "Written in German" without changing its score.
  The right-to-work question is answered only from `authorized_to_work_de`.
  `companies_de.yaml` lists 27 employers' boards (21 on), and Adzuna's German
  API is searched for a German home. Nothing changes for a profile that does
  not name DE, except 10 tracker postings in Frankfurt, Stuttgart and
  Düsseldorf, which are now known to be in Germany instead of unknown.
- **Ireland** (`country: IE`, or `also_countries: [IE]`; ADR 0043). Irish
  postings are placed on the CSO's 835 towns ("Dublin 2" and "D02" are
  Dublin; "Galway" is the city, not the county), measured in kilometres,
  paid in euros ("€55,000 per annum", "€40k", "€40 ph"), shown in their own
  view on Matches, and asked "Do you have the right to work in Ireland?",
  answered only from `authorized_to_work_ie`. `companies_ie.yaml` lists 16
  employers' boards with Irish postings, 4 switched on. Nothing changes for
  a profile that does not name IE (0 of 3,628 tracker rows moved).

- **Requirements that name your profile, on the job page.** Above the
  posting text, under "From the posting's qualifications section", the
  sentences that name a term your profile claims (the keyword bank, your
  skills lists and project stacks) are shown with the matched words
  highlighted and the term named; the other requirements are collapsed
  under "N other requirements not matched to your profile". Terms in
  `skills.unverified_candidates` or `aspirational_do_not_claim` never
  count. No score, no ranking change, no model call, nothing stored; a
  posting with no qualifications section shows nothing. A wording
  difference is not a match ("libraries" for "library" is missed).
- **Posting age on every match card.** Matches (new, saved and applied
  cards) and Turbo show "posted 12 days ago", "posted today" or "posting
  date unknown" in the flags row; hovering shows the date. Display only:
  nothing is sorted, hidden or re-ranked by age. A folded card shows its
  best-scoring copy's date, so a repost can read younger than the first
  posting; near midnight an age can be a day off; a future date reads
  "posted today".
- **Years on every card.** When the model enrichment never ran on a posting
  but its text states a requirement ("3+ years of experience"), Matches,
  Turbo, the job page, the Pipeline saved card and `jsa matches` now show
  "3+ yrs (from the text)"; an enrichment figure still shows plain, and
  "years not stated" appears only when neither exists. The Pipeline years
  sort uses the figure shown. Display only: the years filter and scoring
  are unchanged.
- **The United Kingdom** as a home country (`country: GB`, or `UK`) or a
  followed one (`also_countries: [GB]`): UK towns (in English, Welsh and
  Gaelic) and postcode districts from the Office for National Statistics,
  pay in pounds, miles, 43 UK employers' boards, the right-to-work question,
  and a UK switch on Matches. Optional Adzuna and Reed searches through
  their own APIs (`ADZUNA_APP_ID`, `ADZUNA_APP_KEY`, `REED_API_KEY` in
  `.env`; skipped without them), never storing a job an employer's board
  already listed, and every Adzuna listing credited to Adzuna with a link
  ([ADR 0041](docs/decisions/0041-the-united-kingdom.md)).

### Changed

- **Workday boards take turns.** Workday's rate limit meets the first
  board asked, and the run then pauses the rest, so the same two boards
  were asked run after run (2 distinct boards over the last 5 daily runs,
  12 followed). Each run now asks first the Workday board with postings
  left from its last run, then one never asked, then the one asked longest
  ago. No extra requests, and the pause and back-off are unchanged: it
  changes which board meets the limit, and brings no postings back while
  the limit lasts ([ADR 0009](docs/decisions/0009-what-the-shipped-feed-list-is.md),
  note of 2026-12-14).
- **The UK list switches off Lendable's board**, which answers 404 on
  Ashby (and the same token on Greenhouse and Lever). It stays listed with
  `enabled: false`, to turn back on when its new board is found.

- **The pre-commit hook works from a git worktree.** It now finds the main
  checkout's `.venv` Python (never a Windows Store stub, and never a
  Python that can't run), and the scanner reads the main checkout's
  profile there instead of checking nothing. If no Python is found, or the
  main profile can't be resolved, the commit is refused. The clean line now
  ends with `(personal values and fragments checked: N)`, and a profile
  that yields zero values prints a warning.
- **Feed health across runs.** A feed refused for a rate limit twice in a
  row (a Workday limit met partway through a board counts) is asked less
  often: after 1, 2, 4, then 7 days, so it is due at least weekly. It shows
  as "skipped: rate limited N runs in a row, next try <date>". Workday
  boards not asked because an earlier board met the limit show as "not
  reached (Workday paused)" and don't add to their own streak; under that
  run-wide pause each Workday board may actually be asked less often than
  weekly. `jsa daily`
  and the dashboard banner list each stale feed with the days since it
  last worked, and a run whose only failures are limits already reported
  is no longer marked failed; a new kind of failure still is
  ([ADR 0009](docs/decisions/0009-what-the-shipped-feed-list-is.md), note
  of 2026-12-03).

### Fixed

- **No field name as a stack tag.** A card could show an enrichment field
  name such as "years_required" as a technology. Enrichment no longer
  stores one, and cards, the job page and `jsa matches` leave out any
  already stored.
- **"£27,700 base" is no longer read as billions**: a k/m/b after a figure
  counts only when no letter follows it (every country).
- **Keep no longer hides a follow-up you dated, and a crashed first run no
  longer costs the week its line.** `jsa due` hides only quiet, undated saved
  or ready jobs that you kept; a job with a due date is always listed. The
  weekly apply line now counts only finished runs when deciding whether the
  week already had one.
- **Model calls are capped at 20 a day, for real**: counted by your local
  calendar day (as `jsa usage` shows, which now ends with "Today: N of
  20"), checked before every call including retries and fallbacks, and the
  call that would go over is refused with a clear error. A draft stopped
  there isn't saved and no composed stand-in replaces it (stored answers
  stay, a Suggest press isn't used). A locked tracker refuses calls rather
  than reading as 0. `JSA_DAILY_CALL_CAP` in .env changes the number. A
  fallback model gets room for its reply (it was cut off at 1,200 tokens),
  and a cut-off reply is a counted failure, never a draft
  ([ADR 0038](docs/decisions/0038-a-daily-cap-on-model-calls.md)).

### Added

- **A US / Canada switch on Matches**, behind one opt-in:
  `also_countries: [CA]` under `job_search_preferences` in your profile.
  With it, discovery keeps postings located in Canada alone (read in
  Canadian dollars, never compared with your floor, located by no
  distance), and Matches shows two links, each with its count. Canada lists
  only those postings (and ones in both countries); the US view, Today,
  Pipeline, the morning summary and `jsa matches` leave the Canada-only
  ones out. Turbo follows `?country=CA`. A job in Canada asks Canada's
  work-authorization question and answers it only from
  `authorized_to_work_ca` in your profile; the extension is never given
  your US answer for it. Without the line, nothing changes
  ([ADR 0040](docs/decisions/0040-more-than-one-country-in-one-tracker.md)).
- Today has a "This week" panel: applications sent this week (Monday
  start), days since your last one, and the next ready job. You can set a
  weekly target there; none is set for you, and 0 hides it.
- Today lists saved and ready jobs on open postings that have been quiet for
  21 days or more (up to 5, the rest on Pipeline), each with "Apply now",
  "Keep" (out of sight for 7 days, in `jsa due` too) and "Withdraw". Stale
  ones on closed postings are counted with a link to Pipeline.
- `jsa outcomes --by age`: results grouped by how old the posting was when
  you applied (up to 7 days, 8 to 30, over 30). The first daily run of
  each week adds one line: last week's applications sent, replies heard,
  and the median posting age.
- **Who referred you.** The job page of a saved, ready or applied job has
  a "Referred by" choice among your contacts at that company (or no one);
  it records only that, never a stage. Pipeline cards say "referred" when
  it is set, and `jsa outcomes --by referral` counts referred and cold
  applications side by side
  ([ADR 0004](docs/decisions/0004-outreach.md), note of 2026-12-04).
- **People you know.** Companies has a "People you know" section: your
  contacts per company, each company's saved and ready jobs as links, and
  a form to add someone (name, title, how you know them; you type each
  one in). Today says "You know someone at N companies in your queue" and
  links there; the line is hidden when N is 0.
- **Refused drafts are counted.** When the check refuses an outreach
  draft, the contact's count goes up by one and the job page shows it
  beside "Draft a message" ("2 drafts refused"). The refused text is
  never kept, and no message is queued.
- **Canada** as a second country (`country: CA`): Statistics Canada towns,
  three-character postal areas (a full postal code is never kept), province
  scoring, Canadian dollars, kilometres, "legally entitled to work in
  Canada", Canadian contact formats removed from imported resumes, and a
  national map in Canada's own projection
  ([ADR 0037](docs/decisions/0037-canada.md)). No nationwide job source:
  22 Canadian employers' own boards (`companies_ca.yaml`), each confirmed
  and verified. French pay text is not read yet.
- **Follow-ups in one press.** After "I applied", the job page offers a
  follow-up already filled in, due a week after you applied; it is set only
  if you press it. On Pipeline, an applied card that is overdue or quiet
  offers "I followed up: remind me in 7 days", "keep waiting 7 days" and
  "mark ghosted". Today shows applications gone quiet as their own number
  beside "Follow-ups due".

### Added

- Suggested answers can have their own model provider (`JSA_SUGGEST_BASE_URL`,
  `JSA_SUGGEST_API_KEY`, `JSA_SUGGEST_MODELS`, optionally
  `JSA_SUGGEST_REASONING_EFFORT`): any OpenAI-compatible one, such as Google's
  Gemini. Unset, nothing changes.
- Suggested answers are written in plain words, and a sentence your profile
  doesn't back up is marked in the panel for you to check, not removed
  (`suggest.MARK_UNSUPPORTED`, on). A degree, a do-not-claim term or unfinished work
  called done still drops the answer.
- The extension's panel can draft a resume for a saved job that has none, and
  shows a waiting draft's text and flags with Approve and Deny buttons, so a
  resume can be read and decided without switching to Review.

### Fixed

- The extension's panel shows the last suggestions for each question on
  the form again, at no cost, after a reload or a dashboard restart.
- Suggested answers: "have you applied or interviewed here before?" gets no
  suggestions; "anything else / additional context" questions are read as open;
  "which product are you most interested in?" may be answered in a sentence;
  labels from the prompt ("This role Own ...", "LangChain I ...") and sentences
  said twice are taken out before the check; and an option written by a backup
  model says so.
- A suggested answer's note names every word it marked, not only the first
  eight.
- The word check no longer marks "requires", or a number your profile states
  written out in words ("fifty" for "50+").
- The word check now checks one- and two-digit numbers too: "50 tickets" in a
  cover letter, answer or outreach message is refused unless your profile, the
  job, or (for a sentence about the employer) the posting says 50. Before, only
  numbers of three or more characters were checked.
- Suggested answers no longer end with a sentence on how your work prepares you
  for the role: on real forms it was the one that claimed things your profile
  doesn't say.
- A question like "why are you interested in working at <company>?" is now
  read as a why-this-company question.
- A question asking you to explain your work ("Describe an example of an
  agent and the considerations that shape its harness") now gets answers that
  cover what it asks about, from your notes, with no sentence about the
  posting.
- A sentence about the role that names something on your do-not-claim list
  ("This role requires ... C++") is now cut from a suggested answer instead of
  costing the whole answer. A sentence about you that names one still refuses
  it.
- A suggested answer the check leaves out is now kept in the tracker with its
  text and the reason, so a missing option can be explained.
- Suggested answers no longer end with a duty copied from the posting with no
  subject ("Build and maintain infrastructure for ..."), which read as a claim
  about you. The duty sentence now starts with the company's name or "This
  role".
- Suggested answers in the extension now start from the question and the
  listing: the question picks the posting's lines (the role and what it asks
  for, the company's blurb only when asked about the employer; never pay, perks
  or legal text), each option draws on different work of yours, and an option
  that repeats another or opens by describing the employer is refused. Up to two
  options, not three. A box beside each question takes a line of your own for
  that press; it is checked, sent with that press and not stored. Education
  questions get your exact profile line with no model call, and start-date,
  deadline and "where did you hear" questions are left to you.
- Suggested answers in the extension are now asked to answer the question, in
  their first sentence. Filler made of a stock opening and your bullets is gone:
  you get up to three checked answers, or, if none passes, your own sentences
  marked as not an answer. The check on what's said about you is unchanged.
- The extension attaches your cover letter to Greenhouse's custom upload
  questions ("Portfolio or Cover Letter"). It was reading each one as "Attach",
  the name of its button. An upload with no letter drafted for the job now says
  so, instead of staying empty without a word.

### Changed

- Whether a posting is still up now shows on its job page as well as in
  Pipeline. A job gone from a feed says "dropped off the feed", since it may
  still be open; a job added by hand says "not checked automatically".
- A job page's title links straight to where you apply: the board's own form
  on Greenhouse, Lever and Ashby, otherwise the listing. "Open the original
  posting" stays at the bottom.
- **The extension looks like the dashboard**: its colours, frosted panel and
  buttons, in light and dark, on the panel and the options page. The panel is
  simpler: one main action pinned at the bottom, a × instead of Hide buttons,
  what needs you first, and the filled fields folded away. What it does is
  unchanged, and it still never submits.
- **Everything the tool assumes about the US is in one country pack**
  (`jsa/countries/`), and a profile names its country with
  `job_search_preferences.country` (default US). Nothing changes for a US
  profile; another country can now be added as a pack
  ([ADR 0036](docs/decisions/0036-country-packs.md)).
- **The pay floor is `compensation_floor`**, in your country's currency.
  `compensation_floor_usd` still works; setting both is an error.
- The resume import removes every country's contact formats, not only the
  working country's.
- **The radius is `radius`, in your country's unit** (miles in the US; a
  country pack can use km). `radius_miles` still works and is always miles;
  setting both is an error. Distances are still measured in miles inside.
- Pay reading: "$100,000 TO $140,000" (an upper-case TO), "a minimum annual
  salary of $X ... and a maximum of $Z", and a currency code after a figure
  ("$132,000 - $151,000 CAD" is CAD, not your currency, so it is shown but
  not compared). In the owner's tracker this changed 3 of 2,219 readings,
  each a posting that said CAD.

## [0.3.0] - 2026-10-26

Everything below landed after 0.2.0.

### Changed

- **Outreach drafts keep sentences about the recipient apart from sentences
  about you**, and keep your facts' own wording: 2 of 9 measured messages
  passed the unchanged check, against 0 of 18 before
  ([ADR 0010](docs/decisions/0010-outreach-verification.md)).
- **Any OpenAI-compatible model provider**, not only NVIDIA: set
  `JSA_LLM_BASE_URL`, `JSA_LLM_API_KEY` and `JSA_LLM_MODELS` (and
  `JSA_LLM_ENRICH_MODELS`). Unset, every request is exactly as before.
  NVIDIA's "thinking" field is sent only to NVIDIA unless
  `JSA_LLM_THINKING_SWITCH=1`. `jsa env` shows the provider and models.
- **Job boards no longer receive your email.** Discovery's requests name the
  tool and link to the project; a contact address is added only if you set
  `JSA_CONTACT_EMAIL`. Until now your profile's email was sent when that
  setting was empty. `jsa doctor` says which contact is sent.
- **Degree flags read the posting's own text** on cards, the job page and
  `jsa matches`: "degree or equivalent experience" instead of the model's
  "asks for a degree", which was wrong on 219 of 363 postings. The Matches
  filter is now "Asks for a bachelor's or more" / "Open to equivalent
  experience" ([ADR 0032](docs/decisions/0032-what-postings-ask-for-not-who-gets-hired.md)).

### Added

- **Four more employer boards in the shipped list:** Disney (Workday),
  Flexport, Celonis and Reddit (Greenhouse). Each was seen through The Muse or
  We Work Remotely with no board of its own, and measured before it was added
  ([ADR 0009](docs/decisions/0009-what-the-shipped-feed-list-is.md)).

- **Replies have their own tab**, and a "thank you for applying" receipt
  gets **Got it** (one, or all at once): noted, no stage moves. Also
  `jsa inbox ack [reply#]`.
- **The extension's toolbar icon brings the panel back** on an application
  page, after it was hidden or didn't appear.
- **Add, save and draft a resume from the extension's panel** for a job not
  yet in your tracker or not saved: one model call, up to 10 a day; you still
  approve it in Review ([ADR 0031](docs/decisions/0031-autofill-in-your-browser-you-press-submit.md)).
- Outreach's check no longer lets a claim about you through: the posting's
  stack and the recipient's title and company only in sentences about the
  recipient, the full degree check, and a word check even with no job
  ([ADR 0010](docs/decisions/0010-outreach-verification.md)).
- **Drafting prompts that keep sentences about the employer apart** from
  sentences about you, switched on with the sentence-by-sentence check:
  suggestions now pass 26 of 30 when measured (was 1 of 20), and the company
  answer is drafted again
  ([ADR 0035](docs/decisions/0035-who-each-sentence-is-about.md)).
- **A check that knows who each sentence is about** (written answers and
  suggestions): sentences about the employer may use the
  posting's words, everything about you is checked as before
  ([ADR 0035](docs/decisions/0035-who-each-sentence-is-about.md)).
- **"Record it as applied?"** in the browser extension: after you submit,
  the board's "application received" page brings up the question, and one
  click records it as "I submitted this" does
  ([ADR 0031](docs/decisions/0031-autofill-in-your-browser-you-press-submit.md)).
- **Suggested answers** in the browser extension's panel: the open
  questions a fill left empty, three checked options for one when you press
  Suggest (20 a day), inserted only when you pick one, and your submitted
  answers offered again for the same question
  ([ADR 0034](docs/decisions/0034-suggested-answers.md)).
- **About this company and role** in the browser extension's panel: the
  posting's and the company's education asks and the role's nationwide mix,
  reading the company's own board at most weekly when needed
  ([ADR 0031](docs/decisions/0031-autofill-in-your-browser-you-press-submit.md)).
- **Who holds this kind of job, nationwide**: the education mix of workers
  in a posting's occupation (BLS table 5.3, titles mapped with O*NET), on
  job pages and Turbo cards, with an About this data page
  ([ADR 0033](docs/decisions/0033-who-holds-each-kind-of-job.md)).
- **What postings ask for in education**, read from the text with no model:
  on each job page, for each company (a new Companies page and `jsa
  companies`), and as a Matches option, "Open to equivalent experience"
  ([ADR 0032](docs/decisions/0032-what-postings-ask-for-not-who-gets-hired.md)).

- **A browser extension that fills, and you submit** (`extension/`, loaded
  unpacked in Chrome): fills Greenhouse, Lever and Ashby applications from
  your profile, approved documents and answers, outlines what it left for
  you, and never presses Submit. Pair it from the dashboard's new Extension
  page ([ADR 0031](docs/decisions/0031-autofill-in-your-browser-you-press-submit.md)).
- **An apply session:** "Start applying (N ready)" on Pipeline walks your
  ready jobs one form after another; you submit each, and "I submitted this,
  next" records it and opens the next. It never moves on by itself.

- **Recruitee boards** (`kind: recruitee` in your companies list), in
  discovery, `jsa verify`, `jsa add <link>` and `jsa find`'s live check,
  with the board's pay field when it gives one. SmartRecruiters and Breezy
  HR were checked and declined on their own terms
  ([ADR 0020](docs/decisions/0020-postings-the-tool-may-not-read.md)).

- **Federal jobs from USAJOBS**, asked about your own cities like The Muse,
  once you put a free key and the email you requested it with in `.env`
  (`USAJOBS_API_KEY`, `USAJOBS_EMAIL`). Each posting links to USAJOBS, where
  you apply. `jsa doctor` says when only one of the two is set
  ([ADR 0013](docs/decisions/0013-one-nationwide-source.md)).

### Fixed

- **Suggest leaves start date and availability to you**, like salary: "When
  would you be able to start work?" got drafts about the job instead.
- **An applied job moved back by mistake can be moved to applied again.**
  It was refused as a second application; the original record of what was
  sent is kept as it was.
- **The README can't silently drift from the code** on what can be counted:
  source counts, supported boards and link hosts, scoring weights, hard
  rejects, commands and settings it names, and the test count
  (`tests/test_docs_agree.py`). The weights sentence now includes pay's 10%.
  Line coverage re-measured: 89% (was 80% at 888 tests).
- **The model fallback chain had gone stale.** Of six drafting models, only
  the first still answered on NVIDIA (two 410 Gone, one 404, two timeouts).
  The chain is now the three that answered when probed on 2026-10-24
  (nemotron-3-ultra-550b, gpt-oss-20b, nemotron-3.5-lightning); enrichment
  drops super-120b (404).
- A tracker made before a newer source kind is now rebuilt for it (with a
  backup first); the check used to look for one kind's name only.
- `jsa verify --write` changes only the `verified:` values in
  `companies.yaml`, keeping every comment, and a feed that fails one run is
  reported and left verified. It used to rewrite the whole file without its
  comments and switch off any board that failed once.
- **Setup refuses the example's stand-in cities.** "Start from the example"
  filled "Other cities" with "Your City, ST" and the like, and saving kept
  them as real places.
- **Setup no longer tells you to copy the draft over the profile it just
  became**; step 4 says the draft is your profile now. The page also names
  `JSA_LLM_API_KEY` for other providers, and gives the first search's time
  as about 20 minutes (measured 18 over 60 sources; it said 13).
- **Matches says when the three-per-company cap hides cards** ("11 more
  hidden: at most 3 per company"). A first search over a few boards used
  to read "14 unreviewed, showing 3" with no reason.

## [0.2.0] - 2026-10-05

The first packaged release. Everything below landed after 0.1.0.

### Added

- **Install it as a command:** `pipx install git+https://github.com/MaxJ14251/jobsearch-assistant`
  gives `jsa`. Your files live in your own folder (`JSA_HOME`, or a per-user
  default); a clone keeps its layout. `jsa init` starts your profile and
  `.env` from their templates and never overwrites one.
- **Fill in a stub posting in place:** `jsa fill <job#>` keeps the job's
  number, application and drafts, and discovery never overwrites the text
  ([ADR 0020](docs/decisions/0020-postings-the-tool-may-not-read.md)).
- **Read replies from Gmail**, read-only, and suggest stage changes for you
  to confirm ([ADR 0021](docs/decisions/0021-reading-replies-from-the-mailbox.md)).
- **A role search box** on Matches instead of the engineering/sales
  dropdown; it filters the cards, the map and your applications together.
- **Import a resume** (.docx or PDF) into a draft profile, from the command
  line or a dashboard drop zone ([ADR 0022](docs/decisions/0022-importing-a-resume.md)).
- **The resume report** (`jsa coach`, and beside Approve), and reason codes
  on rejection ([ADR 0023](docs/decisions/0023-the-resume-report.md),
  [ADR 0024](docs/decisions/0024-reason-codes-on-rejection.md)).
- **Backups:** `jsa backup`, a snapshot before risky upgrades, and `jsa
  restore` ([ADR 0025](docs/decisions/0025-backing-up-the-tracker.md)).
- **`jsa outcomes`:** plain counts of what happened to each application, by
  source, role kind, cover letter, redraft, speed or channel.
- **Interview prep is suggested** when an application reaches an interview
  stage, with a button on the job page.
- **Turbo:** swipe through matches; right saves and drafts in the
  background, and nothing is ever submitted
  ([ADR 0026](docs/decisions/0026-turbo-decides-interest-never-submits.md)).
- **Application answers:** profile facts verbatim and checked written
  answers, each with a copy button ([ADR 0027](docs/decisions/0027-application-answers.md)).
- **`jsa daily`:** backup, discovery and inbox in one run you schedule, and a
  "since last run" banner ([ADR 0028](docs/decisions/0028-a-daily-run-the-owner-schedules.md)).
- **Ranking nudged by your own swipes:** bounded, explained and resettable
  ([ADR 0029](docs/decisions/0029-ranking-nudged-by-your-swipes.md)).
- **A setup page for newcomers:** import, a preferences form, first-run
  adopt and a first search in the background.
- **`jsa find`:** look for a LinkedIn or Indeed listing on the employer's own
  board, without ever opening LinkedIn or Indeed
  ([ADR 0030](docs/decisions/0030-finding-a-listing-on-the-employers-board.md)).
- **An apply-by-hand checklist** on the job page, and where you applied
  recorded with "I applied" ([ADR 0012](docs/decisions/0012-what-applied-means.md)).
- **`jsa usage`:** every model call counted (retries and fallbacks too),
  tokens and failures, an estimated cost when you set prices; no prompt or
  reply text is kept.
- **Drafting evals in CI:** 16 fictional postings with written expectations
  for which bullets, summary and skills a resume leads with.

### Changed

- **Tailored resumes:** experience renders without ids, dates read
  "Mar 2022", every skill category prints, and ties prefer a released
  project with a public repo ([ADR 0005](docs/decisions/0005-role-kind-and-tag-vocabulary.md)).
- A warning when drafting, prepping or writing outreach against a
  near-empty posting.
- A faster first discovery: Workday skips detail requests for titles that
  can't match.
- Every dashboard form has a size limit, and every POST states its length.
- The dashboard's code is a package (`jsa/web/`) with its pages as template
  files; the pages are unchanged.
- Shipped files (schema, map data, companies list, example profile, `.env`
  template) moved into `jsa/resources/`.

### Fixed

- The fixes from the October review ([docs/reviews/2026-10-review.md](docs/reviews/2026-10-review.md)),
  among them:
  - a late draft can no longer move an applied, interview or closed
    application back to "ready";
  - the dashboard no longer fails while another command upgrades the tracker;
  - "Check email" no longer blocks the dashboard;
  - a half-finished `jsa restore --all` can no longer happen;
  - `jsa find` no longer calls a near-name company or a same-name city "the
    same job";
  - a resume import no longer lets a name slip to the model;
  - interview prep works for someone who holds a degree.

## [0.1.0] - 2026-09-14

- Initial release: discovery from public job boards, scoring, tailored
  resumes and cover letters drafted from your own profile and checked
  against it, human approval for every document, outreach drafts, interview
  prep, and a local dashboard.
