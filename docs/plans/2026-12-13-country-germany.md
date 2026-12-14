# Plan: Germany, the fifth country pack
Status: built on country-packs (3186713)
Refinement passes: 1
Proposed: 2026-12-13
Approved: 2026-12-13 (the owner, in chat: build all four countries autonomously)

Written at the owner's request in chat on 2026-12-13, one of four country
plans asked for together (Ireland, Germany, the Netherlands, Australia).
That request overrides the one-plan-at-a-time rule for these four only. The
owner also asked that they run without stopping for the owner. Every choice
is made below under "Decided (by the brainstormer)", and "Owner decisions"
is empty.

**Builds on the Ireland plan** (`2026-12-13-country-ireland.md`). It reuses
that plan's `CLAIM_TOWN_CODES` rule. Start from `main` if it holds the Irish
pack (`jsa/countries/ie/`). Otherwise start from the branch
`plan/country-ireland` once that plan's Status reads `built`. If neither
exists, stop with `stopped: waiting for country-ireland to be built`.

## Goal
A profile can follow Germany (`also_countries: [DE]`) or live there
(`country: DE`). German postings:
- get their own view on Matches (`?country=DE`);
- are placed on German municipalities, with "Munich", "Muenchen" and
  "München" all one place;
- read their pay in euros whether written "€60,000" or "60.000 € brutto",
  and a month's pay as a year's;
- have their "(m/w/d)" title markers read past, so a title still meets its
  target;
- say on the card when the posting is written in German. They are neither
  hidden nor marked down for it.

Employers' own boards come from a new `jsa/resources/companies_de.yaml`.
For a German home, Adzuna's German API is used too. Nothing changes for a
profile that does not name DE.

## Why
**Order of the four plans: 1 Ireland, 2 Germany, 3 the Netherlands, 4
Australia.** The brief suggested Australia second "unless the evidence says
otherwise", and it does. Measured 2026-12-13:

| | Ireland | Germany | Netherlands | Australia |
|---|---|---|---|---|
| Postings on boards already read (US, CA, GB lists) | 151 on 18 boards | 208 on 28 | 97 on 19 | 97 on 19 |
| Postings on employer boards found today | 334 on 16 | 854 on 27 | 207 on 9 | 143 on 16 |
| Distinct postings, together | 556 | 1,187 | 403 | 348 |
| Written in English | 555 | 901 | 386 | 348 |
| Adzuna covers it | no | yes | yes | yes |

Germany has the most postings of the four, and the most in English alone,
so it comes right after Ireland, the cheapest build.
- It adds the European number reader ("60.000 €") and month-to-year pay,
  which the Netherlands then reuses; so Germany goes before the
  Netherlands.
- Australia, with the fewest postings and the most place collisions, goes
  last.

### Measurements
**Boards.** One public GET per board to the Greenhouse, Lever and Ashby
APIs, 1 s apart, 611 requests in all, across all four countries. Every
board in the US, CA and GB lists was read, plus 47 guessed German employer
tokens, each tried on each ATS in turn. A posting counts for Germany when
its location names Germany or a German city; "Berlin, CT" and "Hamburg, NY"
do not count. No request failed, except one UK-list board now at 404
(`lendable`). That is outside this plan.

**Language.** Counted by stop words, with no model:
- 286 of the 1,187 German postings (24%) are written in German, and 901 in
  English.
- 461 titles (39%) carry a gender marker such as "(m/w/d)".
- On Adzuna's German API, 17 of 50 results were German, 24 English, and 9
  too short to tell (Adzuna returns a snippet).

**Pay text on the 1,187 postings:**
- 438 carry a structured pay field (Ashby, Greenhouse, Lever), which the
  parser already reads.
- 212 have a € figure in the text.
- Pay words: "brutto" 5, "pro Monat" 8, "monatlich" 10, "per month" 28,
  "package" 88.

