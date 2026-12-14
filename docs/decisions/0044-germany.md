# ADR 0044 — Germany, the fifth country pack

Status: built on branch `country-packs` (3186713), waiting for the owner's review
Date: 2026-12-13
Relates to: ADR 0036 (country packs), ADR 0040 (following a second country),
ADR 0041 (the UK and its aggregators), ADR 0043 (Ireland, whose
`CLAIM_TOWN_CODES` this reuses). Plan: `docs/plans/2026-12-13-country-germany.md`.

Germany works as the UK and Ireland do: a profile's home (`country: DE`) or
a country a profile follows (`also_countries: [DE]`). Everything the tool
assumes about Germany is in `jsa/countries/de/`. The code outside it learned
the European number format, a month's pay, a title's gender marker, a
language tag, one more claim rule and a per-country Adzuna adapter. Each is
read only when a pack sets it, and only Germany sets them; each was measured
not to move a US, Canadian, UK or Irish result (below).

The owner asked for the four country packs to be built without stopping for
them. Every decision here was the plan's or the lead engineer's, and each is
listed with its reason so the owner can overturn it.

## Decisions

### Code, regions and places

1. **Code `DE`**, "Germany", "German". Regions are the 16 states under
   their ISO 3166-2:DE codes, read in German and English, with and without
   umlauts ("Bayern", "Bavaria", "Baden-Wuerttemberg", "NRW").
2. **Places are the BKG's VG250 municipalities** (10,939 points), each at
   its official point, plus the short name of a qualified one ("Halle" for
   "Halle (Saale)", "Freiburg" for "Freiburg im Breisgau") and the "ae/oe/ue/ss"
   spellings ("Muenchen", "Giessen"). 12,109 names.
