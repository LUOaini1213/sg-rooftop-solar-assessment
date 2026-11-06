"""Offline: recompute every results file from committed data, then rebuild README.md.

    python scripts/run_assessment.py
"""

from __future__ import annotations

import _bootstrap  # noqa: F401

from sgsolar import RESULTS_DIR
from sgsolar.pipeline import run, write
from sgsolar.readme import write_readme


def main() -> None:
    res = run()
    write(res)
    for lname, p in res["summary"]["portfolio"].items():
        print(
            f"{lname:9s} {p['n_sites']} sites  {p['kwp']:9.1f} kWp  {p['annual_mwh']:8.1f} MWh/yr  "
            f"{p['specific_yield_kwh_kwp']:7.1f} kWh/kWp  PR {p['pr']:.3f}"
        )
    print(f"results -> {RESULTS_DIR.name}/")
    write_readme()
    print("README.md rebuilt from docs/README.template.md")


if __name__ == "__main__":
    main()
