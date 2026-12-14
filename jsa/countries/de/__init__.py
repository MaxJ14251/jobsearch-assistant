"""Germany, the fifth country pack (ADR 0044).

Its 16 states, its municipalities, and the wording, pay, form and contact
conventions a German profile works in. Kept free of other jsa imports, as
the other packs are.

Measured before it was written (plan 2026-12-13-country-germany, ADR 0044):
the BKG's VG250 and its licence, German employers' own boards, Adzuna's
German API, and what German pay text, titles and locations look like.
"""

from __future__ import annotations

import re
import unicodedata
from pathlib import Path

CODE = "DE"
NAME = "Germany"

# The 16 states, by their ISO 3166-2:DE codes, under their German names.
STATES = {
    "BW": "Baden-Württemberg", "BY": "Bayern", "BE": "Berlin", "BB": "Brandenburg",
    "HB": "Bremen", "HH": "Hamburg", "HE": "Hessen", "MV": "Mecklenburg-Vorpommern",
    "NI": "Niedersachsen", "NW": "Nordrhein-Westfalen", "RP": "Rheinland-Pfalz",
    "SL": "Saarland", "SN": "Sachsen", "ST": "Sachsen-Anhalt",
    "SH": "Schleswig-Holstein", "TH": "Thüringen",
}
TERRITORIES: dict[str, str] = {}
SUBDIVISIONS = {**STATES, **TERRITORIES}
# Postings write a state in German or English ("Bayern", "Bavaria"), with
# or without its umlaut ("Baden-Wurttemberg", "Baden-Wuerttemberg").
_ENGLISH_STATES = {
    "BY": "Bavaria", "HE": "Hesse", "NI": "Lower Saxony", "NW": "North Rhine-Westphalia",
    "RP": "Rhineland-Palatinate", "SN": "Saxony", "ST": "Saxony-Anhalt",
    "TH": "Thuringia", "MV": "Mecklenburg-Western Pomerania",
}


def _spellings(name: str) -> set[str]:
    low = name.lower()
    folded = "".join(c for c in unicodedata.normalize("NFKD", low)
                     if not unicodedata.combining(c))
    swapped = (low.replace("ä", "ae").replace("ö", "oe").replace("ü", "ue")
               .replace("ß", "ss"))
    return {low, folded, swapped}


REGION_BY_NAME = {}
for _code, _name in SUBDIVISIONS.items():
    for _s in _spellings(_name):
        REGION_BY_NAME[_s] = _code
for _code, _name in _ENGLISH_STATES.items():
    REGION_BY_NAME[_name.lower()] = _code
REGION_BY_NAME.update({"nrw": "NW", "north rhine westphalia": "NW",
                       "baden wurttemberg": "BW", "baden-wurttemberg": "BW"})

# --- places ---------------------------------------------------------------------
# English names, and the cities whose names are also a state's: a bare
# "Berlin" is the city (places.resolve reads an alias before refusing a
# region's name). "Frankfurt" alone is Frankfurt am Main, the larger by far
# in postings; "Frankfurt (Oder)" is read as itself.
PLACE_ALIASES = {
    "berlin": ("Berlin", "BE"), "hamburg": ("Hamburg", "HH"), "bremen": ("Bremen", "HB"),
    "munich": ("München", "BY"), "munchen": ("München", "BY"),
    "muenchen": ("München", "BY"), "cologne": ("Köln", "NW"),
    "nuremberg": ("Nürnberg", "BY"), "hanover": ("Hannover", "NI"),
    "brunswick": ("Braunschweig", "NI"),
    "frankfurt": ("Frankfurt am Main", "HE"), "frankfurt/main": ("Frankfurt am Main", "HE"),
    "frankfurt a.m.": ("Frankfurt am Main", "HE"),
    "frankfurt a. m.": ("Frankfurt am Main", "HE"),
    "frankfurt am main": ("Frankfurt am Main", "HE"),
    "frankfurt (oder)": ("Frankfurt (Oder)", "BB"),
    "dusseldorf": ("Düsseldorf", "NW"), "duesseldorf": ("Düsseldorf", "NW"),
}
FIRST_WORD: tuple = ()
FOLD_ACCENTS = True
# Never cut at a hyphen: "Castrop-Rauxel" is one town.
ALIAS_SPLIT = r"/"
# "Hamburg, Berlin": a list of towns with no country (6 postings measured).
TOWN_LISTS = True

