"""Re-check the grid emission factors in the config against EMA's published data.

Network step; not run in CI. Downloads the CSV behind the "Emission Factors"
chart of EMA's Singapore Energy Statistics (Chapter 2), confirms that the
values in config/assumptions.yaml match it, and records the URL, retrieval
time and SHA-256 in data/ema/manifest.json. The CSV itself is not committed;
only the two values the model uses are (in the config).

    python scripts/fetch_ema_gef.py
"""

from __future__ import annotations

import csv
import datetime as dt
import hashlib
import io
import json

import _bootstrap  # noqa: F401
import requests

from sgsolar import DATA_DIR
from sgsolar.config import load_config

PAGE_URL = "https://www.ema.gov.sg/resources/singapore-energy-statistics/chapter2"
CSV_URL = (
    "https://www.ema.gov.sg/content/dam/corporate/resources/"
    "singapore-energy-statistics/chapter-2/chart/GEFBMF.csv"
)


def main() -> None:
    cfg = load_config()["carbon"]
    r = requests.get(CSV_URL, headers={"User-Agent": "Mozilla/5.0"}, timeout=60)
    r.raise_for_status()
    raw = r.content
    rows = {row["date"]: row for row in csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))}
    year = str(cfg["factor_year"])
    gef = float(rows[year]["Grid Emission Factor"])
    bm = float(rows[year]["Build Margin Emission Factor"])
    latest = max(rows)
    if latest != year:
        raise SystemExit(f"EMA now publishes {latest}; config uses {year}. Update the config.")
    if (gef, bm) != (cfg["grid_emission_factor_kg_per_kwh"], cfg["build_margin_kg_per_kwh"]):
        raise SystemExit(f"EMA {year}: GEF={gef}, BM={bm} differ from config")

    manifest = {
        "page_url": PAGE_URL,
        "csv_url": CSV_URL,
        "retrieved_utc": dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat(),
        "csv_sha256": hashlib.sha256(raw).hexdigest(),
        "csv_committed": False,
        "year": int(year),
        "grid_emission_factor_kg_per_kwh": gef,
        "build_margin_kg_per_kwh": bm,
        "years_in_csv": sorted(int(y) for y in rows),
    }
    out = DATA_DIR / "ema" / "manifest.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(manifest, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"EMA {year}: GEF {gef} kgCO2/kWh, BM {bm} kgCO2/kWh -> {out.relative_to(DATA_DIR.parent)}")


if __name__ == "__main__":
    main()
