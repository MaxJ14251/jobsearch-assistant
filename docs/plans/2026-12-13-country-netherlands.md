# Plan: the Netherlands, the sixth country pack
Status: built on country-packs (d6b97bd)
Refinement passes: 1
Proposed: 2026-12-13
Approved: 2026-12-13 (the owner, in chat: build all four countries autonomously)

Written at the owner's request in chat on 2026-12-13, one of four country
plans asked for together (Ireland, Germany, the Netherlands, Australia).
That request overrides the one-plan-at-a-time rule for these four only. The
owner also asked that they run without stopping for the owner: every choice
is made below under "Decided (by the brainstormer)", and "Owner decisions"
is empty.

**Builds on the Germany plan** (`2026-12-13-country-germany.md`), which
itself builds on Ireland's. It reuses:
- `CLAIM_TOWN_CODES` (Ireland);
- `MIXED_DECIMALS`, `MONTHLY_PAY`, `_european`, `PAY_CUES`/`PAY_VETO`,
  `LANGUAGE_TAG`, the title hook pattern, `where.py` rule C, and the
  per-country Adzuna table (Germany).

Start from `main` if it holds `jsa/countries/de/`. Otherwise start from the
branch `plan/country-germany` once that plan's Status reads `built`. If
neither exists, stop with `stopped: waiting for country-germany to be
built`.

## Goal
A profile can follow the Netherlands (`also_countries: [NL]`) or live there
(`country: NL`). Dutch postings:
- get their own view on Matches (`?country=NL`);
- are placed on Dutch towns, with "The Hague", "Den Haag" and
  "'s-Gravenhage" as one place;
- read "€ 4.000 - € 5.500 bruto per maand" as a year's pay;
- are tagged when written in Dutch;
- answer the Dutch right-to-work question only from `authorized_to_work_nl`.

"Delft, NL" stops being read as Newfoundland. Employers' boards come from
`jsa/resources/companies_nl.yaml`, and Adzuna's Dutch API serves a Dutch
home. Nothing changes for a profile that does not name NL, except that one
misread posting (Done-when 2).

## Why
**Order of the four plans: 1 Ireland, 2 Germany, 3 the Netherlands, 4
Australia.** Measured 2026-12-13:

| | Ireland | Germany | Netherlands | Australia |
|---|---|---|---|---|
| Postings on boards already read (US, CA, GB lists) | 151 on 18 boards | 208 on 28 | 97 on 19 | 97 on 19 |
| Postings on employer boards found today | 334 on 16 | 854 on 27 | 207 on 9 | 143 on 16 |
| Distinct postings, together | 556 | 1,187 | 403 | 348 |
| Written in English | 555 | 901 | 386 | 348 |
| Adzuna covers it | no | yes | yes | yes |

- The Netherlands has more English postings than Australia, and its pay and
  title work is Germany's, reused. So it comes third, after Germany.
- The brief's default order put it last. The counts above, and the shared
  work, say otherwise.

### Measurements
**Boards.** One public GET per board to the Greenhouse, Lever and Ashby
APIs, 1 s apart, 611 requests across the four countries.
- Every board in the US, CA and GB lists was read, plus 40 guessed Dutch
  employer tokens on each ATS.
- A posting counts for the Netherlands when its location names it or a
  Dutch city; "Amsterdam, NY", "Rotterdam, NY" and "Holland, MI" do not
  count.
- Of the existing boards, the most Dutch postings were at Flexport 23,
  ElevenLabs 13, Lightspeed 12 and Celonis 11.

**The 403 Dutch postings:**
- 15 are written in Dutch (3.7%), 386 in English, and 2 are too short to
  tell (stop-word count, no model);
- 14 titles carry a gender marker;
- 122 have a structured pay field, and 73 a € figure in the text;
- "vakantiegeld" appears in 4, and "per month" in 1.

**Adzuna.**
- Its API spec lists `nl` (https://developer.adzuna.com/swagger/spec/test2.json,
  read 2026-12-13).
- One live search with the owner's key, "software engineer" in Amsterdam,
  answered 200: 282 hits; 50 returned; 50 name the employer; 33 state pay;
  0 predicted; 50 with a place list.