_COUNTRY = r"(?:germany|deutschland|de|deu|ger)"
COUNTRY_NOISE = (
    r"^" + _COUNTRY + r"\s*[-–—,:]\s*|"
    r"\s*[-–—,]\s*" + _COUNTRY + r"(?:\s+[-–—]\s+.*)?$")

# No postal codes are shipped: no open official PLZ data exists (ADR 0044).
# A home is a town. The pattern still recognises a PLZ, so one typed as a
# home finds nothing rather than being read as a town.
POSTAL_CODE = r"\d{5}"
POSTAL_COLUMN = "code"
POSTAL_AREA_ONLY = False


def postal_key(code: str) -> str:
    return "".join((code or "").split())


# --- scoring ----------------------------------------------------------------------
IN_TEXT = "Germany"
ADJECTIVE = "German"
REGION_WORD = "state"
POSTAL_NAME = "postcode"
POSTAL_EXAMPLE = "a town like Leipzig (postcodes are not looked up)"
PLACE_FORM = "Town, State"
SCORING_REGIONS = STATES

# The states whose names are no other country's town: a sign on their own.
_STATE_WORDS = (
    r"bayern|bavaria|baden-w(?:u|ue|ü)rttemberg|baden w(?:u|ue|ü)rttemberg|"
    r"nordrhein-westfalen|north rhine-westphalia|nrw|hessen|hesse|"
    r"niedersachsen|lower saxony|sachsen-anhalt|saxony-anhalt|sachsen|saxony|"
    r"th(?:u|ue|ü)ringen|thuringia|rheinland-pfalz|rhineland-palatinate|saarland|"
    r"mecklenburg-vorpommern|schleswig-holstein")
_GERMANY = r"\bgermany\b|\bdeutschland\b|\bgerman\b(?!town)|\b(?:" + _STATE_WORDS + r")\b"
# Checked first: a location naming Germany is home, whatever else it lists.
HOME_SIGNAL = r"(" + _GERMANY + r"|\bremote[ ,–-]*\(?de\b)"
# Abroad from Germany: the US, Canada, the UK, Ireland, Austria, Switzerland
# and the rest of the named world. EMEA, Europe, the EU and DACH are not
# abroad. Delaware's "DE" is not listed: a German posting writes "Berlin, DE"
# (ADR 0044, decision 13).
_US_CODES = ("al|ak|az|ar|ca|co|ct|dc|fl|ga|id|il|ia|ks|ky|la|md|ma|mi|mn|"
             "ms|mo|mt|ne|nv|nh|nj|nm|ny|nc|nd|oh|pa|ri|sc|sd|tn|tx|ut|vt|va|"
             "wa|wv|wi|wy")
_PROVINCE_CODES = "ab|bc|mb|nb|nl|ns|nt|nu|on|pe|qc|sk|yt"
ABROAD = (
    r"(\bremote[ ,–-]*\(?(?:us|ca|can|uk|gb|ie)\b|\(us\)|\bus\s*[-–—]\s*remote\b|"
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
    r"france|paris|lyon|netherlands|amsterdam|rotterdam|the hague|spain|madrid|"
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
    r"australia|sydney|melbourne|new south wales|new zealand|auckland|"
    r"brazil|sao paulo|mexico|argentina|buenos aires|chile|santiago|"
    r"colombia|bogota|peru|lima|costa rica|"
    r"south africa|cape town|johannesburg|nigeria|lagos|kenya|nairobi|"
    r"middle east|apac|latam|asia)\b|"
    r",\s*(?:" + _US_CODES + "|" + _PROVINCE_CODES + r")(?![\w-]))"
)

REGION_WORDS = {
    "remote", "hybrid", "onsite", "on-site", "in office", "in-office",
    "germany", "deutschland", "de", "deu",
    "uk", "us", "usa", "u.s.", "emea", "apac", "latam", "europe", "eu", "dach",
    "americas", "amer", "north america", "middle east", "global", "worldwide", "anywhere",
}
TITLE_REGION_SUFFIX = r"\s*[-–—,]\s*(remote|germany|deutschland|dach|emea|apac|latam)\b.*$"

