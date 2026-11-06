"""Fetch roof outlines for the configured sites from OpenStreetMap (Overpass API).

Network step; not run in CI. Writes only the derived polygons and the tags we
use to ``data/osm/roofs.geojson`` (ODbL, see data/osm/README.md) and a
manifest with the retrieval time and SHA-256 hashes.

    python scripts/fetch_osm.py
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json

import _bootstrap  # noqa: F401
import requests

from sgsolar import DATA_DIR
from sgsolar.config import load_config

DEFAULT_ENDPOINT = "https://overpass-api.de/api/interpreter"
KEEP_TAGS = ("name", "building", "building:levels", "roof:shape", "height", "layer")
USER_AGENT = "sg-rooftop-solar-assessment/0.1 (personal research; github.com/LUOaini1213)"


def build_query(cfg: dict) -> str:
    roof_ids = ",".join(str(s["osm_way"]) for s in cfg["sites"])
    ctx = [str(s["osm_context_way"]) for s in cfg["sites"] if s.get("osm_context_way")]
    q = f"[out:json][timeout:120];\nway(id:{roof_ids});\nout tags geom;\n"
    if ctx:
        q += f"way(id:{','.join(ctx)});\nout tags;\n"
    return q


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--endpoint", default=DEFAULT_ENDPOINT)
    args = ap.parse_args()

    cfg = load_config()
    query = build_query(cfg)
    resp = requests.post(
        args.endpoint, data={"data": query}, headers={"User-Agent": USER_AGENT}, timeout=180
    )
    resp.raise_for_status()
    raw = resp.content
    payload = resp.json()
    retrieved = dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat()

    by_id = {(e["type"], e["id"]): e for e in payload["elements"]}
    features = []
    for site in cfg["sites"]:
        el = by_id.get(("way", site["osm_way"]))
        if el is None or "geometry" not in el:
            raise SystemExit(f"way {site['osm_way']} ({site['id']}) missing from Overpass reply")
        coords = [[round(p["lon"], 7), round(p["lat"], 7)] for p in el["geometry"]]
        if coords[0] != coords[-1]:
            raise SystemExit(f"way {site['osm_way']} is not closed")
        ctx_name = None
        if site.get("osm_context_way"):
            ctx = by_id.get(("way", site["osm_context_way"]))
            ctx_name = (ctx or {}).get("tags", {}).get("name")
        tags = {k: v for k, v in el.get("tags", {}).items() if k in KEEP_TAGS}
        features.append(
            {
                "type": "Feature",
                "properties": {
                    "site_id": site["id"],
                    "osm_type": "way",
                    "osm_id": site["osm_way"],
                    "osm_tags": tags,
                    "osm_context_way": site.get("osm_context_way"),
                    "osm_context_name": ctx_name,
                },
                "geometry": {"type": "Polygon", "coordinates": [coords]},
            }
        )

    collection = {
        "type": "FeatureCollection",
        "attribution": "© OpenStreetMap contributors",
        "license": "Open Database License (ODbL) v1.0, https://opendatacommons.org/licenses/odbl/1-0/",
        "source": "OpenStreetMap via Overpass API",
        "osm_base_timestamp": payload.get("osm3s", {}).get("timestamp_osm_base"),
        "retrieved_utc": retrieved,
        "features": features,
    }
    out = DATA_DIR / "osm" / "roofs.geojson"
    out.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(collection, indent=1, ensure_ascii=False) + "\n"
    out.write_text(text, encoding="utf-8", newline="\n")

    manifest = {
        "endpoint": args.endpoint,
        "query": query,
        "retrieved_utc": retrieved,
        "osm_base_timestamp": collection["osm_base_timestamp"],
        "raw_response_sha256": hashlib.sha256(raw).hexdigest(),
        "raw_response_committed": False,
        "derived_file": "data/osm/roofs.geojson",
        "derived_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
    }
    (DATA_DIR / "osm" / "manifest.json").write_text(
        json.dumps(manifest, indent=1) + "\n", encoding="utf-8", newline="\n"
    )
    print(f"wrote {len(features)} roofs -> {out.relative_to(DATA_DIR.parent)}")


if __name__ == "__main__":
    main()