- Their descriptions: 25 Dutch, 22 English, 3 unclear.
- So a Dutch home's aggregator results are half Dutch, where the boards
  are mostly English.

**The tracker** (read only, 3,628 postings). 3 rows name a Dutch place:
- "The Hague" (decided unknown);
- "Delft, NL" (decided **CA**: the Canada pack reads ", NL" as Newfoundland
  and Labrador, and the owner follows Canada, so this Dutch posting sits in
  the owner's Canada view);
- "Rotterdam" (decided US, through Rotterdam, New York).

**Main's decisions for the 99 distinct Dutch location strings:**
- 41 unknown, among them "Amsterdam", "Amsterdam, Netherlands",
  "Netherlands" and "The Hague";
- 47 GB, where London is listed too;
- 1 CA ("Delft, NL");
- US for "Rotterdam", "Amsterdam; Chicago; New York" and "Amsterdam; San
  Francisco".

### Public sources, read 2026-12-13
- **Places.** BAG woonplaatsen (Kadaster) through PDOK's OGC API,
  https://api.pdok.nl/kadaster/bag/ogc/v2/collections/woonplaats/items.
  - Each item has a name, province and outline. The licence is Public
    Domain Mark 1.0, per the API's landing page (https://api.pdok.nl/kadaster/bag/ogc/v2/).
  - CBS counts 2,501 woonplaatsen on 1 January 2025
    (https://www.cbs.nl/nl-nl/cijfers/detail/86097NED).
- **Outline.** CBS gebiedsindelingen, `provincie_gegeneraliseerd`, CC BY
  4.0: https://api.pdok.nl/cbs/gebiedsindelingen/ogc/v1/collections/provincie_gegeneraliseerd
- **Province codes.** ISO 3166-2:NL (NL-NH Noord-Holland, NL-ZH
  Zuid-Holland, NL-UT Utrecht…): https://en.wikipedia.org/wiki/ISO_3166-2:NL
- **Postcodes.** CBS "Postcode4 statistieken" through PDOK,
  https://api.pdok.nl/cbs/postcode4/ogc/v1, CC BY 4.0.
  - Per CBS, the areas are derived by Esri Nederland from BAG, and
    redistribution is allowed with "© CBS, © ESRI Nederland"
    (https://www.cbs.nl/nl-nl/longread/diversen/2025/statistische-gegevens-per-vierkant-en-postcode-2022-2023-2024?onepage=true).
  - Whether the PDOK collection carries geometry was **not** checked; step
    1 checks it.
  - The 2024 State–PostNL covenant says the postcode should be widely
    available "zonder beperkingen voor hergebruik"
    (https://zoek.officielebekendmakingen.nl/stcrt-2024-1185.html).
- **Pay.**
  - Minimum wage €14.71 an hour from 1 January 2026, and €14.99 from 1 July
    2026 (https://www.rijksoverheid.nl/onderwerpen/minimumloon/bedragen-minimumloon/bedragen-minimumloon-2026).
  - Holiday pay is at least 8% of a year's gross pay
    (https://www.rijksoverheid.nl/onderwerpen/vakantiedagen-en-vakantiegeld/vraag-en-antwoord/hoe-hoog-is-mijn-vakantiegeld).
  - CBS counts 35+ hours a week as full time
    (https://www.cbs.nl/nl-nl/nieuws/2020/08/meer-dan-de-helft-werkt-voltijds).
- **Right to work.**
  - Dutch, EEA and Swiss nationals need no work permit; others need a
    residence permit that allows work, or a TWV
    (https://www.government.nl/documents/question-and-answer/foreign-citizens-working-in-the-netherlands/what-permits-do-foreign-workers-need;
    https://business.gov.nl/regulation/work-permit-employees/).
  - A highly skilled migrant's permit is applied for by an IND-recognised
    sponsor (https://ind.nl/en/residence-permits/work/highly-skilled-migrant).
- **Distance.** Kilometres (https://www.rac.co.uk/drive/travel/country/netherlands).
- **"NL" is also Newfoundland and Labrador** (ISO 3166-2:CA, and Canada
  Post's abbreviations,
  https://www.canadapost-postescanada.ca/cpc/en/support/articles/addressing-guidelines/symbols-and-abbreviations.page).
- **Aggregators other than Adzuna.** None qualifies:
  - UWV has "no API of all vacancies"
    (https://data.overheid.nl/community/datarequest/vacatures-werk-nl). Its
    Open Match Data holds totals, not postings.
  - No developer programme was found for Nationale Vacaturebank.
  - EURES: no public API.
  - Jooble and Careerjet are for website publishers.
  - LinkedIn, Indeed, Glassdoor and ycombinator.com were not looked at.
- **Ambiguous names** (Wikipedia): Amsterdam and Rotterdam, New York;
  Holland, Michigan; Zwolle, Louisiana; Groningen, Minnesota.

## Done when
1. Full suite passes. The country baseline and the 25 golden pages are
   byte-identical to main's. The Canadian, UK, Irish and German tests pass
   unchanged. `tools/scan_secrets.py` is clean.
2. **On a tracker copy, with the owner's profile as it is** (home US,
   following CA and GB), only two rows change:
   - "The Hague": `country` goes from unknown to NL, and nothing else
     changes.
   - "Delft, NL": `country` goes from CA to NL. Its `match_score`,
     `match_reasons` and `dedup_key` change too: it leaves the Canada view
     (its ` @CA` mark goes) and is scored as main scores any posting it
     cannot place.
   - Every other row: 0 changes in score, reasons, the six pay columns,
     `dedup_key` or `country`. "Rotterdam" stays US.
3. With `also_countries: [CA, GB, NL]` given in code, only rows decided NL
   change. The count is recorded; 2 expected.
4. `tests/fixtures/nl_locations.json` holds the 99 measured strings and
   main's decisions. `tests/test_netherlands.py::test_live_location_shapes`
   pins:
   - every string naming the Netherlands, a province or a Dutch
     `LARGE_CITIES` city has NL among its codes;
   - no string loses a code, except CA on "Delft, NL" (rule B);
   - "Rotterdam" alone stays US.
5. **Pay** (fictional texts):

   | Text | Read as |
   |---|---|
   | "€ 4.000 - € 5.500 bruto per maand" | EUR 48,000-66,000 a year, text noting the month |
   | "€4.000,- per maand" | EUR 48,000 a year |
   | "€60.000 - €75.000 per jaar" | a year |
   | "€60,000 - €75,000" | a year |
   | "€ 18,50 per uur" | an hour |
   | "8% vakantiegeld" | nothing |
   | "€ 500 reiskostenvergoeding" | nothing |

   The German, UK and US cases from earlier plans still read as before.
6. **Titles.**
   - "Software Engineer (m/v/x)" scores like "Software Engineer".
   - "Medewerker Klantenservice" meets a fictional target "Customer Service
     Associate".
   - On the 403-posting sample, 0 titles keep a gender marker after
     `scoring.scoring_title`.
7. **Language.** "Written in Dutch" on Dutch postings read in the Dutch
   pack, with no score change. On the sample, the share tagged is within 2
   points of 3.7%.
8. **Adzuna.**
   - A fictional Adzuna response for `nl` reads through the shared adapter
     (`tests/test_netherlands_aggregator.py`).
   - The German and UK aggregator tests pass unchanged.
   - One live probe on a scratch home leaves no key in any output.
9. `jsa verify` over `companies_nl.yaml` (scratch home following NL): every
   enabled board answers.
10. `tests/test_netherlands_e2e.py`:
    - a made-up Utrecht profile (`country: NL`);
    - a made-up US profile with `also_countries: [NL]`, whose Dutch cards
      appear only under `?country=NL`;
    - the right-to-work answer comes from `authorized_to_work_nl` alone.

## Steps
One commit each, on `plan/country-netherlands`. Tests first where named.

0. **Baseline.**
   - Copy the tracker twice, read only (`...?mode=ro` then `.backup()`).
   - Rescore copy A with the starting code.
   - Save the 99 strings and their decisions as
     `tests/fixtures/nl_locations.json`.
1. **Data build: `tools/build_nl_data.py`**, patterned on
   `tools/build_gb_data.py`: a cache, 1 s between requests, and a printed
   count and SHA-256 per file.
   - `jsa/resources/data/nl/nl_places.csv.gz`: the BAG woonplaatsen,
     placed at the centroid of each outline in CRS84, with each one's
     province.
   - `jsa/resources/data/nl/nl_outline.json.gz`: the 12 generalised
     provinces.
   - **Postcodes.** Read one item of `api.pdok.nl/cbs/postcode4/ogc/v1`'s
     postcode collection.
     - If it has a geometry or point, write
       `jsa/resources/data/nl/nl_pc4.csv.gz` (4-digit code, lat, lon) with
       the credit "© CBS, © ESRI Nederland, CC BY 4.0".
     - If not, write no postal file, and record that in the ADR.
     - Either way the pack works (`places._zips_of` returns nothing for a
       missing file).
   - Duplicate names within the country: kept for the clearly larger (4×
     the area), as ADR 0041, decision 8.
2. **The pack: `jsa/countries/nl/__init__.py`**, from `tests/testland.py`,
   filled as in "Decided".
   - Register it in `PACKS` and `pyproject.toml` (`jsa.countries.nl`).
   - Tests first in `tests/test_netherlands.py`:
     - "Den Haag", "The Hague", "Hague" and "'s-Gravenhage" are one place;
     - "Den Bosch" is "'s-Hertogenbosch";
     - "Amsterdam, North Holland, Netherlands" works;
     - a home "1012 AB" is kept as "1012" (if postcodes ship).
   - Privacy samples. The country guard keeps Dutch strings in the pack.
3. **`LARGE_CITIES` for the Netherlands.**
   - **Candidates:** the 30 largest woonplaatsen by area in the built file,
     plus "'s-Gravenhage" and its aliases.
   - **Removed:** every name main already decides for some pack when it
     stands alone (measured: "Rotterdam" is US today), and any name in
     another pack's `LARGE_CITIES` or `PLACE_ALIASES`.
   - **Pinned:** "amsterdam", "utrecht", "eindhoven", "the hague",
     "den haag" and "groningen" are in; "rotterdam" is not.
4. **`jsa/where.py`: rule B.**
   - **The rule.** When a pack claims a "Town, XX" part through
     `CLAIM_TOWN_CODES` (the town is its own and XX its code), and another
     pack claims that same part only through a code after a comma, with the
     town not one of its own, the second claim is dropped.
   - It touches only locations that a town-and-code claim already gives to
     another pack.
   - Tests first in `tests/test_where.py`:
     - "Delft, NL" -> NL (main: CA);
     - "St. John's, NL" -> CA;
     - "Amsterdam, NL" -> NL;
     - "Amsterdam, NY" -> unknown, as on main;
     - "Holland, MI" -> US;
     - "Rotterdam, NY" -> US;
     - "Amsterdam; Chicago; New York" -> NL US.
   - Australia's plan reuses this rule for "Darwin, NT".
5. **Pay.**
   - The pack sets `MIXED_DECIMALS` and `MONTHLY_PAY`.
   - Cues: salaris, jaarsalaris, maandsalaris, bruto, beloning, uurloon,
     per jaar, per maand, per uur.
   - Month words: "per maand", "p/m", "p.m.", "maandelijks", "per month",
     "a month".
   - Veto: financiering, omzet, budget, bonus, vakantiegeld, reiskosten,
     vergoeding, toeslag.
   - One addition, read only when `MIXED_DECIMALS` is set: the Dutch whole
     amount "4.000,-" (a trailing ",-") is a figure. Germany's cases are
     unchanged.
   - Tests: Done-when 5.
   - Measure on the 403 postings before and after. Set `PAY_LOW`/`PAY_HIGH`
     from the 5th and 95th percentiles of EUR yearly minimums, rounded to
     €5,000. The provisional values are €40,000 and €120,000.
6. **Titles and language.** These are the German hooks with Dutch words.
   - Gender markers: "(m/v/x)", "(m/v)", "(v/m/x)", "(m/v/d)", plus
     Germany's.
   - Title words:
     - ontwikkelaar -> developer
     - medewerker -> associate
     - adviseur -> advisor
     - beheerder -> administrator
     - projectleider -> project lead
     - teamleider -> team lead
     - stagiair/stage -> intern
     - verkoop -> sales
     - klantenservice -> customer service
     - analist -> analyst
     - ingenieur -> engineer
   - `LANGUAGE_TAG = ("Dutch", <stop-word pattern>)`.
   - Tests: Done-when 6 and 7.
7. **Employers: `jsa/resources/companies_nl.yaml`**, confirmed and
   verified as in ADR 0041, decision 20. The 9 measured, with Dutch
   postings that day:
   - **Enabled, 6** (a quarter or more of the board in the Netherlands):
     - Adyen (greenhouse `adyen`, 72/237)
     - Mollie (ashby `mollie`, 20/49)
     - Insify (lever `insify`, 17/17)
     - Catawiki (greenhouse `catawiki`, 15/26)
     - Polarsteps (ashby `polarsteps`, 6/6)
     - myTomorrows (ashby `mytomorrows`, 4/4)
   - **Listed `enabled: false`, 3:**
     - DEPT (greenhouse `dept`, 38/206)
     - Databricks (31/801)
     - Elastic (4/341)
   - Adzuna goes last.
8. **Adzuna for a Dutch home.**
   - Add `"adzuna_nl": "NL"` to Germany's `ADZUNA_COUNTRY` table.
   - Add `CREDITS["adzuna_nl"]`, with the host from live `redirect_url`s.
   - Add the kind to the key table and to `BY_TITLE` in `jsa/discover.py`.
   - Set `SOURCE_KINDS = frozenset({"adzuna_nl"})` and
     `AGGREGATOR_SUFFIX = "Netherlands"`.
   - All of ADR 0041's rules hold.
   - Tests: Done-when 8. Live: one probe and two searches at most.
9. **Forms.** `AUTHORIZED_KEY = "authorized_to_work_nl"`, with the question
   as in "Decided". Test as for the UK.
10. **End to end:** Done-when 10.
11. **Measure and record.**
    - Rescore copy B with the branch, and copy C with the opt-in in code.
      Compare, and render the golden pages.
    - Write the ADR (`docs/decisions/<next>-the-netherlands.md`) with every
      number and decision.
    - Add notes on ADR 0036, 0037 (", NL" is no longer read as
      Newfoundland when a Dutch town precedes it) and 0040, and a CHANGELOG
      line.
    - Copies go to the Recycle Bin.

## Out of scope
- Adding holiday pay (8%) or a 13th month to any figure. CAO scales.
  Full 6-character postcodes. A live basemap. Role education data.
- Translation. A score change for language. Hiding Dutch postings.
- Any change to the US, Canadian, UK, Irish or German packs' `ABROAD`,
  `HOME_SIGNAL`, `LARGE_CITIES` or scoring. Bare "Rotterdam" stays US, as on
  main. Treating a posting decided in an unfollowed country as abroad is a
  separate plan.
- UWV, Nationale Vacaturebank, EURES, Jooble, Careerjet. Web pages of job
  sites. LinkedIn, Indeed, Glassdoor, ycombinator.com, Job Bank.
- Adzuna for a profile that only follows the Netherlands. Editing the
  owner's profile.

## Paid model calls
None.

## Owner decisions
None. The owner asked for these four plans to run without stopping for
them. Every choice is under "Decided (by the brainstormer)", each the safe,
reversible option.

## Decided (by the brainstormer)
1. **Code `NL`**, name "Netherlands", `IN_TEXT` "the Netherlands",
   `ADJECTIVE` "Dutch".
   - `CLAIM_SIGNAL`: "Netherlands", "Nederland", a province name, or "NL"
     in capitals through `CLAIM_TOWN_CODES` only. With the code alone it
     would take Newfoundland.
   - Not "Holland" alone: Holland, Michigan is a US city, and "North/South
     Holland" are read as provinces.
2. **Regions are the 12 provinces** (ISO 3166-2:NL, `REGION_WORD`
   "province"), read in Dutch and English: "Noord-Holland"/"North Holland",
   "Fryslân"/"Friesland".
   - `CLAIM_REGION_NAMES = True`, so "Utrecht", "Groningen" and "Limburg"
     need other evidence when another pack has a town of the name.
   - `PLACE_FORM` "Town, Province".
3. **Places are BAG woonplaatsen** (public domain).
   - Official names get the common names as aliases: "'s-Gravenhage" for
     The Hague, Den Haag and Hague; "'s-Hertogenbosch" for Den Bosch.
   - Accents fold. `ALIAS_SPLIT` "/". `TOWN_LISTS = True`: "Amsterdam,
     Rotterdam" is a measured shape, 18 postings.
4. **Postcodes: 4-digit areas if CBS's PC4 data carries geometry, else
   none.**
   - `POSTAL_AREA_ONLY = True`: "1012 AB" is kept as "1012", as Canada
     keeps "M5V". A full code can be one street.
   - Undo: delete the file.
5. **Pay.**
   - EUR, Dutch and English number formats.
   - A month's pay × 12, said so in the text. Holiday pay and a 13th month
     are never added: they are not in the stated figure, and adding them
     would make a posting look better paid than it says.
   - A year €15,000 to €1,000,000; an hour €12 to €150; a month €1,000 to
     €30,000.
   - 2,080 hours a year: a 40-hour week, the common "op basis van 40 uur";
     CBS counts 35+ as full time.
6. **Language: tag, never skip or score**, as for Germany. It matters
   little on the boards (3.7%), and more on Adzuna (25 of 50).
7. **Kilometres**, `DEFAULT_RADIUS` 40 km. The country is small:
   Amsterdam to Utrecht is about 35 km.
8. **Right to work.**
   - `AUTHORIZED_KEY = "authorized_to_work_nl"`.
   - `AUTH_QUESTION = "Do you have the right to work in the Netherlands?"`.
   - `AUTH_EXAMPLE = "EU/EEA or Swiss citizen, or a residence permit that
     allows work"`.
   - One key per country: a residence permit is national.
9. **Employer boards: a quarter or more here, or disabled**, as in the
   other plans. Following a country reads whole boards, so a big
   multinational board would put its US postings in the home view.
10. **Abroad, from a Dutch home.** The US, Canada, the UK, Ireland, Germany
    and the rest of the named world are abroad. EMEA, Europe, EU and
    Benelux are not.
11. **Rule B in `where.py`.** "Delft, NL" is a measured misreading in the
    owner's own Canada view. The rule changes only code-only claims that
    lose to a town-and-code claim; 1 tracker row.
12. **A4, dates `03/2025`, no role education, no live basemap.**
    - The outline is drawn with Albers, parallels 51.0° and 53.2° N,
      origin 52.2° N, 5.3° E. The parallels follow the one-sixth rule
      (Snyder, USGS PP 1395, https://pubs.usgs.gov/pp/1395/report.pdf).
13. **`REMOTE_LABEL` "Remote (Netherlands)"**.
14. **Contact patterns.**
    - Numbers: +31 or 0 and nine digits.
    - Postcodes: "1234 AB".
    - Streets: "Street 12" ("Damstraat 12").
    - Samples are fictional.

## Risks and undo
- **Risk: rule B moves a Canadian posting the owner relies on.** It applies
  only when a Dutch town precedes ", NL". Measured: 1 row ("Delft, NL"),
  which was wrong. "St. John's, NL" is pinned as Canadian.
- **Risk: Dutch number shapes misread elsewhere.** Every new pay behaviour
  is behind a pack setting that only DE and NL set.
- **Risk: PC4 data turns out unusable.** Step 1 decides, and the pack works
  without it.
- **Undo.**
  - Remove NL from `PACKS` and rescore. "The Hague" goes back to unknown,
    and "Delft, NL" back to CA.
  - Remove `NL` from `also_countries` if added.
  - Revert the commits.

## Refinement log
- 2026-12-13, pass 1:
  - Researched public sources: places, PC4, pay, right to work and
    aggregators.
  - Probed 611 board-API requests and Adzuna `nl` once.
  - Measured language, markers and pay on 403 postings, and main's
    decisions on 99 strings.
  - Found "Delft, NL" decided as Canada in the tracker.
  - Decided every open point (the owner asked for no stops).
  - Marked proposed.