# --- which country a posting is in (jsa/where.py, ADR 0040 and 0044) ------------
# An explicit sign: Germany's names, or a state's name that is no other
# country's town. "Berlin", "Hamburg" and "Bremen" as states need other
# German evidence (CLAIM_REGION_NAMES): the US has towns of those names.
CLAIM_SIGNAL = r"(" + _GERMANY + r")"
CLAIM_REGION_NAMES = True
# "Berlin, DE": a German town and the country code. Never "DE" alone, which
# is Delaware's too ("Wilmington, DE" stays the US's: Germany has no
# Wilmington), and the tie guard leaves a town both have under DE as it was.
CLAIM_TOWN_CODES = frozenset({"DE"})
# Rule C (where._only_their_towns): a location Germany names outright, which
# the US claims only through small US towns that are German towns too
# ("Remote; Frankfurt am Main; Ulm; ...; Karlsruhe"), is Germany's alone.
CLAIM_OVER_BARE_TOWNS = True
# "Hamburg, Berlin": a comma list of German large cities is a sign.
CLAIM_TOWN_LISTS = True
# "Remote - DE", only when no other pack claims the location.
CLAIM_WEAK_SIGNAL = r"\bremote\s*[-–—,:(]\s*(?-i:DE)\b"
# A bare town is a sign only when it is an independent city ("kreisfreie
# Stadt") or Hannover, Aachen or Saarbrücken, and, measured on main before
# this pack, no pack decided it alone, and no other pack lists it as a large
# city or an alias (ADR 0044, plan step 3). Left out for that: Karlsruhe,
# Nürnberg/Nuremberg, Kiel and others the US claims through towns of its
# own; tests/test_germany.py runs main's decision for each.
_LARGE = (
    "aachen", "ansbach", "aschaffenburg", "augsburg", "baden-baden", "bayreuth",
    "berlin", "bielefeld", "bochum", "bonn", "bottrop", "brandenburg an der havel",
    "braunschweig", "bremen", "bremerhaven", "chemnitz", "coburg", "cottbus",
    "darmstadt", "delmenhorst", "dessau-roßlau", "dortmund", "dresden", "duisburg",
    "dusseldorf", "erfurt", "erlangen", "essen", "frankenthal", "frankenthal (pfalz)",
    "frankfurt", "frankfurt (oder)", "frankfurt am main", "freiburg",
    "freiburg im breisgau", "furth", "gelsenkirchen", "gera", "hagen", "halle",
    "halle (saale)", "hamburg", "hamm", "hanau", "hannover", "heidelberg", "heilbronn",
    "herne", "hof", "ingolstadt", "kaiserslautern", "kassel", "kaufbeuren", "kempten",
    "kempten (allgau)", "koblenz", "koln", "krefeld", "landau", "landau in der pfalz",
    "landshut", "leipzig", "leverkusen", "ludwigshafen", "ludwigshafen am rhein",
    "magdeburg", "mainz", "mannheim", "memmingen", "monchengladbach", "mulheim",
    "mulheim an der ruhr", "munchen", "neumunster", "neustadt an der weinstraße",
    "oberhausen", "offenbach", "offenbach am main", "oldenburg (oldb)", "osnabruck",
    "passau", "pforzheim", "pirmasens", "potsdam", "regensburg", "remscheid",
    "rosenheim", "rostock", "saarbrucken", "salzgitter", "schwabach", "schweinfurt",
    "schwerin", "solingen", "speyer", "straubing", "stuttgart", "suhl", "trier", "ulm",
    "weiden", "weiden i.d.opf.", "wiesbaden", "wilhelmshaven", "wolfsburg", "worms",
    "wuppertal", "wurzburg", "zweibrucken",
    # English names, and the pinned spellings (plan step 3)
    "munich", "cologne", "hanover", "muenchen", "koeln", "duesseldorf",
)
LARGE_CITIES = frozenset(
    "".join(c for c in unicodedata.normalize("NFKD", n)).encode("ascii", "ignore").decode()
    for n in _LARGE)

# --- pay ----------------------------------------------------------------------
# Euros, written the English way ("€60,000 - €75,000") or the German way
# ("60.000 € - 75.000 € brutto pro Jahr", "4.500 € pro Monat", "18,50 €
# pro Stunde"). Read only in this pack (MIXED_DECIMALS, salary._european).
CURRENCY = "EUR"
CURRENCY_SYMBOL = "€"
MIXED_DECIMALS = True
PAY_WORDS = (r"p\.\s?a\.", r"pro jahr", r"j(?:ä|ae|a)hrlich", r"im jahr", r"per annum")
PAY_CUES = (r"gehalt", r"grundgehalt", r"jahresgehalt", r"bruttojahresgehalt",
            r"monatsgehalt", r"brutto",
            r"verg(?:ü|ue|u)tung", r"gehaltsspanne", r"festgehalt", r"stundenlohn",
            r"pro jahr", r"j(?:ä|ae|a)hrlich", r"salary", r"compensation", r"pay range")
