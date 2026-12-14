"""Australia, the seventh country pack (ADR 0045).

Its six states and two territories, its towns and postal areas, and the
wording, pay, form and contact conventions an Australian profile works in.
Kept free of other jsa imports, as the other packs are.

Measured before it was written (plan 2026-12-13-country-australia, ADR
0045): the ABS's Urban Centres and Localities, Postal Areas and their
licence, Australian employers' own boards, Adzuna's Australian API, and what
Australian pay text and locations look like.
"""

from __future__ import annotations

from pathlib import Path

CODE = "AU"
NAME = "Australia"

# The six states and two territories, by their ISO 3166-2:AU codes.
STATES = {
    "NSW": "New South Wales", "VIC": "Victoria", "QLD": "Queensland",
    "WA": "Western Australia", "SA": "South Australia", "TAS": "Tasmania",
    "NT": "Northern Territory", "ACT": "Australian Capital Territory",
}
TERRITORIES: dict[str, str] = {}
SUBDIVISIONS = {**STATES, **TERRITORIES}
REGION_BY_NAME = {name.lower(): code for code, name in SUBDIVISIONS.items()}
REGION_BY_NAME.update({"vic.": "VIC", "qld.": "QLD", "tas.": "TAS"})

# --- places ---------------------------------------------------------------------
# The ABS writes the capital's centre "Canberra"; postings also say "Sydney
# CBD" or "Melbourne CBD" for the city.
PLACE_ALIASES = {
    "sydney cbd": ("Sydney", "NSW"), "melbourne cbd": ("Melbourne", "VIC"),
    "brisbane cbd": ("Brisbane", "QLD"), "adelaide cbd": ("Adelaide", "SA"),
    "perth cbd": ("Perth", "WA"),
}
FIRST_WORD = (("st.", "saint"), ("mt.", "mount"), ("mt", "mount"))
FOLD_ACCENTS = True
ALIAS_SPLIT = r"/"
# "Sydney, Brisbane, Melbourne": a list of towns with no country (7
# postings measured).
TOWN_LISTS = True

_COUNTRY = r"(?:australia|au|aus)"
# "AU - Melbourne", "AU: Sydney (45 Clarence St)", "Melbourne: (260 Burwood
# Rd)", "Sydney NSW 2000", "Sydney, Australia HQ": the country before, and a
# street address, a state code, a postcode or "HQ" after, are read past.
COUNTRY_NOISE = (
    r"^" + _COUNTRY + r"\s*[-–—,:]\s*|"
    r":?\s*\(\d[^)]*\)\s*$|"
    r"\s+HQ$|"
    r"(?:\s+(?-i:NSW|VIC|QLD|WA|SA|TAS|NT|ACT))?,?\s+\d{4}$|"
    r"(?<=\w)\s+(?-i:NSW|VIC|QLD|WA|SA|TAS|NT|ACT)$|"
    r"\s*[-–—,]\s*" + _COUNTRY + r"(?:\s+[-–—]\s+.*)?(?:\s+HQ)?$")

# Postcodes: the ABS's Postal Areas, each a 4-digit area already.
POSTAL_CODE = r"\d{4}"
POSTAL_COLUMN = "code"
POSTAL_AREA_ONLY = False


def postal_key(code: str) -> str:
    return "".join((code or "").split())


# --- scoring ----------------------------------------------------------------------
IN_TEXT = "Australia"
ADJECTIVE = "Australian"
REGION_WORD = "state"
POSTAL_NAME = "postcode"
POSTAL_EXAMPLE = "a postcode like 2000"
PLACE_FORM = "Town, ST"
SCORING_REGIONS = STATES

# The states whose full names are no other country's place. Not "Victoria"
# (Victoria, British Columbia).
_STATE_WORDS = (r"new south wales|queensland|western australia|south australia|tasmania|"
                r"northern territory|australian capital territory")
# "AU - Sydney", "AU: Brisbane (243 Edward St)": the code in capitals heading
# the location (66 measured postings).
_AUSTRALIA = (r"\baustralian?\b|\b(?:" + _STATE_WORDS + r")\b|"
              r"(?:^|[;|]\s*)(?-i:AU)\s*[-–—:]|"
              # "Parramatta, NSW": a state code no other country uses, in
              # capitals after a comma. Not WA, SA or NT (ADR 0045).
              r",\s*(?-i:NSW|VIC|QLD|TAS|ACT)\b")
