"""Ireland, the fourth country pack (ADR 0042).

Its 26 counties, its towns, and the wording, pay, form and contact
conventions an Irish profile works in. Kept free of other jsa imports, as
the other packs are. Northern Ireland is not here: it stays in the UK pack.

Measured before it was written (plan 2026-12-13-country-ireland, ADR 0042):
the CSO's urban areas and their licence, Irish employers' own boards, and
what Irish pay text and locations look like on them.
"""

from __future__ import annotations

from pathlib import Path

CODE = "IE"
NAME = "Ireland"

# The 26 counties, by their ISO 3166-2:IE codes. Postings name a county
# rarely ("Dublin, Dublin, Ireland") and a province never, so provinces are
# not regions here (ADR 0042).
STATES = {
    "CW": "Carlow", "CN": "Cavan", "CE": "Clare", "CO": "Cork", "DL": "Donegal",
    "D": "Dublin", "G": "Galway", "KY": "Kerry", "KE": "Kildare", "KK": "Kilkenny",
    "LS": "Laois", "LM": "Leitrim", "LK": "Limerick", "LD": "Longford", "LH": "Louth",
    "MO": "Mayo", "MH": "Meath", "MN": "Monaghan", "OY": "Offaly", "RN": "Roscommon",
    "SO": "Sligo", "TA": "Tipperary", "WD": "Waterford", "WH": "Westmeath",
    "WX": "Wexford", "WW": "Wicklow",
}
TERRITORIES: dict[str, str] = {}
SUBDIVISIONS = {**STATES, **TERRITORIES}
# A county is written bare, or with "County" or "Co." before it.
REGION_BY_NAME = {name.lower(): code for code, name in SUBDIVISIONS.items()}
for _code, _name in SUBDIVISIONS.items():
    for _prefix in ("county ", "co. ", "co "):
        REGION_BY_NAME[_prefix + _name.lower()] = _code

# --- places ---------------------------------------------------------------------
# Nineteen counties share their name with their county town. A bare
# "Galway" is the city, not the county (places.resolve reads an alias before
# refusing a region's name), and "Galway, Galway" is still read as both.
_COUNTY_TOWNS = ("carlow", "cavan", "cork", "donegal", "dublin", "galway", "kildare",
                 "kilkenny", "leitrim", "limerick", "longford", "louth", "monaghan",
                 "roscommon", "sligo", "tipperary", "waterford", "wexford", "wicklow")
PLACE_ALIASES = {name: (name.title(), REGION_BY_NAME[name]) for name in _COUNTY_TOWNS}
# Dublin's postal districts ("Dublin 2", "Dublin 6W", "D02") and the parts of
# the city postings name, which the CSO counts inside "Dublin city and
# suburbs".
_DISTRICTS = [str(n) for n in range(1, 19)] + ["20", "22", "24", "6w"]
PLACE_ALIASES.update({f"dublin {d}": ("Dublin", "D") for d in _DISTRICTS})
PLACE_ALIASES.update({f"d{int(d):02d}" if d.isdigit() else "d6w": ("Dublin", "D")
                      for d in _DISTRICTS})
PLACE_ALIASES.update({
    "dublin city": ("Dublin", "D"), "county dublin": ("Dublin", "D"),
    "dun laoghaire": ("Dublin", "D"), "dún laoghaire": ("Dublin", "D"),
    "sandyford": ("Dublin", "D"),
    "ballsbridge": ("Dublin", "D"), "blanchardstown": ("Dublin", "D"),
    "tallaght": ("Dublin", "D"), "leopardstown": ("Dublin", "D"),
    "cherrywood": ("Dublin", "D"), "citywest": ("Dublin", "D"),
    "grand canal dock": ("Dublin", "D"), "cork city": ("Cork", "CO"),
    "galway city": ("Galway", "G"), "limerick city": ("Limerick", "LK"),
    "dingle": ("Dingle-Daingean Uí Chúis", "KY"),
})
FIRST_WORD: tuple = ()
# The CSO writes Irish names with their fadas ("An Spidéal"); postings may not.
FOLD_ACCENTS = True
# Never cut at a hyphen: "Greystones-Delgany" is one urban area.
ALIAS_SPLIT = r"/"

# The country around the real text: "Dublin, Ireland", "Ireland - Dublin",
# "Cork, IE". "Northern Ireland" is not it: no separator before "Ireland".
_COUNTRY = r"(?:ireland|republic of ireland|eire|éire|ie|irl)"
COUNTRY_NOISE = (
    r"^" + _COUNTRY + r"\s*[-–—,:]\s*|"
    r"\s*[-–—,]\s*" + _COUNTRY + r"(?:\s+[-–—]\s+.*)?$")

