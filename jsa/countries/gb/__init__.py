"""The United Kingdom pack (ADR 0041).

Its four nations, its towns and postcode districts, and the wording, pay,
form and contact conventions a UK profile works in. Kept free of other jsa
imports, as the US and Canada packs are.

The code is GB, the ISO 3166 code, as US and CA are; "UK" is accepted
wherever a person types a code (countries.get) and means the same pack.
Measured before it was written (ADR 0041, 2026-12-08): ONS's place and
postcode data and its licence, 43 UK employers' boards, and what UK pay
text and locations look like on them.
"""

from __future__ import annotations

from pathlib import Path

CODE = "GB"
NAME = "United Kingdom"

# The four nations, by their ISO 3166-2:GB codes. Postings name the nation
# ("Edinburgh, Scotland", "London, England") or nothing; no posting measured
# named a county, so counties are not regions here (ADR 0041).
STATES = {"ENG": "England", "SCT": "Scotland", "WLS": "Wales", "NIR": "Northern Ireland"}
TERRITORIES: dict[str, str] = {}
SUBDIVISIONS = {**STATES, **TERRITORIES}
REGION_BY_NAME = {name.lower(): code for code, name in SUBDIVISIONS.items()}
REGION_BY_NAME.update({"cymru": "WLS", "alba": "SCT", "ni": "NIR"})

# --- places ---------------------------------------------------------------------
# Names a posting uses that ONS's built-up areas do not. London is one place
# in the data (ADR 0041); its districts and the City are written as London.
PLACE_ALIASES = {
    "greater london": ("London", "ENG"),
    "central london": ("London", "ENG"),
    "city of london": ("London", "ENG"),
    "london city": ("London", "ENG"),
    "shoreditch": ("London", "ENG"),
    "canary wharf": ("London", "ENG"),
    "kings cross": ("London", "ENG"),
    "king's cross": ("London", "ENG"),
    "farringdon": ("London", "ENG"),
    "old street": ("London", "ENG"),
    "brighton": ("Brighton and Hove", "ENG"),
    "hove": ("Brighton and Hove", "ENG"),
    "newcastle": ("Newcastle upon Tyne", "ENG"),
    "hull": ("Kingston upon Hull", "ENG"),
    "stoke": ("Stoke-on-Trent", "ENG"),
}
FIRST_WORD = (("st.", "saint"), ("st", "saint"))
# "Ystradgynlais" and the Gaelic names keep their letters; postings drop the
# odd accent on a Welsh name ("Caerffili"), so fold.
FOLD_ACCENTS = True
# Never cut at a hyphen: "Stoke-on-Trent" must not answer to "Stoke" by
# accident (it does by alias, on purpose) nor "Hay-on-Wye" to "Hay".
ALIAS_SPLIT = r"/"
# "Cardiff, London": two towns with a comma and no nation, 31 of the 931 UK
# postings measured (ADR 0041). Read only here (places._many).
TOWN_LISTS = True

# The country around the real text: "London, United Kingdom", "UK - London",
# and whatever a board appends after the country ("London, United Kingdom -
# Deliveroo", 72 of the 931): nothing finer than the country follows it.
_COUNTRY = r"(?:uk|u\.k\.|united kingdom|great britain|gb|gbr)"
COUNTRY_NOISE = (
    r"^" + _COUNTRY + r"\s*[-–—,:]\s*|^(?:uk|united kingdom)\s+(?=[a-z])|"
    r"\s*[-–—,]\s*" + _COUNTRY + r"(?:\s+[-–—]\s+.*)?$")

# A home given as a postcode: the full "SW1A 1AA" or just its district
# "SW1A". Only the district is ever kept or looked up (ADR 0041), as Canada
# keeps only "M5V": the data holds nothing finer.
POSTAL_CODE = r"[A-Za-z]{1,2}\d[A-Za-z\d]?(?:\s*\d[A-Za-z]{2})?"
POSTAL_COLUMN = "district"
POSTAL_AREA_ONLY = True
# A location may be a postcode district alone ("SW1A, UK"): Reed names the
# employer's postcode and no town (90 of 100 measured live, 2026-12-08), and
# the adapter keeps only its district. Read only here (places._one).
POSTCODES_IN_LOCATIONS = True