HOME_SIGNAL = r"(" + _AUSTRALIA + r"|\bremote[ ,–-]*\(?au\b)"
# Abroad from Australia: the US, Canada, the UK, Ireland, Germany, the
# Netherlands, New Zealand and the rest of the named world. APAC and ANZ are
# not abroad. Washington's ", WA" and Canada's ", NT" are not listed: they
# are Western Australia's and the Northern Territory's here (ADR 0045).
_US_CODES = ("al|ak|az|ar|ca|co|ct|dc|fl|ga|id|il|ia|ks|ky|la|md|ma|mi|mn|"
             "ms|mo|mt|ne|nv|nh|nj|nm|ny|nc|nd|oh|pa|ri|sc|sd|tn|tx|ut|vt|va|"
             "wv|wi|wy|de")
_PROVINCE_CODES = "ab|bc|mb|nb|nl|ns|nu|on|pe|qc|sk|yt"
ABROAD = (
    r"(\bremote[ ,–-]*\(?(?:us|ca|can|uk|gb|ie|de|nl|nz)\b|\(us\)|\bus\s*[-–—]\s*remote\b|"
    r"\bremote (?:in|within) (?:the )?(?:us|u\.s\.|uk)(?![\w.])|"
    r"\b(united states|usa|u\.s\.a?\.?|us only|us[- ]remote|"
    r"alabama|alaska|arizona|arkansas|california|colorado|connecticut|delaware|"
    r"florida|georgia|hawaii|idaho|illinois|indiana|iowa|kansas|kentucky|"
    r"louisiana|maine|maryland|massachusetts|michigan|minnesota|mississippi|"
    r"missouri|montana|nebraska|nevada|new hampshire|new jersey|new mexico|"
    r"new york|north carolina|north dakota|ohio|oklahoma|oregon|pennsylvania|"
    r"rhode island|south carolina|south dakota|tennessee|texas|utah|vermont|"
    r"virginia|washington|west virginia|wisconsin|wyoming|"
    r"nyc|san francisco|seattle|boston|chicago|austin|los angeles|denver|"
    r"atlanta|miami|dallas|houston|san diego|san jose|palo alto|mountain view|"
    r"sunnyvale|new england|"
    r"canada|toronto|vancouver|montreal|ottawa|calgary|edmonton|waterloo|"
    r"alberta|british columbia|manitoba|new brunswick|newfoundland|nova scotia|"
    r"ontario|quebec|saskatchewan|"
    r"u\.?k|united kingdom|great britain|britain|england|scotland|wales|"
    r"northern ireland|belfast|london|manchester|edinburgh|glasgow|birmingham|"
    r"leeds|bristol|cambridge|oxford|ireland|dublin|cork|galway|"
    r"france|paris|lyon|netherlands|amsterdam|rotterdam|the hague|germany|berlin|munich|"
    r"hamburg|frankfurt|spain|madrid|"
    r"barcelona|portugal|lisbon|italy|rome|milan|switzerland|zurich|zürich|geneva|"
    r"basel|austria|österreich|vienna|wien|graz|"
    r"belgium|brussels|ghent|sweden|stockholm|norway|oslo|denmark|copenhagen|"
    r"finland|helsinki|poland|warsaw|krakow|czech|prague|hungary|budapest|"
    r"romania|bucharest|greece|athens|turkey|istanbul|ukraine|kyiv|estonia|tallinn|"
    r"lithuania|vilnius|latvia|riga|serbia|belgrade|bulgaria|sofia|croatia|zagreb|"
    r"israel|tel aviv|uae|dubai|abu dhabi|saudi|qatar|doha|egypt|cairo|"
    r"india|bangalore|bengaluru|mumbai|delhi|hyderabad|pune|"
    r"china|beijing|shanghai|shenzhen|hong kong|taiwan|taipei|"
    r"japan|tokyo|osaka|korea|seoul|singapore|malaysia|kuala lumpur|"
    r"indonesia|jakarta|thailand|bangkok|vietnam|hanoi|philippines|manila|"
    r"new zealand|auckland|wellington|christchurch|"
    r"brazil|sao paulo|mexico|argentina|buenos aires|chile|santiago|"
    r"colombia|bogota|peru|lima|costa rica|"
    r"south africa|cape town|johannesburg|nigeria|lagos|kenya|nairobi|"
    r"middle east|latam)\b|"
    r",\s*(?:" + _US_CODES + "|" + _PROVINCE_CODES + r")(?![\w-]))"
)

