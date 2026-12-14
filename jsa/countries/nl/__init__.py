"""The Netherlands, the sixth country pack (ADR 0044).

Its 12 provinces, its woonplaatsen, and the wording, pay, form and contact
conventions a Dutch profile works in. Kept free of other jsa imports, as the
other packs are.

Measured before it was written (plan 2026-12-13-country-netherlands, ADR
0044): the BAG and CBS data on PDOK and their licences, Dutch employers' own
boards, Adzuna's Dutch API, and what Dutch pay text, titles and locations
look like.
"""

from __future__ import annotations

import re
import unicodedata
from pathlib import Path

CODE = "NL"
NAME = "Netherlands"

# The 12 provinces, by their ISO 3166-2:NL codes, under their Dutch names.
STATES = {
    "DR": "Drenthe", "FL": "Flevoland", "FR": "Fryslân", "GE": "Gelderland",
    "GR": "Groningen", "LI": "Limburg", "NB": "Noord-Brabant", "NH": "Noord-Holland",
    "OV": "Overijssel", "UT": "Utrecht", "ZE": "Zeeland", "ZH": "Zuid-Holland",
}
TERRITORIES: dict[str, str] = {}
SUBDIVISIONS = {**STATES, **TERRITORIES}
# Postings write a province in Dutch or English ("Noord-Holland", "North
# Holland"), with or without its accent or hyphen. Not "Zealand": it is in
# "New Zealand" (ADR 0045).
_ENGLISH_STATES = {
    "FR": ("Friesland", "Frisia"), "NB": ("North Brabant",), "NH": ("North Holland",),
    "ZH": ("South Holland",), "GE": ("Guelders",),
}


def _fold(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", text)
                   if not unicodedata.combining(c))


REGION_BY_NAME = {}
for _code, _name in SUBDIVISIONS.items():
    for _s in {_name.lower(), _fold(_name.lower()), _name.lower().replace("-", " ")}:
        REGION_BY_NAME[_s] = _code
for _code, _names in _ENGLISH_STATES.items():
    for _name in _names:
        REGION_BY_NAME[_name.lower()] = _code
        REGION_BY_NAME[_name.lower().replace(" ", "-")] = _code

# --- places ---------------------------------------------------------------------
# The common names of places whose official BAG name differs, and the cities
# whose names are also a province's: a bare "Utrecht" is the city
# (places.resolve reads an alias before refusing a region's name).
PLACE_ALIASES = {
    "the hague": ("'s-Gravenhage", "ZH"), "den haag": ("'s-Gravenhage", "ZH"),
    "hague": ("'s-Gravenhage", "ZH"), "s-gravenhage": ("'s-Gravenhage", "ZH"),
    "den bosch": ("'s-Hertogenbosch", "NB"), "s-hertogenbosch": ("'s-Hertogenbosch", "NB"),
    "utrecht": ("Utrecht", "UT"), "groningen": ("Groningen", "GR"),
}
FIRST_WORD: tuple = ()
FOLD_ACCENTS = True
# Never cut at a hyphen: "Alphen aan den Rijn" and "Capelle aan den IJssel"
# have none, but "Etten-Leur" does.
ALIAS_SPLIT = r"/"
# "Amsterdam, Rotterdam": a list of towns with no country (18 postings
# measured).
TOWN_LISTS = True

_COUNTRY = r"(?:the netherlands|netherlands|nederland|holland|nl|nld)"
COUNTRY_NOISE = (
    r"^" + _COUNTRY + r"\s*[-–—,:]?\s+|"
    r"\s*[-–—,]\s*" + _COUNTRY + r"(?:\s+[-–—]\s+.*)?$")

# Postcodes: the 4-digit areas (CBS postcode4). "1012 AB" is kept as "1012":
# a full code can be one street, and only the area is needed (ADR 0044).
POSTAL_CODE = r"[1-9]\d{3}(?:\s?[A-Za-z]{2})?"
POSTAL_COLUMN = "code"
POSTAL_AREA_ONLY = True