# No postal codes are shipped: Eircode's database is licensed, not open
# (ADR 0042). A home is a town. The pattern still recognises an Eircode, so
# one typed as a home finds nothing rather than being read as a town.
POSTAL_CODE = r"(?:[A-Za-z]\d{2}|[Dd]6[Ww])\s?[A-Za-z\d]{4}"
POSTAL_COLUMN = "code"
POSTAL_AREA_ONLY = False


def postal_key(code: str) -> str:
    return "".join((code or "").split()).upper()


# --- scoring ----------------------------------------------------------------------
IN_TEXT = "Ireland"
ADJECTIVE = "Irish"
REGION_WORD = "county"
POSTAL_NAME = "Eircode"
POSTAL_EXAMPLE = "a town like Galway (Eircodes are not looked up)"
PLACE_FORM = "Town, County"
SCORING_REGIONS = STATES

# Checked first: a location naming Ireland is home, whatever else it lists
# ("UK & Ireland" is open to someone in Ireland). Northern Ireland is not.
# "N. Ireland", "N Ireland" and "Northern-Ireland" are Northern Ireland too.
_IRELAND = (r"(?<!northern )(?<!northern-)(?<!\bn\. )(?<!\bn )(?<!\bn\.)\bireland\b|"
            r"\beire\b|\birish\b")
HOME_SIGNAL = (
    r"(" + _IRELAND + r"|\bremote[ ,–-]*\(?ie\b|,\s*ie\s*$|,\s*irl\s*$)"
)
# Abroad from Ireland: the United States, Canada, the UK with Northern
# Ireland, and the rest of the named world as the UK pack lists it. EMEA,
# Europe and the EU are not abroad: an Irish resident can usually take a job
# advertised for them (ADR 0042, as ADR 0041 decided for the UK).
_US_CODES = ("al|ak|az|ar|ca|co|ct|de|dc|fl|ga|id|il|ia|ks|ky|la|md|ma|mi|mn|"
             "ms|mo|mt|ne|nv|nh|nj|nm|ny|nc|nd|oh|pa|ri|sc|sd|tn|tx|ut|vt|va|"
             "wa|wv|wi|wy")
_PROVINCE_CODES = "ab|bc|mb|nb|nl|ns|nt|nu|on|pe|qc|sk|yt"
ABROAD = (
    r"(\bremote[ ,–-]*\(?(?:us|ca|can|uk|gb)\b|\(us\)|\bus\s*[-–—]\s*remote\b|"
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
    r"leeds|bristol|cambridge|oxford|"
    r"france|paris|lyon|germany|berlin|munich|hamburg|"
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
    "ireland", "ie", "irl", "eire", "republic of ireland",
    "uk", "us", "usa", "u.s.", "emea", "apac", "latam", "europe", "eu", "americas",
    "amer", "north america", "middle east", "global", "worldwide", "anywhere",
}
TITLE_REGION_SUFFIX = r"\s*[-–—,]\s*(remote|ireland|emea|apac|latam)\b.*$"

# --- which country a posting is in (jsa/where.py, ADR 0040 and 0042) ------------
# An explicit sign: Ireland's names ("Ireland", not "Northern Ireland").
CLAIM_SIGNAL = r"(" + _IRELAND + r")"
# "Dublin, IE": a town of Ireland's followed by its code (where._claims, ADR
# 0042). Only the country code: Ireland's county codes are also US states'
# (CO, KY, MO, MN), and no measured posting writes a county code.
CLAIM_TOWN_CODES = frozenset({"IE"})
# A bare town is a sign only when it is one of the 25 largest urban areas
# (by area) and, measured on main before this pack, no pack decided it alone
# (ADR 0042, plan step 4). Left out for that: Galway, Dundalk, Sligo,
# Kilkenny and Bray, which the US pack claims through towns of its own. None
# is in another pack's LARGE_CITIES or PLACE_ALIASES. Dublin's postal
# districts ("Dublin 2", "D02") are signs too: no other pack has them.
LARGE_CITIES = frozenset({
    "dublin", "cork", "limerick", "waterford", "letterkenny", "ennis", "clonmel",
    "tralee", "drogheda", "athlone", "mullingar", "cavan", "carlow", "tullamore",
    "newbridge", "navan", "buncrana", "swords", "greystones-delgany", "westport",
    "dun laoghaire",
} | {k for k in PLACE_ALIASES if k.startswith(("dublin ", "d0", "d1", "d2", "d6w"))})

