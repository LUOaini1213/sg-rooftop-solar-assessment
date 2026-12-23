"""Provenance of committed data, documentation hygiene and README template rules."""

from __future__ import annotations

import hashlib
import json
import re
import subprocess

import pytest

from sgsolar import DATA_DIR, REPO_ROOT
from sgsolar.pvgis import PVGIS_DIR, load_manifest, load_pvcalc, load_tmy, pvgis_aspect, pvgis_equivalent_loss_pct
from sgsolar.readme import NAME_TOKENS, PLACEHOLDER, TEMPLATE


def sha256(path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_osm_file_hash_licence_and_sites(cfg):
    man = json.loads((DATA_DIR / "osm" / "manifest.json").read_text(encoding="utf-8"))
    roofs_path = DATA_DIR / "osm" / "roofs.geojson"
    assert sha256(roofs_path) == man["derived_sha256"]
    roofs = json.loads(roofs_path.read_text(encoding="utf-8"))
    assert "OpenStreetMap contributors" in roofs["attribution"]
    assert "ODbL" in roofs["license"]
    got = {(f["properties"]["site_id"], f["properties"]["osm_id"]) for f in roofs["features"]}
    assert got == {(s["id"], s["osm_way"]) for s in cfg["sites"]}


def test_pvgis_files_match_manifest_hashes(cfg):
    man = load_manifest()
    assert set(man["sites"]) == {s["id"] for s in cfg["sites"]}
    for sid, m in man["sites"].items():
        assert sha256(PVGIS_DIR / f"tmy_{sid}.csv.gz") == m["tmy"]["derived_sha256"]
        assert sha256(PVGIS_DIR / f"pvcalc_{sid}.json") == m["pvcalc"]["raw_sha256"]
        assert m["tmy"]["meteo_data"]["radiation_db"] == cfg["pvgis"]["raddatabase"]


def test_tmy_files_are_complete_and_physical(cfg):
    for s in cfg["sites"]:
        w = load_tmy(s["id"])
        assert len(w) == 8760
        assert (w[["ghi", "dni", "dhi"]] >= 0).all().all()
        assert (w["dhi"] <= w["ghi"] + 1.0).all()
        assert 1500 < w["ghi"].sum() / 1000 < 2100  # kWh/m2/yr, broad alarm band
        assert w["temp_air"].between(15, 40).all()


def test_pvcalc_inputs_match_config(cfg):
    lay = cfg["layouts"][cfg["pvgis"]["pvcalc"]["layout"]]
    for s in cfg["sites"]:
        inp = load_pvcalc(s["id"])["inputs"]
        assert inp["pv_module"]["system_loss"] == pytest.approx(pvgis_equivalent_loss_pct(cfg))
        fixed = inp["mounting_system"]["fixed"]
        assert fixed["slope"]["value"] == lay["tilt_deg"]
        assert fixed["azimuth"]["value"] == pvgis_aspect(lay["azimuth_deg"])
        assert inp["meteo_data"]["radiation_db"] == cfg["pvgis"]["raddatabase"]


def test_pvgis_aspect_convention():
    assert pvgis_aspect(180) == 0  # south
    assert pvgis_aspect(270) == 90  # west
    assert pvgis_aspect(90) == -90  # east


def test_ema_manifest_matches_config(cfg):
    man = json.loads((DATA_DIR / "ema" / "manifest.json").read_text(encoding="utf-8"))
    assert man["year"] == cfg["carbon"]["factor_year"]
    assert man["grid_emission_factor_kg_per_kwh"] == cfg["carbon"]["grid_emission_factor_kg_per_kwh"]
    assert man["build_margin_kg_per_kwh"] == cfg["carbon"]["build_margin_kg_per_kwh"]


def _get(cfg, dotted):
    node = cfg
    for k in dotted.split("."):
        node = node[k]
    return node


def test_assumption_sources_cover_real_keys_and_documented_tags(cfg):
    sources_md = (REPO_ROOT / "docs" / "sources.md").read_text(encoding="utf-8")
    for key, tag in cfg["assumption_sources"].items():
        _get(cfg, key)  # raises if the key does not exist
        for t in re.findall(r"\[([A-Z0-9-]+)\]", tag):
            assert t == "A" or f"[{t}]" in sources_md, f"{t} not described in docs/sources.md"


def test_external_constants_are_cited_in_sources_md(cfg):
    text = (REPO_ROOT / "docs" / "sources.md").read_text(encoding="utf-8")
    for v in (cfg["carbon"]["grid_emission_factor_kg_per_kwh"], cfg["carbon"]["build_margin_kg_per_kwh"]):
        assert str(v) in text
    seris = cfg["reference"]["seris_2020"]
    for v in ("1,644", "1.30", "1.35", "79%", "82%"):
        assert v in text
    assert seris["long_term_ghi_kwh_m2"] == 1644
    assert "2026-11-06" in text


def test_template_has_no_hand_typed_numbers():
    text = PLACEHOLDER.sub("", TEMPLATE.read_text(encoding="utf-8"))
    text = re.sub(r"\]\([^)]*\)", "]", text)
    text = re.sub(r"https?://\S+", "", text)
    for name in NAME_TOKENS:
        text = text.replace(name, "")
    bad = [line for line in text.splitlines() if re.search(r"\d", line)]
    assert not bad, f"digits typed into the README template: {bad}"


def test_readme_states_personal_project_and_not_official():
    text = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    head = text[:1500]
    assert "Personal project on public data" in head
    assert "not** an official LTA" in head
    assert "JTC or HDB" in head


def _tracked_text_files():
    try:
        out = subprocess.run(["git", "ls-files"], cwd=REPO_ROOT, capture_output=True, text=True, check=True).stdout
        files = [REPO_ROOT / f for f in out.splitlines()]
    except (OSError, subprocess.CalledProcessError):
        files = []
    if not files:  # not a git checkout: scan the obvious text files
        files = [p for p in REPO_ROOT.rglob("*") if p.is_file() and ".venv" not in p.parts and ".git" not in p.parts]
    return [p for p in files if p.suffix in {".py", ".md", ".yaml", ".yml", ".json", ".toml", ".txt", ".csv", ".geojson", ""}]


def test_no_absolute_local_paths_or_secrets_in_tracked_files():
    patterns = [r"[A-Za-z]:\\{1,2}Users", r"[A-Za-z]:/Users", r"/home/[a-z]", r"/Users/[A-Za-z]",
                r"(?i)api[_-]?key\s*[:=]", r"(?i)password\s*[:=]", r"ghp_[A-Za-z0-9]{20}"]
    for p in _tracked_text_files():
        if not p.exists() or p.name == "test_data_and_docs.py":
            continue
        text = p.read_text(encoding="utf-8", errors="ignore")
        for pat in patterns:
            assert not re.search(pat, text), f"{pat} found in {p.relative_to(REPO_ROOT)}"


def test_licence_is_mit_with_owner():
    text = (REPO_ROOT / "LICENSE").read_text(encoding="utf-8")
    assert text.startswith("MIT License")
    assert "Copyright (c) 2026 LUOaini1213" in text


def test_site_table_renderer_matches_results_at_stated_precision(cfg):
    """Unit test of the README renderer (not golden: it renders from results/ afresh)."""
    import pandas as pd

    from sgsolar import RESULTS_DIR
    from sgsolar.readme import load_context, table

    md = table("sites", load_context()).splitlines()
    sites = pd.read_csv(RESULTS_DIR / "sites.csv")
    sites = sites[sites["layout"] == cfg["sensitivity"]["layout"]]
    body = [line for line in md[2:] if not line.startswith("| **")]
    assert len(body) == len(sites)
    for line, r in zip(body, sites.itertuples()):
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        assert cells[0] == r.label
        assert cells[2] == f"{r.usable_m2:,.0f}"
        assert cells[3] == f"{r.kwp:,.0f}"
        assert cells[4] == f"{r.annual_mwh:,.0f}"
        assert cells[5] == f"{r.specific_yield_kwh_kwp:,.0f}"
        assert cells[6] == f"{r.pr:.3f}"
        assert cells[7] == f"{r.avoided_tco2:,.0f}"
