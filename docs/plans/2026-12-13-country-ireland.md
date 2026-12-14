# Plan: Ireland, the fourth country pack
Status: built on country-packs (dea1730)
Refinement passes: 1
Proposed: 2026-12-13
Approved: 2026-12-13 (the owner, in chat: build all four countries autonomously)

Written at the owner's request in chat on 2026-12-13, one of four country
plans asked for together (Ireland, Germany, the Netherlands, Australia).
That request overrides the one-plan-at-a-time rule for these four only. The
owner also asked that these four run without stopping for the owner: every
choice is made below under "Decided (by the brainstormer)", and "Owner
decisions" is empty.

## Goal
A profile can follow Ireland as it follows Canada and the UK:
`also_countries: [IE]` from a US, Canadian or UK home, or `country: IE` as
a home. Irish postings get their own view on Matches (`?country=IE`), are
placed on Irish towns, read their pay in euros, measure in kilometres, and
answer Ireland's right-to-work question only from `authorized_to_work_ie`.
Postings from Irish employers' own boards arrive from a new
`jsa/resources/companies_ie.yaml`. Nothing changes for a profile that does
not name IE.

## Why
**Build order across the four plans: 1 Ireland, 2 Germany, 3 the
Netherlands, 4 Australia.** The brief suggested Ireland, Australia, Germany,
the Netherlands "unless the evidence says otherwise". It does, for
Australia. The evidence, all measured 2026-12-13:

| | Ireland | Germany | Netherlands | Australia |
|---|---|---|---|---|
| Postings on boards the tool already reads (US, CA, GB lists) | 151 on 18 boards | 208 on 28 | 97 on 19 | 97 on 19 |
| Postings on employer boards found today | 334 on 16 | 854 on 27 | 207 on 9 | 143 on 16 |
| Distinct postings, both together | 556 | 1,187 | 403 | 348 |
| Written in English (stop-word count, below) | 555 | 901 | 386 | 348 |
| Adzuna API covers it | no | yes | yes | yes |
| Open postal-code data a public repo may ship | no | no | probably (CBS PC4) | yes (ABS) |
| New pay format needed | no (€50,000) | yes (60.000 €, monthly) | yes (monthly, 4.000,-) | "+ super" wording only |

- Ireland first: the second-most English postings and the smallest build.
  Its pay is written like the UK's ("€50,000 per annum"), so the parser
  needs only the symbol. Its places come from one ArcGIS service, as the
  UK's did. 151 Irish postings already sit on boards the owner reads;
  discovery drops them today because no pack claims them.
- Germany second: the most postings of the four, even counting English ones
  only (901). It needs the European number format, and the Netherlands
  reuses that, so it goes before the Netherlands.
- The Netherlands third: more English postings than Australia (386 to 348),
  and cheap once Germany's number reader exists.
- Australia last: the fewest postings. Its `", WA"`, `", NT"` and `"Victoria"`
  collide with Washington, Canada's Northwest Territories and Victoria BC,
  and it uses every place rule the other three add.

How these were measured:
- **Boards.** One public GET per board to the Greenhouse, Lever and Ashby
  APIs, 1 s apart, 611 requests in all.
  - Every Greenhouse, Lever and Ashby board in `companies.yaml`,
    `companies_ca.yaml` and `companies_gb.yaml` was read.
  - So were 40 guessed Irish employer tokens, each tried on each ATS in
    turn.
  - A posting counts for Ireland when its location names Ireland or an Irish
    town. "Dublin, CA/OH/GA" and "Northern Ireland" do not count.
  - Language is a stop-word count on the description, with no model.
  - No errors, except one board in the UK list, which now answers 404
    (`lendable`, Ashby). That is outside this plan.
- **Adzuna.**
  - The country enum in its API spec, https://developer.adzuna.com/swagger/spec/test2.json
    (read 2026-12-13), lists 19 codes: gb, us, at, au, be, br, ca, ch, de,
    es, fr, in, it, mx, nl, nz, pl, sg, za. "ie" is not among them.
  - One live search with the owner's key answered 404 for `ie`, and 200 for
    `au` (1,354 hits), `de` (488) and `nl` (282). No key or URL was
    printed.
