"""Fetch PVGIS 5.3 TMY weather and PVcalc cross-check results for every site.

Network step; not run in CI. For each site (at its roof centroid):
  * TMY: the hourly JSON reply is reduced to the five columns the model uses
    and written as data/pvgis/tmy_<site>.csv.gz (deterministic gzip). The raw
    reply is not committed; its SHA-256 is recorded in the manifest.
  * PVcalc: the small JSON reply is committed byte-for-byte as
    data/pvgis/pvcalc_<site>.json.

PVGIS terms: free for public use if the source is acknowledged
("PVGIS © European Communities, 2001-2026"). See docs/sources.md.

    python scripts/fetch_pvgis.py
"""

from __future__ import annotations

import datetime as dt
import gzip
import hashlib
import io
import json
import time

import _bootstrap  # noqa: F401
import pandas as pd
import requests
from shapely.geometry import shape

from sgsolar import DATA_DIR
from sgsolar.config import load_config
from sgsolar.pvgis import PVGIS_DIR, TMY_COLUMNS, pvcalc_url, pvgis_equivalent_loss_pct, tmy_url

USER_AGENT = "sg-rooftop-solar-assessment/0.1 (personal research; github.com/LUOaini1213)"


def site_centroids() -> dict[str, tuple[float, float]]:
    roofs = json.loads((DATA_DIR / "osm" / "roofs.geojson").read_text(encoding="utf-8"))
    out = {}
    for f in roofs["features"]:
        c = shape(f["geometry"]).centroid
        out[f["properties"]["site_id"]] = (round(c.y, 4), round(c.x, 4))
    return out


def get(url: str) -> bytes:
    for attempt in range(4):
        r = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=120)
        if r.status_code in (429, 529):
            time.sleep(5 * (attempt + 1))
            continue
        r.raise_for_status()
        return r.content
    raise RuntimeError(f"PVGIS kept refusing: {url}")


def deterministic_gzip(text: str) -> bytes:
    buf = io.BytesIO()
    with gzip.GzipFile(fileobj=buf, mode="wb", mtime=0, filename="") as gz:
        gz.write(text.encode("utf-8"))
    return buf.getvalue()


def main() -> None:
    cfg = load_config()
    PVGIS_DIR.mkdir(parents=True, exist_ok=True)
    manifest = {
        "api_base": cfg["pvgis"]["api_base"],
        "pvcalc_loss_pct": pvgis_equivalent_loss_pct(cfg),
        "credit": "PVGIS © European Communities, 2001-2026",
        "sites": {},
    }
    for site_id, (lat, lon) in site_centroids().items():
        retrieved = dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat()

        url = tmy_url(cfg, lat, lon)
        raw = get(url)
        reply = json.loads(raw)
        db = reply["inputs"]["meteo_data"]["radiation_db"]
        if db != cfg["pvgis"]["raddatabase"]:
            raise SystemExit(f"{site_id}: PVGIS used {db}, config expects {cfg['pvgis']['raddatabase']}")
        hourly = pd.DataFrame(reply["outputs"]["tmy_hourly"])
        derived = hourly[["time(UTC)", *TMY_COLUMNS]].rename(
            columns={"time(UTC)": "time_utc", **TMY_COLUMNS}
        )
        csv_text = derived.to_csv(index=False, lineterminator="\n")
        gz = deterministic_gzip(csv_text)
        (PVGIS_DIR / f"tmy_{site_id}.csv.gz").write_bytes(gz)
        time.sleep(1.0)

        purl = pvcalc_url(cfg, lat, lon)
        praw = get(purl)
        (PVGIS_DIR / f"pvcalc_{site_id}.json").write_bytes(praw)
        time.sleep(1.0)

        manifest["sites"][site_id] = {
            "lat": lat,
            "lon": lon,
            "retrieved_utc": retrieved,
            "tmy": {
                "url": url,
                "location": reply["inputs"]["location"],
                "meteo_data": reply["inputs"]["meteo_data"],
                "months_selected": reply["outputs"]["months_selected"],
                "raw_sha256": hashlib.sha256(raw).hexdigest(),
                "raw_committed": False,
                "derived_file": f"data/pvgis/tmy_{site_id}.csv.gz",
                "derived_sha256": hashlib.sha256(gz).hexdigest(),
                "rows": int(len(derived)),
            },
            "pvcalc": {
                "url": purl,
                "file": f"data/pvgis/pvcalc_{site_id}.json",
                "raw_sha256": hashlib.sha256(praw).hexdigest(),
                "raw_committed": True,
            },
        }
        print(f"{site_id}: lat={lat} lon={lon} rows={len(derived)} db={db}")

    (PVGIS_DIR / "manifest.json").write_text(
        json.dumps(manifest, indent=1) + "\n", encoding="utf-8", newline="\n"
    )


if __name__ == "__main__":
    main()
