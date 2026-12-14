# ADR 0043 — Ireland, the fourth country pack

Status: built on branch `country-packs` (dea1730), waiting for the owner's review
Date: 2026-12-13
Relates to: ADR 0036 (country packs), ADR 0040 (following a second country),
ADR 0041 (the UK, the pattern this follows), ADR 0020 (postings the tool may
not read). Plan: `docs/plans/2026-12-13-country-ireland.md`.

Ireland works as the UK does: a profile's home (`country: IE`) or a country
a profile follows (`also_countries: [IE]`). Everything the tool assumes about
Ireland is in `jsa/countries/ie/`. The code outside it learned four generic
things (decisions 4, 7, 10 and 11), each measured not to move a US,
Canadian or UK result (below).

The owner asked for the four country packs to be built without stopping for
them. Every decision here was the plan's or the lead engineer's, and each is
listed with its reason so the owner can overturn it.

## Decisions

### Code, regions and places

1. **`IE`**, "Ireland", "Irish". No alias: no measured string types "IRL"
   as a code (it is read as country noise all the same).
2. **Regions are the 26 counties** under their ISO 3166-2:IE codes, read
   bare, with "County" or with "Co." ("Co. Cork"). Provinces are not
   regions: no measured posting names one, and one string names a county.
3. **Places are the CSO's 2022 urban areas** (867), each at its centroid.
   The five "<City> city and suburbs" are named for the city. A name shared
   within Ireland is kept only for the area at least four times larger than
   the next (ADR 0041, decision 8): 13 names were dropped, 835 rows remain.
   Accents fold ("An Spidéal").
4. **A county town's name is the town.** Nineteen counties share their
   name with their county town ("Galway", "Cork", "Wexford"). `places.resolve`
   refused any bare region name (Pennsylvania's borough of Oklahoma); it now
   lets a pack's explicit `PLACE_ALIASES` entry win. No other pack has an
   alias that is also a region name (checked), so nothing else moves.
5. **Dublin's districts are Dublin**: "Dublin 1" to "Dublin 24", "Dublin
   6W", "D01" to "D24", "Dún Laoghaire" and a few named parts the CSO counts
   inside "Dublin city and suburbs", by alias.
6. **No postal data.** Eircode's database is licensed, not open
   (eircode.ie: businesses "can licence the Eircode database"), and no
   official open routing-key data was found. `POSTAL_FILE` names a file that
   is not shipped; a home is a town. The resume import still removes an
   Eircode.

### Which country a posting is in

7. **`CLAIM_TOWN_CODES`, a generic rule in `where._claims`.** A part written
   "Town, XX", with XX in capitals, is a pack's when XX is a code it lists
   and the town is one of its places (anywhere in it, for its country code;
   in that region, for a region code). Not when another pack also has that
   town under that code: then the location is decided as it was before.
   Ireland lists only `IE`: its county codes are also US states' (CO, KY,
   MO, MN), and no measured posting writes one. So "Naas, IE" is Ireland's
   and "Dublin, CA" stays the US's. (The plan put the "another pack has it
   too" guard in the Australia plan; it is written here once, so every pack
   that sets the rule gets it.)
8. **`LARGE_CITIES`: 20 of the 25 largest urban areas**, those that no pack
   decided on main when they stand alone, plus Dublin's districts and Dún
   Laoghaire. Measured on main: Galway, Dundalk, Sligo, Kilkenny and Bray
   are decided US alone (US towns of those names), so they are left out and
   stay as they were. None of the 25 is in another pack's `LARGE_CITIES` or
   `PLACE_ALIASES`. Waterford, Westport and Newbridge are US town names
   too, but no pack decided them alone, so they are in, as the plan's rule
   says.
9. **The claim signal is "Ireland" (not "Northern Ireland", "N. Ireland",
   "N Ireland" or "Northern-Ireland"), "Éire" and "Irish".** Northern
   Ireland stays the UK's: "Belfast, Northern Ireland" is decided GB alone.
   "UK & Ireland" is GB and IE.
