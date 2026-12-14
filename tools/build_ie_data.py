"""Build Ireland's shipped data files in jsa/resources/data/ie/ from the CSO and Tailte Éireann.

Run it and diff:

    python tools/build_ie_data.py --out jsa/resources/data --cache <somewhere>

It asks two public ArcGIS feature services plain queries, waits a second
between requests, keeps every answer in --cache so a second run asks for
nothing, and prints each file's row count and SHA-256 (gzip with mtime=0, so
the same answers give the same bytes).

This is a BUILD tool, as tools/build_gb_data.py is: nothing in jsa/ imports it.

Sources and licence (ADR 0042), both CC BY 4.0:
  "(c) Central Statistics Office & Tailte Éireann. Contains Irish Public
  Sector Data licensed under CC BY 4.0"

  Urban Areas, National Statistical Boundaries 2022 (CSO, published by
  Tailte Éireann), 867 areas, each placed at its centroid
                              -> data/ie/ie_places.csv.gz  (a point per town)
  Counties, National Statutory Boundaries 2019, generalised 20 m (26)
                              -> data/ie/ie_outline.json.gz (the national map)

No postal file: Eircode's database is licensed, not open, and no official
open routing-key data was found (ADR 0042). Northern Ireland is in neither
layer; it stays in the UK pack.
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

URBAN = ("https://services-eu1.arcgis.com/BuS9rtTsYEV5C0xh/arcgis/rest/services/"
         "Urban_Areas_National_Statistical_Boundaries_2022_Ungeneralised_View/"
         "FeatureServer/0/query")
COUNTIES = ("https://services-eu1.arcgis.com/FH5XCsx8rYXqnjF5/arcgis/rest/services/"
            "Counties___OSi_National_Statutory_Boundaries___Generalised_20m/"
            "FeatureServer/0/query")
UA = "jobsearch-assistant data build (tools/build_ie_data.py)"
DELAY = 1.0          # seconds between requests: one at a time, politely
PAGE = 1000
CREDIT = ("(c) Central Statistics Office & Tailte Éireann. Contains Irish Public "
          "Sector Data licensed under CC BY 4.0")

# The 26 counties by their ISO 3166-2:IE codes.
COUNTY_CODES = {
    "carlow": "CW", "cavan": "CN", "clare": "CE", "cork": "CO", "donegal": "DL",
    "dublin": "D", "galway": "G", "kerry": "KY", "kildare": "KE", "kilkenny": "KK",
    "laois": "LS", "leitrim": "LM", "limerick": "LK", "longford": "LD", "louth": "LH",
    "mayo": "MO", "meath": "MH", "monaghan": "MN", "offaly": "OY", "roscommon": "RN",
    "sligo": "SO", "tipperary": "TA", "waterford": "WD", "westmeath": "WH",
    "wexford": "WX", "wicklow": "WW",
}

# The CSO names its five cities "<City> city and suburbs"; a posting says the
# city. Every rename the build makes is printed.
CITY_SUFFIX = re.compile(r"\s+city and suburbs$", re.I)

# One name in Ireland more than once: the largest urban area keeps it only
# when it is at least this many times the next one's area, as the UK's build
# does (ADR 0041, decision 8). Otherwise no town keeps it.
DOMINANT = 4.0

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
        raise SystemExit(f"the service refused the query {name}: {data['error']}")
    if cached:
        cached.parent.mkdir(parents=True, exist_ok=True)
        cached.write_bytes(body)
    return data


def _pages(url: str, params: dict, cache: Path | None, tag: str) -> list[dict]:
    out, start = [], 0
    while True:
        data = _get(url, {**params, "resultOffset": str(start),
                          "resultRecordCount": str(PAGE), "f": "json"},
                    cache, f"ie_{tag}_{start}.json")
        feats = data.get("features") or []
        out.extend(feats)
        if len(feats) < PAGE and not data.get("exceededTransferLimit"):
            return out
        start += PAGE


def county_code(name: str) -> str:
    code = COUNTY_CODES.get((name or "").strip().lower())
    if not code:
        raise SystemExit(f"unknown county {name!r}")
    return code


def build_places(feats: list[dict]) -> tuple[list[tuple[str, str, float, float]],
                                             int, list[tuple[str, str]]]:
    """(name, county, lat, lon) per town; how many shared names were left
    out (DOMINANT); and each rename made."""
    by_name: dict[str, list[tuple[float, str, float, float]]] = {}
    renames = []
    for f in feats:
        a = f["attributes"]
        raw = (a["URBAN_AREA_NAME"] or "").strip()
        name = CITY_SUFFIX.sub("", raw)
        if name != raw:
            renames.append((raw, name))
        c = f.get("centroid") or {}
        if not name or c.get("x") is None:
            continue
        by_name.setdefault(name.lower(), []).append(
            (float(a.get("Shape__Area") or 0), name, round(c["y"], 4), round(c["x"], 4))
            + (county_code(a["COUNTY"]),))
    rows, shared = [], 0
    for points in by_name.values():
        points.sort(reverse=True)
        if len(points) > 1 and points[0][0] < DOMINANT * points[1][0]:
            shared += 1
            continue
        _, name, lat, lon, county = points[0]
        rows.append((name, county, lat, lon))
    return sorted(rows), shared, sorted(renames)


def build_outline(cache: Path | None) -> dict[str, list]:
    feats = _pages(COUNTIES, {"where": "1=1", "outFields": "ENGLISH",
                              "returnGeometry": "true", "outSR": "4326",
                              "geometryPrecision": "4"}, cache, "counties")
    out: dict[str, list] = {}
    for f in feats:
        county = county_code(f["attributes"]["ENGLISH"])
        for ring in (f.get("geometry") or {}).get("rings") or []:
            ring = [(x, y) for x, y in ring]
            if _area(ring) < MIN_RING:
                continue
            pts = simplify(ring, OUTLINE_OFFSET)
            if len(pts) >= 4:
                out.setdefault(county, []).append([[round(x, 3), round(y, 3)] for x, y in pts])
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
    dest = args.out / "ie"
    dest.mkdir(parents=True, exist_ok=True)

    urban = _pages(URBAN, {"where": "1=1", "outFields": "URBAN_AREA_NAME,COUNTY,Shape__Area",
                           "returnGeometry": "false", "returnCentroid": "true",
                           "outSR": "4326", "orderByFields": "OBJECTID"}, args.cache, "urban")
    places, shared, renames = build_places(urban)
    outline = build_outline(args.cache)
    print(f"urban areas read {len(urban)}; names shared within Ireland, left out {shared}")
    for raw, name in renames:
        print(f"  renamed {raw!r} -> {name!r}")

    files = {
        "ie_places.csv.gz": (_csv(["name", "state", "lat", "lon"], places), len(places)),
        "ie_outline.json.gz": (json.dumps(outline, separators=(",", ":")).encode("utf-8"),
                               sum(len(v) for v in outline.values())),
    }
    for name, (payload, count) in files.items():
        digest = write_gz(dest / name, payload)
        print(f"{name:30} {count:6} rows  sha256 {digest}")
    print(CREDIT)


if __name__ == "__main__":
    main()