def postal_key(code: str) -> str:
    return "".join((code or "").split())[:4]


# --- scoring ----------------------------------------------------------------------
IN_TEXT = "the Netherlands"
ADJECTIVE = "Dutch"
REGION_WORD = "province"
POSTAL_NAME = "postcode"
POSTAL_EXAMPLE = "a postcode like 3511 AB (only 3511 is kept)"
PLACE_FORM = "Town, Province"
SCORING_REGIONS = STATES

# The provinces whose names are no other country's town: a sign on their own.
# Not Utrecht, Groningen or Limburg (towns elsewhere, or a Belgian province),
# not Zeeland (Michigan) and not "Holland" alone (Holland, Michigan).
_PROVINCE_WORDS = (
    r"noord-holland|noord holland|north holland|north-holland|zuid-holland|zuid holland|"
    r"south holland|south-holland|noord-brabant|noord brabant|north brabant|gelderland|"
    r"overijssel|flevoland|friesland|fryslan|drenthe")
_NETHERLANDS = r"\b(?:the )?netherlands\b|\bnederland\b|\b(?:" + _PROVINCE_WORDS + r")\b"
# Checked first: a location naming the Netherlands is home, whatever else it
# lists.
HOME_SIGNAL = r"(" + _NETHERLANDS + r"|\bremote[ ,–-]*\(?nl\b)"
# Abroad from the Netherlands: the US, Canada, the UK, Ireland, Germany,
# Belgium and the rest of the named world. EMEA, Europe, the EU and Benelux
# are not abroad. Canada's "NL" (Newfoundland) is not listed: a Dutch
# posting writes "Delft, NL" (ADR 0044, decision 12).
_US_CODES = ("al|ak|az|ar|ca|co|ct|dc|fl|ga|id|il|ia|ks|ky|la|md|ma|mi|mn|"
             "ms|mo|mt|ne|nv|nh|nj|nm|ny|nc|nd|oh|pa|ri|sc|sd|tn|tx|ut|vt|va|"
             "wa|wv|wi|wy|de")
_PROVINCE_CODES = "ab|bc|mb|nb|ns|nt|nu|on|pe|qc|sk|yt"
ABROAD = (
    r"(\bremote[ ,–-]*\(?(?:us|ca|can|uk|gb|ie|de)\b|\(us\)|\bus\s*[-–—]\s*remote\b|"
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
    r"france|paris|lyon|germany|deutschland|berlin|munich|münchen|munchen|hamburg|"
    r"frankfurt|cologne|köln|dusseldorf|düsseldorf|stuttgart|spain|madrid|"
    r"barcelona|portugal|lisbon|italy|rome|milan|switzerland|zurich|zürich|geneva|"
    r"basel|austria|vienna|"
    r"belgium|belgië|brussels|antwerp|ghent|sweden|stockholm|norway|oslo|denmark|copenhagen|"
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
    "netherlands", "the netherlands", "nederland", "holland", "nl", "nld",
    "uk", "us", "usa", "u.s.", "emea", "apac", "latam", "europe", "eu", "benelux",
    "americas", "amer", "north america", "middle east", "global", "worldwide", "anywhere",
}
TITLE_REGION_SUFFIX = (r"\s*[-–—,]\s*(remote|netherlands|the netherlands|nederland|"
                       r"benelux|emea|apac|latam)\b.*$")

