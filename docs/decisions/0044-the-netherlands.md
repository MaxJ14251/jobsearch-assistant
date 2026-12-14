# ADR 0044 — The Netherlands, the sixth country pack

Status: built on branch `country-packs` (d6b97bd), waiting for the owner's review
Date: 2026-12-13
Relates to: ADR 0036 (country packs), ADR 0037 (Canada, whose "NL" is
Newfoundland and Labrador), ADR 0040 (following a second country), ADR 0041
(the UK and its aggregators), ADR 0042 (Ireland's `CLAIM_TOWN_CODES`), ADR
0043 (Germany's European number format, month pay and title hooks, reused
here). Plan: `docs/plans/2026-12-13-country-netherlands.md`.

The Netherlands works as Germany does: a profile's home (`country: NL`) or a
country a profile follows (`also_countries: [NL]`). Everything the tool
assumes about it is in `jsa/countries/nl/`. Outside it, the code learned one
claim rule (rule B), a town list that mixes a large city with smaller
places, and three more pay shapes for the packs that write numbers the
European way. Each is read only when a pack sets it; each was measured not
to move a US, Canadian, UK, Irish or German result except as listed below.

The owner asked for the four country packs to be built without stopping for
them. Every decision here was the plan's or the lead engineer's, and each is
listed with its reason so the owner can overturn it.

## Decisions

### Code, regions and places

1. **Code `NL`**, "Netherlands", "the Netherlands" in text, "Dutch". Regions
   are the 12 provinces under their ISO 3166-2:NL codes, read in Dutch and
   English ("Noord-Holland", "North Holland", "Fryslân", "Friesland").
2. **Places are the BAG's woonplaatsen** (Kadaster, public domain), each at
   a point inside its outline. Only those in force: the BAG also lists 120
   withdrawn ones, and one of them is an older "Amsterdam" (a change from
   the plan, which did not say so). 2,503 in force; 2,385 names shipped.
3. **A name two woonplaatsen share** is kept for the clearly larger (4
   times the area, ADR 0041's rule), and dropped otherwise: 42 dropped.
4. **The village called Nederland** (Overijssel) is left out: a posting
   saying "Nederland" means the country.
5. **Common names by alias**: "Den Haag", "The Hague", "Hague" and
   "'s-Gravenhage" are one place; "Den Bosch" is "'s-Hertogenbosch";
   "Utrecht" and "Groningen" alone are the cities, not the provinces.
6. **Postcodes: the 4,071 numeric areas** of CBS postcode4 (2024), each at a
   point inside its area. Step 1 of the plan checked that the PDOK
   collection carries outlines; it does. A home "1012 AB" is kept as "1012"
   (`POSTAL_AREA_ONLY`), as Canada keeps "M5V".

### Which country a posting is in

7. **A sign of its own**: "Netherlands", "Nederland" or a province name no
   other country has as a town. Not "Holland" (Holland, Michigan), not
   "Zeeland" (Michigan) and not "Utrecht", "Groningen" or "Limburg" as
   provinces (`CLAIM_REGION_NAMES` needs other evidence for them; for
   Limburg, also a Belgian province, through `CLAIM_REGION_NAMES_SHARED`,
   so "Limburg, Belgium" is not Dutch).
8. **"Town, NL"** is the Netherlands' when the town is Dutch
   (`CLAIM_TOWN_CODES`), never "NL" alone, which is Newfoundland and
   Labrador's too.
9. **Rule B** (`where._lost_to_a_town_and_code`): when one pack claims a
   "Town, XX" part through its town and code, and another claims that part
   only through the code, with the town not one of its own under that code,
   the second claim is dropped, unless something else in the location is
   the second pack's. "Delft, NL" is the Netherlands' (main: Canada's), and
   "St. John's, NL" stays Canada's. The red team ran 5,424 "Town, XX"
   strings through it: the only change was Canada and the Netherlands
   becoming the Netherlands, 284 times.
10. **Large cities**: the 30 woonplaatsen with the most residents (each CBS
    postcode area's residents given to the woonplaats holding it), minus
    Rotterdam, Breda and Zwolle, which main reads as the US's, plus "the
    hague", "den haag" and "den bosch". The plan said "by area"; area put
    Lelystad, Harlingen and Vlieland first, because woonplaats outlines
    take in water, so residents were used instead. "Hague" alone stays the
    US's, as on main.
11. **A comma list of towns** is a sign when one of them is a large city and
    the rest are Dutch places (`CLAIM_TOWN_LIST_PLACES`, the Netherlands
    alone): "Amsterdam, Rotterdam" (18 postings) and "Rotterdam, Amsterdam,
    Veenendaal, Zwolle, Maastricht". Words like "hybrid" are passed over.
    Germany's all-large-cities rule is unchanged.
12. **Abroad from a Dutch home**: the US, Canada, the UK, Ireland, Germany,
    Belgium and the rest of the named world; not EMEA, Europe, the EU or
    Benelux. ", DE" is abroad either way (Delaware or Germany). ", NL" is
    not Canada's here. ", NH" and ", UT" stay US codes: a Dutch posting
    writes "North Holland" and "Utrecht" in full.

### Pay

13. **Euros, written either way**, as Germany's (`MIXED_DECIMALS`), and
    three shapes measured on the Dutch postings, read in every pack that
    sets `MIXED_DECIMALS` (Germany too):
    - the whole amount "€4.000,-";
    - the code before the figure: "Salary range: Between EUR 84.000 and
      99.000 gross per year", "EUR 60,000 - EUR 70,000", "EUR 70,000 to
      90,000" (each measured on Dutch postings, unread before);
    - a pack's range words between figures ("tussen €38.000 en €45.000";
      "tot", "en"), and its hour and month words after a single figure.
14. **A month's pay is a year's × 12**, said in the text. Holiday pay (at
    least 8%) and a 13th month are never added: they are not in the stated
    figure, and adding them would make a posting look better paid than it
    says. A figure stated "incl. 8% holiday allowance" is read as stated.
15. **The month bound is €1,000-€15,000**, Germany's. The plan said
    €30,000; Germany's red team showed a high bound reads a year as a
    month.
16. **Not pay**: holiday pay, travel and other allowances
    ("reiskostenvergoeding"), a bonus, turnover, funding ("€43M"),
    budgets and options.
17. **2,080 hours a year** (40 a week, "op basis van 40 uur"); a year
    €15,000-€1,000,000, an hour €12-€150.
18. **The pay ranking's scale is €40,000 to €165,000**: the 5th and 95th
    percentiles of the 22 yearly minimums in euros (€38,000 and €165,800),
    rounded to €5,000. The plan's provisional €120,000 had 3 of the 22
    above it.

### Titles and language

19. **Gender markers** "(m/v/x)", "(m/v)", "(v/m/x)", "(m/v/d)" and
    Germany's are read past for scoring; Dutch job words count for their
    English ones ("Medewerker Klantenservice" meets "Customer Service
    Associate"). 20 of the 354 Dutch postings carry a marker; 0 after.
20. **"Written in Dutch"** on the card, never a score change, counted by
    stop words that are not also English or German ones. 16 of 354 (4.5%;
    the plan's day measured 3.7%).

### Everything else in the pack

21. **Kilometres, 40 km by default** (Amsterdam to Utrecht is about 35 km).
    A4, dates "03/2025", no education by role, no live basemap; the map is
    Albers with parallels 51.0° and 53.2° N.
22. **Right to work**: "Do you have the right to work in the
    Netherlands?", from `authorized_to_work_nl` only.
23. **Contact patterns** remove Dutch numbers ("020 555 0142", "+31", "0031",
    "(+31)", "06.12.34.56.78"), postcodes before a town or a separator,
    streets ("Lindenlaan 7") and "Town, Province" from a resume before any
    model reads it. The red team found that a pair of ISO dates
    ("2019-09-01 2020-08-31") was taken for a phone number by the Irish,
    German and Dutch patterns, which run on every resume whatever the
    home. All three now refuse a figure that follows a digit and a hyphen, or
    precedes a hyphen and a digit; tested for every pack. A number after a label and a
    hyphen ("Mobil-0151 …", "Mob-06-…") is still removed (reviewer).

### Employers and Adzuna

24. **Employer boards: a quarter or more in the Netherlands, or off.** On:
    Adyen (72 of 237), Mollie (23 of 49), Insify (17 of 17), Catawiki (15 of
    26), Polarsteps (6 of 6). Off: DEPT (38 of 206), Databricks (34 of
    801), Elastic (4 of 341), and myTomorrows (2 of 4 in Amsterdam, but
    written "Amsterdam HQ", which is not placed, so on it would only add
    its US postings to a Dutch home).
25. **Adzuna's Dutch API** (`adzuna_nl`), through the shared adapter, for a
    Dutch home only, with the same keys as the UK's. Every listing links to
    www.adzuna.nl and credits Adzuna.

## Sources and licences

- BAG woonplaatsen, Kadaster, through PDOK's OGC API
  (https://api.pdok.nl/kadaster/bag/ogc/v2), Public Domain Mark 1.0.
- CBS postcode4 (https://api.pdok.nl/cbs/postcode4/ogc/v1), CC BY 4.0,
  "© CBS, © ESRI Nederland".
- CBS gebiedsindelingen, `provincie_gegeneraliseerd`
  (https://api.pdok.nl/cbs/gebiedsindelingen/ogc/v1), CC BY 4.0, "© CBS".
- The rest (minimum wage, holiday pay, right to work, ISO codes) is cited
  in the plan.

`tools/build_nl_data.py` rebuilds the three files from a cache, one request
a second; the same answers give the same bytes. The three files are listed in
`tools/scan_secrets.py`'s public-data files, as the US, Canadian and UK ones
are: every 4-digit postcode the country has is bound to match some 4-digit
fragment of a personal value. Key and home-path checks still run on them.

| file | rows | SHA-256 |
|---|---|---|
| `nl_places.csv.gz` | 2,385 | `1967e6b7bdc362452af49fe08f1a945c5f64443bf3ff062c4342fb17ccf79c31` |
| `nl_pc4.csv.gz` | 4,071 | `bfd369c43194769c5bb0697020acaf8158cbe250e22660dded00ee3a4a4feca3` |
| `nl_outline.json.gz` | 22 rings | `6449539968706c2f3363f2f522c44536993699c5893d619c2ab0f7cf6b6346d6` |

## Measured (2026-12-13)

**US, Canada, the UK, Ireland and Germany unchanged, but for two rows.** A
copy of the owner's tracker (3,628 postings) was rescored with the
Germany commit's code (3186713) and with this branch, with the owner's
profile as it is (home US, following CA and GB).

| | changed |
|---|---|
| `jobs.country` | 2: "The Hague" unknown to NL; "Delft, NL" CA to NL |
| score, reasons and card key | 1: "Delft, NL", which leaves the Canada view and is scored as main scores a posting it cannot place |
| pay (six columns) | 0 |

The plan expected exactly those two. With `also_countries: [CA, GB, NL]`
given in code (never written into the profile), the same 2 rows change and
no others; "Delft, NL" gains a pay range in euros.

**Germany's readings.** On the 1,123 German postings, every count (pay
fields, text pay by period, month pay, unread euros, markers, language) is
the same before and after. The red team ran 242 test strings: 9 German ones
that were not read are now read (for example "Gehalt € 4000 bis € 5000
monatlich" as €48,000-€60,000), and none that was read changed.

**On the boards** (the cached boards, which include the 9 Dutch
candidates):
- 50 distinct location strings name the Netherlands or a Dutch city, on 349
  postings. Main decided 35 unknown, 6 DE and GB, 3 US, 2 GB, 1 IE, 1 DE,
  1 DE, GB and IE, and 1 CA ("Delft, NL"). With this pack, 47 have NL
  among their codes; no string loses a code except CA on "Delft, NL".
  The 3 without NL are "Amsterdam HQ", "Berlin, Amsterdam, Milan or
  Poland" and "Rotterdam" (US). They are in
  `tests/fixtures/nl_locations.json`.
- Pay on the 354 postings decided NL: 5 from the boards' pay fields in
  euros (1 USD), 17 read from the text as a year's in euros, 3 as an
  hour's; 81 have a € or "EUR" in the text, and the 60 not read are, read
  one by one, benefits, allowances, budgets and funding.
- `jsa verify` from a scratch Dutch home: all 5 enabled boards answered.
- **Adzuna, one live search** from that home (a made-up profile in
  Utrecht), keys loaded by the app's own loader: 50 postings, 18 with pay,
  all linking to www.adzuna.nl, placed as "Amersfoort, Netherlands",
  "'s-Hertogenbosch, Netherlands" and the like. No key appeared in a status
  line or a stored link.

**Calls:** 0 paid model calls. 1 Adzuna search. 5 board requests. PDOK
pages: 9, once each, cached.

## Left out

- "Rotterdam" alone stays the US's (Rotterdam, New York), as on main; so
  do "Breda", "Zwolle" and "Hague".
- "Amsterdam HQ" and other "Town HQ" shapes are not placed (Germany's
  "Berlin HQ" too).
- A live basemap, education by role, CAO pay scales.
- Adding holiday pay or a 13th month to a stated figure.
- Translating descriptions; scoring by language.
- The `/about-data` page still credits the US sources for a country with no
  education data.
- Following the Netherlands does not run Adzuna (ADR 0041, decision 26).
- Red team minors: a Dutch number written "+31 6–1234…" with an en dash, or
  followed directly by "/", is not removed; "Order #0123456789" is removed
  as a number by every pack, as on main.