3. **A name several municipalities share** is kept for the clearly larger
   (4 times the area, ADR 0041's rule), and dropped otherwise: 426 dropped.
   One change from the plan: an independent city keeps a name it shares,
   whatever the areas. Area alone dropped "Essen", "Hagen", "Halle",
   "Oberhausen", "Offenbach" and "Fürth", because a rural namesake was
   nearly as large; postings mean the city.
4. **English names and the city-states by alias**: Munich, Cologne,
   Nuremberg, Hanover, Brunswick; "Frankfurt" is Frankfurt am Main;
   "Berlin", "Hamburg" and "Bremen" alone are the cities (ADR 0043's
   alias-wins rule in `places.resolve`).
5. **"Frankfurt (Oder)"** is read as itself: `places._one` now tries a name
   with its parentheses first. Only an exact name in the pack's data
   matches, so "Boise (HQ)" still reads as Boise.
6. **"Hamburg, Berlin"** (a measured shape) is two towns:
   `places._town_list` accepts a region's name the pack names as a town on
   purpose. Only Germany has such aliases among the packs that set
   `TOWN_LISTS`.
7. **No postcodes.** No open official PLZ data exists; GeoNames names no
   German source; OSM and GISCO are share-alike. A home is a town.

### Which country a posting is in

8. **`CLAIM_SIGNAL`**: "Germany", "Deutschland", "German", or a state's name
   that is no other country's town. Berlin, Hamburg and Bremen as states
   need other German evidence (`CLAIM_REGION_NAMES`).
9. **"Berlin, DE"** through `CLAIM_TOWN_CODES` (ADR 0043). "DE" alone is
   never a sign, because it is Delaware's code too: "Wilmington, DE" stays
   the US's.
10. **`LARGE_CITIES`**: the 107 independent cities ("Kreisfreie Stadt" and
    Baden-Württemberg's "Stadtkreis") plus Hannover, Aachen and
    Saarbrücken, with their short names, less every name main decides for
    some pack when it stands alone: Amberg, Bamberg, Brandenburg, Emden,
    Flensburg, Jena, Karlsruhe, Kiel, Lübeck, Münster, Oldenburg and Weimar.
    Nürnberg is left out as the plan pins it; "Munich", "Cologne",
    "Hanover", "Muenchen", "Koeln" and "Duesseldorf" are added. No name is
    in another pack's `LARGE_CITIES` or aliases. A test runs each name
    through the other packs' claims.
11. **Rule C** (`where._only_their_towns`). The US claims a location through
    bare small towns ("Remote; Frankfurt am Main; Ulm; ...; Karlsruhe"). If
    every one of those towns is a German town too, and Germany names the
    location outright, the US loses the claim. This is gated to a pack that
    sets `CLAIM_OVER_BARE_TOWNS`, and only Germany does. The red team showed
    that the ungated rule took "Edmonton" (3 tracker rows) from the US for
    Canada and "Perth; London" for the UK.
12. **A comma list of German large cities** ("Hamburg, Berlin") is a sign,
    for a pack that sets `CLAIM_TOWN_LISTS` (Germany only; the UK's
    "Manchester, Leeds" stays unknown, as before).
13. **Abroad from a German home**: the US, Canada, the UK, Ireland, Austria,
    Switzerland and the rest of the named world. EMEA, Europe, the EU and
    DACH are not abroad. Delaware's ", DE" is not listed, so "Berlin, DE" is
    at home.

### Pay

14. **EUR, the English way and the German way.** `MIXED_DECIMALS`: a dot or
    a comma before exactly three digits splits thousands, and one before one
    or two digits marks cents. So "€60.000" is €60,000 a year, never €60 an
    hour. A new `salary._european` reads a symbol or code after the figure
    ("60.000 € - 75.000 € brutto pro Jahr", "65.000 EUR"), only when the
    English readers find nothing. Its cue and veto words are the pack's.
    Its veto reads before the figure (70 characters, within the sentence)
    and, after it, only a
    unit of money in its own clause. So "60.000 - 75.000 € + Bonus" keeps
    its base (in the English format, "Salary: €70,000 + bonus" is still
    vetoed by the English reader's own rule, in every pack, as before), while "Zielvergütung (OTE) ... (200.000 bis 300.000 €)" is
    vetoed.
15. **A month's pay is stored as a year's** (× 12), and the text says "(a
    month's pay × 12)". The month word must sit in the figure's own clause,
    before or after it ("4.500 € brutto pro Monat", "monatliches Fix-Gehalt
    von 3.500,00 €", "Monatsgehalt: 5.000 €"). A year's word beside the figure wins: "Jahresgehalt
    25.000 €, zahlbar monatlich" is a year (red team). A month runs €1,000
    to €15,000, so a larger figure is a year's pay. Nothing is added for a
    13th month or holiday pay.
16. **A single figure is vetoed by the pack's own words too** ("€20,000 per
    year to spend on tools", "virtuelle Anteile im Wert von 20.000 €"), within
    its clause. This was measured: 23 postings of one employer read a
    tools budget as salary before it.
17. **Bounds**: a year €15,000 to €1,000,000; an hour €12 to €150 (the
    minimum wage is €13.90); 2,080 hours a year. No day rates.
18. **`PAY_LOW` €40,000, `PAY_HIGH` €265,000**: the 5th and 95th
    percentiles of the 61 yearly minimums in euros on German postings
    (€42,000 and €265,000), rounded to €5,000 by ADR 0041's rule. The top
    is set by one employer's five structured pay fields at €265,000, so it
    squeezes every other German posting's pay score; it can be lowered by
    hand if that proves too flat (red team).

### Titles and language

19. **Gender markers are read past** ("(m/w/d)", "(w/m/d)", "(f/m/d)", "(all
    genders)", "(gn)", "*in") by the pack's `title_in_english`. Common
    German job words get English ones: "Softwareentwickler (w/m/d)" scores
    as "software developer". On the 1,123 German postings, 529 titles carry
    a marker and 0 do after `scoring.scoring_title`.
20. **"Written in German" is a reason on the card, never a score.**
    `scoring.written_in` adds it when the posting's pack sets `LANGUAGE_TAG`
    and the description has at least 10 of that language's stop words,
    more than English's. 282 of the 1,123 (25.1%) are tagged; the plan
    measured 24%. No posting read in another pack gets it.

### Everything else in the pack

21. Kilometres, 50 by default; A4; dates "03/2025"; no role education; no
    live basemap. The outline uses Albers with parallels at 48.7° and 53.8°
    N and the origin at 51.2° N, 10.4° E.
22. **Right to work**: `authorized_to_work_de`, "Do you have the right to
    work in Germany?", example "EU/EEA or Swiss citizen, or a residence title
    that permits work". It is one key per country, not one for the EU,
    because a residence title is national.
23. **Contact patterns**: +49 or 0 numbers, but never a span of months like
    "01/2020-03/2023"; "99999 Town"; "Lindenweg 7". The samples are
    fictional, and every pack's samples are removed in every country.

### Employers and Adzuna

24. **`companies_de.yaml`**: 27 boards, each checked on 2026-12-13 to be the
    employer's own. 21 are switched on, each with a quarter or more of its
    postings in Germany (ADR 0043, decision 9). 6 are listed off: HelloFresh
    (78/357), SumUp (30/340), Trade Republic (6/36), Contentful (3/47) and
    DeepL (1/7; it was 2/7 on the plan's day). Grover is off too: all 6 of
    its postings say "Berlin HQ", which no pack places, so following it
    would put them in the home view. Celonis is in the US list.
25. **Adzuna, one adapter for every country**: `ADZUNA_COUNTRY = {"adzuna":
    "GB", "adzuna_de": "DE"}`. The kind picks the API's country, the pack
    that reads places and pay, and the location suffix (`AGGREGATOR_SUFFIX`:
    "UK" for the UK, so its output is byte-identical; "Germany" here). It
    uses the same `ADZUNA_APP_ID` and `ADZUNA_APP_KEY`. The credit links to
    www.adzuna.de, the host of the live results' links. Every ADR 0041 rule
    still holds: at most 8 searches a run, a stop at the first 429, keys
    only from `.env` and never logged, the app id stripped from links, a
    predicted salary never read, aggregators never close a posting, and
    nothing for a profile whose home is elsewhere.

## Sources and licences

- **Places and outline.** BKG, Verwaltungsgebiete 1:250 000 (VG250), as of
  1 January, through the public WFS https://sgx.geodatenzentrum.de/wfs_vg250
  (layers vg250_pk, vg250_gem, vg250_krs, vg250_lan), by
  `tools/build_de_data.py`. The tool keeps a response cache and waits 1 s
  between requests. Licence: Datenlizenz Deutschland – Namensnennung 2.0
  (https://www.govdata.de/dl-de/by-2-0). The data files stay under it, not
  MIT. The credit is "© BKG (2026) dl-de/by-2-0 (Daten verändert),
  Datenquellen:
  https://sgx.geodatenzentrum.de/web_public/gdz/datenquellen/datenquellen_vg_nuts.pdf".

  | file | rows | SHA-256 |
  |---|---|---|
  | `de_places.csv.gz` | 12,109 | `5e806e0d92ee4b0ab1221882fb7efe1c8a62a2324e312cf029111fe71d1c4c2b` |
  | `de_outline.json.gz` | 31 rings | `0a7dbf92127a44ecdeb2311277f2f38b21e6328f4e2304db660a75bf24e35c98` |

- **Pay and right to work**: as the plan read them (minimum wage, §3 ArbZG,
  the EU Blue Card).
- **Adzuna**: its API lists `de`. Its terms are as read for ADR 0041:
  personal job search is permitted, and every advert is credited.

## Measured (2026-12-13)

**US, Canada, the UK and Ireland unchanged.** A copy of the owner's tracker
(3,628 postings) was rescored twice, with the owner's profile as it is (home
US, following CA and GB): once with the Ireland commit's code (dea1730) and
once with this branch.

| | changed |
|---|---|
| scores, reasons, pay (six columns), card keys | 0 |
| `jobs.country`, unknown to DE | 10 ("Frankfurt" 8, "Stuttgart" 1, "Düsseldorf" 1) |

The plan expected exactly those 10. With `also_countries: [CA, GB, DE]`
given in code (never written into the profile), the same 10 rows change and
no others. They are now read in the German pack and the German view: 5 gain
a pay range in euros, which was unread before, and all 10 gain the " @DE"
card mark. Before the red team's fix, the ungated rule C also moved 3
"Edmonton" rows. The 25 golden pages are byte-identical.

**On the boards** (the 168 boards cached for Ireland, which include the 27
German candidates):
- 119 distinct location strings name Germany or a German city, on 1,150
  postings. The plan's day counted 210; the boards' wording has moved.
  Main decided 98 unknown, 14 GB, 3 US ("Karlsruhe", "Kiel", "Nuremberg"),
  2 GB and IE, 1 IE and 1 GB and US. With this pack, 103 have DE among
  their codes, no string loses a code, and the 3 US strings stay US. The 13
  still unknown join towns with "or", "and", " - " or "und Umgebung", or
  say "Berlin HQ". They are in `tests/fixtures/de_locations.json`.
- Pay on the 1,123 postings with DE among their codes: 42 from the boards'
  pay fields in euros (2 GBP, 1 USD); 19 read from the text in euros, 8 of
  them a month's pay × 12; 306 have a € or "EUR" in the text. Of the 256
  with a € that is not read, 96 have a pay word within 80 characters
  before it. Read one by one, those are benefits ("Competitive salary and
  VSOP; Relocation support: up to €2,500"), allowances and budgets.
- `jsa verify` from a scratch German home: all 21 enabled boards answered
  with listings.
- **Adzuna, one live search** ("Software Engineer", Berlin, 50 km) from a
  scratch home with a made-up profile, with the keys loaded by the app's own
  loader. It returned 50 postings: 23 with pay, all linking to
  www.adzuna.de, placed in "Berlin, Germany", "Potsdam, Germany" and
  "Strausberg, Germany". No key appeared in a status line or a stored link.

**Calls:** 0 paid model calls. 1 Adzuna search. 21 board requests (`jsa
verify`). VG250 pages: 35, once each, cached.

## Left out

- Postcodes, a live basemap, education by role, TVöD/TV-L pay scales.
- The 13 location shapes above that stay unknown ("Berlin and Munich",
  "Munich - Berlin - London", "Berlin HQ", "Hamburg und Umgebung").
- "Hanover" alone is now Germany's (the plan's alias). Main decided it
  unknown, so no decision was lost, but a Hanover, NH posting written that
  way would read as German.
- "Base salary of €100-150k, with on-target earnings..." combines the
  base with the OTE range (€100,000-€300,000). The English reader does this
  in every pack; it is not changed here.
- Translating descriptions; a language key on the profile; scoring by
  language.
- The `/about-data` page still credits the US sources for a country with no
  education data (as ADR 0043 found).
- Following Germany does not run Adzuna (ADR 0041, decision 26).