# Not base pay. Measured on the German postings (ADR 0044): a tools budget
# "per year to spend on", and the OTE written as "Zielvergütung".
PAY_VETO = (r"finanzierung", r"umsatz", r"budget", r"zuschuss", r"provision", r"bonus",
            r"variabel", r"mio\b", r"millionen", r"pr(?:ä|ae)mie", r"zielverg",
            r"zielgehalt", r"zieleinkommen", r"ote\b", r"equity", r"to spend", r"allowance",
            r"anteile", r"vsop", r"esop", r"im wert von", r"aktienoptionen")
HOUR_WORDS = (r"pro stunde", r"je stunde", r"/\s?std\.?", r"st(?:ü|ue)ndlich", r"per hour",
              r"/\s?h")
MONTH_WORDS = (r"pro monat", r"im monat", r"monatlich", r"monats\w+", r"mtl\.", r"/\s?monat",
               r"per month", r"a month", r"monthly")
RANGE_WORDS = (r"bis",)
# A month's pay is stored as a year's: × 12, said in the text. Nothing is
# added for a 13th month or holiday pay (ADR 0044, decision 15). The top is
# €15,000 a month (€180,000 a year): a larger figure is a year's.
MONTHLY_BOUNDS = (1_000, 15_000)
# 40 hours a week, within §3 ArbZG's 8 hours a working day on average.
HOURS_PER_YEAR = 2080
ANNUAL_BOUNDS = (15_000, 1_000_000)
# The minimum wage is €13.90 (2026); €12 leaves room for rounding down. The
# top is 150, as the UK's: a day rate is not read.
HOURLY_BOUNDS = (12, 150)
# The pay ranking's scale: the 5th and 95th percentiles of the 61 yearly
# minimums in euros on postings decided Germany, €42,000 and €265,000 (ADR
# 0044, measured 2026-12-13), rounded to €5,000 as ADR 0041 did.
PAY_LOW = 40_000
PAY_HIGH = 265_000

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
# Albers over the 16 states; parallels by the one-sixth rule (Snyder).
MAP_OFFSHORE: tuple = ()
MAP_PARALLELS = (48.7, 53.8)
MAP_ORIGIN = (51.2, 10.4)
MAP_MAINLAND = "Germany"
MAP_OFFSHORE_NAMES = "the islands"

# --- job sources --------------------------------------------------------------
# Adzuna's German API, for a German home only (ADR 0044, decision 25).
SOURCE_KINDS = frozenset({"adzuna_de"})
# An aggregator's place is written "Town, Germany" (the UK's "Town, UK").
AGGREGATOR_SUFFIX = "Germany"
SEED_COMPANIES = Path(__file__).resolve().parents[2] / "resources" / "companies_de.yaml"

# --- forms --------------------------------------------------------------------
REMOTE_LABEL = "Remote (Germany)"
AUTH_QUESTION = "Do you have the right to work in Germany?"
AUTH_EXAMPLE = "EU/EEA or Swiss citizen, or a residence title that permits work"
AUTHORIZED_KEY = "authorized_to_work_de"

# --- titles and language (jsa/scoring.py) --------------------------------------
# 39% of German titles carry a gender marker, "(m/w/d)" and its variants.
_GENDER = re.compile(
    r"\s*[(\[]\s*(?:[mwfdx]\s*[/|,]\s*){1,3}[mwfdx]\s*[)\]]|\s*\(\s*all genders?\s*\)|"
    r"\s*\(\s*gn\s*\*?\s*\)|\s*\(\s*w\s*/\s*m\s*/\s*d\s*\)|\s*\*\s*in\b", re.I)
