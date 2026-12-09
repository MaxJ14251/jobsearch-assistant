"""Build the United Kingdom's shipped data files in jsa/resources/data/gb/ from ONS.

Run it and diff:

    python tools/build_gb_data.py --out jsa/resources/data --cache <somewhere>

It asks the Office for National Statistics' Open Geography portal (public
ArcGIS feature services) plain queries, so nothing is bulk-downloaded, and
prints the count and SHA-256 of each file it writes (gzip with mtime=0, so
the same answers give the same bytes). --cache keeps the answers (a few MB
of JSON) so a second run asks for nothing.

This is a BUILD tool, as tools/build_ca_data.py is: nothing in jsa/ imports it.

Sources and licence (ADR 0041). Every layer is ONS's, under the Open
Government Licence v3.0:
  "Source: Office for National Statistics licensed under the Open Government
  Licence v.3.0. Contains OS data (c) Crown copyright and database right 2025.
  Contains Royal Mail data (c) Royal Mail copyright and database right 2025."

  BUA_2022_GB, built-up areas 2022 (England, Wales, Scotland)
                              -> data/gb/gb_places.csv.gz  (a point per town)
  ONSPD_NOV_2025_UK, the postcode directory, averaged per postcode district
  on the server (live postcodes only)
                              -> data/gb/gb_postcode_districts.csv.gz
  Local_Authority_Districts_December_2024_Boundaries_UK_BUC
                              -> Belfast's point (the city is its council)
  London: the centre of postcode district WC2N (Charing Cross), see london()
  Countries_December_2024_Boundaries_UK_BUC
                              -> data/gb/gb_outline.json.gz (the national map)

Northern Ireland's postcodes ("BT...") are left out of the postcode file:
ONS's licence page says they need a licence from Land and Property Services
for anything beyond internal business use, and this repository is public.
Only the outward code ("SW1A", the postcode district) is kept: the app never
stores or looks up a full postcode, as Canada keeps only "M5V" (ADR 0037).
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

ONS = "https://services1.arcgis.com/ESMARspQHYMw9BZ9/arcgis/rest/services/"
BUA = ONS + "BUA_2022_GB/FeatureServer/0/query"
ONSPD = ONS + "ONSPD_NOV_2025_UK/FeatureServer/0/query"
LAD = ONS + "Local_Authority_Districts_December_2024_Boundaries_UK_BUC/FeatureServer/0/query"
COUNTRIES = ONS + "Countries_December_2024_Boundaries_UK_BUC/FeatureServer/0/query"
UA = "jobsearch-assistant data build (tools/build_gb_data.py)"
DELAY = 1.0          # seconds between requests: one at a time, politely
PAGE = 1000

# Built-up area codes by their first three characters: the nation each is in.
# K08 areas cross the England-Wales border (Chester, Hay-on-Wye). Listed in
# both, a bare "Chester" would name two places and find neither, so they are
# England's, where Chester, the one large town among the ten, is.
NATIONS = {"E63": ("ENG",), "W45": ("WLS",), "S45": ("SCT",), "K08": ("ENG",)}
COUNTRY_CODES = {"E92000001": "ENG", "W92000004": "WLS", "S92000003": "SCT",
                 "N92000002": "NIR"}

# One name in one nation more than once ("Newport" four times in England):
# the largest built-up area keeps the name only when it is at least this
# many times the next one's area. Otherwise no town keeps it, and a posting
# naming it stays unplaced rather than guessed (places.py's rule).
DOMINANT = 4.0

# Outline rings smaller than this (square degrees) are dropped: the Scottish
# islands have hundreds of islets that show as nothing at national scale.
MIN_RING = 0.002
OUTLINE_OFFSET = 0.01


def _get(url: str, params: dict, cache: Path | None, name: str) -> dict:
    cached = cache / name if cache else None
    if cached and cached.exists():
        print(f"  cached  {name}")
        return json.loads(cached.read_bytes())
    print(f"  fetch   {name}")
    time.sleep(DELAY)
    req = urllib.request.Request(f"{url}?{urllib.parse.urlencode(params)}",
                                 headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=600) as resp:
        body = resp.read()
    data = json.loads(body)
    if "error" in data:
        raise SystemExit(f"ONS refused the query {name}: {data['error']}")
    if cached:
        cached.parent.mkdir(parents=True, exist_ok=True)
        cached.write_bytes(body)
    return data


def _pages(url: str, params: dict, cache: Path | None, tag: str) -> list[dict]:
    out, start = [], 0
    while True:
        data = _get(url, {**params, "resultOffset": str(start),
                          "resultRecordCount": str(PAGE), "f": "json"},
                    cache, f"ons_{tag}_{start}.json")
        feats = data.get("features") or []
        out.extend(feats)
        if len(feats) < PAGE and not data.get("exceededTransferLimit"):
            return out
        start += PAGE


def _plain(name: str) -> str:
    """"Newport (Isle of Wight)" -> "Newport": ONS's own disambiguator."""
    return re.sub(r"\s*\(.*?\)\s*$", "", name or "").strip()


