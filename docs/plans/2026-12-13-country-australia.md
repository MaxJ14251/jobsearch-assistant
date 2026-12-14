# Plan: Australia, the seventh country pack
Status: built on country-packs (eb89ca5)
Refinement passes: 1
Proposed: 2026-12-13
Approved: 2026-12-13 (the owner, in chat: build all four countries autonomously)

Written at the owner's request in chat on 2026-12-13, one of four country
plans asked for together (Ireland, Germany, the Netherlands, Australia).
That request overrides the one-plan-at-a-time rule for these four only. The
owner also asked that they run without stopping for the owner. Every choice
is made below under "Decided (by the brainstormer)", and "Owner decisions"
is empty.

**Builds on the Netherlands plan** (`2026-12-13-country-netherlands.md`),
and through it on Germany's and Ireland's. It reuses from them:
- `CLAIM_TOWN_CODES` (Ireland);
- `where.py` rule C and the per-country Adzuna table (Germany);
- `where.py` rule B (the Netherlands).

Start from `main` if it holds `jsa/countries/nl/`. Otherwise start from the
branch `plan/country-netherlands` once that plan's Status reads `built`. If
neither, stop with `stopped: waiting for country-netherlands to be built`.

## Goal
A profile can follow Australia (`also_countries: [AU]`) or live there
(`country: AU`). Australian postings:
- get their own view on Matches (`?country=AU`);
- are placed on Australian towns and 4-digit postcodes;
- read their pay in Australian dollars, with "+ super" understood;
- answer the Australian right-to-work question only from
  `authorized_to_work_au`.

"Perth, WA" is Western Australia and "Seattle, WA" stays Washington.
"Darwin, NT" is no longer read as Canada's Northwest Territories.
"Sydney; Brisbane; Melbourne" is no longer decided US. Employer boards come
from `jsa/resources/companies_au.yaml`, and Adzuna's Australian API serves
an Australian home. Nothing changes for a profile that does not name AU.

## Why
**Order of the four plans: 1 Ireland, 2 Germany, 3 the Netherlands, 4
Australia.** The brief suggested Australia second "unless the evidence says
otherwise". Measured 2026-12-13:

| | Ireland | Germany | Netherlands | Australia |
|---|---|---|---|---|
| Postings on boards already read (US, CA, GB lists) | 151 on 18 boards | 208 on 28 | 97 on 19 | 97 on 19 |
| Postings on employer boards found today | 334 on 16 | 854 on 27 | 207 on 9 | 143 on 16 |
| Distinct postings, together | 556 | 1,187 | 403 | 348 |
| Written in English | 555 | 901 | 386 | 348 |

Australia has the fewest postings of the four, even counting English ones
only. Its locations also collide with the US and Canada more than any
other's:
- ", WA" ends 210 tracker postings, all Washington;
- ", NT" is a Canadian territory;
- "Victoria", "Perth", "Melbourne" and "Sydney" are cities in Canada, the
  US or Scotland.

It needs every place rule the three plans before it add, so it goes last.
It is still worth building:
- it is the only one of the four with complete open postal data;
- Adzuna covers it, with 1,354 hits for one search;
- every posting is in English.

### Measurements
**Boards.** One public GET per board to the Greenhouse, Lever and Ashby
APIs, 1 s apart, 611 requests across the four countries.
- Every board in the US, CA and GB lists was read, plus 46 guessed
  Australian employer tokens on each ATS.
- A posting counts for Australia when its location names it or an
  Australian city: "Sydney, NS", "Melbourne, FL" and "Perth, Scotland" do
  not count.
- Of the existing boards, Anthropic had 21 Australian postings, Riot Games
  13 and OpenAI 10.
- All 348 postings are in English, by a stop-word count with no model.

**Pay text.**
- 132 postings carry a structured pay field, which the parser already
  reads.
- 55 have a "$" figure in the text.
- "per annum" appears in 3 and "package" in 25.
- A figure followed by "super" within 40 characters: 1.
- "inc./incl./including super": 0.

**Adzuna.**
- Its API spec lists `au` (https://developer.adzuna.com/swagger/spec/test2.json,
  read 2026-12-13).