REGION_WORDS = {
    "remote", "hybrid", "onsite", "on-site", "in office", "in-office",
    "australia", "au", "aus", "apac", "anz", "asia pacific", "oceania",
    "uk", "us", "usa", "u.s.", "emea", "latam", "global", "worldwide", "anywhere",
}
TITLE_REGION_SUFFIX = r"\s*[-–—,]\s*(remote|australia|anz|apac)\b.*$"

# --- which country a posting is in (jsa/where.py, ADR 0040 and 0045) ------------
CLAIM_SIGNAL = r"(" + _AUSTRALIA + r")"
# "Victoria" needs other Australian evidence: Canada has a large Victoria.
CLAIM_REGION_NAMES = True
# "Parramatta, NSW", "Perth, WA", "Sydney, AU": an Australian town and its
# state or the country code. Never a state code alone (256 locations in
# the owner's tracker contain ", WA", every one in Washington). The tie guard leaves a town
# both have under one code as main decided it ("Esperance, WA").
CLAIM_TOWN_CODES = frozenset({"AU", "NSW", "VIC", "QLD", "WA", "SA", "TAS", "NT", "ACT"})
# Rule C (where._only_their_towns), as for Germany.
CLAIM_OVER_BARE_TOWNS = True
# "Sydney, Brisbane, Melbourne": a comma list of Australian towns with a
# large city among them (the Netherlands' rule).
CLAIM_TOWN_LISTS = True
CLAIM_TOWN_LIST_PLACES = True
# Rule D (where._only_their_region): "Victoria" beside an Australian sign
# is the state, not Canada's city, unless the location names Canada too.
CLAIM_REGION_OVER_CITIES = True
CLAIM_WEAK_SIGNAL = r"\bremote\s*[-–—,:(]\s*(?-i:AU)\b"
# A bare town is a sign only when it is one of the 40 largest Urban Centres
# and Localities by area and, measured on main before this pack, no pack
# decided it alone, no other pack lists it as a large city or an alias, and
# no other pack has a place of that name (ADR 0045). Left out for that:
# Brisbane, Perth, Pine Creek and Mackay (main reads them as the US's),
# Newcastle (the UK's), Bunbury, Gladstone and Launceston (other packs have
# places of those names), Albany (New York's capital) and Central Coast
# (California's). Melbourne stays (pinned by the plan): Canada has a small
# Melbourne, but main decides "Melbourne" no one's.
_LARGE = (
    "melbourne", "sydney", "adelaide", "gold coast", "ali curung", "canberra",
    "sunshine coast", "townsville", "darwin", "hobart", "wollongong",
    "woorabinda", "cairns", "geelong", "bendigo", "timber creek", "yarralin", "dalby",
    "ballarat", "maitland", "toowoomba", "karratha", "port hedland", "bundaberg",
    "saibai island", "yulara", "badu island", "rockhampton", "hervey bay", "dubbo",
)
LARGE_CITIES = frozenset(_LARGE)

# --- pay ----------------------------------------------------------------------
# Australian dollars in the English number format. A bare "$" on a posting
# read in Australia is AUD; an explicit "USD" stays USD (ADR 0040's rule).
CURRENCY = "AUD"
CURRENCY_SYMBOL = "$"
# "+ super" and "plus super": the figure is base pay, super on top.
PAY_WORDS = (r"per annum", r"p\.a\.", r"\+\s?super(?:annuation)?",
             r"plus super(?:annuation)?", r"package")
# A figure "incl. super" is kept as stated and says so (ADR 0045,
# decision 16): 0 measured postings use the shape, so nothing is converted.
INCLUDES_WORDS = (r"inc\.?\s+super", r"incl\.?\s+super", r"including super",
                  r"inclusive of super", r"package incl")
INCLUDES_NOTE = " (includes super)"
# 38 hours a week, the National Employment Standards' maximum.
HOURS_PER_YEAR = 1976
ANNUAL_BOUNDS = (30_000, 1_000_000)
# The minimum wage is $26.44 an hour (2026); $20 leaves room for junior
# rates. The top keeps a $900 day rate from reading as an hour.
HOURLY_BOUNDS = (20, 200)
PAY_LOW = 70_000
PAY_HIGH = 200_000