**Adzuna.**
- Its API spec lists `de` among 19 countries
  (https://developer.adzuna.com/swagger/spec/test2.json, read 2026-12-13).
- One live search ("software engineer", Berlin) with the owner's key
  answered 200: 488 hits; 50 returned; 50 name the employer; 23 state pay;
  0 predicted; 50 give a place list.
- No key or URL was printed. Terms as read for ADR 0041 (decision 21):
  permitted for personal job search, and every advert credited to Adzuna.

**The tracker** (read only, 3,628 postings): 10 postings name a German
place, and all are decided unknown today: "Frankfurt" 8, "Stuttgart" 1,
"Düsseldorf" 1.

**What main decides for the 210 distinct German location strings**
(`where.posting_countries`):
- 128 unknown, among them "Berlin", "Berlin, Germany", "Munich",
  "Germany", "Remote - Germany" and "Berlin, DE";
- 70 GB alone, where London is listed too;
- 4 US: "Karlsruhe", "Nuremberg", and "Remote; Frankfurt am Main; Ulm;
  Stuttgart; München; Nürnberg; Ingolstadt; Karlsruhe", which the US pack
  claims through small US towns of those names;
- the rest US and GB together.

### Public sources, read 2026-12-13
- **Places and outline.** BKG, Verwaltungsgebiete 1:250 000 (VG250), the
  states and about 10,800 municipalities as of 1 January.
  - Product page: https://gdz.bkg.bund.de/index.php/default/verwaltungsgebiete-1-250-000-stand-01-01-vg250-01-01.html
  - WFS: https://sgx.geodatenzentrum.de/wfs_vg250
  - Licence: Datenlizenz Deutschland – Namensnennung 2.0
    (https://www.govdata.de/dl-de/by-2-0). It allows copying, changing and
    passing data on, with credit, and has no share-alike clause.
  - Credit for changed data, per BKG
    (https://gdz.bkg.bund.de/index.php/default/hinweise-zu-nutzungsbedingungen-und-quellenvermerken/):
    "© BKG (2026) dl-de/by-2-0 (Daten verändert), Datenquellen:
    https://sgx.geodatenzentrum.de/web_public/gdz/datenquellen/datenquellen_vg_nuts.pdf".
  - The data files stay under that licence, not MIT; the credit goes beside
    them.
- **State codes.** ISO 3166-2:DE, 16 states (DE-BE Berlin, DE-BY Bayern
  (Bavaria), DE-HH Hamburg…): https://en.wikipedia.org/wiki/ISO_3166-2:DE
- **Postcodes (PLZ).** No open official dataset, so none is shipped.
  - BKG's PLZ product is for federal authorities under licence and credits
    Deutsche Post Direkt
    (https://gdz.bkg.bund.de/index.php/default/postleitzahlgebiete-deutschland-plz.html).
  - GeoNames' dump is CC BY 4.0
    (https://download.geonames.org/export/zip/readme.txt), but names no
    source for Germany.
  - OpenStreetMap (ODbL) and Eurostat GISCO points (CC BY-SA 4.0,
    https://ec.europa.eu/eurostat/web/gisco/geodata/administrative-units/postal-codes)
    are share-alike.
- **Pay.**
  - The minimum wage is €13.90 an hour from 2026-01-01, rising to €14.60 in
    2027 (https://www.bundesregierung.de/breg-de/service/fragen-und-anworten/mindestlohn-steigt-2391010).
  - Working time: §3 ArbZG, 8 hours a day on average, Monday to Saturday
    (https://www.gesetze-im-internet.de/arbzg/__3.html).
  - German number format, a comma for decimals and a dot for thousands:
    https://en.wikipedia.org/wiki/Decimal_separator
  - The EU Pay Transparency Directive's deadline was 7 June 2026, and
    Germany has not transposed it. The Bundestag's hib of 16 July 2026 says
    there is no bill yet (https://www.bundestag.de/presse/hib/kurzmeldungen-1195086).
    So pay in the text stays rare, as measured.
- **Right to work.**
  - EU citizens need no title to work; others need a residence title that
    permits work. The EU Blue Card's 2026 threshold is €50,700
    (https://www.make-it-in-germany.com/en/working-in-germany/job-search-application/eu-citizens
    and .../visa-recognition/visa-types/eu-blue-card, read through search
    results because the site sent a browser check).
  - No official form wording was found.
- **Aggregators other than Adzuna.** None qualifies:
  - The Bundesagentur für Arbeit has no official API. bundesAPI's README
    says the BA "bietet dafür bis heute keine offizielle API an"
    (https://github.com/bundesAPI/jobsuche-api). The BA's terms forbid
    "unauthorised communication or programming interfaces"
    (https://www.arbeitsagentur.de/en/terms-of-use, 2a(3)).
  - Arbeitnow's free API (https://www.arbeitnow.com/blog/job-board-api)
    re-lists other boards' ATS postings and states no terms for
    attribution or limits.
  - StepStone has no public search API.
  - EURES has no public API.
  - Jooble and Careerjet are for website publishers.
  - LinkedIn, Indeed, Glassdoor and ycombinator.com were not looked at.
- **Ambiguous names**, each a US place on Wikipedia: Berlin
  (Connecticut, New Hampshire), Hamburg (New York), Hanover (New
  Hampshire), Potsdam (New York), Dresden (Ohio), Munich (North Dakota),
  Heidelberg (Pennsylvania), Bremen (Georgia); and Frankfort, Kentucky.
  "DE" in capitals is also Delaware's code.

## Done when
1. Full suite passes. `tests/test_country_baseline.py` and the 25 golden
   pages are byte-identical to main's. `tests/test_canada.py`,
   `tests/test_uk.py`, `tests/test_uk_aggregators.py`,
   `tests/test_ireland.py` and `tests/test_where.py` pass unchanged.
   `tools/scan_secrets.py` is clean.
2. **US, Canada, the UK and Ireland are unchanged on a tracker copy** (as
   in step 0), with the owner's profile as it is (home US, following CA and
   GB):
   - 0 rows change in `match_score`, `match_reasons`, the six pay columns
     or `dedup_key`;
   - `country` changes in exactly the 10 rows named above, from unknown
     to DE.
3. The same copy, rescored with `also_countries: [CA, GB, DE]` given in
   code, changes only rows decided DE. Their number is recorded; 10
   expected.
4. `tests/fixtures/de_locations.json` holds the 210 measured German
   location strings with main's decisions.
   `tests/test_germany.py::test_live_location_shapes` pins:
   - every string naming Germany, a German state or a German
     `LARGE_CITIES` city has DE among its codes;
   - no string loses a code main gave it, except the US code on strings
     whose only US claim is German town names (rule C in step 4). These
     are listed in the test; there is 1 today.
   - "Karlsruhe" alone and "Nuremberg" alone stay US, as on main.
5. **Pay** (fictional texts in `tests/test_germany.py`):

   | Text | Read as |
   |---|---|
   | "60.000 € - 75.000 € brutto pro Jahr" | EUR 60,000-75,000 a year |
   | "€60,000 - €75,000" | the same |
   | "€60.000" | a year, never €60 an hour |
   | "4.500 € brutto pro Monat" | EUR 54,000 a year, text noting the month |
   | "18,50 € pro Stunde" | an hour |
   | "Series B: 30 Mio. €" | nothing |
   | "Entgeltgruppe E13 TV-L" | nothing |
   | "$150,000 USD" | stays USD |

   The same English texts read in the UK and US packs give main's answers.
6. **Titles.** "Senior Software Engineer (m/w/d)" scores like "Senior
   Software Engineer". "Softwareentwickler (w/m/d)" meets a fictional
   target "Software Developer". On the 1,187-posting sample, 0 titles
   still carry a gender marker after `scoring.scoring_title`.
7. **Language.**
   - A posting read in the German pack whose description is German has the
     reason "Written in German", and the same score as without the reason.
   - Measured on the sample: the share tagged is within 2 points of the 24%
     above.
   - No posting read in another pack gets the reason.
8. **Adzuna (German home only).**
   - `tests/test_germany_aggregator.py` reads a fictional Adzuna response
     for `de`: the place comes from its `area` list; a predicted salary is
     never pay; and the app id is stripped from links.
   - The credit link is Adzuna's German site.
   - `tests/test_uk_aggregators.py` passes unchanged.
   - One live probe on a scratch home with a made-up Berlin profile returns
     postings, and no key appears in any status line, log or file.
9. `jsa verify` over `companies_de.yaml` (scratch home following DE): every
   enabled board answers with listings.
10. `tests/test_germany_e2e.py`, patterned on `tests/test_canada_e2e.py`:
    - a made-up Munich profile (`country: DE`);
    - a made-up US profile with `also_countries: [DE]`, whose German cards
      appear only under `?country=DE`;
    - the right-to-work answer comes from `authorized_to_work_de` alone.

## Steps
One commit each, on `plan/country-germany`. Tests first where named.

0. **Baseline.**
   - Copy the tracker twice, read only:
     `sqlite3.connect("file:jobsearch.db?mode=ro", uri=True).backup(...)`.
   - Rescore copy A with the code you start from (`JSA_DB=<copyA> jsa
     rescore`).
   - Save the 210 location strings and today's decisions as
     `tests/fixtures/de_locations.json`. These are public employer
     location strings.
1. **Data build: `tools/build_de_data.py`**, patterned on
   `tools/build_gb_data.py`: a response cache, 1 s between requests, and a
   printed row count and SHA-256 per file.
   - From the VG250 WFS, read the municipalities layer and the states layer
     (their type names from GetCapabilities). Write:
     - `jsa/resources/data/de/de_places.csv.gz`: name, state code, lat, lon
       at each municipality's centroid in EPSG:4326;
     - `jsa/resources/data/de/de_outline.json.gz`: the 16 states.
   - **Duplicate names.** A name two municipalities share within Germany is
     kept only for the clearly larger (4 times the area or more), otherwise
     dropped (ADR 0041, decision 8). Print the count dropped.
   - The credit line goes in the tool's docstring and the ADR.
   - Print how many of the 210 strings' town parts the file places.
2. **The pack: `jsa/countries/de/__init__.py`**, from `tests/testland.py`,
   filled as in "Decided".
   - Register it in `PACKS` and in `pyproject.toml` (`jsa.countries.de`).
   - Tests first in `tests/test_germany.py` for places:
     - "München", "Muenchen" and "Munich" are one place;
     - "Köln" is "Cologne";
     - "Frankfurt" is Frankfurt am Main, and "Frankfurt (Oder)" is itself;
     - "Gießen" is "Giessen";
     - "Berlin, Berlin, Germany" works.
   - Contact samples go into the privacy test. `tests/test_country_guard.py`
     keeps German strings inside the pack.
3. **`LARGE_CITIES` for Germany.**
   - **Candidates:** the municipalities VG250's district layer marks as
     independent cities ("Kreisfreie Stadt", about 107), plus Hannover,
     Aachen and Saarbrücken (each seats a regional association instead).
   - **Removed:** every name main already decides for some pack when it
     stands alone. Measured: "Karlsruhe" and "Nuremberg" are US today. Also
     removed is any name in another pack's `LARGE_CITIES` or
     `PLACE_ALIASES`.
   - **Pinned:** "berlin", "munchen", "hamburg", "koln", "frankfurt am main",
     "stuttgart" and "dusseldorf" are in, with their English and
     transliterated aliases; "karlsruhe" and "nurnberg" are not.
   - The test runs main's decision for each candidate, so the removal rule
     itself is checked.
4. **`jsa/where.py`: rule C**, plus the Irish plan's `CLAIM_TOWN_CODES`,
   which this pack sets for "DE".
   - **Rule C.** When one pack claims a location through its own signal or
     one of its `LARGE_CITIES`, a pack with no `LARGE_CITIES` (today only
     the US) that claims it only through bare town parts loses that claim,
     but only if every one of those parts is also a town of the first pack.
   - Measured effect on the live strings: "Remote; Frankfurt am Main; Ulm;
     Stuttgart; München; Nürnberg; Ingolstadt; Karlsruhe" goes from US to
     DE.
   - Effects that must not happen:
     - "Amsterdam; Chicago; New York" keeps US, because Chicago is no German
       town;
     - "Karlsruhe" alone keeps US, because Germany does not claim a bare
       Karlsruhe.
     - **Scores do not move.** Scoring reads the home pack's `ABROAD`, not
       `jobs.country`.
   - Tests first in `tests/test_where.py`:
     - those three cases;
     - "Berlin, DE" -> DE, but "Wilmington, DE" -> US (no Wilmington in
       Germany);
     - "Berlin, CT" -> unknown, as on main;
     - "Hanover, NH" -> US;
     - "Hamburg, NY" -> US;
     - "Germany; Remote" -> DE.
5. **Pay: the European number format and month's pay**, in
   `jsa/salary.py`, read only for a pack that sets each option.
   - **`MIXED_DECIMALS = True`.** `_patterns` builds the pack's figure
     pattern so that a dot or comma followed by exactly three digits splits
     thousands, and one followed by one or two digits marks cents. So
     "€60.000" and "€60,000" are both 60,000, and "18,50 €" is 18.50.
   - **A symbol after the figure** ("60.000 €", "60.000 EUR"), read by a
     new `_european(text)`, run when the English readers find nothing (as
     `_french` is). Its cue, unit and veto words come from the pack:
     - `PAY_CUES`: Gehalt, Jahresgehalt, Bruttojahresgehalt, brutto,
       Vergütung, Gehaltsspanne, Festgehalt, Stundenlohn, pro Jahr,
       jährlich, p.a.;
     - `PAY_VETO`: Finanzierung, Umsatz, Budget, Zuschuss, Provision,
       Bonus, variabel, Mio.
   - **`MONTHLY_PAY = True`.** A figure followed by "pro Monat",
     "monatlich", "mtl.", "/Monat", "per month" or "a month", with a pack
     bound of €1,000 to €30,000 a month, is stored as a year's pay. That is
     the figure times 12, with the text ending "(a month's pay × 12)".
   - `_french` and every other pack are untouched.
   - Tests: Done-when 5, plus the GB and US cases.
   - Then measure on the 1,187 postings: pay read before and after, by
     shape, and set `PAY_LOW`/`PAY_HIGH` from the 5th and 95th percentiles
     of EUR yearly minimums, rounded to €5,000 (ADR 0041's rule). The
     provisional values are €45,000 and €130,000.
6. **Titles and language** (pack hooks the scorer already calls).
   - **`title_in_english(title)`** (`scoring.scoring_title` reads it):
     - drop a gender marker: "(m/w/d)", "(w/m/d)", "(m/f/d)", "(f/m/d)",
       "(d/m/w)", "(m/w/x)", "(all genders)", "(gn)" in any order or case;
     - then replace German job words from a short table, like Canada's
       `FRENCH_TITLE_WORDS`: Softwareentwickler/Entwickler -> software
       developer/developer, Ingenieur -> engineer, Werkstudent -> working
       student, Praktikum/Praktikant -> intern, Leiter/Leitung ->
       head/lead, Berater -> consultant, Vertrieb -> sales,
       Kundenservice -> customer service, Projektmanager -> project
       manager, Datenanalyst -> data analyst;
     - return None when nothing German was found, as Canada's does.
   - **`LANGUAGE_TAG = ("German", <stop-word pattern>)`.** In
     `jsa/scoring.py`, when the working pack sets it and the description
     has at least 10 stop-word hits with more of that language's than
     English's, add the reason "Written in German". The score is not
     changed. Only a pack that sets it is affected.
   - Tests: Done-when 6 and 7.
7. **Employers: `jsa/resources/companies_de.yaml`**, with a header like
   `companies_gb.yaml`'s. Confirm each board as the employer's own (as in
   ADR 0041, decision 20); set `verified` only after `jsa verify`; set
   `SEED_COMPANIES`. The 27 measured, with German postings that day:
   - **Enabled, 23** (at least a quarter of the board in Germany; "Decided",
     item 10):
     - Enpal (ashby `enpal`, 137/194)
     - Isar Aerospace (greenhouse `isaraerospace`, 123/149)
     - Helsing (greenhouse `helsing`, 120/165)
     - Flix (greenhouse `flix`, 61/184)
     - GetYourGuide (ashby `getyourguide`, 53/77)
     - n8n (ashby `n8n`, 46/80)
     - Upvest (ashby `upvest`, 29/34)
     - FINN (lever `finn`, 28/31)
     - Raisin (greenhouse `raisin`, 24/35)
     - Parloa (ashby `parloa`, 21/37)
     - trivago (greenhouse `trivago`, 18/18)
     - N26 (greenhouse `n26`, 16/27)
     - Staffbase (greenhouse `staffbase`, 13/26)
     - Forto (ashby `forto`, 9/12)
     - Aleph Alpha (ashby `alephalpha`, 6/6)
     - Babbel (ashby `babbel`, 6/8)
     - Grover (greenhouse `grover`, 6/6)
     - commercetools (greenhouse `commercetools`, 6/18)
     - Knowunity (ashby `knowunity`, 6/6)
     - Langdock (ashby `langdock`, 4/4)
     - DeepL (ashby `deepl`, 2/7)
     - MOIA (greenhouse `moia`, 2/2)
     - Billie (ashby `billie`, 1/1)
   - **Listed `enabled: false`, 4**, with counts:
     - HelloFresh 78/357
     - SumUp 30/340
     - Trade Republic (greenhouse `traderepublicbank`) 6/36
     - Contentful 3/47
   - Celonis is not repeated: it is in the US list, with 60 German postings
     that day.
   - Adzuna goes last (step 8).
8. **Adzuna for a German home: one adapter for every Adzuna country.**
   - In `jsa/sources.py`, the UK-only names become a table:
     - `ADZUNA_COUNTRY = {"adzuna": "GB", "adzuna_de": "DE"}`;
     - the base URL `https://api.adzuna.com/v1/api/jobs/{cc}/search/1`.
   - `_aggregator_location`, the pay helper (`_gbp`) and `dedup_in` take the
     country from the entry's kind. Location suffix: the pack's
     `AGGREGATOR_SUFFIX`, which is "UK" for GB, so GB's output stays
     byte-identical, and "Germany" for DE.
   - Add `CREDITS["adzuna_de"]` with Adzuna's German site. Take its host
     from the live results' `redirect_url`; don't assume it.
   - In `jsa/discover.py`, add `adzuna_de` to the key table (the same
     `ADZUNA_APP_ID`/`ADZUNA_APP_KEY`) and to `BY_TITLE`.
   - The German pack sets `SOURCE_KINDS = frozenset({"adzuna_de"})`.
   - The Adzuna entry goes last in `companies_de.yaml`.
   - All of ADR 0041's rules hold:
     - at most 8 searches a run;
     - a stop at the first 429;
     - keys only from `.env`, never logged;
     - the app id stripped from links;
     - a predicted salary never read;
     - aggregators never close a posting;
     - skipped for a profile whose home is elsewhere (ADR 0041, decision
       26).
   - Tests first: Done-when 8.
   - Live: two searches and one probe at most, on a scratch home.
9. **Forms.**
   - `AUTHORIZED_KEY = "authorized_to_work_de"`, with the question as in
     "Decided".
   - Test as `tests/test_uk.py` does: only that key answers, and the
     extension is never sent another country's key.
10. **End to end:** `tests/test_germany_e2e.py` (Done-when 10).
11. **Measure and record.**
    - Rescore copy B with the branch, and copy C with the opt-in given in
      code. Compare with A column by column, and render the golden pages.
    - Write ADR `docs/decisions/0043-germany.md` with the numbers, sources,
      licences and every decision below. If Ireland's ADR took a different
      number, use the next free one.
    - Add dated notes on ADR 0036, 0040 and 0041 (the shared Adzuna
      adapter), and a CHANGELOG line.
    - Copies go to the Recycle Bin.

## Out of scope
- Shipping postcodes: no PLZ data of any kind. TVöD/TV-L pay scales.
  Commission or OTE figures. A live basemap. Education-by-role data.
- Translating descriptions, by a model or otherwise. A score change for
  language, or hiding non-English postings. A profile key for spoken
  languages: a separate plan.
- Any change to the US, Canadian, UK or Irish packs' `ABROAD`,
  `HOME_SIGNAL`, `LARGE_CITIES` or scoring. Bare "Karlsruhe" and
  "Nuremberg" stay decided as on main. Treating a posting decided in an
  unfollowed country as abroad is a separate plan.
- The Bundesagentur für Arbeit's interface, Arbeitnow, StepStone, EURES,
  Jooble and Careerjet. Any job site's web pages. LinkedIn, Indeed,
  Glassdoor, ycombinator.com and Job Bank, ever.
- Running Adzuna for a profile that only follows Germany.
- Editing `profile/master_profile.yaml`.

## Paid model calls
None.

## Owner decisions
None. The owner asked for these four plans to run without stopping for
them; every choice is under "Decided (by the brainstormer)", each the safe,
reversible option.

## Decided (by the brainstormer)
1. **Code `DE`**, name "Germany", `IN_TEXT` "Germany", `ADJECTIVE`
   "German".
   - "Deutschland" is read in locations.
   - `CLAIM_SIGNAL` takes "Germany", "Deutschland", a state name in
     English or German, or "DE" in capitals ending a part. The capital
     code alone is never enough: "Town, DE" is claimed only through
     `CLAIM_TOWN_CODES`, so Delaware stays the US's.
2. **Regions are the 16 states** under ISO 3166-2:DE codes (`REGION_WORD`
   "state"), read in German and English ("Bayern", "Bavaria").
   - `CLAIM_REGION_NAMES = True`. So "Berlin", "Hamburg" and "Bremen" as
     region names need other German evidence, because other packs have
     towns of those names (`where._claims` already does this).
   - `PLACE_FORM` "Town, State".
3. **Places are VG250 municipalities.**
   - Accents fold. Umlauts also get the "ae/oe/ue" and "ss" spellings as
     aliases, built by the tool.
   - English names by alias: Munich, Cologne, Nuremberg, Hanover,
     Brunswick, Frankfurt for Frankfurt am Main.
   - `ALIAS_SPLIT` "/". `TOWN_LISTS = True`, as the UK: "Hamburg, Berlin"
     is a measured shape, 6 postings.
4. **No postcodes.** No open official PLZ data exists; GeoNames names no
   German source; OSM and GISCO are share-alike.
   - `POSTAL_EXAMPLE` says to give a town ("a town like Leipzig (postcodes
     are not looked up)").
   - The resume import still removes "12345 Town".
   - Undo: none needed. An open source found later can be added.
5. **Pay.**
   - EUR, read as English ("€60,000") and German ("60.000 €").
   - A month's pay × 12, stated in the text. No 13th month and no holiday
     pay added: only what the posting states, so a figure never looks
     higher than it is.
   - A year €15,000 to €1,000,000. An hour €12 to €150; €12 sits below the
     €13.90 minimum to leave room for written-down rounding. A month
     €1,000 to €30,000.
   - 2,080 hours a year (40 a week, within §3 ArbZG).
   - No day rates.
6. **Language: tag, never skip or score.**
   - Measured, 24% of German postings are in German.
   - Skipping would hide them from a German speaker.
   - Scoring them down would guess at what the person speaks, which no
     profile records.
   - So the card says so, and the person decides.
   - Undo: unset `LANGUAGE_TAG`.
7. **Titles: read past gender markers and common German job words.** 39%
   of titles carry a marker, which no English target contains. Undo: remove
   the hook.
8. **Kilometres**, `DEFAULT_RADIUS` 50 km.
9. **Right to work.**
   - `AUTHORIZED_KEY = "authorized_to_work_de"`.
   - `AUTH_QUESTION = "Do you have the right to work in Germany?"`.
   - `AUTH_EXAMPLE = "EU/EEA or Swiss citizen, or a residence title that
     permits work"`.
   - One key per country, not an EU key: a residence title or Blue Card is
     national. An EU citizen answers yes in each followed EU country.
10. **Employer boards: a quarter or more in Germany, or disabled**, for the
    same reason as the Irish plan's: following a country reads whole
    boards, and the US postings land in the home view. Undo: flip a flag.
11. **Abroad, from a German home.**
    - The US, Canada, the UK, Ireland and the rest of the named world are
      abroad.
    - EMEA, Europe, EU and DACH are not.
    - Austria and Switzerland are abroad, because they are other countries
      that need their own right to work: Swiss citizens are free to work in
      Germany, but a German resident is not free to work in Switzerland.
12. **Adzuna through one generalised adapter, per-country kinds.**
    - `countries.country_of_source` maps a kind to one country, so each
      country gets its own kind. They share one key and one code path.
    - GB keeps the kind `adzuna`, so nothing stored changes.
    - Only for a German home (ADR 0041, decision 26).
13. **A4, dates `03/2025`, no role education, no live basemap.**
    - The outline is drawn with Albers, parallels 48.7° and 53.8° N,
      origin 51.2° N, 10.4° E. The parallels follow the one-sixth rule:
      Snyder, USGS PP 1395, https://pubs.usgs.gov/pp/1395/report.pdf.
14. **`REMOTE_LABEL` "Remote (Germany)"**.
15. **Contact patterns:** +49 or 0 numbers; "12345 Town"; "Street 12" with
    the number after the name ("Musterstraße 12"). Fictional samples.

## Risks and undo
- **Risk: European figures misread in another country.** Every new pay
  behaviour sits behind a pack setting that only DE (and later NL) sets.
  Done-when 1, 2 and 5 hold the others.
- **Risk: rule C moves a US decision the owner relies on.** It only removes
  a US claim made entirely through German town names, and scores read the
  home pack's `ABROAD`, not `jobs.country`. Measured on the tracker: 0 such
  rows.
- **Risk: the shared Adzuna adapter breaks the UK.**
  `tests/test_uk_aggregators.py` must pass unchanged, and GB's location
  suffix is kept.
- **Risk: VG250 municipality names differ from what postings write**
  ("Parsdorf, Bavaria" names a village part, not a municipality). Such
  postings are still decided DE by the state and country words; the build
  prints how many town parts go unplaced.
- **Undo.**
  - Remove DE from `PACKS`. Rescore: the 10 tracker rows go back to
    unknown.
  - Remove `DE` from `also_countries` if the owner had added it.
  - Revert the commits. The Adzuna table reverts with them, and GB's entry
    was unchanged throughout.

## Refinement log
- 2026-12-13, pass 1:
  - Researched public sources: places, postcodes, pay, right to work and
    aggregators.
  - Probed 611 board-API requests and Adzuna `de` once.
  - Measured language, gender markers and pay shapes on 1,187 postings, and
    main's decisions on 210 strings.
  - Counted the tracker: 10 rows.
  - Decided every open point (the owner asked for no stops).
  - Marked proposed.