# --- which country a posting is in (jsa/where.py, ADR 0040 and 0044) ------------
# An explicit sign: the Netherlands' names, or a province's name that is no
# other country's town. "Utrecht", "Groningen" and "Limburg" as provinces
# need other Dutch evidence (CLAIM_REGION_NAMES).
CLAIM_SIGNAL = r"(" + _NETHERLANDS + r")"
CLAIM_REGION_NAMES = True
# Limburg is a Belgian province too: alone it is no sign ("Limburg, Belgium"),
# only beside a Dutch place (QA, ADR 0044).
CLAIM_REGION_NAMES_SHARED = frozenset({"limburg"})
# "Delft, NL": a Dutch town and the country code. Never "NL" alone, which is
# Newfoundland and Labrador's too ("St. John's, NL" stays Canada's), and
# rule B (where._lost_to_a_town_and_code) drops Canada's claim through the
# code alone when the town is Dutch and not Canadian.
CLAIM_TOWN_CODES = frozenset({"NL"})
# "Amsterdam, Rotterdam": a comma list of Dutch towns, at least one of them
# a large city, is a sign (ADR 0044). "Rotterdam" alone stays the US's.
CLAIM_TOWN_LISTS = True
CLAIM_TOWN_LIST_PLACES = True
# "Remote - NL", only when no other pack claims the location.
CLAIM_WEAK_SIGNAL = r"\bremote\s*[-–—,:(]\s*(?-i:NL)\b"
# A bare town is a sign only when it is one of the 30 woonplaatsen with the
# most residents (CBS postcode4 2024, each area given to the woonplaats
# holding it) and, measured on main before this pack, no pack decided it
# alone, and no other pack lists it as a large city or an alias (ADR 0044).
# Left out for that: Rotterdam, Breda and Zwolle, and "Hague" alone, which
# main reads as the US's (towns in New York, Maine and Louisiana).
_LARGE = (
    "amsterdam", "'s-gravenhage", "s-gravenhage", "utrecht", "eindhoven", "almere",
    "groningen", "tilburg", "nijmegen", "arnhem", "haarlem", "enschede", "amersfoort",
    "apeldoorn", "leiden", "zoetermeer", "maastricht", "dordrecht", "'s-hertogenbosch",
    "s-hertogenbosch", "delft", "leeuwarden", "helmond", "amstelveen", "hilversum",
    "alkmaar", "lelystad", "deventer", "purmerend",
    # The common names (plan step 3)
    "the hague", "den haag", "den bosch",
)
LARGE_CITIES = frozenset(_LARGE)

# --- pay ----------------------------------------------------------------------
# Euros, written the English way ("€60,000 - €75,000") or the Dutch way
# ("€ 4.000 - € 5.500 bruto per maand", "€4.000,- per maand", "€ 18,50 per
# uur"). Read only in packs with MIXED_DECIMALS (salary._european).
CURRENCY = "EUR"
CURRENCY_SYMBOL = "€"
MIXED_DECIMALS = True
PAY_WORDS = (r"per jaar", r"p\.\s?j\.", r"jaarlijks", r"per annum", r"p\.\s?a\.")
PAY_CUES = (r"salaris", r"jaarsalaris", r"maandsalaris", r"bruto", r"brutosalaris",
            r"beloning", r"uurloon", r"salarisindicatie", r"per jaar", r"per maand",
            r"per uur", r"salary", r"compensation", r"pay range")
# Not base pay: holiday pay ("8% vakantiegeld"), travel and other
# allowances, a bonus, turnover and funding (ADR 0044).
PAY_VETO = (r"financiering", r"omzet", r"budget", r"bonus", r"vakantiegeld",
            r"reiskosten", r"vergoeding", r"toeslag", r"mln\b", r"miljoen", r"equity",
            r"ote\b", r"to spend", r"allowance", r"opties", r"esop", r"vsop")
HOUR_WORDS = (r"per uur", r"p/u", r"/\s?uur", r"per hour", r"/\s?h")
MONTH_WORDS = (r"per maand", r"p/m", r"p\.m\.", r"maandelijks", r"/\s?maand",
               r"per month", r"a month", r"monthly")
