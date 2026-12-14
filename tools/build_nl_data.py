"""Build the Netherlands' shipped data files in jsa/resources/data/nl/ from PDOK.

Run it and diff:

    python tools/build_nl_data.py --out jsa/resources/data --cache <somewhere>

It asks PDOK's public OGC API Features services plain item queries, one page
at a time, waits a second between requests, keeps every answer in --cache so
a second run asks for nothing, and prints each file's row count and SHA-256
(gzip with mtime=0, so the same answers give the same bytes).

This is a BUILD tool, as tools/build_gb_data.py is: nothing in jsa/ imports it.

Sources and licences (ADR 0044). The data files stay under their sources'
licences, not this repository's:

  BAG woonplaatsen (Kadaster), Public Domain Mark 1.0
      https://api.pdok.nl/kadaster/bag/ogc/v2/collections/woonplaats
      -> data/nl/nl_places.csv.gz   (a point inside each place, its province)
  CBS postcode4 (numeric postcode areas), CC BY 4.0, "© CBS, © ESRI Nederland"
      https://api.pdok.nl/cbs/postcode4/ogc/v1/collections/postcode4
      -> data/nl/nl_pc4.csv.gz      (the 4-digit code at a point inside it)
  CBS gebiedsindelingen, provincie_gegeneraliseerd, CC BY 4.0, "© CBS"
      https://api.pdok.nl/cbs/gebiedsindelingen/ogc/v1
      -> data/nl/nl_outline.json.gz (the 12 provinces, for the national map)
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_map_data import _area, point_on_land, simplify, write_gz  # noqa: E402

UA = "jobsearch-assistant data build (tools/build_nl_data.py)"
DELAY = 1.0          # seconds between requests: one at a time, politely
PAGE = 1000
PLACES = "https://api.pdok.nl/kadaster/bag/ogc/v2/collections/woonplaats/items"
PC4 = "https://api.pdok.nl/cbs/postcode4/ogc/v1/collections/postcode4/items"
PROVINCES = ("https://api.pdok.nl/cbs/gebiedsindelingen/ogc/v1/collections/"
             "provincie_gegeneraliseerd/items")
IN_FORCE = "Woonplaats aangewezen"
# A village in Overijssel is called Nederland; a posting saying "Nederland"
# means the country, so the village is left out.
COUNTRY_NAMES = {"nederland"}
PC4_YEAR = 2024      # the latest year CBS has published postcode areas for
CREDIT = ("BAG woonplaatsen: Kadaster, Public Domain Mark 1.0. Postcode areas: "
          "© CBS, © ESRI Nederland, CC BY 4.0. Province outline: © CBS, CC BY 4.0.")

# ISO 3166-2:NL, by the province names the sources use.
PROVINCE_CODES = {
    "Drenthe": "DR", "Flevoland": "FL", "Fryslân": "FR", "Friesland": "FR",
    "Gelderland": "GE", "Groningen": "GR", "Limburg": "LI", "Noord-Brabant": "NB",
    "Noord-Holland": "NH", "Overijssel": "OV", "Utrecht": "UT", "Zeeland": "ZE",
    "Zuid-Holland": "ZH",
}
# A name two woonplaatsen share (Hengelo, Gelderland and Overijssel) is kept
# for the clearly larger only, as the UK's build does (ADR 0041, decision 8).
DOMINANT = 4.0
MIN_RING = 0.0005
OUTLINE_OFFSET = 0.005


def _get(url: str, params: dict, cache: Path | None, name: str) -> dict:
    cached = cache / name if cache else None
    if cached and cached.exists():
        print(f"  cached  {name}")
        return json.loads(cached.read_bytes())
    print(f"  fetch   {name}")
    time.sleep(DELAY)
    full = url + ("&" if "?" in url else "?") + urllib.parse.urlencode(params) if params else url
    req = urllib.request.Request(full, headers={"User-Agent": UA,
                                                "Accept": "application/geo+json"})
    with urllib.request.urlopen(req, timeout=300) as resp:
        body = resp.read()
    if cached:
        cached.parent.mkdir(parents=True, exist_ok=True)
        cached.write_bytes(body)
    return json.loads(body)


def _pages(url: str, prefix: str, cache: Path | None, extra: dict | None = None) -> list[dict]:
    """Every item, following the API's "next" links (a cursor)."""
    out, n = [], 0
    data = _get(url, {"f": "json", "limit": PAGE, **(extra or {})}, cache, f"{prefix}_{n}.json")
    while True:
        out.extend(data.get("features") or [])
        # Only PDOK's own "next" links are followed (QA, ADR 0044).
        nxt = [link["href"] for link in data.get("links", []) if link.get("rel") == "next"
               and str(link.get("href", "")).startswith("https://api.pdok.nl/")]
        if not nxt or not data.get("features"):
            return out
        n += 1
        data = _get(nxt[0], {}, cache, f"{prefix}_{n}.json")