# --- distance -------------------------------------------------------------------
DISTANCE_UNIT = "km"
DISTANCE_UNITS = "km"
DISTANCE_SHORT = "km"
MILES_PER_UNIT = 0.621371192237334
DEFAULT_RADIUS = 50

# --- resumes and letters --------------------------------------------------------
PAPER = "a4"
NUMERIC_DATE = "{month:02d}/{year}"

# --- who holds each kind of job -----------------------------------------------
ROLE_EDUCATION = False

# --- the national map -----------------------------------------------------------
# Australian Albers (EPSG:3577): parallels 18° S and 36° S, origin 0°, 132° E.
MAP_OFFSHORE: tuple = ()
MAP_PARALLELS = (-18.0, -36.0)
MAP_ORIGIN = (0.0, 132.0)
MAP_MAINLAND = "Australia"
MAP_OFFSHORE_NAMES = "the islands"

# --- job sources --------------------------------------------------------------
SOURCE_KINDS = frozenset({"adzuna_au"})
AGGREGATOR_SUFFIX = "Australia"
SEED_COMPANIES = Path(__file__).resolve().parents[2] / "resources" / "companies_au.yaml"

# --- forms --------------------------------------------------------------------
REMOTE_LABEL = "Remote (Australia)"
AUTH_QUESTION = "Do you have the right to work in Australia?"
AUTH_EXAMPLE = "Australian citizen, permanent resident, or a visa with work rights"
AUTHORIZED_KEY = "authorized_to_work_au"

# --- contact details on a resume ----------------------------------------------
# Samples use ACMA's fictional ranges (0491 570 xxx, 02 5550 xxxx).
# An Australian number: +61 (optionally "(0)") or a leading 0, then nine
# digits ("0491 570 156", "0491.570.156", "(02) 5550 1234", "+61 412 555
# 014"). Not a date.
CONTACT_PHONE = (r"(?<![\w+/.])(?<!\d-)(?:(?:\+61|0061|\(\+61\))[\s.-]?(?:\(0\)\s?)?|\(?0)"
                 r"\d(?:\s?[\s).-]{0,2}\s?\d){8}(?![\d/]|\.\d|-\d)")
# A postcode after its state: "NSW 2000". The town before it is
# CONTACT_CITY_REGION's.
CONTACT_POSTAL = r"\b(?:NSW|VIC|Vic\.?|QLD|Qld\.?|WA|SA|TAS|Tas\.?|NT|ACT)\s+\d{4}\b"
CONTACT_CITY_REGION = (
    r"\b([A-Z][\w.'-]+(?: [A-Z][\w.'-]+){0,2}),? "
    # SA, WA and NT only with a postcode or "Australia" after them: "QA
    # Lead, SA Health" is a job, not a town (QA, 2026-12-14).
    r"(Australia|NSW|VIC|Vic\.?|QLD|Qld\.?|TAS|Tas\.?|ACT|New South Wales|Victoria|"
    r"Queensland|Western Australia|South Australia|Tasmania|Northern Territory|"
    r"Australian Capital Territory|(?:WA|SA|NT)(?=,?\s+(?:\d{4}|Australia)\b))(?!\w)"
    # "Exampleton NSW 2999": the postcode goes with the town and state, so
    # replacing the longer match leaves no digits behind.
    r"(?:,?\s+\d{4}\b)?")
CONTACT_STREET = (
    r"\b\d{1,5}[A-Za-z]?(?:/\d{1,5})? [A-Z][\w'-]+(?: [A-Z][\w'-]+){0,2} "
    r"(?:St|Street|Rd|Road|Ave|Avenue|Pde|Parade|Dr|Drive|Ln|Lane|Ct|Court|Pl|Place|"
    r"Tce|Terrace|Hwy|Highway|Cres|Crescent|Blvd|Way|Cl|Close)\b\.?")
CONTACT_SAMPLE = {"phone": "0491 570 156", "postal": "NSW 2999",
                  "street": "12 Example St", "city_region": "Exampleton, NSW"}

# The shipped data files (ABS, tools/build_au_data.py).
DATA = Path(__file__).resolve().parents[2] / "resources" / "data" / "au"
PLACES_FILE = DATA / "au_places.csv.gz"
POSTAL_FILE = DATA / "au_postcodes.csv.gz"
OUTLINE_FILE = DATA / "au_outline.json.gz"


def basemap_file(tier: str) -> Path:
    # Not built for Australia (ADR 0045): the live map shows the local view.
    return DATA / f"au_basemap_{tier}.json.gz"