def postal_key(code: str) -> str:
    """"SW1A 1AA", "sw1a1aa" and "SW1A" all find the district SW1A. The
    inward code is always a digit and two letters, so it is the last three."""
    text = "".join((code or "").split()).upper()
    return text[:-3] if len(text) >= 5 and text[-3].isdigit() else text


# --- scoring ----------------------------------------------------------------------
IN_TEXT = "the UK"
ADJECTIVE = "UK"
REGION_WORD = "nation"
POSTAL_NAME = "postcode"
POSTAL_EXAMPLE = "a postcode like SW1A 1AA (only SW1A is kept)"
PLACE_FORM = "Town, Nation"
SCORING_REGIONS = STATES

# Checked first: a location naming the UK or a nation is home, whatever else
# it lists ("Remote (US or UK)" is open to someone in the UK). "New England"
# and "New South Wales" are not England or Wales.
_NATIONS = (r"(?<!new )\bengland\b|\bscotland\b|(?<!new south )\bwales\b|"
            r"\bnorthern ireland\b")
HOME_SIGNAL = (
    r"(\bunited kingdom\b|\bu\.?k\b\.?|\bgreat britain\b|\bbritain\b|"
    r"\bremote[ ,–-]*\(?gb\b|,\s*gbr?\s*$|" + _NATIONS + r")"
)
# Abroad from the UK: the United States (its name, states, big cities, and a
# state code after a comma, "Austin, TX"), Canada and its provinces, then the
# rest of the world as the Canada pack lists it. A state code that is also a
# word after a comma ("London, or remote": OR, IN, ME, HI, OK) is left out;
# those states are caught by name. CA is in: California and Canada are both
# abroad from here.
_US_CODES = ("al|ak|az|ar|ca|co|ct|de|dc|fl|ga|id|il|ia|ks|ky|la|md|ma|mi|mn|"
             "ms|mo|mt|ne|nv|nh|nj|nm|ny|nc|nd|oh|pa|ri|sc|sd|tn|tx|ut|vt|va|"
             "wa|wv|wi|wy")
_PROVINCE_CODES = "ab|bc|mb|nb|nl|ns|nt|nu|on|pe|qc|sk|yt"
ABROAD = (
    r"(\bremote[ ,–-]*\(?(?:us|ca|can)\b|\(us\)|\bus\s*[-–—]\s*remote\b|"
    r"\bremote (?:in|within) (?:the )?(?:us|u\.s\.)(?![\w.])|"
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
    r"ireland|dublin|cork|galway|france|paris|lyon|germany|berlin|munich|hamburg|"
    r"netherlands|amsterdam|rotterdam|the hague|spain|madrid|barcelona|"
    r"portugal|lisbon|italy|rome|milan|switzerland|zurich|geneva|austria|vienna|"
    r"belgium|brussels|ghent|sweden|stockholm|norway|oslo|denmark|copenhagen|"
    r"finland|helsinki|poland|warsaw|krakow|czech|prague|hungary|budapest|"
    r"romania|bucharest|greece|athens|turkey|istanbul|ukraine|kyiv|estonia|tallinn|"
    r"lithuania|vilnius|latvia|riga|serbia|belgrade|bulgaria|sofia|croatia|zagreb|"
    r"israel|tel aviv|uae|dubai|abu dhabi|saudi|qatar|doha|egypt|cairo|"
    r"india|bangalore|bengaluru|mumbai|delhi|hyderabad|pune|"
    r"china|beijing|shanghai|shenzhen|hong kong|taiwan|taipei|"
    r"japan|tokyo|osaka|korea|seoul|singapore|malaysia|kuala lumpur|"
    r"indonesia|jakarta|thailand|bangkok|vietnam|hanoi|philippines|manila|"
    r"australia|sydney|melbourne|new south wales|new zealand|auckland|"
    r"brazil|sao paulo|mexico|argentina|buenos aires|chile|santiago|"
    r"colombia|bogota|peru|lima|costa rica|"
    r"south africa|cape town|johannesburg|nigeria|lagos|kenya|nairobi|"
    r"middle east|apac|latam|asia)\b|"
    r",\s*(?:" + _US_CODES + "|" + _PROVINCE_CODES + r")(?![\w-]))"
)