- **The tracker** (read only, 3,628 postings): 0 postings name an Irish
  place.

What main does with Irish locations today (`where.posting_countries` on the
120 distinct Irish location strings from the boards above):
- 44 are decided unknown: "Dublin, Ireland", "Dublin", "Ireland",
  "Remote - Ireland", "Dublin, IE" and "Cork, Ireland" are all unknown.
- 63 are decided GB alone: those that also list London.
- The rest go to US or CA alongside them.

No string is decided IE, because no pack has that code. That is why a
profile cannot follow Ireland.

Public sources, all read 2026-12-13:
- **Places.** CSO Urban Areas, National Statistical Boundaries 2022
  (publisher Tailte Éireann), 867 rows, with fields `URBAN_AREA_NAME`,
  `COUNTY` and ITM centroids:
  https://services-eu1.arcgis.com/BuS9rtTsYEV5C0xh/arcgis/rest/services/Urban_Areas_National_Statistical_Boundaries_2022_Ungeneralised_View/FeatureServer/0
  - It answers `returnCentroid=true&returnGeometry=false&outSR=4326`. A
    test row came back at 53.25 N, 9.16 W.
  - Licence CC BY 4.0 (the item's metadata,
    https://www.arcgis.com/sharing/rest/content/items/8e526e870da5496994fb3cf2f98a02c2?f=json),
    with credit "© Central Statistics Office & Tailte Éireann".
  - data.gov.ie's statement: https://data.gov.ie/pages/opendatalicence.
  - The CSO's note that urban areas replaced 2016's "settlements":
    https://www.cso.ie/en/census/census2022/census2022urbanboundariesandbuiltupareas
- **Outline.** Counties, National Statutory Boundaries 2019, Generalised
  20m, 26 rows (Northern Ireland is not in it), CC BY 4.0,
  "© Tailte Éireann":
  https://services-eu1.arcgis.com/FH5XCsx8rYXqnjF5/arcgis/rest/services/Counties___OSi_National_Statutory_Boundaries___Generalised_20m/FeatureServer/0
- **County codes.** ISO 3166-2:IE, 26 county codes (IE-D Dublin, IE-CO
  Cork, IE-G Galway…): https://en.wikipedia.org/wiki/ISO_3166-2:IE
- **Eircode.** The database is licensed, not open: "Businesses and
  organisations can licence the Eircode database"
  (https://www.eircode.ie/faqs; also https://www.eircode.ie/what-is-eircode).
  - No official open routing-key boundaries or centres were found on
    data.gov.ie or Tailte Éireann.
  - Autoaddress's unofficial routing-key boundaries have no named licence
    and are dated 2016 (https://docs2.autoaddress.com/en/articles/3215874).
    Dropped.
- **Pay.** The national minimum wage is €14.15 an hour from 1 January 2026:
  https://www.citizensinformation.ie/en/employment/employment-rights-and-conditions/pay-and-employment/minimum-wage/
  - Under-20 rates are lower, per the same page.
  - No statutory standard week, and a 48-hour average maximum:
    https://www.citizensinformation.ie/en/employment/employment-rights-and-conditions/hours-of-work/working-hours/
  - A 39-hour week is a common convention; live public-sector ads say
    "based on working a 39-hour week" (https://www.jobalert.ie/latest-Permanent-jobs-in-Dublin).
  - Ads write "€36,605 per annum", "€40k - €50k" and "€40 - €50 ph"
    (https://www.morganmckinley.com/ie/jobs/dublin/accounts-assistant-part-time-permanent/1102935).
- **Right to work.**
  - EU/EEA and Swiss citizens need no employment permit, and UK citizens
    may work under the Common Travel Area:
    https://www.citizensinformation.ie/en/moving-country/working-in-ireland/migrant-workers/coming-from-eu-to-work/
  - Stamp 4 holders need no permit; Stamp 1 means working on a permit,
    such as a Critical Skills Employment Permit:
    https://www.irishimmigration.ie/registering-your-immigration-permission/information-on-registering/immigration-permission-stamps/
  - No official form wording was found. The question below mirrors the UK
    pack's.
- **Distance.** Speed limits went metric on 20 January 2005 (S.I. 10/2005,
  https://www.irishstatutebook.ie/2005/en/si/0010.html). Distance signs are
  in km per Wikipedia (https://en.wikipedia.org/wiki/Road_signs_in_Ireland,
  unsourced there). No official source for the signs was found.
- **Other aggregators.** None has a documented API whose terms allow this
  use, so none is used:
  - IrishJobs.ie, Jobs.ie and publicjobs.ie: no API found.
  - EURES: no public API; its legal notice is https://eures.europa.eu/legal-notice_en.
  - Jooble: the API is for "webmasters of an internet portal"
    (https://jooble.org/api/about).
  - Careerjet: for publishers, and forbids building "an independent job
    database" (https://www.careerjet.ie/partners/api/terms-and-conditions).
  - LinkedIn, Indeed, Glassdoor and ycombinator.com were not looked at
    (ADR 0020).

## Done when
1. Full suite passes. `tests/test_country_baseline.py` and the 25 golden
   pages (`tests/test_golden_pages.py`) are byte-identical to main's.
   `tests/test_uk.py`, `tests/test_canada.py`, `tests/test_where.py` and
   `tests/test_uk_aggregators.py` pass unchanged.
2. `tools/scan_secrets.py` is clean.
3. **US, Canada and the UK are unchanged on a tracker copy (method below),
   with the owner's profile as it is** (home US, following CA and GB, no
   IE): 0 of the rows change in `match_score`, `match_reasons`, the pay
   columns (`salary_min`, `salary_max`, `salary_period`, `salary_currency`,
   `salary_text`, `salary_source`), `dedup_key` or `country`. Expected
   change: 0 rows. The tracker holds no posting naming an Irish place.
4. The same copy, rescored with `also_countries: [CA, GB, IE]` given in
   code (never written into the profile), changes 0 rows outside postings
   decided IE. That count is recorded; it is 0 today.
5. `tests/fixtures/ie_locations.json` holds the 120 measured Irish location
   strings and main's decision for each. A new test,
   `tests/test_ireland.py::test_live_location_shapes`, pins the new
   decisions:
   - every string that names Ireland or an Irish town in `LARGE_CITIES` is
     decided with IE among its codes;
   - no string loses a code main gave it.
   These are public employer location strings, not personal data.
6. Pay, in `tests/test_ireland.py`, with fictional texts in the measured
   shapes:
   - "€55,000 - €65,000 per annum" reads as EUR 55,000-65,000 a year;
   - "€40k - €50k" reads as a year;
   - "€40 - €50 ph" reads as an hour;
   - "$120,000 USD" stays USD;
   - "€450 per day" is not read.
7. `jsa verify` over `companies_ie.yaml` (run from a scratch home following
   IE) reports every enabled board answering with listings.
8. An end-to-end test (`tests/test_ireland_e2e.py`, patterned on
   `tests/test_canada_e2e.py`) covers:
   - a made-up Galway profile with `country: IE`, scored over Irish and US
     postings;
   - a made-up US profile with `also_countries: [IE]` sees Irish cards only
     under `?country=IE`;
   - the right-to-work answer comes from `authorized_to_work_ie` alone.

## Steps
Each step is its own commit on `plan/country-ireland`. Write the test first
where one is named.

0. **Baseline.** On main, before any change:
   - Copy the tracker twice into a scratch folder. Use
     `sqlite3.connect("file:jobsearch.db?mode=ro", uri=True).backup(...)`:
     never write the real one.
   - Rescore copy A with main's code (`JSA_DB=<copyA> jsa rescore`) and keep
     it.
   - Save the 120 location strings with main's decisions as
     `tests/fixtures/ie_locations.json`. Re-read the boards named in "Why"
     at the polite delay, or take the strings from this plan's measurement
     if a board has changed.
1. **Data build: `tools/build_ie_data.py`**, patterned on
   `tools/build_gb_data.py`: a response cache, 1 s between requests,
   `build_map_data.simplify`/`write_gz`, and a printed row count and
   SHA-256 per file.
   - `jsa/resources/data/ie/ie_places.csv.gz`: one row per urban area (name,
     county, lat, lon) from the CSO layer above, centroids in EPSG:4326.
     Where a name is written as a city with a suffix (for example "… City
     and Suburbs", if the layer uses it), keep the town's name. List each
     rename in the tool, as `london()` does for the UK.
   - `jsa/resources/data/ie/ie_outline.json.gz` from the 26 counties.
   - The licence line, "© Central Statistics Office & Tailte Éireann.
     Contains Irish Public Sector Data licensed under CC BY 4.0", goes in
     the tool's docstring and the ADR.
   - No postal file (see "Decided", item 4).
2. **The pack: `jsa/countries/ie/__init__.py`**, copied from
   `tests/testland.py` and filled as in "Decided".
   - Register it in `jsa/countries/__init__.py` `PACKS` and in
     `pyproject.toml` packages (`jsa.countries.ie`).
   - Tests first in `tests/test_ireland.py`: places, "Dublin 2" read as
     Dublin, county names, accents ("Dún Laoghaire"), and pay (Done-when 6).
   - Contact samples for the privacy test.
   - `tests/test_country_guard.py`: Irish strings (Ireland, EUR, €, county
     names, Eircode, km) appear only inside the pack.
3. **Which country a posting is in (`jsa/where.py`), one generic rule.**
   A part written "Town, XX" is claimed by a pack when XX is one of its codes
   (its ISO code or a county code) and the town is one of its places in that
   county or anywhere in it. This is an optional pack setting,
   `CLAIM_TOWN_CODES`, read only in `where._claims` for a pack that sets it.
   So "Dublin, IE" is Ireland's, and "Dublin, CA" is not.
   - Test first in `tests/test_where.py`: "Dublin, IE" -> IE;
     "Dublin, CA" -> US (unchanged); "Dublin, OH" -> unknown (unchanged);
     "Cork, Ireland" -> IE; "Remote - Ireland" -> IE;
     "Belfast" -> GB (unchanged); "Northern Ireland" -> GB, not IE;
     "UK & Ireland" -> GB IE.
4. **`LARGE_CITIES` for Ireland.**
   - **Candidates:** the 25 largest urban areas by polygon area in the built
     file.
   - **Removed:** every name that, on main, `where.posting_countries` already
     decides for some pack when it stands alone. Measured: "Galway" is US
     today, so it stays out. Also removed is every name in another pack's
     `LARGE_CITIES` or `PLACE_ALIASES`.
   - **Pinned by test:** "dublin", "cork" and "limerick" are in; "galway"
     is not.
   - A bare large-city name then claims Ireland through the existing
     `_places_something` path. No other where.py change.
5. **Pay.** The pack sets `CURRENCY = "EUR"`, `CURRENCY_SYMBOL = "€"` and
   `PAY_WORDS = (r"per annum", r"p\.a\.")`, as the UK does. No change to
   `jsa/salary.py`: its patterns already take the symbol from the pack.
   - Tests: Done-when 6.
   - Then measure on the 556 Irish postings: how many stated figures read.
   - Set `PAY_LOW`/`PAY_HIGH` to the 5th and 95th percentiles of the yearly
     minimums read in EUR, rounded to €5,000, the rule ADR 0041 used.
     - The provisional values are €55,000 and €195,000, from the first €
       figure in 77 postings (p5 €60,790, p95 €197,400). The measured
       values replace them.
6. **Employers: `jsa/resources/companies_ie.yaml`**, with a header like
   `companies_gb.yaml`'s, recording how they were chosen.
   - Each board is confirmed to be the employer's own:
     - Greenhouse by its board name;
     - Lever and Ashby by postings naming the company.
   - Entries are `verified: true` only after `jsa verify` passes.
   - Set `SEED_COMPANIES`.
   - The 16 measured, with Irish postings that day:
     - **Enabled, 5:** at least a quarter of each board's postings are in
       Ireland (see "Decided", item 9):
       - CarTrawler (lever `cartrawler`, 9 of 9);
       - Intercom (greenhouse `intercom`, 51 of 142; its board's name
         reads "Fin" and all 20 sampled postings name Intercom, so record
         that);
       - Workhuman (ashby `workhuman`, 5 of 15);
       - Wayflyer (ashby `wayflyer`, 4 of 11);
       - Flipdish (greenhouse `flipdish`, 4 of 11).
     - **Listed with `enabled: false`, 11:** most of each board is
       elsewhere, each with its counts in a comment:
       - Stripe 86/731, MongoDB 75/450, Toast 35/267, Datadog 24/405,
         Okta 16/339, Twilio 8/111;
       - Tines 5/35, Squarespace 4/22, Dropbox 3/89, Coinbase 3/245,
         NearForm 2/25.
7. **Forms and answers.** `AUTHORIZED_KEY = "authorized_to_work_ie"` and the
   question as in "Decided".
   - Test in `tests/test_ireland.py`, as `tests/test_uk.py` does for GB: a
     job decided IE asks Ireland's question. It answers only from
     `authorized_to_work_ie`, never from `work_authorization` or another
     country's key.
   - The extension is never sent another country's key for it
     (`jsa/web/routes_ext.py` already reads the pack's key).
8. **End to end:** `tests/test_ireland_e2e.py` (Done-when 8).
9. **Measure and record.**
   - Rescore copy B with the branch (Done-when 3), and copy C with the
     opt-in given in code (Done-when 4).
   - Compare A with B and C column by column, and render the golden pages.
   - Write ADR `docs/decisions/0042-ireland.md` with the numbers, the
     sources and licences, and every decision below. Add a dated note to
     ADR 0036 and ADR 0040.
   - Add a CHANGELOG line.
   - Delete the copies to the Recycle Bin.

## Out of scope
- Eircode lookups or any Eircode data. A live basemap or education-by-role
  data for Ireland. Northern Ireland (it stays in the UK pack).
- Any change to the US, Canadian or UK packs' `ABROAD`, `HOME_SIGNAL`,
  `LARGE_CITIES` or scoring. In particular, "Galway" alone stays decided as
  today.
- Treating a posting decided in a country the profile neither lives in nor
  follows as abroad. It would correct some scores but change US results; a
  separate plan.
- Any aggregator. Adzuna does not cover Ireland; the others have no
  suitable API. Never a web page of any job site; never LinkedIn, Indeed,
  Glassdoor, ycombinator.com or Job Bank.
- Editing `profile/master_profile.yaml`. Following Ireland is the owner's
  one-line profile change, made when they choose.
- Translation by a model, or any paid call.

## Paid model calls
None.

## Owner decisions
None. The owner asked for these four plans to run without stopping for
them. Each choice is under "Decided (by the brainstormer)", and each takes
the safe, reversible option.

## Decided (by the brainstormer)
1. **Code `IE`** (ISO 3166-1), name "Ireland", `IN_TEXT` "Ireland",
   `ADJECTIVE` "Irish". No alias: "IRL" is not typed as a country code in
   the measured strings.
2. **Regions are the 26 counties** under their ISO 3166-2:IE codes
   (`REGION_WORD` "county").
   - Names are read with or without "County" and "Co.": "Co. Cork",
     "County Dublin".
   - Postings name counties rarely and provinces never. Of the 120 strings,
     only "Dublin, Dublin, Ireland" (7 postings) names one. So provinces are
     not regions.
   - `PLACE_FORM` "Town, County".
3. **Places are CSO urban areas** (867), placed at their centroids.
   - Accents fold (`FOLD_ACCENTS`).
   - `ALIAS_SPLIT` is "/", as the UK's.
   - Dublin's postal districts ("Dublin 2", "Dublin 6W", "D02") are read as
     Dublin by a pattern in the pack's aliases.
4. **No postal data.** Eircode is licensed, not open, and no official open
   routing-key data exists.
   - `POSTAL_FILE` points at a file that is not shipped. `places._zips_of`
     already returns nothing for a missing file.
   - `POSTAL_NAME` is "Eircode", and `POSTAL_EXAMPLE` says to give a town
     ("a town like Galway (Eircodes are not looked up)").
   - The resume import still removes an Eircode (`CONTACT_POSTAL`).
   - Undo: none needed. A later open routing-key file can be added.
5. **EUR, the UK's pay wording**, and these values:
   - a year's pay €15,000 to €1,000,000;
   - an hour's €9 to €150. The bottom sits below the €14.15 minimum
     because under-20 rates are lower. The top is £150 as in the UK, so a
     day rate is never read as an hour;
   - 2,028 hours a year (a 39-hour week);
   - no day rates.
6. **Kilometres**, `DEFAULT_RADIUS` 50 km.
   - The 2005 change was to speed limits; signs are in km per the sources
     above.
   - 50 km reaches Dublin's commuter towns (Naas, Drogheda) without
     reaching Dundalk.
7. **Right to work.**
   - `AUTHORIZED_KEY = "authorized_to_work_ie"`.
   - `AUTH_QUESTION = "Do you have the right to work in Ireland?"`.
   - `AUTH_EXAMPLE = "Irish, EU/EEA, Swiss or UK citizen, or Stamp 4"`.
   - **One key per country, not one EU key.** A residence permit or Stamp
     is national, so an EU-wide key would answer wrongly for a non-EU
     person with an Irish permit. An EU citizen answers yes in each country
     they follow. Nothing assumes an answer (ADR 0040, decision 6).
8. **Abroad, from an Irish home.**
   - The US, Canada and the UK (with Northern Ireland) are abroad, and so
     is the rest of the named world, as the UK pack lists it.
   - EMEA, Europe and EU are not abroad. An Irish resident can usually take
     a job advertised for them, as ADR 0041 decided for the UK.
   - The UK is abroad even though the Common Travel Area allows work there:
     abroad here means "not where you live", and a profile that wants UK
     jobs follows GB.
9. **Employer boards: a quarter or more in Ireland, or disabled.**
   - Following Ireland reads every posting on these boards, and the US ones
     land in the home view. The owner asked to "minimize listing bloat"
     (ADR 0040).
   - So a board is enabled only when at least 25% of its postings that day
     are in Ireland. The rest are listed `enabled: false`, with counts, for
     a person to turn on.
   - Undo: flip a flag.
10. **Language: English only**, measured: 555 of 556 Irish postings are in
    English. Irish-language place names fold through the data.
11. **Paper A4, dates `03/2025`, no role education line, no live basemap.**
    - The national map draws the outline with Albers, standard parallels
      51.8° and 54.8° N, origin 53.3° N, 8.0° W.
    - The parallels follow the one-sixth rule for conic projections
      (Snyder, *Map Projections: A Working Manual*, USGS PP 1395,
      https://pubs.usgs.gov/pp/1395/report.pdf).
12. **`REMOTE_LABEL` "Remote (Ireland)".**
13. **Contact patterns on a resume:**
    - +353, or 0 and nine digits;
    - an Eircode (a letter and two digits, or D6W, then four characters);
    - "Town, Co. County" and "Town, Ireland";
    - an Irish street line.
    - `CONTACT_SAMPLE` values are fictional.
14. **Order and dependencies.** This plan goes first and depends on no
    other. It adds the `CLAIM_TOWN_CODES` rule (step 3), which the other
    three reuse.

## Risks and undo
- **Risk: another country's results move.**
  - `where._towns_of_others` grows by Ireland's towns, so a Canadian
    province name that is also an Irish town would need more evidence. None
    was found, and Done-when 3 measures it.
  - A new `LARGE_CITIES` name could claim a string main gave to someone
    else. Step 4 removes every such name, and test 5 pins it.
- **Risk: a US home view gains US postings from Irish boards.** Limited by
  decision 9.
- **Risk: CSO names differ from what postings write.** Measured shapes are
  pinned in the fixture, and an alias list covers the rest.
- **Undo.**
  - Remove IE from `PACKS`. Rescore: postings decided IE go back to
    unknown, and their cards leave the IE view.
  - A profile naming IE then fails to load with a plain ConfigError,
    exactly as for any unknown code. So undo also means removing `IE` from
    `also_countries` if the owner had added it.
  - Revert the branch's commits.

## Refinement log
- 2026-12-13, pass 1:
  - Researched public sources (places, Eircode, pay, right to work,
    aggregators).
  - Probed 611 board-API requests and 1 Adzuna request per country.
  - Ran `where.posting_countries` over 120 live strings and counted the
    tracker (0 Irish postings).
  - Set the order of the four plans.
  - Decided every open point (owner asked for no stops).
  - Marked proposed.