def build_places(feats: list[dict], extra: list[tuple[str, str, float, float]]
                 ) -> tuple[list[tuple[str, str, float, float]], int]:
    """(name, nation, lat, lon) per town name, plus its Welsh and Gaelic
    names; and how many names were left out as shared (DOMINANT)."""
    by_key: dict[tuple[str, str], list[tuple[float, float, float]]] = {}
    for f in feats:
        a = f["attributes"]
        nations = NATIONS.get((a["BUA22CD"] or "")[:3])
        if not nations:
            continue
        names = {_plain(a["BUA22NM"])}
        for other in (a.get("BUA22NMW"), a.get("BUA22NMG")):
            if other and other.strip():
                names.add(_plain(other))
        point = (float(a.get("Shape__Area") or 0), round(a["LAT"], 4), round(a["LONG"], 4))
        for nation in nations:
            for name in names:
                if name:
                    by_key.setdefault((name, nation), []).append(point)
    rows, shared = [], 0
    for (name, nation), points in by_key.items():
        points.sort(reverse=True)
        if len(points) > 1 and points[0][0] < DOMINANT * points[1][0]:
            shared += 1
            continue
        rows.append((name, nation, points[0][1], points[0][2]))
    taken = {(n, s) for n, s, _, _ in rows}
    rows += [r for r in extra if (r[0], r[1]) not in taken]
    return sorted(rows), shared


def postcode_districts(cache: Path | None) -> list[tuple[str, float, float]]:
    """(district, lat, lon): the mean point of each district's live
    postcodes, averaged by ONS's own server. Asked one postcode area letter
    at a time, so no answer is near the page limit. No "BT" (see above)."""
    stats = json.dumps([
        {"statisticType": "avg", "onStatisticField": "lat", "outStatisticFieldName": "lat"},
        {"statisticType": "avg", "onStatisticField": "long", "outStatisticFieldName": "lon"},
        {"statisticType": "count", "onStatisticField": "OBJECTID",
         "outStatisticFieldName": "n"}])
    rows = []
    for letter in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
        data = _get(ONSPD, {
            "where": f"pcds LIKE '{letter}%' AND doterm IS NULL AND lat < 90",
            "outStatistics": stats,
            "groupByFieldsForStatistics": "SUBSTRING(pcds,1,CHAR_LENGTH(pcds)-4)",
            "f": "json"}, cache, f"ons_onspd_{letter}.json")
        feats = data.get("features") or []
        if data.get("exceededTransferLimit") or len(feats) >= 2000:
            raise SystemExit(f"postcode area {letter}: answer was cut short")
        for f in feats:
            a = f["attributes"]
            district = (a["EXPR_1"] or "").strip().upper()
            if district and not district.startswith("BT") and a["lat"] is not None:
                rows.append((district, round(a["lat"], 4), round(a["lon"], 4)))
    return sorted(rows)


def belfast(cache: Path | None) -> list[tuple[str, str, float, float]]:
    data = _get(LAD, {"where": "LAD24NM = 'Belfast'", "outFields": "LAD24NM,LAT,LONG",
                      "returnGeometry": "false", "f": "json"}, cache, "ons_lad_belfast.json")
    a = data["features"][0]["attributes"]
    return [("Belfast", "NIR", round(a["LAT"], 4), round(a["LONG"], 4))]


def london(districts: list[tuple[str, float, float]]) -> list[tuple[str, str, float, float]]:
    """London is no single built-up area in the 2022 data (its boroughs are
    each one), so it is placed at Charing Cross, the point UK road distances
    to London are measured from: the centre of its postcode district, WC2N."""
    lat, lon = next((la, lo) for d, la, lo in districts if d == "WC2N")
    return [("London", "ENG", lat, lon)]


def build_outline(cache: Path | None) -> dict[str, list]:
    feats = _pages(COUNTRIES, {"where": "1=1", "outFields": "CTRY24CD",
                               "returnGeometry": "true", "outSR": "4326",
                               "geometryPrecision": "4"}, cache, "countries")
    out: dict[str, list] = {}
    for f in feats:
        nation = COUNTRY_CODES[f["attributes"]["CTRY24CD"]]
        for ring in (f.get("geometry") or {}).get("rings") or []:
            ring = [(x, y) for x, y in ring]
            if _area(ring) < MIN_RING:
                continue
            pts = simplify(ring, OUTLINE_OFFSET)
            if len(pts) >= 4:
                out.setdefault(nation, []).append([[round(x, 3), round(y, 3)] for x, y in pts])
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
    dest = args.out / "gb"
    dest.mkdir(parents=True, exist_ok=True)

    bua = _pages(BUA, {"where": "1=1", "outFields": "BUA22CD,BUA22NM,BUA22NMW,BUA22NMG,"
                       "LAT,LONG,Shape__Area", "returnGeometry": "false",
                       "orderByFields": "OBJECTID"}, args.cache, "bua")
    districts = postcode_districts(args.cache)
    places, shared = build_places(bua, belfast(args.cache) + london(districts))
    outline = build_outline(args.cache)
    print(f"built-up areas read {len(bua)}; names shared within a nation, left out {shared}")

    files = {
        "gb_places.csv.gz": (_csv(["name", "state", "lat", "lon"], places), len(places)),
        "gb_postcode_districts.csv.gz": (_csv(["district", "lat", "lon"], districts),
                                         len(districts)),
        "gb_outline.json.gz": (json.dumps(outline, separators=(",", ":")).encode("utf-8"),
                               sum(len(v) for v in outline.values())),
    }
    for name, (payload, count) in files.items():
        digest = write_gz(dest / name, payload)
        print(f"{name:30} {count:6} rows  sha256 {digest}")
    print("Source: Office for National Statistics licensed under the Open Government "
          "Licence v.3.0. Contains OS data (c) Crown copyright and database right 2025. "
          "Contains Royal Mail data (c) Royal Mail copyright and database right 2025.")


if __name__ == "__main__":
    main()