10. **A country nobody follows does not count** (`where.followed_alone`).
    Found by the red-team: 15 location strings on the UK list's boards
    ("Dublin, Ireland; London, England") were GB alone before this pack and
    are GB and IE with it. Under ADR 0040's rule ("a posting in two
    countries is read at home") a US profile following CA and GB would have
    read them at home, in the US pack, where they are abroad and score 0:
    they would have left the UK view. Now a posting is read in a followed
    country when it is in exactly one of the countries the profile lives in
    or follows, whatever other countries it names. The Matches views, the
    Today and Pipeline counts and the Pipeline tag all use the same rule. A
    posting in two followed countries, or at home and one followed, is home's
    as before. One reading changes on purpose for a profile following only
    some countries: one following only GB now reads a "London, UK; Toronto, ON"
    posting (CA and GB) in the UK, where before it was read at home. For
    the owner's profile (US, following CA and GB, before
    Ireland existed) the two rules agree on every value `jobs.country` could
    hold, and the tracker measurement below shows 0 rows moved.

### Pay

11. **EUR and €, the UK's wording** ("per annum", "p.a."), set by the pack;
    `salary._patterns` already took the symbol from it.
12. **"ph" after a figure is an hour's pay** ("€40 - €50 ph", Irish agency
    wording). A pack setting (`HOUR_WORDS`), read only for Ireland: the US,
    Canada and the UK set none, and a test holds that "$40 - $50 ph" is
    still not read there. "Ph.D." after a figure is not it.
13. **Bounds:** a year €15,000 to €1,000,000; an hour €9 to €150 (below the
    €14.15 minimum, for under-20 rates; the top as the UK's, so a day rate
    is never read as an hour). No day rates. 2,028 hours a year (a 39-hour
    week, the common convention; Ireland has no statutory standard week).
14. **The salary band shown is €60,000 to €210,000**, the 5th and 95th
    percentiles of 79 yearly minimums in euros on the postings decided
    Ireland alone (€59,000 and €210,000), rounded to €5,000.

### Everything else in the pack

15. **Kilometres, 50 by default.** Speed limits went metric in 2005; 50 km
    reaches Dublin's commuter towns (Naas, Drogheda) and not Dundalk.
16. **Right to work:** `authorized_to_work_ie`, "Do you have the right to
    work in Ireland?", example "Irish, EU/EEA, Swiss or UK citizen, or Stamp
    4". One key per country, not one EU key: a Stamp or permit is national.
    Nothing assumes an answer.
17. **Abroad from an Irish home:** the US, Canada, the UK with Northern
    Ireland, and the rest of the named world as the UK pack lists it. EMEA,
    Europe and the EU are not abroad. The UK is abroad though the Common
    Travel Area allows work there: abroad means "not where you live", and a
    profile that wants UK jobs follows GB.
18. **A4, dates 03/2025, no education-by-role line, no live basemap.** The
    outline is drawn with Albers, parallels 51.8° and 54.8° N, origin
    53.3° N, 8.0° W (the one-sixth rule, Snyder, USGS PP 1395).
19. **`REMOTE_LABEL` "Remote (Ireland)"**; contact lines read +353, or 0 and
    eight or nine digits (never with dots between them: "01.02.2023-03" is
    a date span), an Eircode, "Town, Co. County", "Town, Ireland" and an
    Irish street line. The samples are fictional.
20. **Language: English only.** No title hook and no language tag.

### Employers

21. **16 employers' own boards in `companies_ie.yaml`, 4 switched on.**
    Following a country reads every posting on its boards, and the postings
    elsewhere land in the home view (the owner asked to keep listings lean,
    ADR 0040), so a board is on only when at least a quarter of its
    postings were in Ireland on 2026-12-13: CarTrawler (9 of 9), Intercom
    (51 of 142; its Greenhouse board's name reads "Fin", and all 142
    postings name Intercom), Workhuman (5 of 15), Flipdish (4 of 11).
    **Wayflyer is off**: 2 of 11 that day, under the quarter, though the
    plan's day measured 4 of 11 and listed it on. The rule decides. The
    other eleven (Stripe 84/731, MongoDB 75/450, Toast 35/267, Datadog
    24/405, Okta 16/338, Twilio 8/111, Tines 5/35, Squarespace 4/22, Dropbox
    3/89, Coinbase 3/245, NearForm 2/25) are listed off with their counts.
    `jsa verify --country IE` from a scratch home: 4 of 4 enabled boards
    answered with listings. Each board was confirmed the employer's own
    (Greenhouse board names; Lever and Ashby postings naming the company).
