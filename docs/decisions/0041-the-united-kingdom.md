# ADR 0041 — The United Kingdom, the third country pack

Status: accepted 2026-12-08: the owner reviewed it and chose to keep it;
built on branch `uk-pack`, merged into main as 4cc4bf9
Date: 2026-12-08
Relates to: ADR 0036 (country packs), ADR 0037 (Canada, the pattern this
follows), ADR 0040 (following a second country), ADR 0020 (postings the tool
may not read), ADR 0006 (pay), ADR 0014 (distance).

The UK works as Canada does: a profile's home (`country: GB`), or a second
country a US or Canadian profile follows (`also_countries: [GB]`). Everything
the tool assumes about the UK is in `jsa/countries/gb/`; the code outside it
learned three generic things (below), each measured not to move a US or
Canadian result.

The decisions were the lead engineer's, made without the owner, as the brief
asked; each is listed with its reason so the owner can overturn any of them.
On 2026-12-08, after a review that passed on the code, the owner said in
chat to keep the pack as merged.

## Decisions

### Code and naming

1. **`GB`, with `UK` accepted.** ISO 3166 says GB, and postings and the
   Greenhouse/Lever/Ashby location fields write both. `countries.canonical()`
   maps UK to GB wherever a code is read (profile `country`,
   `also_countries`, `jsa verify --country`, the Matches `?country=`), so a
   profile may say either. Stored codes are always GB.
2. **The work-authorization key is `authorized_to_work_gb`**, and the
   question is "Do you have the right to work in the UK?" (the Home Office's
   wording, "right to work"). As in Canada, nothing assumes the answer.
3. **Pages stay in English; place names in Welsh and Gaelic are read**
   (where ONS gives an area a Welsh or Gaelic name, as Caerdydd and Abertawe,
   it is in the data as a name of its own, at the same coordinates).

### Places

4. **Source: ONS Open Geography** (Office for National Statistics, Open
   Government Licence v3), read through its public ArcGIS REST services by
   `tools/build_gb_data.py`, which caches every response, waits a second
   between requests, and prints each file's row count and SHA-256:
   - towns: Built-Up Areas 2022 (England, Wales, Scotland; 8,545 read), with
     each area's Welsh and Gaelic names;
   - postcode districts: ONS Postcode Directory, November 2025, grouped on
     the server by district (the outward code), live postcodes only;
   - the outline: Countries, December 2024, generalised boundaries.

   | file | rows | SHA-256 |
   |---|---|---|
   | `gb_places.csv.gz` | 8,053 | `7a61856254b3c0f9a98039b24f978da8ce6e0ab2795a98aa2922ebce6a415be1` |
   | `gb_postcode_districts.csv.gz` | 2,864 | `e50ad0f50c7001785d295068ce40154208350fd23f4b10669c231701c96f6922` |
   | `gb_outline.json.gz` | 54 rings | `cf87780e391d500e9bcc62ba399365c4e67ddd10d6a200df1dd750f529937e45` |

5. **Postcode districts only** ("SW1A", "M1", "EH8"), as Canada keeps three
   characters: a full postcode can be one building. A home postcode typed in
   full is cut to its district before it is stored, and a full postcode in a
   posting is read as its district.
6. **No Northern Ireland postcodes.** ONS's licence page says BT postcodes
   are licensed by Land & Property Services and need an LPS licence beyond
   internal business use, which a public repo is not. Built-Up Areas do not
   cover Northern Ireland either, so **Belfast is its one town**, placed at
   its council's centre point from the Local Authority Districts layer. A
   Belfast posting is placed; "BT1" is not.
7. **London is added by hand.** It is not a 2022 Built-Up Area (it is split
   into its boroughs), so it is placed at the centre of district WC2N
   (Charing Cross, the traditional centre of London). Shoreditch, Canary
   Wharf, King's Cross, Farringdon, Old Street and "the City" are read as
   London.
8. **A name shared by two towns in one nation is kept only for the clearly
   larger one** (at least 4 times the area of the next), otherwise dropped:
   a bare "Newport" could be Wales's city or a Shropshire town. 249 names
   were dropped. Cross-border areas (code K08) count as England, so
   "Chester" is one town.
9. **Town lists in one string** ("London, Manchester, Leeds"), common on UK
   boards, are read as several places when every part is a known town and
   none is a nation. Only the UK pack turns this on (`TOWN_LISTS`).
10. **A bare town claims the UK only if it is one of 44 large UK cities**
    (`LARGE_CITIES`). The 21 whose name is also a large US or Canadian city
    are left out and named in the comment above it (Birmingham, Cambridge,
    Bristol, Reading, York and others): "Cambridge, MA" stays US and
    "Cambridge" alone stays undecided. London is kept, though Ontario has
    one: alone it is the UK's, but beside a Canadian place and no UK word
    ("Toronto; London") it is Canada's, as it was before this pack.
11. **EMEA and Europe are not "abroad"** for a UK profile: a UK candidate
    can usually take a job advertised for EMEA. The US, Canada and the
    rest of the named world are.