def _rings(geometry: dict | None) -> list[list[tuple[float, float]]]:
    if not geometry:
        return []
    coords = geometry.get("coordinates") or []
    if geometry.get("type") == "Polygon":
        coords = [coords]
    return [[(x, y) for x, y in poly[0]] for poly in coords if poly]


def build_places(features: list[dict]) -> tuple[list[tuple[str, str, float, float]], int]:
    by_name: dict[str, list[tuple[float, str, str, float, float]]] = {}
    for f in features:
        a = f["properties"]
        if a.get("status") != IN_FORCE:     # a withdrawn place keeps its name
            continue
        name = (a.get("woonplaats") or "").strip()
        code = PROVINCE_CODES.get((a.get("provincie_naam") or "").strip())
        rings = _rings(f.get("geometry"))
        if not name or not code or not rings or name.lower() in COUNTRY_NAMES:
            continue
        lon, lat = point_on_land(rings)
        size = sum(map(_area, rings))
        by_name.setdefault(name.lower(), []).append((size, name, code, round(lat, 4),
                                                     round(lon, 4)))
    rows, shared = [], 0
    for entries in by_name.values():
        entries.sort(reverse=True)
        if len(entries) > 1 and entries[0][0] < DOMINANT * entries[1][0]:
            shared += 1
            continue
        rows.append(entries[0][1:])
    return sorted(rows), shared


def build_pc4(features: list[dict]) -> list[tuple[str, float, float]]:
    rows = {}
    for f in features:
        a = f["properties"]
        if a.get("jaarcode") != PC4_YEAR or a.get("postcode") is None:
            continue
        rings = _rings(f.get("geometry"))
        if rings:
            lon, lat = point_on_land(rings)
            rows[f"{int(a['postcode']):04d}"] = (round(lat, 4), round(lon, 4))
    return sorted((code, *pt) for code, pt in rows.items())


def build_outline(features: list[dict]) -> dict[str, list]:
    latest = max((f["properties"].get("jaarcode") or 0) for f in features)
    out: dict[str, list] = {}
    for f in features:
        a = f["properties"]
        if (a.get("jaarcode") or 0) != latest:
            continue
        code = PROVINCE_CODES.get((a.get("statnaam") or "").strip())
        if not code:
            continue
        for ring in _rings(f.get("geometry")):
            if _area(ring) < MIN_RING:
                continue
            pts = simplify(ring, OUTLINE_OFFSET)
            if len(pts) >= 4:
                out.setdefault(code, []).append([[round(x, 3), round(y, 3)] for x, y in pts])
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
    dest = args.out / "nl"
    dest.mkdir(parents=True, exist_ok=True)

    places_raw = _pages(PLACES, "nl_woonplaats", args.cache)
    places, shared = build_places(places_raw)
    pc4 = build_pc4(_pages(PC4, f"nl_pc4_{PC4_YEAR}", args.cache, {"jaarcode": PC4_YEAR}))
    outline = build_outline(_pages(PROVINCES, "nl_provincie", args.cache))
    live = sum(f["properties"].get("status") == IN_FORCE for f in places_raw)
    print(f"woonplaatsen read {len(places_raw)}, in force {live}; names shared within the country, "
          f"left out {shared}")

    files = {
        "nl_places.csv.gz": (_csv(["name", "state", "lat", "lon"], places), len(places)),
        "nl_pc4.csv.gz": (_csv(["code", "lat", "lon"], pc4), len(pc4)),
        "nl_outline.json.gz": (json.dumps(outline, separators=(",", ":")).encode("utf-8"),
                               sum(len(v) for v in outline.values())),
    }
    for name, (payload, count) in files.items():
        digest = write_gz(dest / name, payload)
        print(f"{name:30} {count:6} rows  sha256 {digest}")
    print(CREDIT)


if __name__ == "__main__":
    main()
