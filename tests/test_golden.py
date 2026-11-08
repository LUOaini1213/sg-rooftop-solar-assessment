"""Committed results/ and README.md must be exactly what the code produces.

Marked ``golden``: these catch *any* change (right or wrong), so the mutation
script also reports how many bugs the remaining tests catch without them.
"""

from __future__ import annotations

import io
import json
import math
import re

import pandas as pd
import pytest

from sgsolar import REPO_ROOT, RESULTS_DIR
from sgsolar.pipeline import serialise
from sgsolar.readme import NAME_TOKENS, PLACEHOLDER, build

pytestmark = pytest.mark.golden

NUM = re.compile(r"[-+]?\d[\d,]*(?:\.\d+)?")


def _close(a, b, path="") -> None:
    if isinstance(a, dict):
        assert isinstance(b, dict) and set(a) == set(b), f"keys differ at {path}"
        for k in a:
            _close(a[k], b[k], f"{path}.{k}")
    elif isinstance(a, list):
        assert isinstance(b, list) and len(a) == len(b), f"length differs at {path}"
        for i, (x, y) in enumerate(zip(a, b)):
            _close(x, y, f"{path}[{i}]")
    elif isinstance(a, (int, float)) and not isinstance(a, bool):
        assert isinstance(b, (int, float)), f"type differs at {path}"
        assert math.isclose(a, b, rel_tol=1e-6, abs_tol=1e-6), f"{path}: {a} != {b}"
    else:
        assert a == b, f"{path}: {a!r} != {b!r}"


@pytest.mark.parametrize("name", ["sites.csv", "losses.csv", "monthly.csv", "crosscheck.csv", "sensitivity.csv"])
def test_results_csv_reproduce(full_run, name):
    fresh = pd.read_csv(io.StringIO(serialise(full_run)[name]))
    committed = pd.read_csv(RESULTS_DIR / name)
    assert list(fresh.columns) == list(committed.columns)
    assert len(fresh) == len(committed)
    for col in fresh.columns:
        if pd.api.types.is_numeric_dtype(committed[col]):
            pd.testing.assert_series_equal(fresh[col].astype(float), committed[col].astype(float),
                                           rtol=1e-6, atol=1e-6, check_names=False)
        else:
            assert list(fresh[col].astype(str)) == list(committed[col].astype(str)), col


@pytest.mark.parametrize("name", ["summary.json", "provenance.json"])
def test_results_json_reproduce(full_run, name):
    fresh = json.loads(serialise(full_run)[name])
    committed = json.loads((RESULTS_DIR / name).read_text(encoding="utf-8"))
    _close(fresh, committed)


def test_readme_is_rebuilt_from_template_and_results():
    assert (REPO_ROOT / "README.md").read_text(encoding="utf-8") == build(), (
        "README.md differs from docs/README.template.md + results/; run scripts/run_assessment.py"
    )


def _readme_numbers(text: str) -> list[str]:
    text = re.sub(r"\]\([^)]*\)", "]", text)  # link targets
    text = re.sub(r"https?://\S+", "", text)
    for name in NAME_TOKENS:
        text = text.replace(name, "")
    return NUM.findall(text)


def _allowed_values() -> list[float]:
    vals = []
    for p in RESULTS_DIR.iterdir():
        if p.suffix in (".csv", ".json"):
            vals += [float(t.replace(",", "")) for t in NUM.findall(p.read_text(encoding="utf-8"))]
    return vals


def test_every_number_in_readme_comes_from_results():
    allowed = _allowed_values()
    missing = []
    for tok in _readme_numbers((REPO_ROOT / "README.md").read_text(encoding="utf-8")):
        t = float(tok.replace(",", ""))
        d = len(tok.split(".")[1]) if "." in tok else 0
        ok = any(abs(round(v, d) - t) < 1e-9 or abs(round(100 * v, d) - t) < 1e-9 for v in allowed)
        if not ok:
            missing.append(tok)
    assert not missing, f"README numbers not found in results/: {missing}"


def test_readme_site_table_matches_sites_csv(cfg):
    sites = pd.read_csv(RESULTS_DIR / "sites.csv")
    sites = sites[sites["layout"] == cfg["sensitivity"]["layout"]].set_index("label")
    lines = (REPO_ROOT / "README.md").read_text(encoding="utf-8").splitlines()
    checked = 0
    for line in lines:
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if cells and cells[0] in sites.index and len(cells) == 8:
            r = sites.loc[cells[0]]
            nums = [float(c.replace(",", "")) for c in cells[1:]]
            expect = [r.footprint_m2, r.usable_m2, r.kwp, r.annual_mwh, r.specific_yield_kwh_kwp, r.pr, r.avoided_tco2]
            for shown, true, nd in zip(nums, expect, [0, 0, 0, 0, 0, 3, 0]):
                assert shown == pytest.approx(round(true, nd), abs=10 ** -nd / 2 + 1e-9), cells[0]
            checked += 1
    assert checked == len(sites)


def test_mutation_report_is_present_and_complete():
    rep = json.loads((RESULTS_DIR / "mutation_report.json").read_text(encoding="utf-8"))
    assert rep["baseline_passed"] is True
    assert rep["bootstrap"] is False, "re-run scripts/mutation_test.py without --bootstrap"
    assert rep["mutants_total"] == len(rep["mutants"]) >= 10
    assert rep["killed_full"] == sum(m["killed_full"] for m in rep["mutants"])
    assert rep["killed_invariant"] == sum(m["killed_invariant"] for m in rep["mutants"])
    assert all(m["compiled"] for m in rep["mutants"])