### Pay

12. **GBP and £.** `salary._patterns` already took the symbol and currency
    from the pack. The UK adds two cues: "per annum"/"p.a." after a figure,
    and the money-bag emoji before one (Monzo writes pay that way). Both are
    pack settings (`PAY_WORDS`, `PAY_MARKS`); the US and Canada set none.
13. **A generic fix**, found on UK boards: "£27,700 base" was read as £27.7
    billion (the "b" of "base" taken as a suffix). A "b" followed by a lowercase
    letter is now a word, not billions; k and m read as before, so
    "$95kUSD" and "$90kpa" still do (a first version blocked any letter,
    and the red-team found it lost those). One shape changes in every
    country, for the better: "$85,000 base plus bonus" was read as no pay
    (85,000 billions, out of bounds) and is now $85,000. The tracker copy
    had none of it. Measured on the tracker copy: no US or
    Canadian posting changed.
14. **Bounds:** a year's pay is £15,000 to £1,000,000; an hour's £7 to
    £150. The hourly top is lower than the US's $500 because UK contract
    work is quoted by the day, and a £450 day rate read as hourly would be
    eight times too high. A day rate is not read at all. 1,950 working hours
    a year (37.5 a week).
15. **The salary band shown is £30,000 to £135,000**, the 5th and 95th
    percentiles of 134 yearly minimums on the UK boards (£29,300 and
    £135,000), rounded.

### Everything else in the pack

16. **Miles, 30 by default.** The UK signs roads in miles; 30 miles is a
    commute radius in UK terms (London's is a long one).
17. **A4 paper, dates written 03/2025** in a resume's numeric style.
18. **The map:** the outline is drawn on the national map with an Albers
    projection, standard parallels 50.5° and 58.5° N, centred 54° N, 2° W.
    **No live basemap and no education-by-role data** yet: both are large
    builds, and the pack works without them (the map draws the outline
    only; job pages omit the education line). Listed under "left out".
19. **Contact lines on a resume** read UK shapes: +44 or 0 and ten digits,
    an uppercase postcode, "Town, England/Scotland/Wales/Northern Ireland".

### Employers

20. **43 employers' own boards** (`companies_gb.yaml`): about 100
    UK-headquartered or UK-office employers were tried on Greenhouse, Lever
    and Ashby (302 requests, no errors). Four guessed tokens turned out to
    be someone else's board and are not listed; the 43 left answered with
    UK postings (931 that day), each checked to be the employer's own.

### Two job aggregators, through their own APIs

The coordinator allowed the official developer APIs of Reed and Adzuna, and
nothing else of theirs: no web page of either is ever read. LinkedIn,
Indeed, Glassdoor, Totaljobs, Find a job and the rest stay out (ADR 0020).

21. **Terms, read 2026-12-08.**
    - *Adzuna* (developer.adzuna.com terms): use for a personal job search
      is permitted; the free tier is for evaluation and its limits are in
      the account, none published. Every advert shown must be labelled
      "Adzuna", at least 116×23 pixels, linked to adzuna.co.uk. Adzuna's
      salary estimates ("Jobsworth") need a label of their own; the tool
      avoids that by never reading a predicted salary. On termination the
      data is to be deleted.
    - *Reed* (reed.co.uk/developers): no terms beyond the documentation.
      Basic auth with the key as the user name and an empty password; at
      most 100 results a request; a salary the employer hid is not returned.
      No rate limit is published.
    Neither forbids this use, so both are in.
22. **Keys only in `.env`**: `ADZUNA_APP_ID`, `ADZUNA_APP_KEY`,
    `REED_API_KEY`. Empty means the source is skipped with one line,
    "skipped (no ...)"; the run never fails for it. Keys are never logged:
    an error reports the exception's type and the HTTP status only, and
    Adzuna's links, which carry the app id as a tracking parameter
    (`utm_source`, found live), are stored without it.
23. **Few requests.** Each run asks about the profile's own towns (remote
    entries skipped) and target titles, at most 8 requests per aggregator.
    A 429 stops that aggregator for the run: what earlier searches
    returned is stored, and the limit counts toward the feed's back-off as
    a Workday limit met partway does. A 429 on the first request is a
    failure, as for any feed. A profile with no towns (only remote) or no
    titles skips them, not fails.
    Reed is asked for postings by direct employers only, so agencies'
    re-posts stay out.
