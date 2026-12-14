# ADR 0046 — Australia, the seventh country pack

Status: built on branch `country-packs` (eb89ca5), waiting for the owner's review
Date: 2026-12-14
Relates to: ADR 0036 (country packs), ADR 0037 (Canada, whose "NT" and
"Victoria" are Canada's too), ADR 0040 (following a second country), ADR
0041 (the UK and its aggregators), ADR 0043 (Ireland's `CLAIM_TOWN_CODES`),
ADR 0044 (Germany's rule C), ADR 0045 (the Netherlands' rule B and town
lists). Plan: `docs/plans/2026-12-13-country-australia.md`.

Australia works as the other packs do: a profile's home (`country: AU`) or
a country a profile follows (`also_countries: [AU]`). Every posting is in
English and paid in dollars, so it needs none of Germany's or the
Netherlands' language and number settings. What it adds is places that
share their codes with the US and Canada (", WA", ", NT", "Victoria"), and
superannuation.

## Decisions

### Code, regions and places

1. **Code `AU`**, "Australia", "Australian". Regions are the six states and
   two territories under their ISO 3166-2:AU codes; `REGION_WORD` "state",
   `PLACE_FORM` "Town, ST".
2. **Places are the ABS's Urban Centres and Localities (2021)**, the newest
   town layer (Edition 4's is not out), each at a point inside its outline.
   The "Remainder of State", migratory and no-usual-address rows are left
   out. "(L)" and a state in brackets are dropped from names, and a
   cross-border centre's part is named for its town ("Canberra - Queanbeyan
   (Queanbeyan Part)" is Queanbeyan, NSW). 1,837 rows read; 8 names shared
   within Australia left out (ADR 0041's 4-times-the-area rule); 1,776 names
   shipped.
3. **Postcodes are the ABS's Postal Areas (2026)**: 2,642, each at a point
   inside it. A postcode is already an area (`POSTAL_AREA_ONLY = False`).
4. **Read past** in a location: "AU - " and "AU: " before the town, a
   street address in brackets after it ("AU: Sydney (45 Clarence St)", 28
   measured postings), a state code and postcode ("Sydney NSW 2000"), and
   "HQ" after the country ("Sydney, Australia HQ", 6). CBD names ("Sydney
   CBD") are aliases of their cities.

### Which country a posting is in

5. **A sign of its own**: "Australia", "Australian", a state's full name
   other than Victoria, "AU" in capitals heading the location ("AU -
   Sydney"), or a state code no other country uses (NSW, VIC, QLD, TAS,
   ACT) in capitals after a comma. A change from the plan, which named only
   the first three: "Parramatta, NSW" is a suburb the UCL file does not
   have, and NSW is no one else's code.
6. **Never WA, SA or NT alone.** ", WA" ends 256 tracker locations, every
   one in Washington. "Town, WA", "Town, SA" and "Town, NT" are Australia's
   only when the town is Australian (`CLAIM_TOWN_CODES`, as Ireland and the
   Netherlands do).
7. **The tie guard.** A town both Western Australia and Washington have
   ("Esperance, WA", the only tie the build finds; none between the
   Northern Territory and the Northwest Territories) is decided as main
   decides it: US.
8. **Rule B** (ADR 0045) gives "Darwin, NT" to Australia: Canada claims it
   only through the code. "Yellowknife, NT" stays Canada's.
9. **Rule C** (ADR 0044, `CLAIM_OVER_BARE_TOWNS`): a list that another pack
   claims only through Australian town names is Australia's.
10. **Rule D** (`where._only_their_region`, set by
    `CLAIM_REGION_OVER_CITIES`): a pack whose every claimed part is a bare
    large city of its own that is also a region of another claiming pack
    loses it, when that other pack names itself outright in the location.
    "Melbourne; Victoria; New South Wales" is Australia's alone; "Victoria"
    alone, "Victoria, BC" and "Victoria; Sydney" (no "Australia", no state
    name) stay Canada's, and so does any location naming Canada itself or
    writing "Victoria" with more than the bare name ("Victoria, Canada;
    Sydney, Australia", "Victoria (BC); Australia" are AU and CA; red team
    and reviewer). The plan placed this inside `_only_shared_cities`;
    it is a rule of its own, run just before it, because
    `_only_shared_cities` compares large-city lists, not regions.
11. **Town lists** ("Sydney, Brisbane, Melbourne", 7 postings) are
    Australia's when a large Australian city is among them
    (`CLAIM_TOWN_LISTS`, `CLAIM_TOWN_LIST_PLACES`, as for the Netherlands).
12. **Large cities**: the 40 largest UCLs by area, without the names main
    decides for some pack alone ("Brisbane", "Perth", "Pine Creek" and
    "Mackay" are the US's), "Newcastle" (the UK's alias), names other packs
    have as places ("Bunbury", "Gladstone", "Launceston") and two the US
    uses for other places ("Albany", "Central Coast"). 30 remain. Area is
    the plan's measure; it brings in some large, thinly settled localities
    ("Ali Curung", "Yarralin"), harmless as names no other pack has. Melbourne
    stays, as the plan pins it: Canada has a small Melbourne, but main
    decides "Melbourne" no one's.
13. **"Zealand" is no longer a Dutch province name.** The Dutch pack read
    "Australia/New Zealand" as the Netherlands' through it. "Zeeland"
    itself still is one.

### Pay

14. **AUD and "$"**: a bare "$" on a posting read in Australia is AUD; an
    explicit "USD" stays USD (ADR 0040's rule).
15. **"+ super" and "plus super" are pay wording**: the figure is base pay,
    read as stated. "package" is pay wording too, a change from the plan
    (25 of its measured postings say it): "$140,000 package" is read, and
    labelled only when it says it includes super.
16. **A figure "incl. super" is kept as stated and labelled** "(includes
    super)" (`INCLUDES_WORDS`, a pack-gated setting in `jsa/salary.py`).
    The words must follow the figure that was read within 40 characters, in
    the same sentence ("$140,000 p.a. incl. super"), and not be negated
    ("not including super"). Measured: 0 of 338 postings use that shape, so
    a conversion (÷ 1.12) would have nothing real to be tested against, and
    could mislead when a package includes more than super.
17. **A year A$30,000 to A$1,000,000; an hour A$20 to A$200**; 1,976 hours a
    year (38 × 52). A day rate is not read.
18. **`PAY_LOW` A$70,000, `PAY_HIGH` A$200,000**, the plan's provisional
    values. Measured: 9 yearly AUD minimums on the boards (p5 A$60,000, p95
    A$360,000), too few to set a scale from; the plan's rule keeps the
    provisional values in that case.
19. **Every pack needs a cue for a range**: "Pay: $65 - $80 per hour" is
    read as an hour; "$65 - $80 per hour" with nothing before it is not, in
    any pack. The plan's table wrote it without the cue.

### The rest

20. **Kilometres**, `DEFAULT_RADIUS` 50 km.
21. **Right to work**: `authorized_to_work_au`, "Do you have the right to
    work in Australia?". Nothing assumes the answer.
22. **Abroad from Australia**: the US, Canada, the UK, Ireland, Germany,
    the Netherlands, New Zealand and the rest of the named world. "APAC"
    and "ANZ" are not, as EMEA is not for the European packs. ", WA" and
    ", NT" are not listed as abroad: they are Australia's here.
23. **English only**: no language tag and no title hook (0 of 338 postings
    in another language).
24. **A4, dates "03/2025", no role education, no live basemap.** The
    outline is drawn with Australian Albers (EPSG:3577).
25. **Employer boards: a quarter or more in Australia, or off** (ADR 0045).
    16 listed, 13 on. Adzuna's Australian API last, read only for an
    Australian home (ADR 0041, decision 26).
26. **Contact patterns**: +61 or 0 and nine digits, with spaces, hyphens
    or dots; "NSW 2999" and "Vic. 3999"; "12 Example St"; "Town, NSW". A
    town, state and postcode together ("Exampleton NSW 2999") are one match,
    so no digits are left behind. "Town, SA", "Town, WA" and "Town, NT" need
    a postcode or "Australia" after them, so "QA Lead, SA Health" is a
    headline, not a town (QA). Samples use ACMA's fictional numbers (0491
    570 xxx, 02 5550 xxxx).

27. **Tests placed with the pack.** The plan put the place table
    (Done-when 5) in `tests/test_where.py`; it is in `tests/test_australia.py`
    with the pack's other tests. One UK test changed: it pinned "Sydney, New
    South Wales" as no country's, and it is now Australia's.

## Sources and licences

Based on Australian Bureau of Statistics data, CC BY 4.0
(https://www.abs.gov.au/website-privacy-copyright-and-disclaimer):

- Urban Centres and Localities 2021, ASGS Edition 3
  (https://geo.abs.gov.au/arcgis/rest/services/ASGS2021/UCL/FeatureServer/0).
- Postal Areas 2026, ASGS Edition 4
  (https://geo.abs.gov.au/arcgis/rest/services/ASGS2026/POA/FeatureServer/0).
- States and Territories 2026, generalised
  (https://geo.abs.gov.au/arcgis/rest/services/ASGS2026/STE/MapServer/1).

`tools/build_au_data.py` rebuilds the three files from a cache, one request
a second; a rebuild from the cache gave the same bytes. The three files are
listed in `tools/scan_secrets.py`'s public-data files, as the US, Canadian,
UK and Dutch ones are: every 4-digit postcode is bound to match some
4-digit fragment of a personal value.

| file | rows | SHA-256 |
|---|---|---|
| `au_places.csv.gz` | 1,776 | `eee021afb3469e7852757d88156baf4c7103c5347b3a15398c27779a0ed32e83` |
| `au_postcodes.csv.gz` | 2,642 | `14ea7b5f6e8ebd11a77ed96dac630786226a24e2c0691d1d92ec83d2e8d55af0` |
| `au_outline.json.gz` | 92 rings | `a056f7d3aa76c318404798aaba54d861e12fa3ed5e68af54e46056f77868c2c1` |

## Measured (2026-12-14)

**Nothing else changes.** A copy of the owner's tracker (3,628 postings)
was rescored with the Netherlands commit's code (d6b97bd) and with this
branch, with the owner's profile as it is (home US, following CA and GB),
and again with `also_countries: [CA, GB, AU]` given in code (never written
into the profile).

| | changed, as it is | changed, following AU |
|---|---|---|
| `jobs.country` | 0 | 0 |
| score, reasons, card key | 0 | 0 |
| pay (six columns) | 0 | 0 |

No tracker posting is in Australia. The 256 locations containing ", WA"
are all still US.

**On the boards** (the cached boards, which include the 16 Australian
candidates):
- 43 distinct location strings name Australia or an Australian city, on
  342 postings. Main decided 40 unknown, 2 US ("Brisbane" and "United
  States - West Coast or Australia") and 1 NL ("Australia/New Zealand",
  through "Zealand"). With this pack, every one but "Brisbane" (US, as on
  main) has AU among its codes; none loses a code except NL on "Australia/
  New Zealand". The plan measured 73 strings on a wider read; the cached
  boards hold these 43, in `tests/fixtures/au_locations.json`.
- 338 postings decided AU: 4 with pay fields in AUD (1 USD), 5 read from
  the text as a year's in AUD, 5 as a year's in USD (stated). "package"
  appears in 33, a figure followed by "super" in 1, "incl. super" in 0.
- `jsa verify` from a scratch Australian home: all 13 enabled boards
  answered.
- **Adzuna, one live search** from that home (a made-up profile in Sydney),
  keys loaded by the app's own loader: 50 postings, 2 with pay, all linking
  to www.adzuna.com.au, placed as "Sydney, Australia", "Macquarie Park,
  Australia" and the like. No key appeared in a status line or a stored
  link.

**Calls:** 0 paid model calls. 1 Adzuna search. 13 board requests. ABS
pages: 11, once each, cached.

## Left out

- "Brisbane" and "Perth" alone stay the US's, as on main.
- Suburbs ("Bondi, NSW" is read as Australia's through NSW, but not placed
  on the map).
- Converting a figure including super to base pay; day rates; OTE.
- A live basemap, education by role.
- The `/about-data` page still credits the US sources for a country with no
  education data.
- Following Australia does not run Adzuna (ADR 0041, decision 26).
- Red team minors: "Perth WA" and "Perth WA 6000" (no comma) and "AUS -
  Remote" are no country's; "Queensland" alone is AU and US (Queensland is
  also a US place name); "AU - Auburn, AL" is AU; "$85,000 - $95,000 + 11.5%
  Super" with no cue is not read; "PO Box", "Unit 7" and "Level 2" stay in a
  resume head; some US and Canadian ", WA" / ", NT" towns are not counted as
  abroad from an Australian home (they score as unplaced).
- Red team, second round: "Victoria BC; Australia" (no comma) is AU only
  (main: none); "Victoria (Hybrid); Queensland" is AU, CA and US (main: CA
  and US); "(inclusive of super options)" after a "+ super" figure still
  adds the note.
- "London; Victoria; Australia" is now AU and GB (main: CA): rule D drops
  Canada first, so London is no longer shared.
- QA minors: a state written in lower case ("Exampleton nsw 2999"), a
  town on a second line of the resume head, and hardening the Adzuna key
  handling beyond what ADR 0041 does are left for later.
- Reviewer, second round: "Victoria (Remote); Australia" stays AU and CA
  (Canada keeps it, the safe side); "$140,000 plus super, package incl super
  $155,000" is labelled as including super.
- A city written twice in a resume head in two forms ("Exampleton NSW
  2999", then "Exampleton, NSW") is removed only in its first form, as in
  every pack.
