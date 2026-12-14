"""Build Australia's shipped data files in jsa/resources/data/au/ from the ABS.

Run it and diff:

    python tools/build_au_data.py --out jsa/resources/data --cache <somewhere>

It asks the ABS's public ArcGIS services plain queries, one page at a time,
waits a second between requests, keeps every answer in --cache so a second
run asks for nothing, and prints each file's row count and SHA-256 (gzip with
mtime=0, so the same answers give the same bytes). It also prints the tie
list: Western Australian and Northern Territory towns whose names the US
(Washington) or Canada (the Northwest Territories) also has under the same
code; "Town, WA" for those is decided as main decides it (ADR 0046).

This is a BUILD tool, as tools/build_gb_data.py is: nothing in jsa/ imports it.

Sources and licence (ADR 0046). Based on Australian Bureau of Statistics
data, CC BY 4.0 (https://www.abs.gov.au/website-privacy-copyright-and-disclaimer):

  Urban Centres and Localities (UCL) 2021, ASGS Edition 3
      https://geo.abs.gov.au/arcgis/rest/services/ASGS2021/UCL/FeatureServer/0
      -> data/au/au_places.csv.gz     (a point inside each, its state)
  Postal Areas (POA) 2026, ASGS Edition 4
      https://geo.abs.gov.au/arcgis/rest/services/ASGS2026/POA/FeatureServer/0
      -> data/au/au_postcodes.csv.gz  (a point inside each)
  States and Territories (STE_GEN) 2026, generalised
      https://geo.abs.gov.au/arcgis/rest/services/ASGS2026/STE/MapServer/1
      -> data/au/au_outline.json.gz   (the eight, for the national map)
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
from build_map_data import _area, point_on_land, simplify, write_gz  # noqa: E402

UA = "jobsearch-assistant data build (tools/build_au_data.py)"
DELAY = 1.0
PAGE = 500
UCL = "https://geo.abs.gov.au/arcgis/rest/services/ASGS2021/UCL/FeatureServer/0/query"
POA = "https://geo.abs.gov.au/arcgis/rest/services/ASGS2026/POA/FeatureServer/0/query"
STE = "https://geo.abs.gov.au/arcgis/rest/services/ASGS2026/STE/MapServer/1/query"
CREDIT = "Based on Australian Bureau of Statistics data, CC BY 4.0."

# ISO 3166-2:AU, by the ABS state names. "Other Territories" is left out.
STATE_CODES = {
    "New South Wales": "NSW", "Victoria": "VIC", "Queensland": "QLD",
    "South Australia": "SA", "Western Australia": "WA", "Tasmania": "TAS",
    "Northern Territory": "NT", "Australian Capital Territory": "ACT",
}
# Rows that are no place: "Remainder of State", "Migratory - Offshore -
# Shipping", "No usual address", "Outside Australia".
NOT_A_PLACE = re.compile(r"remainder of|migratory|no usual address|outside australia",
                         re.I)
# "Perth (WA)", "Clunes (L) (Vic.)": the state in brackets and the "(L)" that
# marks a locality are dropped; the state is taken from the row.
BRACKETED_STATE = re.compile(r"(?:\s*\((?:L|NSW|Vic\.?|Qld|SA|WA|Tas\.?|NT|ACT)\))+\s*$")
# A centre across a state border is split, each part named for its town:
# "Canberra - Queanbeyan (Canberra Part)" is Canberra.
PART = re.compile(r"^.+ - .+ \((.+) Part\)$")
DOMINANT = 4.0                 # ADR 0041, decision 8
GENERALISE = 0.001             # degrees, asked of the server: a point inside is all we need
MIN_RING = 0.002
OUTLINE_OFFSET = 0.02


def _get(url: str, params: dict, cache: Path | None, name: str) -> dict:
    cached = cache / name if cache else None
    if cached and cached.exists():
        print(f"  cached  {name}")
        return json.loads(cached.read_bytes())
    print(f"  fetch   {name}")
    time.sleep(DELAY)
    req = urllib.request.Request(url + "?" + urllib.parse.urlencode(params),
                                 headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=300) as resp:
        body = resp.read()
    data = json.loads(body)
    if "error" in data:
        raise RuntimeError(f"{name}: {data['error']}")
    if cached:
        cached.parent.mkdir(parents=True, exist_ok=True)
        cached.write_bytes(body)
    return data


def _all(url: str, fields: str, prefix: str, cache: Path | None) -> list[dict]:
    out, offset = [], 0
    while True:
        data = _get(url, {"where": "1=1", "outFields": fields, "returnGeometry": "true",
                          "outSR": 4326, "f": "geojson", "orderByFields": fields.split(",")[0],
                          "maxAllowableOffset": GENERALISE, "geometryPrecision": 5,
                          "resultOffset": offset, "resultRecordCount": PAGE},
                    cache, f"{prefix}_{offset}.json")
        feats = data.get("features") or []
        out.extend(feats)
        if len(feats) < PAGE:
            return out
        offset += PAGE


def _rings(geometry: dict | None) -> list[list[tuple[float, float]]]:
    if not geometry:
        return []
    coords = geometry.get("coordinates") or []
    if geometry.get("type") == "Polygon":
        coords = [coords]
    return [[(x, y) for x, y in poly[0]] for poly in coords if poly and len(poly[0]) >= 4]


def build_places(features: list[dict]) -> tuple[list[tuple], int, list[str]]:
    by_name: dict[str, list[tuple]] = {}
    renamed = []
    for f in features:
        a = f["properties"]
        name = (a.get("ucl_name_2021") or "").strip()
        code = STATE_CODES.get((a.get("state_name_2021") or "").strip())
        rings = _rings(f.get("geometry"))
        if not name or not code or not rings or NOT_A_PLACE.search(name):
            continue
        plain = BRACKETED_STATE.sub("", name)
        part = PART.match(plain)
        if part:
            plain = part.group(1)
        if plain != name:
            renamed.append(f"{name} -> {plain}, {code}")
        lon, lat = point_on_land(rings)
        size = float(a.get("area_albers_sqkm") or 0)
        by_name.setdefault(plain.lower(), []).append(
            (size, plain, code, round(lat, 4), round(lon, 4)))
    rows, shared = [], 0
    for entries in by_name.values():
        entries.sort(reverse=True)
        if len(entries) > 1 and entries[0][0] < DOMINANT * entries[1][0]:
            shared += 1
            continue
        rows.append(entries[0][1:])
    return sorted(rows), shared, renamed


def build_postcodes(features: list[dict]) -> list[tuple[str, float, float]]:
    rows = {}
    for f in features:
        code = (f["properties"].get("POA_CODE_2026") or "").strip()
        rings = _rings(f.get("geometry"))
        if re.fullmatch(r"\d{4}", code) and rings:
            lon, lat = point_on_land(rings)
            rows[code] = (round(lat, 4), round(lon, 4))
    return sorted((c, *p) for c, p in rows.items())


def build_outline(features: list[dict]) -> dict[str, list]:
    out: dict[str, list] = {}
    for f in features:
        code = STATE_CODES.get((f["properties"].get("STATE_NAME_2026") or "").strip())
        if not code:
            continue
        for ring in _rings(f.get("geometry")):
            if _area(ring) < MIN_RING:
                continue
            pts = simplify(ring, OUTLINE_OFFSET)
            if len(pts) >= 4:
                out.setdefault(code, []).append([[round(x, 3), round(y, 3)] for x, y in pts])
    return dict(sorted(out.items()))


def ties(places: list[tuple]) -> list[str]:
    """WA towns Washington also has, NT towns the Northwest Territories also
    has, read from the US and Canadian packs' own shipped data."""
    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root))
    from jsa import countries
    from jsa import places as jplaces
    out = []
    for name, code, _, _ in places:
        other = {"WA": "US", "NT": "CA"}.get(code)
        if other:
            with countries.using(other):
                if jplaces.resolve(name, code) is not None:
                    out.append(f"{name}, {code} ({other})")
    return out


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
    dest = args.out / "au"
    dest.mkdir(parents=True, exist_ok=True)

    ucl = _all(UCL, "ucl_code_2021,ucl_name_2021,state_name_2021,area_albers_sqkm",
               "au_ucl", args.cache)
    places, shared, renamed = build_places(ucl)
    postcodes = build_postcodes(_all(POA, "POA_CODE_2026", "au_poa", args.cache))
    outline = build_outline(_all(STE, "STATE_CODE_2026,STATE_NAME_2026", "au_ste",
                                 args.cache))
    print(f"UCL rows {len(ucl)}; names shared within Australia, left out {shared}")
    print(f"renamed ({len(renamed)}): " + "; ".join(renamed))
    tie = ties(places)
    print(f"ties, decided as main decides them ({len(tie)}): " + "; ".join(tie))
    files = {
        "au_places.csv.gz": (_csv(["name", "state", "lat", "lon"], places), len(places)),
        "au_postcodes.csv.gz": (_csv(["code", "lat", "lon"], postcodes), len(postcodes)),
        "au_outline.json.gz": (json.dumps(outline, separators=(",", ":")).encode("utf-8"),
                               sum(len(v) for v in outline.values())),
    }
    for name, (payload, count) in files.items():
        digest = write_gz(dest / name, payload)
        print(f"{name:30} {count:6} rows  sha256 {digest}")
    print(CREDIT)


if __name__ == "__main__":
    main()