24. **Repeats against employers' boards.** Aggregators are listed last in
    `companies_gb.yaml`, so a run reads the employers' boards first. An
    aggregator posting is matched to a known employer by name, with legal
    words dropped ("Monzo Bank Ltd" is Monzo), and is not stored when that
    employer already has the same title in the same first place, or within
    5 miles of it (Reed's "EC2A" is the board's "London"). Only trailing
    legal words are dropped, so "UK Power Networks" keeps its "UK". Two copies
    that do get stored (the aggregator's first, an earlier run) still fold
    into one card, because the card key is company and title (ADR 0017).
    **An aggregator never closes a posting by leaving it out**: its answer
    is the newest few for a search, so a posting missing from it has aged
    off the page; and a run skipped for want of a key answered nothing.
25. **Credit wherever a listing shows**: Matches and Turbo cards (new ones
    and your own applications listed among them), the job page, Pipeline
    (live and closed), Today (newest matches, next to apply to, gone quiet),
    Companies, the daily banner, `jsa daily` and `jsa matches` name the
    aggregator and link its site. One template macro draws it, so the
    116×23 minimum is in one place. Reed is
    credited the same way, though it does not ask.
26. **Only for a UK home.** The aggregators are asked about the profile's
    own towns, which a US profile following the UK does not have; for that
    profile they are skipped as "another country", and it reads the UK's
    43 boards (ADR 0040). `jsa verify --country GB` from such a profile skips
    them too, rather than search the UK for its US towns.
27. **Reed's locations are postcodes.** Measured live: 90 of 100 Reed
    postings name the employer's full postcode and no town. The adapter
    keeps only the district ("SW1A1AA" becomes "SW1A"), and the UK pack
    places a district standing alone as a location (`POSTCODES_IN_LOCATIONS`,
    UK only).

### How the owner gets each key

- [ ] Adzuna: sign up at https://developer.adzuna.com/signup (free). On the
      dashboard, copy the Application ID into `ADZUNA_APP_ID` and the
      Application Key into `ADZUNA_APP_KEY` in `.env`.
- [ ] Reed: sign up at https://www.reed.co.uk/developers/jobseeker (free).
      The key arrives by email; put it in `REED_API_KEY` in `.env`.
- [ ] Run `jsa discover`: each source shows a count, or "skipped (no ...)".

## Measured

**US and Canada unchanged.** A copy of the owner's tracker (3,121
postings) was rescored with the code before this branch and with it:

| | changed |
|---|---|
| scores, reasons, pay (five columns), card keys | 0 |
| `jobs.country` | 8 |

The 8: five postings with no country before are now GB (two in Cambridge,
England, and one each in Leeds, Glasgow and Belfast), and three that named
London beside Canadian and US cities went from "CA US" to "CA GB US". No US
or Canadian posting lost its country. With `also_countries: [CA, GB]` on
the same copy, 5 postings move into the UK view (3 scores, 5 reasons, 5 card
keys), as ADR 0040 intends.

**On the UK boards** (1,790 postings, 891 decided UK):
- placed 804; 72 name only the country ("United Kingdom", "UK"), 15 are
  remote only;
- pay found in 139 (134 in GBP), 99 before the two pay fixes above; 5 that
  state pay are still missed (an allowance, two commission figures, a typo).

**Live, on a scratch home with a UK profile (one town, two titles),
2026-12-08:** before the run, one request each: Adzuna 50 postings (all with
employer, link and date; 22 with pay; 49 placed), Reed 100 (86 with pay;
10 placed, which led to the postcode handling above). Then one discovery
with every fix in, over the 43 boards and both aggregators: 285 postings
kept, 260 placed in the UK; Adzuna 88 fetched, 16 kept; Reed 187 fetched,
14 kept; 0 aggregator postings stored at an employer a board already
listed. No key appeared in any status line, log or file of the scratch home
(an earlier run had found the Adzuna app id inside stored links, which is
why they are now stripped).

**Calls:** 0 paid model calls. Live aggregator requests in all: Adzuna 5,
Reed 5 (two scratch discoveries of two searches each, and one probe each).

## Left out

- A live basemap for the UK, and the education of people in each role.
- Northern Ireland postcodes (licence) and towns other than Belfast.
- Day rates; Adzuna's predicted salaries.
- The aggregators for a profile that only follows the UK.
- Whether an Adzuna link still opens without its `utm_source`
  parameter was not checked live: that would mean opening Adzuna's web page,
  which this build does not do. It is an analytics parameter.

## Reviews

The red-team and the reviewer read the change on 2026-12-08. Fixed from
them: the credit missing on applications listed on Matches and on closed
Pipeline cards (and Companies and Today); the suffix fix losing "$95kUSD"
shapes; "Toronto; London" newly claimed for the UK; a 429 dropping what came
before it; a profile with no towns failing the run; postings closed when a
search no longer listed them; Reed's postcode copies not matched to a
board's town; legal words dropped anywhere in a name; `jsa verify` searching
another country's aggregators; the scanner not knowing the three key names;
and counts in this record that did not add up.

## Note, 2026-12-13 (Germany)

Adzuna's adapter now serves more than one country (ADR 0044, decision 25).
`ADZUNA_COUNTRY` maps a kind to its country: `adzuna` is still the UK, with
the same URL, credit, location suffix ("UK", now the pack's
`AGGREGATOR_SUFFIX`) and stored kind, and `adzuna_de` is Germany. Every
rule above holds for both; `tests/test_uk_aggregators.py` passes unchanged.