22. **No aggregator.** Adzuna's API spec lists 19 countries and not Ireland,
    and a live search answered 404 for `ie` (the plan's probe). The others
    (IrishJobs.ie, Jobs.ie, publicjobs.ie, EURES, Jooble, Careerjet) have no
    API whose terms allow this use.

## Sources and licences

- Urban Areas, National Statistical Boundaries 2022, and Counties, National
  Statutory Boundaries 2019 (generalised 20 m), through their public ArcGIS
  services, by `tools/build_ie_data.py` (a response cache, 1 s between
  requests). © Central Statistics Office & Tailte Éireann. Contains Irish
  Public Sector Data licensed under CC BY 4.0.

  | file | rows | SHA-256 |
  |---|---|---|
  | `ie_places.csv.gz` | 835 | `fb718622fc6b6921dedf7e629dd74e11642e88be49a7c20adb129a9982fc6f1e` |
  | `ie_outline.json.gz` | 32 rings | `4832525a780d68ff04680f8e18c3b6a68678b05bd877fd7771b4dc2efc053fbc` |

## Measured (2026-12-13)

**US, Canada and the UK unchanged.** A copy of the owner's tracker (3,628
postings) was rescored with main's code (fbb7bb5) and with this branch, the
owner's profile as it is (home US, following CA and GB):

| | changed |
|---|---|
| scores, reasons, pay (six columns), card keys | 0 |
| `jobs.country` | 0 |

With `also_countries: [CA, GB, IE]` given in code (never written into the
profile): 0 rows changed. The tracker holds no posting naming an Irish
place, as the plan found. The 25 golden pages are byte-identical.

**On the boards** (every Greenhouse, Lever and Ashby board in the US,
Canadian and UK lists, plus the 16 Irish candidates; 168 boards read once,
1 s apart, through the app's own adapters; 0 errors besides Lendable's
404):
- 54 distinct location strings name Ireland or an Irish city, on 472
  postings (the plan's day counted 120 strings; the boards' wording has
  moved since, and the plan's 40 guessed tokens were not re-read). Main
  decided 39 of them unknown and 15 GB. With this pack: 52 have IE among
  their codes; the 15 GB strings are now GB and IE; no string lost a code.
  The two left are "Dublin, London" and "London, Dublin", unknown on main
  and still unknown (a comma list with no country word). They are in
  `tests/fixtures/ie_locations.json`.
- Pay, on the 438 postings decided Ireland alone: 46 from the boards' own
  pay fields (EUR), 1 in USD, 33 read from the text in euros; 104 have a €
  in the text. Of the 27 with a € that is not read: 7 are on-target
  earnings beside "incentive" (vetoed on purpose, as in every pack), 7 are
  written the European way ("€67.000—€67.000 EUR"; read once a pack sets
  the European number format, which the Germany plan adds), 8 are a
  commission-only "€100K + potential", and 5 are budgets, allowances and
  revenue.

**Calls:** 0 paid model calls. 0 Adzuna calls. Board requests: 168 board
reads (one each), 4 more in `jsa verify`, and 2 to look for Lendable's
board elsewhere.

## Left out

- Eircodes, a live basemap and education by role.
- Northern Ireland (the UK pack's).
- The European number format for Irish postings (7 measured); a later note
  can opt Ireland in once Germany's reader exists.
- The `/about-data` page for a country with no education data still credits
  the US sources, for the UK as for Ireland (found by the end-to-end test).
- Treating a posting decided in a country the profile neither lives in nor
  follows as abroad (a separate plan).
- A bare "Galway" stays decided US, as on main (the plan keeps every name
  main decides). For a profile whose home is Ireland, a Galway posting is
  scored at home (scoring reads the home pack), but its prepared answers
  ask the US's work question until the location names Ireland.
- A job's prepared answers for a posting in two countries, neither of them
  home ("London; Dublin"), still give the home answers, as ADR 0040 did for
  "Toronto; London".
