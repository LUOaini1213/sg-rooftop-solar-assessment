"""Mutation-test the test suite: inject deliberate bugs and count how many the tests catch.

Works on a throw-away copy of the repository (system temp dir), never on the
working tree. Steps:
  1. copy the repo (without .git/.venv), run the full suite once: it must pass;
  2. for each mutant: apply one exact text replacement (it must match exactly
     once), byte-compile the file (it must compile), run
       a) the invariant suite  (pytest -m "not golden"), and, if that misses it,
       b) the full suite       (pytest),
     each with -x; a non-zero exit means the mutant was killed;
  3. write results/mutation_report.json in the real repo and delete the copy.

The "golden" tests compare against committed results/README, so they catch
any change at all; the invariant-only count is the more honest measure of
whether the physics and unit tests check the right things.

    python scripts/mutation_test.py            # all mutants (slow: tens of minutes)
    python scripts/mutation_test.py --only M01,M09
"""

from __future__ import annotations

import argparse
import json
import os
import py_compile
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
IGNORE = shutil.ignore_patterns(".git", ".venv", "__pycache__", ".pytest_cache", ".mutation_tmp")

# (id, file, original text, mutated text, what the bug means)
MUTANTS = [
    ("M01", "src/sgsolar/geometry.py", "poly_m.buffer(-setback_m,", "poly_m.buffer(setback_m,",
     "edge setback grows the roof instead of shrinking it"),
    ("M02", "src/sgsolar/geometry.py", "if p.area >= min_part_m2", "if p.area <= min_part_m2",
     "minimum-area filter inverted"),
    ("M03", "src/sgsolar/geometry.py", "float(kept) * utilisation)", "float(kept))",
     "utilisation factor not applied"),
    ("M04", "src/sgsolar/layout.py", "math.sin(b) / math.tan(math.radians(profile_deg))",
     "math.sin(b) * math.tan(math.radians(profile_deg))", "row-pitch formula uses * tan instead of / tan"),
    ("M05", "src/sgsolar/layout.py", "math.tan(math.radians(elevation_deg)) / rel",
     "math.tan(math.radians(elevation_deg)) * rel", "profile angle projection inverted"),
    ("M06", "src/sgsolar/layout.py", "return module_area_m2(usable_m2, gcr) * efficiency * STC_IRRADIANCE_KW_M2",
     "return usable_m2 * efficiency * STC_IRRADIANCE_KW_M2", "capacity ignores the ground coverage ratio"),
    ("M07", "src/sgsolar/layout.py", 'gcr = min(unshaded_gcr(tilt_deg, phi), rs["max_gcr"])',
     "gcr = unshaded_gcr(tilt_deg, phi)", "walkway GCR cap ignored"),
    ("M08", "src/sgsolar/layout.py", "if hour_angle_deg > 0:", "if hour_angle_deg < 0:",
     "morning/afternoon sun azimuth swapped"),
    ("M09", "src/sgsolar/energy.py", 'W_PER_KWP, float(mod["gamma_pdc_per_c"])',
     'W_PER_KWP, -float(mod["gamma_pdc_per_c"])', "temperature coefficient sign flipped"),
    ("M10", "src/sgsolar/energy.py", 'g_eff = g_iam * (1.0 - float(loss["soiling"]))', "g_eff = g_iam * 1.0",
     "soiling loss not applied"),
    ("M11", "src/sgsolar/energy.py", "g_iam = direct * iam_beam +", "g_iam = direct +",
     "reflection (IAM) not applied to beam"),
    ("M12", "src/sgsolar/energy.py", "times = weather.index + pd.Timedelta(hours=time_offset_h)",
     "times = weather.index", "PVGIS half-hour time offset ignored"),
    ("M13", "src/sgsolar/energy.py", 'pac0 = W_PER_KWP / float(sysc["dc_ac_ratio"])', "pac0 = W_PER_KWP",
     "inverter sized at DC nameplate (DC/AC ratio ignored)"),
    ("M14", "src/sgsolar/energy.py", "pr=final / ref_y if ref_y > 0 else 0.0",
     "pr=final / (float(ghi.sum()) / 1000.0) if ref_y > 0 else 0.0", "PR computed on horizontal irradiation"),
    ("M15", "src/sgsolar/energy.py", "(stages[names[i - 1]] - stages[names[i]]) / ref_y",
     "(stages[names[i - 1]] - stages[names[i]]) / stages[names[i - 1]]",
     "waterfall losses relative to the previous step, not the reference"),
    ("M16", "src/sgsolar/energy.py", 'poa_rows, weather["temp_air"]', 'poa_ref, weather["temp_air"]',
     "cell temperature driven by unshaded instead of row irradiance"),
    ("M17", "src/sgsolar/energy.py", "stages = {name: float(arr.sum()) / 1000.0",
     "stages = {name: float(arr.sum()) / 100.0", "Wh to kWh conversion wrong"),
    ("M18", "src/sgsolar/economics.py", "(1 - degradation) ** (t - 1) / (1 + rate) ** t",
     "(1 - degradation) ** (t - 1) / (1 + rate) ** (t - 1)", "energy discounted one year late"),
    ("M19", "src/sgsolar/economics.py", "return annual_mwh * factor_kg_per_kwh",
     "return annual_mwh * factor_kg_per_kwh * 1000", "kg/t unit slip in avoided CO2"),
    ("M20", "src/sgsolar/economics.py", "return capex_per_kwp / net", "return net / capex_per_kwp",
     "payback inverted"),
    ("M21", "src/sgsolar/pipeline.py", "mwh = kwp * sim.specific_yield / 1000.0",
     "mwh = area.usable_m2 * sim.specific_yield / 1000.0", "energy from roof area instead of capacity"),
    ("M22", "src/sgsolar/pipeline.py", 'out.sort(key=lambda r: r["swing_pct"], reverse=True)',
     'out.sort(key=lambda r: r["swing_pct"])', "tornado sorted the wrong way"),
    ("M23", "src/sgsolar/pipeline.py", 'ref = sum(r["kwp"] * r["poa_kwh_m2"] for r in sel)',
     'ref = sum(r["poa_kwh_m2"] for r in sel)', "portfolio PR not capacity-weighted"),
    ("M24", "src/sgsolar/readme.py", 'f"{r.pr:.3f}", f"{r.avoided_tco2:,.0f}"]',
     'f"{r.pr:.2f}", f"{r.avoided_tco2:,.0f}"]', "README table rounds PR differently"),
    ("M25", "src/sgsolar/pvgis.py", 'total = fixed_losses_product(cfg) * float(cfg["system"]["eta_inv_nom"])',
     "total = fixed_losses_product(cfg)", "PVGIS loss parameter omits the inverter"),
    # M26-M31 were written after the test suite had reached 25/25, as a check that
    # the tests generalise beyond the bugs they were tuned against.
    ("M26", "src/sgsolar/energy.py", 'sky_d * float(iam_diff["sky"])', 'sky_d * float(iam_diff["ground"])',
     "sky-diffuse IAM uses the ground-diffuse factor"),
    ("M27", "src/sgsolar/layout.py", 'pitch = mod["slant_length_m"] / gcr', 'pitch = mod["slant_length_m"] * gcr',
     "row pitch multiplied instead of divided by GCR"),
    ("M28", "src/sgsolar/geometry.py", 'usable_area(poly, geo["edge_setback_m"], geo["min_continuous_area_m2"], util)',
     'usable_area(poly, 0.0, geo["min_continuous_area_m2"], util)', "edge setback ignored for the real roofs"),
    ("M29", "src/sgsolar/pipeline.py", '"yield_diff_pct": 100.0 * (sim.specific_yield / float(tot["E_y"]) - 1.0)',
     '"yield_diff_pct": 100.0 * (float(tot["E_y"]) / sim.specific_yield - 1.0)',
     "PVGIS cross-check difference computed the wrong way round"),
    ("M30", "src/sgsolar/energy.py", 'weather["wind_speed"].to_numpy(dtype=float), **tparams',
     '0.0 * weather["wind_speed"].to_numpy(dtype=float), **tparams', "wind cooling ignored in cell temperature"),
    ("M31", "src/sgsolar/economics.py", "return lcoe_sgd_per_kwh * energy / (1 + opex)",
     "return lcoe_sgd_per_kwh * energy / opex", "implied capex drops the capex term"),
    ("M32", "src/sgsolar/energy.py", "dni = beam_normal(ghi, dhi, sun.zenith)",
     'dni = np.where(sun.zenith < 90.0, weather["dni"].to_numpy(dtype=float), 0.0)',
     "TMY beam column (sun at the full hour) combined with the half-hour sun position"),
]