# --- pay ----------------------------------------------------------------------
# Postings state pay in euros, the UK's way: "€55,000 - €65,000 per annum",
# "€40k - €50k", "€40 - €50 ph".
CURRENCY = "EUR"
CURRENCY_SYMBOL = "€"
PAY_WORDS = (r"per annum", r"p\.a\.")
# "ph" after a figure is an hour's pay, as Irish agencies write it (ADR 0042).
HOUR_WORDS = (r"ph(?!\.)", r"p/h")
# A 39-hour week, the common Irish convention (no statutory standard week).
HOURS_PER_YEAR = 2028
ANNUAL_BOUNDS = (15_000, 1_000_000)
# The national minimum wage is €14.15 (2026); under-20 rates are lower, so
# the floor sits below it. The top is 150, as the UK's: a €450 day rate must
# not read as an hour, and a day rate is not read at all.
HOURLY_BOUNDS = (9, 150)
# The pay ranking's scale: the 5th and 95th percentiles of the 79 yearly
# minimums in euros on postings decided Ireland alone, €59,000 and €210,000
# (ADR 0042, measured 2026-12-13), rounded to €5,000 as ADR 0041 did.
PAY_LOW = 60_000
PAY_HIGH = 210_000

# --- distance -------------------------------------------------------------------
DISTANCE_UNIT = "km"
DISTANCE_UNITS = "km"
DISTANCE_SHORT = "km"
MILES_PER_UNIT = 0.621371192237334
# Reaches Dublin's commuter towns (Naas, Drogheda) without Dundalk.
DEFAULT_RADIUS = 50

# --- resumes and letters --------------------------------------------------------
PAPER = "a4"
NUMERIC_DATE = "{month:02d}/{year}"

# --- who holds each kind of job -----------------------------------------------
ROLE_EDUCATION = False

# --- the national map -----------------------------------------------------------
# Albers over the island's 26 counties; parallels by the one-sixth rule.
MAP_OFFSHORE: tuple = ()
MAP_PARALLELS = (51.8, 54.8)
MAP_ORIGIN = (53.3, -8.0)
MAP_MAINLAND = "Ireland"
MAP_OFFSHORE_NAMES = "the islands"

# --- job sources --------------------------------------------------------------
# No aggregator: Adzuna does not cover Ireland, and no other has an API whose
# terms allow this use (ADR 0042). Employer boards belong to no country.
SOURCE_KINDS: frozenset = frozenset()
SEED_COMPANIES = Path(__file__).resolve().parents[2] / "resources" / "companies_ie.yaml"

# --- forms --------------------------------------------------------------------
REMOTE_LABEL = "Remote (Ireland)"
AUTH_QUESTION = "Do you have the right to work in Ireland?"
AUTH_EXAMPLE = "Irish, EU/EEA, Swiss or UK citizen, or Stamp 4"
AUTHORIZED_KEY = "authorized_to_work_ie"

# --- contact details on a resume ----------------------------------------------
# An Irish number: +353 (optionally "(0)") or a leading 0, then eight digits
# (a Dublin landline, "01 555 0142") or nine (a mobile, "087 555 0142").
# No dots between digits: "01.02.2023-03" is a date span, not a number.
CONTACT_PHONE = (r"(?<![\w+])(?<!\d-)(?:\+353[\s.-]?(?:\(0\)\s?)?|\(?0)"
                 r"(?:\d[\s)-]{0,2}){7,8}\d(?!\d|\.\d|-\d)")
# An Eircode: a routing key (a letter and two digits, or D6W), then four.
CONTACT_POSTAL = r"(?<![\w/.@-])(?:[A-Z]\d{2}|D6W) ?[A-Z\d]{4}(?![\w/])"
CONTACT_CITY_REGION = (
    r"\b([A-Z][A-Za-z.'-]+(?: [A-Z][A-Za-z.'-]+){0,2}), "
    r"((?:Co\.?|County) [A-Z][a-z]+|Ireland)\b")
CONTACT_STREET = (
    r"\b\d{1,4}[A-Za-z]? [A-Za-z0-9.' -]{2,40}? (?:Street|St|Road|Rd|Lane|Avenue|"
    r"Ave|Close|Drive|Crescent|Gardens|Terrace|Grove|Court|Place|Way|Park|Square|"
    r"Quay|Green|Row|Hill)\b\.?"
    r"(?:,? (?:Apartment|Apt|Unit) ?\w+)?")
# One fictional value per pattern.
CONTACT_SAMPLE = {"phone": "087 555 0142", "postal": "T12 XY34",
                  "street": "7 Heather Close", "city_region": "Mallow, Co. Cork"}

# The shipped data files (CSO and Tailte Éireann, tools/build_ie_data.py).
DATA = Path(__file__).resolve().parents[2] / "resources" / "data" / "ie"
PLACES_FILE = DATA / "ie_places.csv.gz"
POSTAL_FILE = DATA / "ie_eircodes.csv.gz"          # not shipped (ADR 0042)
OUTLINE_FILE = DATA / "ie_outline.json.gz"


def basemap_file(tier: str) -> Path:
    # Not built for Ireland (ADR 0042): the live map shows the local view.
    return DATA / f"ie_basemap_{tier}.json.gz"
