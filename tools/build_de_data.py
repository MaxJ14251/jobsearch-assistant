"""Build Germany's shipped data files in jsa/resources/data/de/ from the BKG's VG250.

Run it and diff:

    python tools/build_de_data.py --out jsa/resources/data --cache <somewhere>

It asks the BKG's public WFS (Verwaltungsgebiete 1:250 000, VG250) plain
GetFeature queries, one page at a time, waits a second between requests,
keeps every answer in --cache so a second run asks for nothing, and prints
each file's row count and SHA-256 (gzip with mtime=0, so the same answers
give the same bytes).

This is a BUILD tool, as tools/build_gb_data.py is: nothing in jsa/ imports it.

Source and licence (ADR 0044). The data files stay under the source's
licence, Datenlizenz Deutschland – Namensnennung 2.0, not this repository's:
  "© BKG (2026) dl-de/by-2-0 (Daten verändert), Datenquellen:
  https://sgx.geodatenzentrum.de/web_public/gdz/datenquellen/datenquellen_vg_nuts.pdf"

  vg250_pk   the municipalities' points (name, key, lat, lon)
                              -> data/de/de_places.csv.gz  (a point per town)
  vg250_gem  the municipalities' areas, to keep a shared name for the
             clearly larger one only
  vg250_krs  the districts: which municipalities are independent cities
             ("Kreisfreie Stadt"), printed for the pack's LARGE_CITIES
  vg250_lan  the 16 states   -> data/de/de_outline.json.gz (the national map)

No postcodes: no open official PLZ data exists (ADR 0044).
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_map_data import _area, simplify, write_gz  # noqa: E402

WFS = "https://sgx.geodatenzentrum.de/wfs_vg250"
UA = "jobsearch-assistant data build (tools/build_de_data.py)"
DELAY = 1.0          # seconds between requests: one at a time, politely
PAGE = 1000
CREDIT = ("© BKG (2026) dl-de/by-2-0 (Daten verändert), Datenquellen: "
          "https://sgx.geodatenzentrum.de/web_public/gdz/datenquellen/datenquellen_vg_nuts.pdf")

# The 16 states by the first two digits of the official municipality key
# (AGS), as ISO 3166-2:DE codes.
STATE_CODES = {"01": "SH", "02": "HH", "03": "NI", "04": "HB", "05": "NW", "06": "HE",
               "07": "RP", "08": "BW", "09": "BY", "10": "SL", "11": "BE", "12": "BB",
               "13": "MV", "14": "SN", "15": "ST", "16": "TH"}

# One name in Germany more than once ("Neustadt" dozens of times): the
# largest municipality keeps it only when it is at least this many times the
# next one's area, as the UK's build does (ADR 0041, decision 8).
DOMINANT = 4.0

# A name with a qualifier ("Halle (Saale)", "Freiburg im Breisgau",
# "Frankfurt am Main"): postings mostly write the first part, so it is added
# as another name for the same point, and kept only if DOMINANT allows.
QUALIFIER = re.compile(r"^(.+?)\s+(?:\(.*\)|(?:am|an der|an den|im|in der|ob der|bei|"
                       r"vor der)\s+.+)$")
# The districts that are one city: "Kreisfreie Stadt", and Baden-Württemberg's
# "Stadtkreis". Hannover, Aachen and Saarbrücken each seat a regional
# association instead, and are cities of that size too.
CITY_DISTRICTS = ("Kreisfreie Stadt", "Stadtkreis")
REGIONAL_SEATS = ("Hannover", "Aachen", "Saarbrücken")
MIN_RING = 0.002
OUTLINE_OFFSET = 0.01


def _get(params: dict, cache: Path | None, name: str) -> dict:
    cached = cache / name if cache else None
    if cached and cached.exists():
        print(f"  cached  {name}")
        return json.loads(cached.read_bytes())
    print(f"  fetch   {name}")
    time.sleep(DELAY)
    query = {"SERVICE": "WFS", "VERSION": "2.0.0", "REQUEST": "GetFeature",
             "OUTPUTFORMAT": "application/json", "SRSNAME": "EPSG:4326", **params}
    req = urllib.request.Request(f"{WFS}?{urllib.parse.urlencode(query)}",
                                 headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=600) as resp:
        body = resp.read()
    data = json.loads(body)
    if cached:
        cached.parent.mkdir(parents=True, exist_ok=True)
        cached.write_bytes(body)
    return data


def _pages(layer: str, cache: Path | None, extra: dict | None = None) -> list[dict]:
    out, start = [], 0
    while True:
        data = _get({"TYPENAMES": f"vg250:{layer}", "COUNT": str(PAGE),
                     "STARTINDEX": str(start), "SORTBY": "objid", **(extra or {})},
                    cache, f"de_{layer}_{start}.json")
        feats = data.get("features") or []
        out.extend(feats)
        if len(feats) < PAGE:
            return out
        start += PAGE


def _polygons(geometry: dict | None) -> list[list[tuple[float, float]]]:
    if not geometry:
        return []
    coords = geometry.get("coordinates") or []
    if geometry.get("type") == "Polygon":
        coords = [coords]
    return [[(x, y) for x, y in poly[0]] for poly in coords if poly]


def spellings(name: str) -> list[str]:
    """Other ways a posting writes the same name: "München" as "Muenchen",
    "Gießen" as "Giessen". Folding accents ("Munchen") the pack does itself."""
    out = []
    swapped = (name.replace("ä", "ae").replace("ö", "oe").replace("ü", "ue")
               .replace("Ä", "Ae").replace("Ö", "Oe").replace("Ü", "Ue").replace("ß", "ss"))
    if swapped != name:
        out.append(swapped)
    if "ß" in name:
        out.append(name.replace("ß", "ss"))
    return list(dict.fromkeys(out))


def build_places(points: list[dict], areas: dict[str, float], cities: set[str] = frozenset()
                 ) -> tuple[list[tuple[str, str, float, float]], int]:
    """(name, state, lat, lon) per name, each municipality under its own name,
    its short name and its other spellings; and how many names were dropped
    as shared (DOMINANT). A city in `cities` (keys of the independent cities
    and of Hannover, Aachen and Saarbrücken) keeps a name it shares: "Essen"
    is the city of 580,000, not Essen (Oldenburg), whatever their areas."""
    by_name: dict[str, list[tuple[float, str, str, float, float]]] = {}
    seen: set[str] = set()
    for f in points:
        a = f["properties"]
        ags = a.get("ags") or ""
        if ags in seen or ags[:2] not in STATE_CODES:
            continue
        seen.add(ags)
        name = (a.get("gen") or "").strip()
        lat, lon = a.get("lat_dez"), a.get("lon_dez")
        if not name or lat is None or lon is None:
            continue
        names = [name]
        short = QUALIFIER.match(name)
        if short:
            names.append(short.group(1).strip())
        for n in list(names):
            names += spellings(n)
        size = float("inf") if ags in cities else areas.get(ags, 0.0)
        point = (size, STATE_CODES[ags[:2]], round(lat, 4), round(lon, 4))
        for n in dict.fromkeys(names):
            by_name.setdefault(n.lower(), []).append((point[0], n, *point[1:]))
    rows, shared = [], 0
    for entries in by_name.values():
        entries.sort(reverse=True)
        if len(entries) > 1 and entries[0][0] < DOMINANT * entries[1][0]:
            shared += 1
            continue
        _, name, state, lat, lon = entries[0]
        rows.append((name, state, lat, lon))
    return sorted(rows), shared


def build_outline(cache: Path | None) -> dict[str, list]:
    feats = _pages("vg250_lan", cache, {"PROPERTYNAME": "ags,gf,geom"})
    out: dict[str, list] = {}
    for f in feats:
        a = f["properties"]
        if a.get("gf") != 4:
            continue
        state = STATE_CODES[a["ags"][:2]]
        for ring in _polygons(f.get("geometry")):
            if _area(ring) < MIN_RING:
                continue
            pts = simplify(ring, OUTLINE_OFFSET)
            if len(pts) >= 4:
                out.setdefault(state, []).append([[round(x, 3), round(y, 3)] for x, y in pts])
    return dict(sorted(out.items()))


def _csv(header: list[str], rows) -> bytes:
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(header)
    w.writerows(rows)
    return buf.getvalue().encode("utf-8")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", type=Path, default=Path("jsa/resources/data"))
    ap.add_argument("--cache", type=Path, default=None)
    args = ap.parse_args()
    dest = args.out / "de"
    dest.mkdir(parents=True, exist_ok=True)

    points = _pages("vg250_pk", args.cache, {"PROPERTYNAME": "objid,ags,gen,lat_dez,lon_dez"})
    areas: dict[str, float] = {}
    for f in _pages("vg250_gem", args.cache, {"PROPERTYNAME": "objid,ags,gf,geom"}):
        if f["properties"].get("gf") == 4:
            ags = f["properties"]["ags"]
            areas[ags] = areas.get(ags, 0.0) + sum(map(_area, _polygons(f.get("geometry"))))
    districts = _pages("vg250_krs", args.cache, {"PROPERTYNAME": "objid,ags,gen,bez,gf"})
    independent = [f["properties"] for f in districts
                   if f["properties"].get("bez") in CITY_DISTRICTS
                   and f["properties"].get("gf") == 4]
    cities = sorted(a["gen"] for a in independent)
    keys = {a["ags"] for a in independent}
    city_keys = {f["properties"]["ags"] for f in points
                 if f["properties"]["ags"][:5] in keys
                 or f["properties"].get("gen") in REGIONAL_SEATS}
    places, shared = build_places(points, areas, city_keys)
    outline = build_outline(args.cache)
    print(f"municipality points read {len(points)}; names shared within Germany, "
          f"left out {shared}")
    print(f"independent cities (Kreisfreie Stadt, Stadtkreis) {len(cities)}:")
    print("  " + "; ".join(cities))

    files = {
        "de_places.csv.gz": (_csv(["name", "state", "lat", "lon"], places), len(places)),
        "de_outline.json.gz": (json.dumps(outline, separators=(",", ":")).encode("utf-8"),
                               sum(len(v) for v in outline.values())),
    }
    for name, (payload, count) in files.items():
        digest = write_gz(dest / name, payload)
        print(f"{name:30} {count:6} rows  sha256 {digest}")
    print(CREDIT)


if __name__ == "__main__":
    main()