REGION_WORDS = {
    "remote", "hybrid", "onsite", "on-site", "in office", "in-office",
    "uk", "u.k.", "gb", "united kingdom", "great britain", "britain",
    "england", "scotland", "wales", "northern ireland",
    "us", "usa", "u.s.", "emea", "apac", "latam", "europe", "americas",
    "amer", "north america", "middle east", "global", "worldwide", "anywhere",
}
TITLE_REGION_SUFFIX = r"\s*[-–—,]\s*(remote|uk|united kingdom|emea|apac|latam)\b.*$"

# --- which country a posting is in (jsa/where.py, ADR 0040 and 0041) ------------
# Read when a profile elsewhere also follows the UK. An explicit sign: the
# UK's names, a nation ("England", not "New England"), or "GB" in capitals
# ending a part ("London, GB"). "British" is not one: British Columbia.
_CODE_END = r"(?=\s*(?:$|[,);|/(–—])|\s+-|\s+or\b)"
CLAIM_SIGNAL = (
    r"(\bunited kingdom\b|\bu\.?k\b\.?|\bgreat britain\b|"
    r"[,(\-–—]\s*(?-i:GBR?)" + _CODE_END + r"|" + _NATIONS + r")"
)
# A bare town is a sign only when it is one of these large UK cities and no
# large city in the US or Canada has the name (ADR 0041). Left out on
# purpose: Birmingham (Alabama), Cambridge (Massachusetts), Bristol
# (Connecticut), Reading and York (Pennsylvania), Durham (North Carolina),
# Richmond (Virginia), Windsor, Kingston, Hamilton, Halifax and Peterborough
# (Ontario and Nova Scotia), Norwich and Derby (Connecticut), Exeter and
# Portsmouth (New Hampshire), Worcester, Northampton and Ipswich
# (Massachusetts), Lancaster (Pennsylvania), Westminster (Colorado).
# London is kept although Ontario has one: alone it is the UK's, but beside
# a Canadian place with no UK word it is Canada's (where._only_shared_cities).
LARGE_CITIES = frozenset({
    "london", "manchester", "edinburgh", "glasgow", "leeds", "liverpool",
    "sheffield", "nottingham", "leicester", "newcastle upon tyne", "coventry",
    "belfast", "cardiff", "swansea", "brighton", "southampton", "oxford",
    "aberdeen", "dundee", "milton keynes", "guildford", "bath", "bournemouth",
    "bradford", "wolverhampton", "stoke-on-trent", "sunderland", "swindon",
    "slough", "luton", "watford", "basingstoke", "cheltenham", "inverness",
    "stirling", "gateshead", "salford", "huddersfield", "middlesbrough",
    "bolton", "stockport", "preston", "blackpool", "plymouth",
})

# --- pay ----------------------------------------------------------------------
# Postings state pay in pounds: "£55,000 - £65,000 per annum", "£60k-£80k".
CURRENCY = "GBP"
CURRENCY_SYMBOL = "£"
# "per annum" and "p.a." say a figure is a year's pay, as "per year" does.
PAY_WORDS = (r"per annum", r"p\.a\.")
# A money-bag emoji heading a range is pay wording too: Monzo puts
# "💰 £42,500 - £55,000" with no pay word near it (ADR 0041).
PAY_MARKS = ("\N{MONEY BAG}",)
# A 37.5-hour week (the usual UK full-time contract), 52 weeks.
HOURS_PER_YEAR = 1950
ANNUAL_BOUNDS = (15_000, 1_000_000)
# The National Living Wage is £12.21 an hour (April 2025); apprentices and
# under-18s may be paid less, so the floor sits below it. The top is £150,
# not the US's 500: UK contract work is quoted by the day ("£450 per day"),
# and a day rate read as an hour's pay would be eight times too high. A day
# rate is neither a year's nor an hour's pay here, and is not read.
HOURLY_BOUNDS = (7, 150)
# The pay ranking's scale: the 5th and 95th percentiles of the 134 yearly
# minimums in pounds on the 43 boards' UK postings, £29,300 and £135,000
# (ADR 0041), rounded.
PAY_LOW = 30_000
PAY_HIGH = 135_000