- One live search with the owner's key, "software engineer" in Sydney,
  answered 200: 1,354 hits; 50 returned; 50 name the employer; 16 state
  pay; 0 predicted; 50 with a place list; all in English. No key or URL was
  printed.

**The tracker** (read only, 3,628 postings).
- 0 postings name an Australian place.
- 210 locations end ", WA", all in Washington state, and must stay US.

**What main decides for the 73 distinct Australian location strings**
(`where.posting_countries`):
- 57 unknown, among them "Sydney", "Sydney, NSW", "Melbourne, VIC",
  "Perth, WA", "Australia" and "Remote - Australia";
- 9 US. Two are "Brisbane" alone and "United States - West Coast or
  Australia". Six are lists such as "Sydney; Brisbane; Melbourne", claimed
  through Brisbane, California, and similar small US towns.
- 4 CA, 3 of them lists ending "…; Victoria; New South Wales", where Canada
  claims the bare "Victoria";
- the rest GB or GB US.

On fictional strings:
- "Darwin, NT" -> CA;
- "Victoria" -> CA;
- "Perth" -> US;
- "Brisbane" -> US;
- "Sydney, NS" -> CA (correct).

### Public sources, read 2026-12-13
- **Places.** ABS ASGS Edition 3, Urban Centres and Localities (UCL)
  2021: 1,837 rows, of which 28 are not places ("Remainder of State",
  "Migratory - Offshore - Shipping", "No usual address", "Outside
  Australia").
  - Fields include `ucl_name_2021` and `state_name_2021`, with outlines
    only.
  - Endpoint: https://geo.abs.gov.au/arcgis/rest/services/ASGS2021/UCL/FeatureServer/0
  - Definition: https://www.abs.gov.au/statistics/standards/australian-statistical-geography-standard-asgs-edition-3/jul2021-jun2026/significant-urban-areas-urban-centres-and-localities-section-state/urban-centres-and-localities
  - Edition 4's UCL is not yet published. A search result gave October 2027,
    not confirmed on an ABS page
    (https://www.abs.gov.au/statistics/standards/australian-statistical-geography-standard-asgs/edition-4-july-2026-june-2031/access-and-downloads/digital-boundary-files).
- **Postcodes.** ABS Postal Areas (POA), Edition 4 2026: 2,645 rows, 3 of
  them without a shape.
  - Endpoint: https://geo.abs.gov.au/arcgis/rest/services/ASGS2026/POA/FeatureServer/0
  - Notes: https://www.abs.gov.au/statistics/standards/australian-statistical-geography-standard-asgs/edition-4-july-2026-june-2031/non-abs-structures/postal-areas
  - ABS calls them "Mesh Block approximations" of postcodes.
  - Australia Post's own list is "for non-commercial use only"
    (https://auspost.com.au/business/marketing-and-communications/access-data-and-insights/address-data/postcode-data).
    It is not used: POA is ABS's product.
- **Outline.** ABS States and Territories (STE) 2026,
  https://geo.abs.gov.au/arcgis/rest/services/ASGS2026/STE/MapServer.
  Codes 9 ("Other Territories") and Z are dropped.
- **Licence.** CC BY 4.0 (https://www.abs.gov.au/website-privacy-copyright-and-disclaimer).
  Derived data is credited "Based on Australian Bureau of Statistics data"
  (https://www.abs.gov.au/about/legislation-and-policy/purchasing-data/abs-conditions-sale).
- **State codes.** ISO 3166-2:AU (NSW, VIC, QLD, WA, SA, TAS, ACT, NT):
  https://en.wikipedia.org/wiki/ISO_3166-2:AU
- **Pay.** Three ATO and Fair Work pages refused direct reads, so these
  figures come from search results naming them. The builder opens each page
  before writing the ADR.
  - The Superannuation Guarantee is 12% from 1 July 2025
    (https://www.ato.gov.au/businesses-and-organisations/small-business-newsroom/the-final-sg-rate-increase-is-coming-on-1-july).
  - The national minimum wage is $26.44 an hour from 1 July 2026
    (https://www.fairwork.gov.au/about-us/workplace-laws/annual-wage-review/annual-wage-review-2026).
  - The National Employment Standards maximum is 38 hours a week, plus
    reasonable additional hours
    (https://www.fairwork.gov.au/employment-conditions/hours-of-work-breaks-and-rosters/hours-of-work).
  - "Plus super" means super is on top of the figure; "package" or
    "inclusive of super" means it is inside
    (https://au.seek.com/career-advice/article/what-you-need-to-know-about-salary-packages).
- **Right to work.**
  - Only citizens, permanent residents and New Zealand citizens on a
    Special Category visa (subclass 444) work without conditions. Others
    need a visa with work rights, such as the employer-sponsored Skills in
    Demand visa (subclass 482), checked in VEVO.
  - Sources: https://immi.homeaffairs.gov.au/visas/working-in-australia/work-rights-and-exploitation/work-restrictions
    (from a search result) and https://immi.homeaffairs.gov.au/visas/getting-a-visa/visa-listing/special-category-visa-subclass-444.
  - No official form wording was found.
- **Distance.** Metric (SI) under the National Measurement Act 1960
  (https://en.wikipedia.org/wiki/Metrication_in_Australia).
- **Aggregators other than Adzuna.** None qualifies:
  - SEEK's API is for approved hirers and recruitment software
    (https://developer.seek.com/).
  - Workforce Australia: no public API.
  - Jora: no job-seeker API.
  - Jooble and Careerjet are for website publishers.
  - LinkedIn, Indeed, Glassdoor and ycombinator.com were not looked at.
- **Ambiguous names** (Wikipedia):
  - Perth, Scotland and Ontario;
  - Melbourne, Florida;
  - Sydney, Nova Scotia;
  - Newcastle upon Tyne;
  - Victoria, British Columbia;
  - Brisbane, California;
  - Hobart, Indiana.

## Done when
1. Full suite passes. The country baseline and the 25 golden pages are
   byte-identical to main's. The Canadian, UK, Irish, German and Dutch
   tests pass unchanged. `tools/scan_secrets.py` is clean.
2. **On a tracker copy, with the owner's profile as it is: 0 rows change**
   in score, reasons, the six pay columns, `dedup_key` or `country`. In
   particular, the 210 ", WA" rows stay US.
3. With `also_countries: [CA, GB, AU]` given in code, only rows decided AU
   change. The count is recorded; 0 expected.
4. `tests/fixtures/au_locations.json` holds the 73 measured strings and
   main's decisions. `tests/test_australia.py::test_live_location_shapes`
   pins:
   - every string naming Australia, a state or an Australian
     `LARGE_CITIES` city has AU among its codes;
   - no string loses a code, except:
     - US on the 6 lists claimed only through Australian town names (rule
       C);
     - CA on the 3 lists whose only Canadian claim is "Victoria" beside
       an Australian signal (rule D);
   - "Brisbane" alone stays US, and "United States - West Coast or
     Australia" is AU US.
5. **Places**, in `tests/test_where.py`:

   | Location | Decided |
   |---|---|
   | "Perth, WA" | AU |
   | "Seattle, WA" | US |
   | "Spokane, WA" | US |
   | "Darwin, NT" | AU (rule B) |
   | "Yellowknife, NT" | CA |
   | "Sydney, NS" | CA |
   | "Sydney, NSW" | AU |
   | "Melbourne, VIC" | AU |
   | "Melbourne, FL" | unknown, as on main |
   | "Victoria, BC" | CA |
   | "Victoria" | CA |
   | "Melbourne, Victoria" | AU |
   | "Perth, Scotland" | GB |

   Also: every Western Australian town that is also a Washington town in
   the US data stays US with ", WA". The build tool lists them; see step 3.
6. **Pay**, with fictional texts:

   | Text | Read as |
   |---|---|
   | "$120,000 + super" | AUD 120,000 a year |
   | "$110k - $130k plus super" | a year |
   | "$140,000 package incl. super" | AUD 140,000, text noting it includes super |
   | "$65 - $80 per hour" | an hour |
   | "$900 per day" | not read |
   | "$150,000 USD" | stays USD |
   | "Series A: $20M" | nothing |

7. **Adzuna.**
   - A fictional `au` response reads through the shared adapter
     (`tests/test_australia_aggregator.py`).
   - The UK, German and Dutch aggregator tests pass unchanged.
   - One live probe on a scratch home leaves no key in any output.
8. `jsa verify` over `companies_au.yaml` (scratch home following AU): every
   enabled board answers.
9. `tests/test_australia_e2e.py`:
   - a made-up Adelaide profile (`country: AU`, home postcode 5000);
   - a made-up US profile with `also_countries: [AU]`, whose Australian
     cards show only under `?country=AU`, with "$" read as AUD;
   - the right-to-work answer comes from `authorized_to_work_au` alone.

## Steps
One commit each, on `plan/country-australia`. Tests first where named.

0. **Baseline.**
   - Copy the tracker twice, read only (`?mode=ro` then `.backup()`).
   - Rescore copy A with the starting code.
   - Save the 73 strings and their decisions as
     `tests/fixtures/au_locations.json`.
1. **Data build: `tools/build_au_data.py`**, patterned on
   `tools/build_gb_data.py`: a cache, 1 s between requests, and a printed
   count and SHA-256 per file.
   - `jsa/resources/data/au/au_places.csv.gz`: UCL 2021 without the 28
     non-places, each at the centroid of its outline (EPSG:4326), with its
     state code.
     - A name that carries a state in brackets is written without it, and
       the state is taken from the row. The tool lists each such rename.
     - A name shared within Australia is kept for the clearly larger (4× the
       area; ADR 0041, decision 8).
   - `jsa/resources/data/au/au_postcodes.csv.gz`: POA 2026 centroids
     (2,642 with shapes).
   - `jsa/resources/data/au/au_outline.json.gz`: the eight states and
     territories.
   - Credit in the docstring and the ADR: "Based on Australian Bureau of
     Statistics data, CC BY 4.0".
2. **The pack: `jsa/countries/au/__init__.py`**, from `tests/testland.py`,
   filled as in "Decided".
   - Register it in `PACKS` and `pyproject.toml` (`jsa.countries.au`).
   - Tests first in `tests/test_australia.py`: "Sydney NSW 2000" is placed,
     and a home "2000" resolves.
   - Privacy samples. The country guard keeps Australian strings in the
     pack.
3. **Town-and-code claims for Australia, with one guard.**
   - The pack sets `CLAIM_TOWN_CODES` for "AU" and its eight state codes.
   - **The guard**, a small addition to the Irish plan's rule in
     `where._claims`: a "Town, XX" claim is not made when another pack also
     places that town under that code in its own data. So on a tie, main's
     decision stands.
   - The build tool prints the tie list: UCL names in WA that the US data
     also has in Washington, and in NT that Canada has in the Northwest
     Territories. A test pins each one to main's decision.
   - Tests: Done-when 5.
4. **`LARGE_CITIES` for Australia.**
   - **Candidates:** the 40 largest UCLs by area.
   - **Removed:** every name main already decides for some pack when it
     stands alone (measured: "Brisbane" and "Perth" are US), and any name
     in another pack's `LARGE_CITIES` or `PLACE_ALIASES` ("newcastle" is
     the UK's alias).
   - **Pinned:** "sydney", "melbourne" and "adelaide" are in; "brisbane",
     "perth" and "newcastle" are not.
5. **`jsa/where.py`: rule D.**
   - **The rule.** In `_only_shared_cities`, a pack whose only claim is a
     bare large city loses it when another pack claims the same location
     through its `CLAIM_SIGNAL`, and that city's name is one of the
     other pack's region names.
   - Measured effect: the 3 "…; Victoria; New South Wales" lists go from CA
     to AU. "Victoria" alone and "Victoria, BC" stay CA.
   - Rules B and C from the earlier plans apply as they are. Rule B gives
     "Darwin, NT" to AU; rule C gives the 6 multi-city lists to AU.
   - Tests: Done-when 4 and 5.
6. **Pay.** AUD and "$" in English number format, so none of Germany's
   settings are needed.
   - `PAY_WORDS = (r"per annum", r"p\.a\.", r"\+\s?super", r"plus super")`
     makes "+ super" pay wording.
   - One pack-gated note in `jsa/salary.py` (`INCLUDES_WORDS`, set only
     here): a figure followed within 40 characters by "inc./incl./including
     super" or "inclusive of super" keeps its value. Its text gains
     "(includes super)".
   - A day rate is not read.
   - Tests: Done-when 6.
   - Measure on the 348 postings. Set `PAY_LOW`/`PAY_HIGH` from the 5th and
     95th percentiles of AUD yearly minimums, rounded to $5,000. The
     provisional values are A$70,000 and A$200,000, from 13 first figures
     (p5 A$50,000, p95 A$198,000), too few to keep.
7. **Employers: `jsa/resources/companies_au.yaml`**, confirmed and verified
   as in ADR 0041, decision 20. The 16 measured, with Australian postings
   that day:
   - **Enabled, 13** (a quarter or more of the board in Australia):
     - Xero (ashby `xero`, 31/95)
     - Mable (lever `mable`, 16/16)
     - Prospa (greenhouse `prospa`, 8/8)
     - Buildkite (greenhouse `buildkite`, 7/16)
     - Culture Amp (greenhouse `cultureamp`, 6/18)
     - Lorikeet (ashby `lorikeet`, 6/15)
     - Airtasker (ashby `airtasker`, 4/5)
     - Immutable (lever `immutable`, 3/3)
     - Octopus Deploy (greenhouse `octopusdeploy`, 3/5)
     - UpGuard (ashby `upguard`, 3/12)
     - Deputy (lever `deputy`, 1/1)
     - Relevance AI (ashby `relevanceai`, 1/1)
     - Dovetail (ashby `dovetail`, 1/2)
   - **Listed `enabled: false`, 3:**
     - Airwallex (40/524)
     - Megaport (12/67)
     - SiteMinder (1/32)
   - Adzuna goes last.
8. **Adzuna for an Australian home.**
   - Add `"adzuna_au": "AU"` to the `ADZUNA_COUNTRY` table.
   - Add `CREDITS["adzuna_au"]`, with the host from live `redirect_url`s.
   - Add the kind to the key table and to `BY_TITLE` in `jsa/discover.py`.
   - Set `SOURCE_KINDS = frozenset({"adzuna_au"})` and
     `AGGREGATOR_SUFFIX = "Australia"`.
   - All of ADR 0041's rules hold.
   - Tests: Done-when 7. Live: one probe and two searches at most.
9. **Forms.** `AUTHORIZED_KEY = "authorized_to_work_au"`, with the
   question as in "Decided". Test as for the UK.
10. **End to end:** Done-when 9.
11. **Measure and record.**
    - Rescore copy B with the branch, and copy C with the opt-in in code.
      Compare, and render the golden pages.
    - Write the ADR (`docs/decisions/<next>-australia.md`) with every
      number, source and decision.
    - Add notes on ADR 0036, 0037 (", NT" after an Australian town) and
      0040, and a CHANGELOG line.
    - Copies go to the Recycle Bin.

## Out of scope
- Converting a figure "including super" to base pay. Decided below; a
  later plan can revisit it once real postings show the shape.
- Day rates. OTE. A live basemap. Role education data. Suburb-level
  places (SAL).
- Any change to another pack's `ABROAD`, `HOME_SIGNAL`, `LARGE_CITIES` or
  scoring. Bare "Brisbane" and "Perth" stay as main decides them. Treating
  a posting decided in an unfollowed country as abroad is a separate plan.
- SEEK, Workforce Australia, Jora, Jooble, Careerjet. Any job site's web
  pages. LinkedIn, Indeed, Glassdoor, ycombinator.com, Job Bank.
- Adzuna for a profile that only follows Australia. Editing the owner's
  profile.

## Paid model calls
None.

## Owner decisions
None. The owner asked for these four plans to run without stopping for
them. Every choice is under "Decided (by the brainstormer)", each the safe,
reversible option.

## Decided (by the brainstormer)
1. **Code `AU`**, name "Australia", `IN_TEXT` "Australia", `ADJECTIVE`
   "Australian".
   - `CLAIM_SIGNAL`: "Australia", a state's full name ("New South Wales",
     "Queensland", "Western Australia"…), or "AU" in capitals through
     `CLAIM_TOWN_CODES`.
   - A state code alone after a comma is never a claim, because ", WA"
     ends 210 Washington postings in the tracker.
2. **Regions are the eight states and territories** (ISO 3166-2:AU,
   `REGION_WORD` "state").
   - `CLAIM_REGION_NAMES = True`, so "Victoria" needs other Australian
     evidence. Canada has a large Victoria.
   - `PLACE_FORM` "Town, ST" ("Parramatta, NSW").
3. **Places are UCL 2021.** It is the newest town layer: Edition 4's is not
   out. Postcodes are POA 2026.
   - A ", " or space-separated postcode after a state ("Sydney NSW 2000")
     is read past.
   - `POSTAL_AREA_ONLY = False`, because a postcode is already an area.
4. **Pay.**
   - AUD and "$". A bare "$" on a posting read in Australia is AUD, and an
     explicit USD stays USD (ADR 0040's rule for Canada).
   - **"+ super" figures are base pay, read as stated.**
   - **"Incl. super" figures are kept as stated and labelled, not
     converted.**
     - Measured: 0 of 348 board postings use that shape, so a conversion
       rule would have nothing real to be tested against.
     - Labelling can't mislead. A conversion (÷1.12, the 12% Super
       Guarantee) could, when "package" includes more than super.
     - Undo: drop the label.
   - A year A$30,000 to A$1,000,000. An hour A$20 to A$200: the bottom sits
     below the A$26.44 minimum for junior rates, and the top keeps a A$900
     day rate from reading as an hour.
   - 1,976 hours a year (38 × 52).
5. **Kilometres**, `DEFAULT_RADIUS` 50 km. Sydney's metro reaches about 50
   km west of the city.
6. **Right to work.**
   - `AUTHORIZED_KEY = "authorized_to_work_au"`.
   - `AUTH_QUESTION = "Do you have the right to work in Australia?"`.
   - `AUTH_EXAMPLE = "Australian citizen, permanent resident, or a visa with
     work rights"`.
   - Nothing assumes the answer.
7. **Abroad, from an Australian home.** The US, Canada, the UK, Ireland,
   Germany, the Netherlands, New Zealand and the rest of the named world
   are abroad. "APAC" and "ANZ" are not, as EMEA is not for the European
   packs.
8. **Language: English only.** All 348 measured postings are in English.
   No tag and no title hook.
9. **Employer boards: a quarter or more in Australia, or disabled**, as in
   the other three plans: following a country reads whole boards.
10. **The tie guard (step 3).** When a "Town, WA" exists in both
    Washington and Western Australia, main's decision stands. A wrong US
    reading of a rare Western Australian posting is cheaper than moving a
    US posting the owner already has.
11. **Rule D (step 5).** "Victoria" in a list headed "Australia" is the
    state. It changes only locations that an Australian signal already
    claims; 0 tracker rows.
12. **A4, dates `03/2025`, no role education, no live basemap.** The
    outline is drawn with Australian Albers (EPSG:3577: parallels 18° S and
    36° S, origin 0°, 132° E; https://epsg.io/3577), the projection
    Australian agencies use for national maps.
13. **`REMOTE_LABEL` "Remote (Australia)"**.
14. **Contact patterns.**
    - Numbers: +61, or 0 and nine digits ("04xx xxx xxx").
    - "STATE 1234" ("NSW 2000").
    - Street lines: "12 Example St".
    - Fictional samples.

## Risks and undo
- **Risk: Washington postings read as Western Australia.** Three guards
  prevent it:
  - a state code alone never claims;
  - a town-and-code claim needs an Australian town;
  - a town in both stays with main's decision.
  Done-when 2 holds the 210 tracker rows.
- **Risk: rules C and D move US or Canadian decisions.** They apply only to
  locations an Australian signal or large city already claims, and only
  when every US or Canadian claim rests on names Australia owns. Measured
  on the tracker: 0 rows.
- **Risk: UCL 2021 is replaced in 2027.** Rebuild with the tool; the
  SHA-256 lines show the change.
- **Undo.**
  - Remove AU from `PACKS` and rescore. No tracker row moves back, because
    none moved.
  - Remove `AU` from `also_countries` if added.
  - Revert the commits.

## Refinement log
- 2026-12-13, pass 1:
  - Researched public sources: ABS places, postcodes and licence; pay,
    super and right to work; aggregators.
  - Probed 611 board-API requests and Adzuna `au` once.
  - Measured main's decisions on 73 live strings and on ambiguous names,
    and counted ", WA" in the tracker (210).
  - Set the build order last, against the brief's default, from the counts.
  - Decided every open point (the owner asked for no stops).
  - Marked proposed.