def run_pytest(cwd: Path, extra: list[str], timeout: int) -> tuple[int, str]:
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    cmd = [sys.executable, "-m", "pytest", "-x", "-p", "no:cacheprovider", *extra]
    try:
        p = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return 124, "timeout"
    tail = (p.stdout + p.stderr).strip().splitlines()
    return p.returncode, tail[-1] if tail else ""


def collected(cwd: Path, extra: list[str]) -> int:
    """Number of tests a run with ``extra`` arguments will execute."""
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    p = subprocess.run([sys.executable, "-m", "pytest", "-o", "addopts=", "--collect-only", "-q",
                        "-p", "no:cacheprovider", *extra], cwd=cwd, env=env, capture_output=True, text=True)
    m = re.search(r"(\d+)(?:/\d+)? tests? collected", p.stdout)
    if not m:
        raise SystemExit(f"could not count tests: {p.stdout[-300:]}")
    return int(m.group(1))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--only", default="", help="comma-separated mutant ids")
    ap.add_argument("--timeout", type=int, default=900)
    ap.add_argument("--tag", default="", help="write results/mutation_report_<tag>.json (allowed with --only)")
    ap.add_argument("--bootstrap", action="store_true",
                    help="first run only: README/report do not exist yet, so skip the tests that read them")
    args = ap.parse_args()
    # The report-completeness test checks the artefact this script is about to
    # overwrite, not the code under test, so it is never part of a mutation run.
    skip = ["--deselect=tests/test_golden.py::test_mutation_report_is_present_and_complete"]
    if args.bootstrap:
        skip += [f"--deselect=tests/test_golden.py::{t}" for t in (
            "test_readme_is_rebuilt_from_template_and_results", "test_every_number_in_readme_comes_from_results",
            "test_readme_site_table_matches_sites_csv")]
        skip.append("--deselect=tests/test_data_and_docs.py::test_readme_states_personal_project_and_not_official")
    report_skip = [s.split("::", 1)[1] for s in skip]
    chosen = [m for m in MUTANTS if not args.only or m[0] in args.only.split(",")]

    work = Path(tempfile.mkdtemp(prefix="sgsolar-mutation-"))
    copy = work / "repo"
    report = {"bootstrap": args.bootstrap, "deselected_tests": report_skip, "mutants": []}
    try:
        shutil.copytree(REPO, copy, ignore=IGNORE)
        report["baseline_tests"] = collected(copy, skip)
        report["invariant_tests"] = collected(copy, ["-m", "not golden", *skip])
        t0 = time.time()
        code, tail = run_pytest(copy, skip, args.timeout)
        report["baseline_passed"] = code == 0
        report["baseline_summary"] = tail
        print(f"baseline: exit {code} ({tail}) in {time.time() - t0:.0f}s", flush=True)
        if code != 0:
            raise SystemExit("unmodified suite does not pass; fix that first")

        for mid, rel, old, new, why in chosen:
            path = copy / rel
            original = path.read_text(encoding="utf-8")
            n = original.count(old)
            if n != 1:
                raise SystemExit(f"{mid}: pattern found {n} times in {rel}")
            path.write_text(original.replace(old, new), encoding="utf-8", newline="\n")
            try:
                py_compile.compile(str(path), doraise=True)
                compiled = True
            except py_compile.PyCompileError:
                compiled = False
            t0 = time.time()
            inv_code, inv_tail = run_pytest(copy, ["-m", "not golden", *skip], args.timeout) if compiled else (1, "")
            if inv_code != 0:
                full_code, full_tail = inv_code, inv_tail
            else:
                full_code, full_tail = run_pytest(copy, skip, args.timeout)
            path.write_text(original, encoding="utf-8", newline="\n")
            entry = {
                "id": mid, "file": rel, "bug": why, "compiled": compiled,
                "killed_invariant": inv_code != 0, "killed_full": full_code != 0,
                "invariant_result": inv_tail, "full_result": full_tail,
            }
            report["mutants"].append(entry)
            print(f"{mid} inv={'KILLED' if entry['killed_invariant'] else 'survived'} "
                  f"full={'KILLED' if entry['killed_full'] else 'survived'} "
                  f"({time.time() - t0:.0f}s) {why}", flush=True)
    finally:
        shutil.rmtree(work, ignore_errors=True)

    report["mutants_total"] = len(report["mutants"])
    report["killed_full"] = sum(m["killed_full"] for m in report["mutants"])
    report["killed_invariant"] = sum(m["killed_invariant"] for m in report["mutants"])
    report["survivors_full"] = [m["id"] for m in report["mutants"] if not m["killed_full"]]
    report["survivors_invariant"] = [m["id"] for m in report["mutants"] if not m["killed_invariant"]]
    report["ids"] = [m["id"] for m in report["mutants"]]
    if args.tag:
        out = REPO / "results" / f"mutation_report_{args.tag}.json"
        out.write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8", newline="\n")
        print(f"report -> {out.relative_to(REPO)}")
    elif not args.only or args.bootstrap:  # a bootstrap report is flagged and fails the report test
        out = REPO / "results" / "mutation_report.json"
        out.write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8", newline="\n")
        print(f"report -> {out.relative_to(REPO)}")
    print(f"killed: full {report['killed_full']}/{report['mutants_total']}, "
          f"invariant-only {report['killed_invariant']}/{report['mutants_total']}")


if __name__ == "__main__":
    main()