# --- distance -------------------------------------------------------------------
# The UK measures road distance in miles, as the app does.
DISTANCE_UNIT = "mile"
DISTANCE_UNITS = "miles"
DISTANCE_SHORT = "mi"
MILES_PER_UNIT = 1.0
# Shorter than the US 40: London to Reading, a common rail commute, is 40.
DEFAULT_RADIUS = 30

# --- resumes and letters --------------------------------------------------------
# A4 paper. A month and year are written month first ("03/2024"), which a UK
# reader reads the same way.
PAPER = "a4"
NUMERIC_DATE = "{month:02d}/{year}"

# --- who holds each kind of job -----------------------------------------------
# Not built for the UK (ADR 0041): pages show no line rather than another
# country's numbers.
ROLE_EDUCATION = False

# --- the national map -----------------------------------------------------------
# Albers equal-area over the four nations. Nothing is drawn apart.
MAP_OFFSHORE: tuple = ()
MAP_PARALLELS = (50.5, 58.5)
MAP_ORIGIN = (54.0, -2.0)
MAP_MAINLAND = "the UK"
MAP_OFFSHORE_NAMES = "the islands"

# --- job sources --------------------------------------------------------------
# Job aggregators with a published developer API, read only with the owner's
# own key (ADR 0041). Employer boards belong to no country and run here too.
SOURCE_KINDS = frozenset({"adzuna", "reed"})
# An aggregator's place is written "Town, UK" (jsa/sources.py).
AGGREGATOR_SUFFIX = "UK"
# The UK's own employers: 43 confirmed boards with UK postings (ADR 0041).
SEED_COMPANIES = Path(__file__).resolve().parents[2] / "resources" / "companies_gb.yaml"

# --- forms --------------------------------------------------------------------
REMOTE_LABEL = "Remote (UK)"
# UK application forms ask about the right to work (the Home Office's
# right-to-work check), and separately about sponsorship.
AUTH_QUESTION = "Do you have the right to work in the UK?"
AUTH_EXAMPLE = "British citizen"
AUTHORIZED_KEY = "authorized_to_work_gb"

# --- contact details on a resume ----------------------------------------------
# A UK number: +44 (optionally "(0)") or a leading 0, then ten digits with
# spaces where people put them ("020 7946 0958", "+44 7700 900123").
CONTACT_PHONE = (r"(?<![\w+])(?:\+44\s?(?:\(0\)\s?)?|\(?0)"
                 r"(?:\d[\s.)-]{0,2}){9}\d(?!\d)")
CONTACT_POSTAL = r"(?<![\w/.@-])[A-Z]{1,2}\d[A-Z\d]? ?\d[A-Z]{2}(?![\w/])"
CONTACT_CITY_REGION = (
    r"\b([A-Z][A-Za-z.'-]+(?: [A-Z][A-Za-z.'-]+){0,2}), "
    r"(England|Scotland|Wales|Northern Ireland|UK|United Kingdom)\b")
CONTACT_STREET = (
    r"\b\d{1,4}[A-Za-z]? [A-Za-z0-9.' -]{2,40}? (?:Street|St|Road|Rd|Lane|Avenue|"
    r"Ave|Close|Drive|Crescent|Gardens|Terrace|Grove|Mews|Court|Place|Way)\b\.?"
    r"(?:,? (?:Flat|Apartment|Apt|Unit) ?\w+)?")
# One fictional value per pattern. 020 7946 0xxx is Ofcom's range for drama;
# ZZ99 is the code the NHS uses for "no fixed abode", not a delivery address.
CONTACT_SAMPLE = {"phone": "020 7946 0958", "postal": "ZZ99 3CZ",
                  "street": "14 Acacia Avenue", "city_region": "Swindon, England"}

# The shipped data files (ONS, tools/build_gb_data.py).
DATA = Path(__file__).resolve().parents[2] / "resources" / "data" / "gb"
PLACES_FILE = DATA / "gb_places.csv.gz"
POSTAL_FILE = DATA / "gb_postcode_districts.csv.gz"
OUTLINE_FILE = DATA / "gb_outline.json.gz"


def basemap_file(tier: str) -> Path:
    # Not built for the UK (ADR 0041): the live map shows the local view.
    return DATA / f"gb_basemap_{tier}.json.gz"