RANGE_WORDS = (r"tot", r"en")       # "tussen €38.000 en €45.000"
# A month's pay is stored as a year's: × 12, said in the text. Holiday pay
# and a 13th month are never added (ADR 0044, decision 14). The top is
# €15,000 a month, Germany's: the plan's €30,000 was lowered after
# Germany's red team showed a high month bound reads a year as a month.
MONTHLY_BOUNDS = (1_000, 15_000)
# A 40-hour week ("op basis van 40 uur"); CBS counts 35+ as full time.
HOURS_PER_YEAR = 2080
ANNUAL_BOUNDS = (15_000, 1_000_000)
# The minimum wage is €14.71 an hour (2026); €12 leaves room for rounding.
HOURLY_BOUNDS = (12, 150)
# The pay ranking's scale: the 5th and 95th percentiles of the 22 yearly
# minimums in euros on postings decided the Netherlands, €38,000 and
# €165,800 (ADR 0044, measured 2026-12-13), rounded to €5,000 as ADR 0041
# did. The plan's provisional top, €120,000, had 3 of the 22 above it.
PAY_LOW = 40_000
PAY_HIGH = 165_000

# --- distance -------------------------------------------------------------------
DISTANCE_UNIT = "km"
DISTANCE_UNITS = "km"
DISTANCE_SHORT = "km"
MILES_PER_UNIT = 0.621371192237334
# A small country: Amsterdam to Utrecht is about 35 km.
DEFAULT_RADIUS = 40

# --- resumes and letters --------------------------------------------------------
PAPER = "a4"
NUMERIC_DATE = "{month:02d}/{year}"

# --- who holds each kind of job -----------------------------------------------
ROLE_EDUCATION = False

# --- the national map -----------------------------------------------------------
# Albers over the 12 provinces; parallels by the one-sixth rule (Snyder).
MAP_OFFSHORE: tuple = ()
MAP_PARALLELS = (51.0, 53.2)
MAP_ORIGIN = (52.2, 5.3)
MAP_MAINLAND = "the Netherlands"
MAP_OFFSHORE_NAMES = "the islands"

# --- job sources --------------------------------------------------------------
# Adzuna's Dutch API, for a Dutch home only (ADR 0044).
SOURCE_KINDS = frozenset({"adzuna_nl"})
AGGREGATOR_SUFFIX = "Netherlands"
SEED_COMPANIES = Path(__file__).resolve().parents[2] / "resources" / "companies_nl.yaml"

# --- forms --------------------------------------------------------------------
REMOTE_LABEL = "Remote (Netherlands)"
AUTH_QUESTION = "Do you have the right to work in the Netherlands?"
AUTH_EXAMPLE = "EU/EEA or Swiss citizen, or a residence permit that allows work"
AUTHORIZED_KEY = "authorized_to_work_nl"

# --- titles and language (jsa/scoring.py) --------------------------------------
# Dutch titles carry "(m/v/x)" and its variants, and Germany's.
_GENDER = re.compile(
    r"\s*[(\[]\s*(?:[mwvfdx]\s*[/|,]\s*){1,3}[mwvfdx]\s*[)\]]|\s*\(\s*all genders?\s*\)|"
    r"\s*\(\s*gn\s*\*?\s*\)", re.I)
DUTCH_TITLE_WORDS = {
    "ontwikkelaar": "developer", "softwareontwikkelaar": "software developer",
    "medewerker": "associate", "adviseur": "advisor", "beheerder": "administrator",
    "projectleider": "project lead", "teamleider": "team lead", "stagiair": "intern",
    "stage": "intern", "verkoop": "sales", "klantenservice": "customer service",
    "analist": "analyst", "ingenieur": "engineer",
}


def title_in_english(title: str) -> str | None:
    """A Dutch title read past its gender marker and in English job words,
    for scoring; None when there is nothing Dutch in it (ADR 0044)."""
    title = title or ""
    text = _GENDER.sub("", title).strip()
    words = re.findall(r"[\w]+", text.lower())
    dutch = [w for w in words if w in DUTCH_TITLE_WORDS]
    if not dutch and text == title.strip():
        return None
    out = text
    for word in sorted(DUTCH_TITLE_WORDS, key=len, reverse=True):
        out = re.sub(rf"(?<!\w){word}(?!\w)", DUTCH_TITLE_WORDS[word], out, flags=re.I)
    return " ".join(out.split())


