"""Pay ranges, read out of posting text. See docs/decisions/0006-*.

Deterministic on purpose. The enrichment model reads the first 6,000
characters of a posting and runs after scoring; pay ranges sit near the END
(Rocket Lab's is past character 9,000) and must be known AT scoring. A model
also costs a call per posting. So: a pattern, gated by context.

Measured on the 514-posting tracker (2026-09-17): 286 mention a dollar
figure, 234 of them a "$X - $Y" range. The rest are a mix of funding rounds
("raised our $1.5B Series F"), benefits and stipends -- and, read in full, 13
single stated wages ("$30.00/hour", "Zone 1: $98,700 USD"). So:

- A range counts with pay wording within 250 characters before it ("Pay
  Range", "salary", "base", "OTE", "USD"...) and no funding or perk wording
  right next to it.
- A single figure needs stronger evidence -- the wording immediately before
  it, or a unit like "/hour" right after -- and is read only when a posting
  has no usable range.
- The size of the figure decides the period, and must be plausible for it.
  An hourly-sized figure must also say "hour" nearby.
- Several ranges -- SpaceX posts "Level I" and "Level II", others post one per
  city -- combine to the lowest minimum and the highest maximum. Scoring ranks
  on the minimum, so a senior level cannot inflate an entry-level match.
- Annual ranges win over hourly ones when a posting gives both (one does:
  "$33.65 - $38.70 per hour ... annualized to $100,000 - $115,000 per year").

Equity, bonus and "competitive" are not pay and are not stored. A NULL
salary_min with a NULL salary_text means no pay figure was found. Amounts are
whole dollars in the posting's own period; salary_text keeps the exact words.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field, replace
from functools import lru_cache
from types import SimpleNamespace

from . import countries
from .words import plural

# The US figure, kept for anything that reads it by name; the working
# country's own is countries.active().HOURS_PER_YEAR.
HOURS_PER_YEAR = 2080

_NUMBER = r"(\d{1,3}(?:,\d{3})+(?:\.\d{1,2})?|\d+(?:\.\d{1,2})?)"
# The European way too, for a pack with MIXED_DECIMALS (Germany, ADR 0043): a
# dot or a comma before exactly three digits splits thousands ("60.000",
# "60,000"), and one before one or two digits marks cents ("18,50").
_MIXED_NUMBER = r"(\d{1,3}(?:[.,]\d{3})+(?:[.,]\d{1,2})?|\d+(?:[.,]\d{1,2})?)"


# The currency is the working country's (jsa/countries): its symbol starts a
# figure ("$90,000"), its code may follow one ("98,700 USD") and counts as pay
# wording. These patterns are built from it, once per country.
def _pack():
    return countries.active()


@lru_cache(maxsize=None)
def _patterns(code: str) -> SimpleNamespace:
    pack = countries.get(code)
    sym = re.escape(pack.CURRENCY_SYMBOL)
    cur, low = pack.CURRENCY.upper(), pack.CURRENCY.lower()
    # A pack's own words for a year's pay ("per annum", "p.a." in the UK, ADR
    # 0041). The US and Canada have none, so their patterns are as before.
    words = getattr(pack, "PAY_WORDS", ())
    extra = (r"|\b(?:" + "|".join(words) + r")(?!\w)") if words else ""
    # A pack's marks that head a pay line with no word (the UK's money bag).
    marks = getattr(pack, "PAY_MARKS", ())
    extra += ("|" + "|".join(map(re.escape, marks))) if marks else ""
    unit_extra = ("|" + "|".join(words)) if words else ""
    # A pack's own words for an hour's pay after a figure ("€40 - €50 ph" in
    # Ireland, ADR 0042). None elsewhere: the pattern then matches nothing.
    hours = getattr(pack, "HOUR_WORDS", ())
    hour_after = (r"^\s?(?:" + "|".join(hours) + r")(?!\w)") if hours else r"(?!)"
    # Germany's (ADR 0043): its number format, its own pay words ("Gehalt"),
    # and a month's pay ("pro Monat"). Unset elsewhere: patterns as before.
    mixed = getattr(pack, "MIXED_DECIMALS", False)
    number = _MIXED_NUMBER if mixed else _NUMBER
    end = r"(?!\d|[.,]\d)" if mixed else r"(?![\d,])"
    cues = getattr(pack, "PAY_CUES", ())
    cue_extra = ("|" + "|".join(cues)) if cues else ""
    months = getattr(pack, "MONTH_WORDS", ())
    # The month word in the figure's own clause: "4.500 € brutto pro Monat",
    # not "28.000 € jährlich, monatlich ausgezahlt" (red-team, ADR 0043).
    month_after = (r"^[^\d\n.;,]{0,20}?(?<!\w)(?:" + "|".join(months) + r")(?!\w)"
                   if months else r"(?!)")
    vetoes = getattr(pack, "PAY_VETO", ())
    # For a pack with MIXED_DECIMALS only: the Dutch whole amount "4.000,-",
    # its words for "to" between two figures ("tot", "bis"), and its hour and
    # month words as units after a single figure ("€ 18,50 per uur",
    # "€4.000,- per maand"; ADR 0044).
    whole = r"(?:,[-–])?" if mixed else ""
    joins = "".join(rf"(?i:\b{w}\b)|" for w in getattr(pack, "RANGE_WORDS", ())) if mixed else ""
    mixed_units = ("|" + "|".join(hours + months)) if mixed and (hours or months) else ""
    # "monatliches Fix-Gehalt von 3.500,00 €", "Verdiene monatlich rund
    # 4.300 € brutto": the month said before the figure, in its own sentence.
    month_before = (r"(?<!\w)(?:" + "|".join(months) + r")\w*[^\d\n.;,"
                    + re.escape(pack.CURRENCY_SYMBOL) + r"]{0,40}$" if months else r"(?!)")
    # A year's word beside the figure: then it is never a month's pay.
    year_words = getattr(pack, "PAY_WORDS", ()) + (r"jahres\w*", r"annual\w*", r"yearly",
                                                   r"per year", r"a year")
    return SimpleNamespace(
        hour_after=re.compile(hour_after, re.I),
        month_after=re.compile(month_after, re.I),
        month_before=re.compile(month_before, re.I),
        year_near=re.compile(r"(?<!\w)(?:" + "|".join(year_words) + r")", re.I),
        # A pack's own words for what is not base pay, read around a single
        # figure too ("€20,000 per year to spend on tools"). None elsewhere.
        pack_veto=re.compile(r"(?<!\w)(?:" + "|".join(vetoes) + ")" if vetoes else r"(?!)",
                             re.I),
        range=re.compile(
            sym + r"\s?" + number + whole + r"\s?([kK])?"
            + rf"(?:\s?(?:{cur}|{low}))?\s*(?:-|–|—|{joins}[Tt][Oo])\s*(?:{cur}\s*)?{sym}?\s?"
            + number + whole + r"\s?([kK])?"),
        # Wording that says the number is pay. Checked in the text just before
        # the range, which is where "Pay Range:" sits even when a level name
        # intervenes.
        cue=re.compile(
            r"\b(pay|salary|salaries|compensation|base|wage|wages|ote|on-target|"
            rf"earnings|hourly|annual|annually|annualized|per year|{low}{cue_extra})\b"
            + extra, re.I),
        total_label=re.compile(_TOTAL_LABEL_WORDS + rf"[^.{sym}]{{0,25}}$", re.I),
        cents=re.compile(sym + r"\s?\d{1,3}" + (r"[.,]" if mixed else r"\.")
                         + r"\d{2}\b"),
        # A b followed by a lowercase letter starts a word: "£27,700 base" is
        # no billions (Deliveroo's shape, ADR 0041). k and m read as before,
        # so "$95kUSD" and "$90kpa" still do.
        single=re.compile(sym + r"\s?" + number + whole + r"\s?([kKmM]|[bB](?![a-z]))?" + end),
        single_cue=re.compile(
            r"\b(pay|salary|compensation|wage|rate|earnings|ote|starting at|zone \d"
            + cue_extra + r")\b" + rf"[^{sym}.]{{0,40}}$",
            re.I),
        # "a minimum annual salary of $98,300, a midpoint of $115,700, and a
        # maximum of $133,100": a range written out in words. One Canadian
        # employer posts every role this way (14 of 578 measured, ADR 0037).
        min_max=re.compile(
            r"\bminimum\b[^.$]{0,40}?" + sym + r"\s?" + number
            + r"[^.]{0,80}?\bmaximum\b[^.$]{0,20}?" + sym + r"\s?" + number, re.I),
        unit_after=re.compile(
            rf"^\s?(?:{low})?\s?(?:/\s?h(?:ou)?r\b|per\s+hour|an\s+hour|/\s?year|"
            r"per\s+year|annually|a\s+year" + unit_extra + mixed_units + ")",
            re.I),
    )


def _rx() -> SimpleNamespace:
    return _patterns(_pack().CODE)


CUE_WINDOW = 250
LIST_GAP = 120

# A startup board's compensation line names no pay word: Y Combinator's reads
# "$110K - $150K • 0.05% - 0.15% • New York, NY, US". The equity range right
# after the salary range is the cue. A funding round or revenue figure is not
# followed by a percentage range. Found on Kyber (job 1087, 2026-09-30).
_EQUITY_AFTER = re.compile(
    r"^\s*[•·|,]?\s*\d+(?:\.\d+)?\s?%\s*(?:-|–|—|to)\s*\d+(?:\.\d+)?\s?%")

# Wording that says it is not. Checked close to the range only.
_VETO = re.compile(
    r"\b(raised|raise|series|funding|valuation|revenue|arr|stipend|stipends|"
    r"reimburse\w*|allowance|fertility|401|match|donat\w*|budget)\b",
    re.I,
)
VETO_WINDOW = 45

# A range LABELLED as more than base pay. Rocket Lab states two ranges:
# "Total Compensation (base and equity) $93,275–$132,025 USD Base Salary
# $83,200–$114,400 USD", and both were combined, stretching the maximum by the
# equity (found in n22: 23 postings). Only the label directly before the range
# counts, and only these words: "equity" alone is not enough, because "...is
# eligible for equity. The base salary range is $X - $Y" is common and that
# base figure must survive. OTE is still stored as stated (decision 3).
_TOTAL_LABEL_WORDS = (
    r"\b(total\s+(?:target\s+)?(?:compensation|comp|cash|rewards?)|"
    r"(?:base|salary)\s*(?:and|\+|&|plus)\s*(?:equity|stock|bonus)|"
    r"including\s+(?:equity|stock|bonus))\b")
LABEL_WINDOW = 70
# ...unless the range names itself base pay right after: Achievers heads its
# pay "Our Approach to Total Rewards", then "$96,000 - $130,000 reflects the
# salary range for this role" (ADR 0037, 2026-11-11: 5 postings). Rocket
# Lab's total is followed by "USD Base Salary $...", which this doesn't match.
_SAYS_SALARY = re.compile(r"\s*(?:reflects|is)\s+the\s+(?:base\s+)?(?:salary|pay)\s+range\b",
                          re.I)

HOURLY_WINDOW = 90
_HOURLY = re.compile(r"(per\s+hour|/\s?h(?:ou)?r\b|an\s+hour|hourly)", re.I)

# Other evidence an hourly-sized figure is hourly, when the posting never
# says "hour" (n25; the owner's decision, 2026-09-29). Measured on the
# tracker: 69 open postings -- SpaceX's "Level 1: $23.00 - $27.00", Vast's
# "Pay Range: California $38.36-$54.45 USD" -- were refused for that alone.
# - Cents written out: salaries are not quoted to the cent.
# - Wording that says THIS ROLE is paid by the hour: "a non-exempt position",
#   "eligible for overtime pay", a shift differential. Not "non-exempt" or
#   "overtime" anywhere: Vast's benefits paragraph ("vacation for non-exempt
#   staff") and "willingness to work overtime" appear in its salaried
#   postings too -- 39 and 18 of 1,311 with annual pay. These phrasings
#   appear in none of them.
# Size alone is still not enough.
_HOURLY_WORK = re.compile(
    r"\bnon-?exempt\s+(?:\w+\s+)?(?:position|role|job)\b"
    r"|\beligible\s+for\s+overtime\b|\bshift\s+differential|\bper\s+shift\b", re.I)



def _bounds(period: str) -> tuple[int, int]:
    """A plausible figure for a year or an hour, in the working currency."""
    pack = _pack()
    return pack.ANNUAL_BOUNDS if period == "year" else pack.HOURLY_BOUNDS


@dataclass(frozen=True)
class Salary:
    minimum: int
    maximum: int
    period: str            # "year" or "hour"
    text: str              # the words it was read from, for a human to check
    # The code it is in: the working country's unless a board's field says.
    currency: str = field(default_factory=lambda: countries.active().CURRENCY)
    source: str = "text"   # "text": read from the description; "field": the board's own pay data
    # False when a board's pay field left the currency out and the working
    # country's was taken: a posting in another country alone has that
    # country's (in_country). Not a field: it is never stored nor compared,
    # and a figure's fields are what they were before (_combine sets it).
    stated = True

    def annual_minimum(self) -> int:
        hours = _pack().HOURS_PER_YEAR
        return self.minimum * hours if self.period == "hour" else self.minimum

    def annual_maximum(self) -> int:
        hours = _pack().HOURS_PER_YEAR
        return self.maximum * hours if self.period == "hour" else self.maximum

    def label(self) -> str:
        unit = "/hr" if self.period == "hour" else "/yr"
        sym = _pack().CURRENCY_SYMBOL
        code = "" if self.currency == _pack().CURRENCY else f" {self.currency}"
        if self.minimum == self.maximum:
            return f"{sym}{self.minimum:,}{unit}{code}"
        return f"{sym}{self.minimum:,}–{sym}{self.maximum:,}{unit}{code}"


def _amount(digits: str, k: str | None) -> int:
    # Whole dollars. Hourly cents are rounded; salary_text keeps the exact
    # figures for anyone who needs them.
    if getattr(_pack(), "MIXED_DECIMALS", False):
        value = _mixed_value(digits)
    else:
        value = float(digits.replace(",", ""))
    return round(value * 1000 if k else value)


def _mixed_value(digits: str) -> float:
    """"60.000" and "60,000" -> 60000; "18,50" and "18.50" -> 18.5;
    "1.500,00" -> 1500 (_MIXED_NUMBER's reading)."""
    m = re.fullmatch(r"(.*?)(?:[.,](\d{1,2}))?", digits)
    whole = re.sub(r"[.,]", "", m.group(1))
    return float(whole + ("." + m.group(2) if m.group(2) else ""))


# A month's pay, for a pack that sets MONTHLY_PAY (Germany, ADR 0043): a
# figure with a month word after it, plausible for a month, is stored as a
# year's (times 12) and says so. Nothing is added for a 13th month or holiday
# pay: only what the posting states.
MONTH_NOTE = " (a month's pay × 12)"


def _as_month(rx, after: str, low: int, high: int, before: str = "") -> bool:
    bounds = getattr(_pack(), "MONTHLY_BOUNDS", None)
    if not (bounds and bounds[0] <= low <= high <= bounds[1]):
        return False
    if not (rx.month_after.search(after) or rx.month_before.search(before)):
        return False
    # "Jahresgehalt 25.000 €, zahlbar monatlich": a year's word beside it wins.
    return not rx.year_near.search(before[-40:] + " " + re.split(r"[\n;]", after)[0][:20])


# A currency code right after a figure ("$120,000 - $150,000 USD"): a
# Canadian employer posting a US range for a US location says so, and that
# figure is not Canadian dollars (73 of 578 Canadian postings mention USD,
# ADR 0037). Anything else is the working currency.
# Every pack's currency, and the few other dollar-and-pound codes postings use.
OTHER_CODES = ("EUR", "GBP", "AUD")


@lru_cache(maxsize=None)
def _code_after(codes: tuple[str, ...]) -> re.Pattern:
    return re.compile(r"^\s?(" + "|".join(codes) + r")\b", re.I)


def _currency_after(text: str, end: int) -> str:
    codes = tuple(sorted({p.CURRENCY for p in countries.PACKS.values()} | set(OTHER_CODES)))
    m = _code_after(codes).match(text[end:end + 8])
    return m.group(1).upper() if m else _pack().CURRENCY


def _candidates(text: str):
    rx = _rx()
    annual_bounds, hourly_bounds = _bounds("year"), _bounds("hour")
    last_accepted_end = -10**9
    hourly_work = bool(_HOURLY_WORK.search(text))
    for m in rx.range.finditer(text):
        # A list of ranges ("... for Maryland $84,500 - $144,000 for D.C.
        # $96,500 - $164,000 ...") carries its pay wording only at the top. A
        # range that follows an accepted one closely belongs to the same list.
        # Found in the hand-check: job 507's third city was dropped.
        continued = m.start() - last_accepted_end <= LIST_GAP
        low = _amount(m.group(1), m.group(2))
        high = _amount(m.group(3), m.group(4) or m.group(2))
        # "$150-$195k": the k written once applies to both ends.
        if m.group(4) and not m.group(2) and low < 1000:
            low *= 1000
        before = text[max(0, m.start() - CUE_WINDOW):m.start()]
        near = text[max(0, m.start() - VETO_WINDOW):min(len(text), m.end() + VETO_WINDOW)]
        after = text[m.end():m.end() + 40]
        if not (continued or rx.cue.search(before) or rx.cue.search(after)
                or _EQUITY_AFTER.search(after) or rx.hour_after.match(after)):
            continue
        if _VETO.search(near):
            continue
        if (rx.total_label.search(text[max(0, m.start() - LABEL_WINDOW):m.start()])
                and not _SAYS_SALARY.match(after)):
            continue
        if high < low:
            continue
        # The size of the figures decides the period. An hourly-sized range
        # must also say "hour" nearby: "$30 - $40" alone could be anything.
        # The look-back is wide because "the good faith hourly rate estimate
        # for this role is Zone 1: $21.01" puts the word 70 characters away.
        note = ""
        if _as_month(rx, after, low, high, before):
            low, high, period, note = low * 12, high * 12, "year", MONTH_NOTE
        elif annual_bounds[0] <= low and high <= annual_bounds[1]:
            period = "year"
        elif hourly_bounds[0] <= low and high <= hourly_bounds[1]:
            if not (_HOURLY.search(after) or _HOURLY.search(
                    text[max(0, m.start() - HOURLY_WINDOW):m.start()])
                    or rx.cents.search(m.group(0)) or hourly_work
                    or rx.hour_after.match(after)):
                continue
            period = "hour"
        else:
            continue
        # A "range" spanning more than 4x is a parse of two unrelated figures.
        if high > low * 4:
            continue
        last_accepted_end = m.end()
        yield (low, high, period, _snippet(text, m.start(), m.end()) + note,
               _currency_after(text, m.end()))
    for m in rx.min_max.finditer(text):
        low, high = _amount(m.group(1), None), _amount(m.group(2), None)
        for period in ("year", "hour"):
            lo, hi = _bounds(period)
            if lo <= low <= high <= hi and high <= low * 4 and not _VETO.search(m.group(0)):
                if period == "hour" and not _HOURLY.search(text[m.start():m.end() + 40]):
                    break
                yield (low, high, period, _snippet(text, m.start(), m.end()),
                       _currency_after(text, m.end()))
                break


# A single figure is pay only with stronger evidence than a range needs: the
# wording must sit right before it, or a pay unit right after it. The first
# design ignored single figures entirely, on a sample of eight that happened to
# be funding rounds. The full list had 13 postings stating pay that way:
# "$30.00/hour", "Zone 1: $98,700 USD", "On Target Earnings: $125,000".
_SINGLE_VETO = re.compile(
    _VETO.pattern[:-3] + r"|bonus|commission|variable|sign|signing|quota|"
    r"equity|incentive|relocation|home office)\b",
    re.I,
)
SINGLE_CUE_WINDOW = 70
SINGLE_VETO_AFTER = 12
# How far after a single figure a pack's PAY_VETO is read (ADR 0043).
PACK_VETO_AFTER = 30


def _singles(text: str, taken: list[tuple[int, int]]):
    rx = _rx()
    annual_bounds, hourly_bounds = _bounds("year"), _bounds("hour")
    last_end, last_period = -10**9, None
    hourly_work = bool(_HOURLY_WORK.search(text))
    for m in rx.single.finditer(text):
        if any(a <= m.start() < b for a, b in taken):
            continue
        if m.group(2) and m.group(2).lower() in "mb":
            continue                      # "$125M raised", "$1.5B Series F"
        value = _amount(m.group(1), m.group(2))
        before = text[max(0, m.start() - SINGLE_CUE_WINDOW):m.start()]
        after = text[m.end():m.end() + 25]
        # Short after-window: "$52,500 per year), plus variable compensation"
        # must not veto the base figure before it.
        near = text[max(0, m.start() - VETO_WINDOW):m.end() + SINGLE_VETO_AFTER]
        # "Zone 1: $28.85 USD Applicable for: CA, CO, ... Zone 2: $26.93 USD"
        # is one list; the second figure is as far from "hourly" as the list
        # is long. Found in the full audit: four postings lost their Zone 2.
        continued = m.start() - last_end <= LIST_GAP
        if not (continued or rx.single_cue.search(before) or rx.unit_after.search(after)):
            continue
        clause = re.split(r"[,.;\n]", text[m.end():m.end() + PACK_VETO_AFTER])[0]
        if _SINGLE_VETO.search(near) or rx.pack_veto.search(
                text[max(0, m.start() - VETO_WINDOW):m.end()] + clause):
            continue
        note = ""
        if _as_month(rx, after, value, value, before):
            value, period, note = value * 12, "year", MONTH_NOTE
        elif annual_bounds[0] <= value <= annual_bounds[1]:
            period = "year"
        elif hourly_bounds[0] <= value <= hourly_bounds[1]:
            hourly_nearby = (_HOURLY.search(after) or _HOURLY.search(
                text[max(0, m.start() - HOURLY_WINDOW):m.start()]))
            if not (hourly_nearby or (continued and last_period == "hour")
                    or rx.cents.search(m.group(0)) or hourly_work):
                continue
            period = "hour"
        else:
            continue
        last_end, last_period = m.end(), period
        yield (value, value, period, _snippet(text, m.start(), m.end()) + note,
               _currency_after(text, m.end()))


# --- Pay written the French way (a pack with FRENCH_PAY) ----------------------
# The symbol follows the figure, thousands are split by a space (often a
# no-break or narrow no-break one) and cents by a comma: "80 000 $ à
# 95 000 $", "de 80 000 à 95 000 $ par année", "20,00 $/heure". Read only
# when the English reading found nothing, so no English reading changes.
_FR_NUMBER = r"(\d{1,3}(?:[   .]\d{3})+(?:,\d{1,2})?|\d+(?:,\d{1,2})?)"


@lru_cache(maxsize=None)
def _fr_patterns(code: str) -> tuple[re.Pattern, re.Pattern]:
    pack = countries.get(code)
    symbol = (r"\s?" + re.escape(pack.CURRENCY_SYMBOL)
              + rf"(?:\s?{re.escape(pack.CURRENCY)}\b)?")
    return (re.compile(_FR_NUMBER + rf"(?:{symbol})?\s*(?:à|au|et|-|–|—)\s*"
                       + _FR_NUMBER + symbol, re.I),
            re.compile(_FR_NUMBER + symbol + r"(?![\d])", re.I))
_FR_CUE = re.compile(
    r"\b(salaire|rémunération|rémunérations|taux|horaire|fourchette|échelle|"
    r"annuel(?:le)?|par\s+an(?:née)?|traitement)\b", re.I)
_FR_HOURLY = re.compile(
    r"^\s?(?:/\s?h(?:eure|r)?\b|de\s+l['’]heure|par\s+heure|l['’]heure|horaire)", re.I)
_FR_UNIT = re.compile(
    r"^\s?(?:/\s?h(?:eure|r)?\b|de\s+l['’]heure|par\s+heure|/\s?an\b|par\s+an(?:née)?|"
    r"annuel)", re.I)
# Not base pay: funding, budgets, and pay that includes commission ("rémunération
# cible moyenne: 36,00 $/heure" sat under a base of 20,00 $/heure).
_FR_VETO = re.compile(
    r"\b(levée|financement|chiffre\s+d['’]affaires|budget|rembours\w*|allocation|"
    r"prime|primes|commission|commissions|bonis|bonus|cible|variable)\b", re.I)


def _fr_amount(digits: str) -> int:
    whole, _, cents = re.sub(r"[   .]", "", digits).partition(",")
    return round(float(whole + ("." + cents if cents else "")))


def _french(text: str):
    annual_bounds, hourly_bounds = _bounds("year"), _bounds("hour")
    ranges, singles = _fr_patterns(_pack().CODE)
    taken: list[tuple[int, int]] = []
    found = []
    for m in ranges.finditer(text):
        found.append((m, _fr_amount(m.group(1)), _fr_amount(m.group(2))))
        taken.append((m.start(), m.end()))
    for m in singles.finditer(text):
        if not any(a <= m.start() < b for a, b in taken):
            value = _fr_amount(m.group(1))
            found.append((m, value, value))
    for m, low, high in sorted(found, key=lambda f: f[0].start()):
        before = text[max(0, m.start() - SINGLE_CUE_WINDOW):m.start()]
        after = text[m.end():m.end() + 25]
        if not (_FR_CUE.search(before) or _FR_UNIT.search(after)):
            continue
        if _FR_VETO.search(text[max(0, m.start() - VETO_WINDOW):m.end() + SINGLE_VETO_AFTER]):
            continue
        if not low <= high <= low * 4:
            continue
        if annual_bounds[0] <= low and high <= annual_bounds[1]:
            period = "year"
        elif hourly_bounds[0] <= low and high <= hourly_bounds[1] and (
                _FR_HOURLY.search(after) or "," in m.group(0)):
            period = "hour"
        else:
            continue
        yield (low, high, period, _snippet(text, m.start(), m.end()), _pack().CURRENCY)


# --- Pay written the European way (a pack with MIXED_DECIMALS) ---------------
# The symbol or code after the figure, dots for thousands and a comma for
# cents: "60.000 € - 75.000 € brutto pro Jahr", "4.500 € pro Monat",
# "18,50 € pro Stunde" (Germany, ADR 0043). Read only when the English
# readers found nothing, so no English reading changes; its cue, unit and
# veto words are the pack's own.
@lru_cache(maxsize=None)
def _eu_patterns(code: str) -> SimpleNamespace:
    pack = countries.get(code)
    money = (r"\s?(?:" + re.escape(pack.CURRENCY_SYMBOL) + "|" + re.escape(pack.CURRENCY)
             + r"\b)")
    figure = _MIXED_NUMBER + r"\s?([kK])?"
    code_word = re.escape(pack.CURRENCY)
    joins = "|".join(getattr(pack, "RANGE_WORDS", ())) or r"(?!)"
    words = getattr(pack, "PAY_WORDS", ()) + getattr(pack, "HOUR_WORDS", ()) \
        + getattr(pack, "MONTH_WORDS", ())
    return SimpleNamespace(
        range=re.compile(figure + rf"(?:{money})?\s*(?:-|–|—|{joins})\s*"
                         + figure + money + r"(?!\w)", re.I),
        single=re.compile(r"(?<![\d.,])" + figure + money + r"(?!\w)", re.I),
        # The code written before the figure: "EUR 84.000 and 99.000 gross
        # per year", "EUR 60,000 - EUR 70,000" (ADR 0044). The symbol before
        # it is the English reader's.
        pre_range=re.compile(rf"(?<!\w){code_word}\s?" + figure
                             + rf"\s*(?:-|–|—|\band\b|\bto\b|{joins})\s*(?:{code_word}\s?)?"
                             + figure + r"(?![\w.,]\d)", re.I),
        pre_single=re.compile(rf"(?<!\w){code_word}\s?" + figure + r"(?![\w.,]?\d)", re.I),
        cue=re.compile(r"(?<!\w)(?:" + "|".join(getattr(pack, "PAY_CUES", ()) or ["(?!)"])
                       + r")(?!\w)", re.I),
        unit=re.compile(r"^[^\d\n;]{0,20}?(?<!\w)(?:" + "|".join(words or ["(?!)"])
                        + r")(?!\w)", re.I),
        veto=re.compile(r"(?<!\w)(?:" + "|".join(getattr(pack, "PAY_VETO", ()) or ["(?!)"])
                        + r")", re.I),
        unit_veto=re.compile(r"(?<!\w)(?:mio|millionen|mrd|milliarden|umsatz|finanzierung)",
                             re.I),
        hour=re.compile(r"^[^\d\n;]{0,20}?(?<!\w)(?:"
                        + "|".join(getattr(pack, "HOUR_WORDS", ()) or ["(?!)"])
                        + r")(?!\w)", re.I),
    )


def _european(text: str):
    rx, words = _eu_patterns(_pack().CODE), _rx()
    annual_bounds, hourly_bounds = _bounds("year"), _bounds("hour")
    found, taken = [], []
    for pattern in (rx.range, rx.pre_range):
        for m in pattern.finditer(text):
            if not any(a <= m.start() < b for a, b in taken):
                found.append((m, _amount(m.group(1), m.group(2)),
                              _amount(m.group(3), m.group(4) or m.group(2))))
                taken.append((m.start(), m.end()))
    for pattern in (rx.single, rx.pre_single):
        for m in pattern.finditer(text):
            if not any(a <= m.start() < b for a, b in taken):
                value = _amount(m.group(1), m.group(2))
                found.append((m, value, value))
                taken.append((m.start(), m.end()))
    for m, low, high in sorted(found, key=lambda f: f[0].start()):
        before = text[max(0, m.start() - SINGLE_CUE_WINDOW):m.start()]
        after = text[m.end():m.end() + 30]
        if not (rx.cue.search(before) or rx.cue.search(after[:20]) or rx.unit.search(after)):
            continue
        # Before: as far as a cue is read ("Zielvergütung (OTE) in Höhe des
        # Doppelten des Grundgehalts (200.000 bis 300.000 €)"); after: only
        # the rest of its own clause, so "100.000 bis 150.000 €, Zielvergütung
        # (OTE) ..." keeps the base before the comma.
        # After it, only a unit that makes it no wage ("30 Mio. €" is caught
        # before; "12.000.000 € Umsatz" here): "+ Bonus" does not veto the base.
        tail = re.split(r"[,.;\n]", text[m.end():m.end() + SINGLE_VETO_AFTER])[0]
        # The look-back stops at the sentence before ("Wir haben 50 Mio.
        # Nutzer. Gehalt: 70.000 €" is pay; red team).
        back = re.split(r"\.\s|\n", text[max(0, m.start() - SINGLE_CUE_WINDOW):m.start()])[-1]
        if rx.veto.search(back + m.group(0)) or rx.unit_veto.search(tail):
            continue
        if not low <= high <= low * 4:
            continue
        note = ""
        if _as_month(words, after, low, high, before):
            low, high, period, note = low * 12, high * 12, "year", MONTH_NOTE
        elif annual_bounds[0] <= low and high <= annual_bounds[1]:
            period = "year"
        elif hourly_bounds[0] <= low and high <= hourly_bounds[1] and (
                rx.hour.search(after) or re.search(r",\d{2}\b", m.group(0))):
            period = "hour"
        else:
            continue
        yield (low, high, period, _snippet(text, m.start(), m.end()) + note,
               _pack().CURRENCY)


def _snippet(text: str, start: int, end: int) -> str:
    """The pay figure with a little of its own line around it. Never across a
    line break: a posting's title or a heading above the pay is not part of
    it ("Software Developer Expert Remote · Contract · $75/hr Job ...")."""
    begin = max(0, start - 60)
    head = text[begin:start]
    cut = head.rfind("\n")
    if cut >= 0:
        head = head[cut + 1:]
    elif begin and " " in head:
        head = head.split(" ", 1)[1]      # begin on a whole word
    tail = text[end:end + 20].split("\n", 1)[0]
    return " ".join((head + text[start:end] + tail).split())


def _includes_more(text: str, minimum: int) -> bool:
    """A pack's words for a figure that includes something on top of base pay
    ("$140,000 p.a. incl. super", ADR 0045), within 40 characters after the
    figure that was read (the first one written with the minimum's value), in
    the same sentence, and not negated ("not including super"). Such a
    figure is kept as stated, and said."""
    includes = getattr(_pack(), "INCLUDES_WORDS", ())
    if not includes:
        return False
    figure = re.escape(_pack().CURRENCY_SYMBOL) + r"\s?(\d[\d,]*(?:\.\d+)?)\s?([kK])?\b"
    for m in re.finditer(figure, text):
        try:
            value = float(m.group(1).replace(",", "")) * (1000 if m.group(2) else 1)
        except ValueError:
            continue
        if round(value) != minimum:
            continue
        after = text[m.end():m.end() + 40]
        after = re.split(r"\n|\.\s+(?=[A-Z])", after, maxsplit=1)[0]
        return bool(re.search(r"(?<!not )(?<!excluding )(?<!plus )(?:"
                              + "|".join(includes) + ")", after, re.I))
    return False


def extract(text: str | None) -> Salary | None:
    """The posting's pay, or None when it states none we can trust.

    Ranges are preferred. Single figures are read only when no range is.
    """
    text = text or ""
    found = list(_candidates(text))
    if not found:
        taken = [(m.start(), m.end()) for m in _rx().range.finditer(text)]
        found = list(_singles(text, taken))
    if not found and getattr(_pack(), "FRENCH_PAY", False):
        found = list(_french(text))
    if not found and getattr(_pack(), "MIXED_DECIMALS", False):
        found = list(_european(text))
    if not found:
        return None
    # Figures in the working currency win over figures in another; a posting
    # stating only another currency's is kept in that currency.
    home = [c for c in found if c[4] == _pack().CURRENCY]
    found = home or found
    annual = [c for c in found if c[1] and c[2] == "year"]
    chosen = annual or found
    period = chosen[0][2]
    chosen = [c for c in chosen if c[2] == period and c[4] == chosen[0][4]]
    text_out = chosen[0][3]
    if _includes_more(text, min(c[0] for c in chosen)):
        text_out += _pack().INCLUDES_NOTE
    distinct = {(c[0], c[1]) for c in chosen}
    if len(distinct) > 1:
        text_out += f" (+{plural(len(distinct) - 1, 'more range')} combined)"
    return Salary(
        minimum=min(c[0] for c in chosen),
        maximum=max(c[1] for c in chosen),
        period=period,
        text=text_out[:300],
        currency=chosen[0][4],
    )


# --- Pay the boards publish as data (n22) ------------------------------------
# Ashby, Greenhouse and Lever return pay as structured fields when asked, and
# put it nowhere in the description text: measured 2026-09-28, 358 of 463
# Ashby postings said "salary" or "compensation" with no figure beside it.
# A field is the employer's declared range, so it wins over reading the text.
# The rules are the text parser's: base pay only, a year or an hour, plausible
# for its period, several ranges combined.

# Components and range titles that are not base pay. Matched on a whole word.
_NOT_BASE = re.compile(
    r"\b(equity|stock|bonus|commission|ote|on-target|sign[- ]?on|quota|"
    r"variable|incentive|relocation)\b", re.I)


def _plausible(low: int, high: int, period: str) -> bool:
    lo, hi = _bounds(period)
    return lo <= low <= high <= hi


def _money(low: int, high: int, period: str, currency: str) -> str:
    unit = "/yr" if period == "year" else "/hr"
    pack = _pack()
    if currency == pack.CURRENCY:
        sym = pack.CURRENCY_SYMBOL
        fig = f"{sym}{low:,}" if low == high else f"{sym}{low:,}-{sym}{high:,}"
    else:
        fig = f"{low:,}" if low == high else f"{low:,}-{high:,}"
        fig += f" {currency}"
    return fig + unit


def _combine(parts: list[tuple[int, int, str, str | None]], board: str) -> Salary | None:
    """(low, high, period, currency) ranges -> one Salary, or None. A currency
    of None is one the board left out: the working country's is taken.

    Ranges in the working currency win over others (the floor and the
    ranking compare it: dollars in the US); annual over hourly, as in the text
    parser; then the lowest minimum and the highest maximum (ADR 0006
    decision 2).
    """
    parts = [p for p in parts if p[2] in ("year", "hour") and _plausible(*p[:3])]
    if not parts:
        return None
    # A fifth item: whether the board stated the currency.
    parts = [(*p[:3], p[3] or _pack().CURRENCY, bool(p[3])) for p in parts]
    home = [p for p in parts if p[3] == _pack().CURRENCY]
    parts = home or [p for p in parts if p[3] == parts[0][3]]
    parts = [p for p in parts if p[2] == "year"] or parts
    low, high = min(p[0] for p in parts), max(p[1] for p in parts)
    period, currency = parts[0][2], parts[0][3]
    text = f"{board} pay field: {_money(low, high, period, currency)}"
    distinct = {(p[0], p[1]) for p in parts}
    if len(distinct) > 1:
        text += f" ({len(distinct)} ranges combined)"
    pay = Salary(low, high, period, text, currency, "field")
    if not all(p[4] for p in parts):
        object.__setattr__(pay, "stated", False)   # not a field
    return pay


def in_country(pay: Salary | None, code: str | None) -> Salary | None:
    """A board's pay field that left out the currency, on a posting in one
    country (`code`): that country's currency, whichever country the tool is
    working in. A bare "$" on a posting in Canada alone is Canada's dollar,
    never compared with a floor in US dollars (review of the country switch,
    2026-12-06). A stated currency, or a figure read from text, is left be."""
    if pay is None or pay.stated or pay.source != "field" or not code:
        return pay
    pack = countries.get(code)
    if pack.CURRENCY == pay.currency:
        return pay
    text = (f"{pay.text} (no currency given: read as {pack.CURRENCY}, "
            f"the posting is in {pack.NAME})")
    return replace(pay, currency=pack.CURRENCY, text=text)


def _pair(low, high) -> tuple[int, int] | None:
    low = low if low is not None else high
    high = high if high is not None else low
    if low is None:
        return None
    return int(round(float(low))), int(round(float(high)))


def from_ashby(compensation: dict | None) -> Salary | None:
    """Ashby's `compensation` (posting API, includeCompensation=true).

    Salary components only: EquityCashValue, Bonus and Commission sit in the
    same list. Interval is "1 YEAR" or "1 HOUR"; anything else is left unknown.
    """
    if not compensation:
        return None
    components = [c for tier in compensation.get("compensationTiers") or []
                  for c in tier.get("components") or []]
    components = components or compensation.get("summaryComponents") or []
    parts = []
    for c in components:
        if c.get("compensationType") != "Salary":
            continue
        period = {"1 YEAR": "year", "1 HOUR": "hour"}.get(
            str(c.get("interval") or "").upper())
        pair = _pair(c.get("minValue"), c.get("maxValue"))
        if period and pair:
            parts.append((*pair, period,
                          str(c.get("currencyCode") or "").upper() or None))
    return _combine(parts, "Ashby")


def from_greenhouse(ranges: list | None) -> Salary | None:
    """Greenhouse's `pay_input_ranges` (job board API, pay_transparency=true).

    In cents, and with no interval field: the period is in the range's own
    title ("Hourly Pay Range (CA Only)") or, failing that, in the size of the
    figure -- and an hourly-sized figure that does not say "hour" is refused,
    exactly as ADR 0006 refuses it in text.
    """
    parts = []
    for r in ranges or []:
        title = str(r.get("title") or "")
        if _NOT_BASE.search(title):
            continue
        lo, hi = r.get("min_cents"), r.get("max_cents")
        pair = _pair(lo / 100 if lo is not None else None,
                     hi / 100 if hi is not None else None)
        if not pair:
            continue
        if re.search(r"\bhour", title, re.I):
            period = "hour"
        elif pair[1] >= _bounds("year")[0]:
            period = "year"
        else:
            continue
        parts.append((*pair, period,
                      str(r.get("currency_type") or "").upper() or None))
    return _combine(parts, "Greenhouse")


def from_lever(salary_range: dict | None) -> Salary | None:
    """Lever's `salaryRange` {min, max, currency, interval}."""
    if not salary_range:
        return None
    period = {"per-year-salary": "year", "per-hour-wage": "hour"}.get(
        str(salary_range.get("interval") or ""))
    pair = _pair(salary_range.get("min"), salary_range.get("max"))
    if not period or not pair:
        return None
    return _combine([(*pair, period,
                      str(salary_range.get("currency") or "").upper() or None)],
                    "Lever")


def from_recruitee(salary: dict | None) -> Salary | None:
    """Recruitee's `salary` {min, max, period, currency}; figures are strings.

    Boards fill in the period and currency with no figures at all (one board
    measured on 2026-10-07: 27 of 37 postings), and some pay by the month;
    only a year or an hour with a figure counts, as everywhere else."""
    if not salary:
        return None
    period = {"year": "year", "hour": "hour"}.get(str(salary.get("period") or ""))
    try:
        pair = _pair(salary.get("min") or None, salary.get("max") or None)
    except ValueError:
        return None
    if not period or not pair:
        return None
    return _combine([(*pair, period,
                      str(salary.get("currency") or "").upper() or None)],
                    "Recruitee")


def columns(salary: Salary | None) -> dict[str, object]:
    """The jobs-table columns for a result. None clears them all."""
    if salary is None:
        return {"salary_min": None, "salary_max": None, "salary_period": None,
                "salary_text": None, "salary_currency": None, "salary_source": None}
    return {"salary_min": salary.minimum, "salary_max": salary.maximum,
            "salary_period": salary.period, "salary_text": salary.text,
            "salary_currency": salary.currency, "salary_source": salary.source}


def from_row(row) -> Salary | None:
    """Stored pay, for COMPARING: the floor and the pay ranking.

    Only the working currency compares with itself (dollars in the US). A
    figure in another currency is stored and shown, and is unknown here --
    which the floor never rejects (ADR 0001 decision 4) and the ranking does
    not reward.
    """
    get = row.get if hasattr(row, "get") else (lambda k: row[k] if k in row.keys() else None)
    low, high = get("salary_min"), get("salary_max")
    if low is None or high is None:
        return None
    home = _pack().CURRENCY
    currency = (get("salary_currency") or home).upper()
    if currency != home:
        return None
    return Salary(int(low), int(high), get("salary_period") or "year",
                  get("salary_text") or "", currency, get("salary_source") or "text")