# Common German job words in English, longest first when replaced.
GERMAN_TITLE_WORDS = {
    "softwareentwickler": "software developer", "softwareentwicklerin": "software developer",
    "entwickler": "developer", "entwicklerin": "developer",
    "softwareingenieur": "software engineer", "ingenieur": "engineer",
    "ingenieurin": "engineer", "werkstudent": "working student",
    "werkstudentin": "working student", "praktikum": "intern", "praktikant": "intern",
    "praktikantin": "intern", "leiter": "head", "leiterin": "head", "leitung": "lead",
    "berater": "consultant", "beraterin": "consultant", "vertrieb": "sales",
    "kundenservice": "customer service", "projektmanager": "project manager",
    "projektmanagerin": "project manager", "datenanalyst": "data analyst",
    "datenanalystin": "data analyst", "mitarbeiter": "associate",
    "mitarbeiterin": "associate", "systemadministrator": "system administrator",
}


def title_in_english(title: str) -> str | None:
    """A German title read past its gender marker and in English job words,
    for scoring; None when there is nothing German in it (ADR 0044)."""
    title = title or ""
    text = _GENDER.sub("", title).strip()
    words = re.findall(r"[\wäöüß]+", text.lower())
    german = [w for w in words if w in GERMAN_TITLE_WORDS]
    if not german and text == title.strip():
        return None
    out = text
    for word in sorted(GERMAN_TITLE_WORDS, key=len, reverse=True):
        out = re.sub(rf"(?<![\wäöüß]){word}(?![\wäöüß])", GERMAN_TITLE_WORDS[word], out,
                     flags=re.I)
    return " ".join(out.split())


# The card says a posting is written in German; the score never changes and
# nothing is hidden (ADR 0044, decision 20). Counted by stop words.
LANGUAGE_TAG = ("German", r"\b(?:der|die|das|und|ist|mit|für|fur|wir|sie|nicht|auf|"
                          r"ein|eine|einen|zu|von|den|dem|bei|oder|auch|sind|werden|"
                          r"unsere|unser|uns|dich|du|deine|dein|ihre|ihr|über|sowie)\b")

# --- contact details on a resume ----------------------------------------------
# A German number: +49 (optionally "(0)") or a leading 0, an area code, then
# the rest with spaces or hyphens ("030 5550 1234", "+49 151 5550 1234",
# "030/5550123"). Not a month and year span: "01/2020-03/2023".
CONTACT_PHONE = (r"(?<![\w+/.])(?<!\d-)(?:\+49[\s.-]?(?:\(0\)\s?)?|\(?0)\d{1,5}\)?"
                 r"(?:[\s/-]{1,3})?\d(?:[\s-]?\d){4,10}(?![\d/]|\.\d|-\d)")
# A PLZ before its town: "99999 Lindau".
CONTACT_POSTAL = r"(?<![\w/.@-])\d{5}(?= [A-ZÄÖÜ])"
CONTACT_CITY_REGION = (
    r"\b([A-ZÄÖÜ][\wäöüß.'-]+(?: [A-ZÄÖÜ][\wäöüß.'-]+){0,2}), "
    r"(Deutschland|Germany|Bayern|Bavaria|Berlin|Hamburg|Bremen|Hessen|Sachsen|"
    r"Niedersachsen|Nordrhein-Westfalen|Baden-Württemberg|Rheinland-Pfalz|Saarland|"
    r"Brandenburg|Thüringen|Sachsen-Anhalt|Schleswig-Holstein|Mecklenburg-Vorpommern)\b")
CONTACT_STREET = (
    r"\b[A-ZÄÖÜ][\wäöüß.-]*(?:straße|strasse|str\.|weg|platz|allee|gasse|ring|damm|"
    r"ufer|chaussee)(?: [A-Za-zäöüß]+)? \d{1,4}[a-z]?\b")
# One fictional value per pattern.
CONTACT_SAMPLE = {"phone": "030 5550 1234", "postal": "99999",
                  "street": "Lindenweg 7", "city_region": "Lindau, Bayern"}

# The shipped data files (BKG VG250, tools/build_de_data.py).
DATA = Path(__file__).resolve().parents[2] / "resources" / "data" / "de"
PLACES_FILE = DATA / "de_places.csv.gz"
POSTAL_FILE = DATA / "de_plz.csv.gz"               # not shipped (ADR 0044)
OUTLINE_FILE = DATA / "de_outline.json.gz"


def basemap_file(tier: str) -> Path:
    # Not built for Germany (ADR 0044): the live map shows the local view.
    return DATA / f"de_basemap_{tier}.json.gz"