# The card says a posting is written in Dutch; the score never changes and
# nothing is hidden (ADR 0044, decision 20). Counted by stop words that are
# not also English or German ones.
LANGUAGE_TAG = ("Dutch", r"\b(?:het|een|en|van|voor|met|wij|jij|je|jouw|onze|ons|"
                         r"niet|ook|bij|naar|wordt|worden|heeft|hebben|zijn|deze|"
                         r"waar|wat|om|te|aan|over|binnen|hebt)\b")

# --- contact details on a resume ----------------------------------------------
# A Dutch number: +31, 0031 or (+31) (optionally "(0)") or a leading 0,
# then nine digits with spaces or hyphens ("020 555 1234", "020 - 555 1234",
# "06-12345678", "+31 6 1234 5678"), or a mobile in pairs with dots
# ("06.12.34.56.78"). Not a month and year span ("01/2020-03/2023") or a
# pair of ISO dates ("2019-09-01 2020-08-31"; red team, ADR 0044).
CONTACT_PHONE = (r"(?<![\w+/.])(?<!\d-)(?:(?:\+31|0031|\(\+31\))[\s.-]?(?:\(0\)\s?)?|\(?0)"
                 r"(?:\d(?:\s?[\s)-]{0,2}\s?\d){8}|6(?:\.\d{2}){4})(?![\d/]|\.\d|-\d)")
# A postcode before its town (PostNL writes it in capitals), a separator or
# the end of its line: "1234 AB Lindedorp", "1234 AB  LINDEDORP", "1234 AB |".
# Not a year and a degree, a role or a word ("2020 BA", "2019 MSc", "2021 QA
# Lead", "2019 UX Designer"; SA, SD and SS are never postcodes).
CONTACT_POSTAL = (r"(?<![\w/.@-])[1-9]\d{3} ?"
                  r"(?!BA\b|BS\b|MA\b|MS\b|MB\b|PH\b|SA\b|SD\b|SS\b|UX\b|UI\b|QA\b|HR\b)"
                  r"[A-Z]{2}(?=\s+[A-Z'][A-Za-z]|[ \t]*(?:[,|;·•\n]|$))")
CONTACT_CITY_REGION = (
    r"\b([A-Z'][\w.'-]+(?: [A-Za-z][\w.'-]+){0,3}), "
    r"(Nederland|Netherlands|[Tt]he Netherlands|Holland|Noord-Holland|Zuid-Holland|Utrecht|"
    r"Noord-Brabant|Gelderland|Overijssel|Limburg|Groningen|Friesland|Fryslân|Drenthe|"
    r"Flevoland|Zeeland|North Holland|South Holland)\b")
CONTACT_STREET = (
    r"\b[A-Z][\w.'-]*(?:straat|weg|laan|plein|gracht|kade|singel|dijk|steeg|hof)"
    r" \d{1,4}(?:[ -]?[a-zA-Z])?\b")
# One fictional value per pattern.
CONTACT_SAMPLE = {"phone": "020 555 0142", "postal": "9999 ZZ",
                  "street": "Lindenlaan 7", "city_region": "Lindedorp, Drenthe"}

# The shipped data files (BAG and CBS on PDOK, tools/build_nl_data.py).
DATA = Path(__file__).resolve().parents[2] / "resources" / "data" / "nl"
PLACES_FILE = DATA / "nl_places.csv.gz"
POSTAL_FILE = DATA / "nl_pc4.csv.gz"
OUTLINE_FILE = DATA / "nl_outline.json.gz"


def basemap_file(tier: str) -> Path:
    # Not built for the Netherlands (ADR 0044): the live map shows the local
    # view.
    return DATA / f"nl_basemap_{tier}.json.gz"
