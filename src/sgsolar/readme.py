"""Render README.md from docs/README.template.md and the committed results files.

Template syntax:
  {{ dotted.path | format-spec }}   value from the results context, Python format spec
  {{ table:name }}                  a Markdown table built from a results CSV

The context is {summary, provenance, mutation, mutation_fresh, config}; ``config`` is the copy
of the assumptions stored in results/provenance.json. Every number in the
README therefore comes from a file under results/.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pandas as pd

from . import REPO_ROOT, RESULTS_DIR

TEMPLATE = REPO_ROOT / "docs" / "README.template.md"
README = REPO_ROOT / "README.md"
PLACEHOLDER = re.compile(r"\{\{\s*([^{}|]+?)\s*(?:\|\s*([^{}]*?)\s*)?\}\}")
# Names that contain digits but are not quantities; the number audits ignore them.
NAME_TOKENS = ("SHA-256", "ERA5")
MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
LOSS_LABELS = {
    "rows": "Row-to-row shading and sky/ground view",
    "iam": "Reflection (angle of incidence)",
    "soiling": "Soiling",
    "temperature": "Temperature",
    "mismatch": "Module mismatch",
    "dc_wiring": "DC wiring",
    "module_other": "Connections, LID, nameplate",
    "inverter": "Inverter (efficiency and clipping)",
}
SENS_LABELS = {
    "utilisation_scale": "Utilisation factor (scale)",
    "module_efficiency": "Module efficiency",
    "tilt_deg": "Tilt (deg)",
    "soiling": "Soiling loss",
}


def load_context(results_dir: Path = RESULTS_DIR) -> dict:
    def j(name):
        p = results_dir / name
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}

    prov = j("provenance.json")
    return {
        "summary": j("summary.json"),
        "provenance": prov,
        "mutation": j("mutation_report.json"),
        "mutation_fresh": j("mutation_report_fresh.json"),
        "config": prov.get("config", {}),
    }


def resolve(ctx: dict, path: str):
    node = ctx
    for key in path.split("."):
        if isinstance(node, list):
            node = node[int(key)]
        else:
            node = node[key]
    return node


def fmt(value, spec: str | None) -> str:
    if spec is None or spec == "":
        return str(value)
    if spec == "len":
        return str(len(value))
    if spec == "join":
        return ", ".join(str(v) for v in value) if value else "none"
    return format(value, spec)


def _md(df: pd.DataFrame, numeric: bool = True) -> str:
    head = "| " + " | ".join(df.columns) + " |"
    sep = "|" + "|".join("---" if i == 0 or not numeric else "---:" for i in range(len(df.columns))) + "|"
    body = ["| " + " | ".join(str(v) for v in row) + " |" for row in df.itertuples(index=False)]
    return "\n".join([head, sep, *body])


def table(name: str, ctx: dict, results_dir: Path = RESULTS_DIR) -> str:
    cfg = ctx["config"]
    if name == "sites":
        s = pd.read_csv(results_dir / "sites.csv")
        s = s[s["layout"] == cfg["sensitivity"]["layout"]]
        p = ctx["summary"]["portfolio"][cfg["sensitivity"]["layout"]]
        rows = [
            [r.label, f"{r.footprint_m2:,.0f}", f"{r.usable_m2:,.0f}", f"{r.kwp:,.0f}", f"{r.annual_mwh:,.0f}",
             f"{r.specific_yield_kwh_kwp:,.0f}", f"{r.pr:.3f}", f"{r.avoided_tco2:,.0f}"]
            for r in s.itertuples()
        ]
        rows.append(
            ["**Total / portfolio**", f"**{p['footprint_m2']:,.0f}**", f"**{p['usable_m2']:,.0f}**",
             f"**{p['kwp']:,.0f}**", f"**{p['annual_mwh']:,.0f}**", f"**{p['specific_yield_kwh_kwp']:,.0f}**",
             f"**{p['pr']:.3f}**", f"**{p['avoided_tco2']:,.0f}**"]
        )
        cols = ["Site", "Footprint (m²)", "Usable (m²)", "Capacity (kWp)", "Energy (MWh/yr)",
                "Specific yield (kWh/kWp)", "PR", "Avoided CO₂ (t/yr)"]
        return _md(pd.DataFrame(rows, columns=cols))
    if name == "layouts":
        rows = []
        for lname, p in ctx["summary"]["portfolio"].items():
            lay = cfg["layouts"][lname]
            gcr = f"{p['gcr_min']:.2f}" if f"{p['gcr_min']:.2f}" == f"{p['gcr_max']:.2f}" else f"{p['gcr_min']:.2f}–{p['gcr_max']:.2f}"
            rows.append([f"`{lname}`", f"{lay['tilt_deg']}", gcr, f"{p['kwp']:,.0f}", f"{p['annual_mwh']:,.0f}",
                         f"{p['specific_yield_kwh_kwp']:,.0f}", f"{p['pr']:.3f}"])
        cols = ["Layout", "Tilt (deg)", "GCR", "Capacity (kWp)", "Energy (MWh/yr)", "Specific yield (kWh/kWp)", "PR"]
        return _md(pd.DataFrame(rows, columns=cols))
    if name == "crosscheck":
        x = pd.read_csv(results_dir / "crosscheck.csv")
        rows = [
            [r.label, f"{r.model_yield_kwh_kwp:,.0f}", f"{r.pvgis_yield_kwh_kwp:,.0f}", f"{r.yield_diff_pct:+.1f}",
             f"{r.poa_diff_pct:+.1f}", f"{r.model_temperature_loss_pct:.1f}", f"{r.pvgis_temp_irradiance_loss_pct:.1f}"]
            for r in x.itertuples()
        ]
        cols = ["Site", "This model (kWh/kWp)", "PVGIS PVcalc (kWh/kWp)", "Yield diff (%)", "In-plane irradiation diff (%)",
                "Temperature loss, model (%)", "Temperature + low-light loss, PVGIS (%)"]
        return _md(pd.DataFrame(rows, columns=cols))
    if name == "losses":
        port = ctx["summary"]["portfolio"]
        names = list(port)
        rows = [[LOSS_LABELS[k], *[f"{100 * port[n]['losses'][k]:.1f}" for n in names]] for k in LOSS_LABELS]
        rows.append(["**Performance ratio**", *[f"**{100 * port[n]['pr']:.1f}**" for n in names]])
        return _md(pd.DataFrame(rows, columns=["Loss (share of reference yield, %)", *[f"`{n}`" for n in names]]))
    if name == "monthly":
        m = ctx["summary"]["portfolio"][cfg["sensitivity"]["layout"]]["monthly_mwh"]
        return _md(pd.DataFrame([[f"{v:,.0f}" for v in m]], columns=list(MONTHS)))
    if name == "sensitivity":
        s = pd.read_csv(results_dir / "sensitivity.csv")
        rows = [
            [SENS_LABELS[r.parameter], f"{r.base_value:g}", f"{r.low_value:g} → {r.pct_low:+.1f}%",
             f"{r.high_value:g} → {r.pct_high:+.1f}%", f"{r.swing_pct:.1f}"]
            for r in s.itertuples()
        ]
        cols = ["Parameter", "Base", "Low setting → energy change", "High setting → energy change", "Swing (pp)"]
        return _md(pd.DataFrame(rows, columns=cols))
    if name == "assumptions":
        rows = []
        for key, src in cfg["assumption_sources"].items():
            rows.append([f"`{key}`", f"{resolve({'c': cfg}, 'c.' + key)}", src])
        return _md(pd.DataFrame(rows, columns=["Parameter", "Value", "Source"]), numeric=False)
    raise KeyError(f"unknown table: {name}")


def render(template_text: str, ctx: dict, results_dir: Path = RESULTS_DIR) -> str:
    def sub(m: re.Match) -> str:
        path, spec = m.group(1).strip(), m.group(2)
        if path.startswith("table:"):
            return table(path.split(":", 1)[1], ctx, results_dir)
        return fmt(resolve(ctx, path), spec)

    return PLACEHOLDER.sub(sub, template_text)


def build(results_dir: Path = RESULTS_DIR, template: Path = TEMPLATE) -> str:
    return render(template.read_text(encoding="utf-8"), load_context(results_dir), results_dir)


def write_readme() -> None:
    README.write_text(build(), encoding="utf-8", newline="\n")
