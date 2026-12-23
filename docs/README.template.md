<!-- GENERATED FILE: edit docs/README.template.md and run `python scripts/run_assessment.py`.
     Every number below is filled in from results/ by src/sgsolar/readme.py; tests fail if they drift. -->

# Rooftop solar screening: Singapore bus depots and interchanges

> **Personal project on public data.** This is a self-directed, screening-level estimate built with open tools
> (pvlib) and open data (OpenStreetMap, PVGIS, published EMA and SERIS figures). It is **not** an official LTA,
> JTC or HDB design or study, it was not commissioned or reviewed by any agency or by a licensed engineer, and it
> does not replace a site survey or a PV system design.

**What it does.** For {{summary.portfolio.low_tilt.n_sites | d}} real transport roofs mapped in OpenStreetMap it
estimates usable roof area, PV capacity, hourly energy (pvlib, typical meteorological year from PVGIS
{{provenance.pvgis.version}}), performance ratio and a loss breakdown, cross-checks the yield against PVGIS's own
calculator and a published Singapore figure, converts energy to avoided CO₂ with EMA's grid emission factor, and
runs a one-at-a-time sensitivity. Every assumption is in [`config/assumptions.yaml`](config/assumptions.yaml);
every number in this README is generated from files in [`results/`](results/).

## Headline results

Low-tilt layout (`low_tilt`: {{config.layouts.low_tilt.tilt_deg}}° tilt, facing south): about
**{{summary.portfolio.low_tilt.mwp | .1f}} MWp** on {{summary.portfolio.low_tilt.n_sites | d}} roofs, producing
**{{summary.portfolio.low_tilt.annual_gwh | .1f}} GWh/yr** at a portfolio specific yield of
**{{summary.portfolio.low_tilt.specific_yield_kwh_kwp | ,.0f}} kWh/kWp** (PR {{summary.portfolio.low_tilt.pr | .3f}}),
avoiding about **{{summary.portfolio.low_tilt.avoided_tco2 | ,.0f}} t CO₂/yr** at EMA's
{{config.carbon.factor_year}} grid emission factor.

**Main limits.** Capacity and energy scale one-for-one with an assumed usable share of each roof
({{config.geometry.utilisation_factor.depot | .0%}} for depots, {{config.geometry.utilisation_factor.interchange | .0%}} for interchanges, city-wide averages from SERIS); no roof was surveyed and
any PV already installed is unknown. The irradiation data is {{summary.crosscheck.seris.ghi_excess_pct | .1f}}% above SERIS's long-term ground value, so the
yields are probably on the high side. The prices behind the cost and payback figures further down are placeholders.

{{table:sites}}

Source: [`results/sites.csv`](results/sites.csv) (rows with `layout = low_tilt`) and
[`results/summary.json`](results/summary.json). Capacity is DC nameplate; energy is AC at the inverter output.

**Low tilt vs steeper tilt.** Near the equator the sun is high all year, so the steeper layout loses on both counts:
the row-spacing rule lowers the ground coverage ratio (capacity {{summary.layout_comparison.tilted_vs_low_kwp_pct | +.1f}}%)
and the tilt itself lowers the specific yield ({{summary.layout_comparison.tilted_vs_low_yield_pct | +.1f}}%), for
{{summary.layout_comparison.tilted_vs_low_energy_pct | +.1f}}% energy overall.

{{table:layouts}}

## Cross-checks

**Against PVGIS PVcalc** (same PVGIS-ERA5 irradiance source, so this checks the PV model and not the solar resource; same coordinates, {{config.layouts.low_tilt.tilt_deg}}° tilt, free-standing rack, PVGIS
`loss` = {{provenance.pvgis.pvcalc_loss_pct | .2f}}% derived from this model's non-weather losses, PVGIS averages
{{provenance.pvgis.year_min}}–{{provenance.pvgis.year_max}}). The comparison uses an isolated row (no row-to-row
effects) so that both tools see the same geometry. Mean difference in specific yield:
**{{summary.crosscheck.pvgis_mean_yield_diff_pct | +.1f}}%** (site range
{{summary.crosscheck.pvgis_min_yield_diff_pct | +.1f}}% to {{summary.crosscheck.pvgis_max_yield_diff_pct | +.1f}}%).
The close match partly comes from differences that cancel: this model's in-plane irradiation differs from
PVGIS's by {{summary.crosscheck.pvgis_mean_poa_diff_pct | +.1f}}% on average (typical-year file vs PVGIS's
multi-year mean), but it loses less to heat ({{summary.crosscheck.model_isolated_mean_temperature_loss_pct | .1f}}%
with the SAPM open-rack model vs PVGIS's {{summary.crosscheck.pvgis_mean_temp_irradiance_loss_pct | .1f}}% for
temperature plus low irradiance), so its PR is higher ({{summary.crosscheck.model_isolated_mean_pr | .3f}} vs
{{summary.crosscheck.pvgis_mean_pr | .3f}}).

{{table:crosscheck}}

**Against a published Singapore figure.** SERIS's *Update of the Solar PV Roadmap for Singapore*
([citation](docs/sources.md)) projects, for systems built in the base year of that report, PR {{config.reference.seris_2020.pr_bas_2020 | .0%}}–{{config.reference.seris_2020.pr_acc_2020 | .0%}}
and {{config.reference.seris_2020.yield_bas_2020_kwh_kwp | ,d}}–{{config.reference.seris_2020.yield_acc_2020_kwh_kwp | ,d}} kWh/kWp,
based on a long-term horizontal irradiation of {{config.reference.seris_2020.long_term_ghi_kwh_m2 | ,d}} kWh/m²
(NEA, Changi). This model's PR ({{summary.portfolio.low_tilt.pr | .3f}}) sits inside that band, but its specific
yield is {{summary.crosscheck.seris.yield_vs_seris_bas_pct | .1f}}% above the lower SERIS figure because the
PVGIS typical-year irradiation at these sites ({{summary.portfolio.low_tilt.kwp_weighted_ghi_kwh_m2 | ,.0f}} kWh/m²,
capacity-weighted) is {{summary.crosscheck.seris.ghi_excess_pct | .1f}}% higher than the SERIS long-term value.
Rescaled to the SERIS irradiation, the yield would be
{{summary.crosscheck.seris.yield_rescaled_to_seris_ghi_kwh_kwp | ,.0f}} kWh/kWp
({{summary.crosscheck.seris.rescaled_vs_seris_bas_pct | +.1f}}% vs SERIS). So the gap in specific yield comes mainly
from the irradiance dataset, not the PV model. For total energy the usable roof share matters more (see Sensitivity).

## Loss breakdown

Share of the reference yield (unshaded in-plane irradiation × capacity) lost at each step, capacity-weighted over
all sites; the losses and the PR add up to one hundred per cent. Temperature is the largest loss, as SERIS also
reports for Singapore (about {{config.reference.seris_2020.temperature_pr_loss | .0%}} of PR).

{{table:losses}}

Source: `portfolio.*.losses` in [`results/summary.json`](results/summary.json); per site in
[`results/losses.csv`](results/losses.csv).

## Monthly profile

Portfolio AC energy, `low_tilt` layout, MWh per month (`portfolio.low_tilt.monthly_mwh` in
[`results/summary.json`](results/summary.json); per site in [`results/monthly.csv`](results/monthly.csv)):

{{table:monthly}}

## Sensitivity

One parameter at a time, `low_tilt` layout, change in portfolio energy against the base case of
{{summary.sensitivity_base_mwh | ,.0f}} MWh/yr ([`results/sensitivity.csv`](results/sensitivity.csv)). Tilt also
changes the row pitch; efficiency and utilisation change capacity, not specific yield. Flatter modules gain a
little in this model; the base tilt is an assumption, and how tilt affects rain run-off and soiling is not
modelled.

{{table:sensitivity}}

## Carbon and illustrative economics

Avoided emissions = annual energy × EMA's Grid Emission Factor for {{config.carbon.factor_year}}
({{config.carbon.grid_emission_factor_kg_per_kwh}} kg CO₂/kWh, Singapore Energy Statistics
{{config.carbon.ses_edition}}): **{{summary.portfolio.low_tilt.avoided_tco2 | ,.0f}} t CO₂/yr** for the `low_tilt`
layout. With EMA's build-margin factor ({{config.carbon.build_margin_kg_per_kwh}} kg CO₂/kWh) it is
{{summary.portfolio.low_tilt.avoided_tco2_build_margin | ,.0f}} t CO₂/yr. Both are CO₂ only, and neither is a
measured marginal factor for the generation that solar would actually displace.

**Illustrative only — the two prices below are placeholders, not quotes or tariffs.** With a capex of
SGD {{config.economics.capex_sgd_per_kwp | ,d}}/kWp and SERIS's financial assumptions (O&M
{{config.economics.om_fraction_of_capex | .1%}} and insurance {{config.economics.insurance_fraction_of_capex | .1%}}
of capex per year, {{config.economics.lifetime_years}} years, {{config.economics.degradation_per_year | .1%}}/yr
degradation, {{config.economics.discount_rate | .0%}} discount rate), the `low_tilt` LCOE is
SGD {{summary.economics.low_tilt.lcoe_sgd_per_kwh | .3f}}/kWh. At an assumed electricity value of
SGD {{config.economics.electricity_value_sgd_per_kwh | .2f}}/kWh the simple payback is
{{summary.economics.low_tilt.simple_payback_years | .1f}} years. As a sanity check on the capex placeholder:
inverting the same LCOE formula on SERIS's large-rooftop LCOE of SGD
{{config.economics.seris_lcoe_2019_large_rooftop_sgd_per_kwh | .4f}}/kWh gives about
SGD {{summary.economics.seris_implied_capex_sgd_per_kwp | ,.0f}}/kWp (this ignores SERIS's loan structure and
inverter warranty costs, so it is approximate).

## Method

- **Roofs.** Building outlines from OpenStreetMap (Overpass API), projected to {{config.geometry.projected_crs}}.
  Usable area = outline shrunk by an edge setback of {{config.geometry.edge_setback_m}} m, pieces smaller than
  {{config.geometry.min_continuous_area_m2}} m² dropped, then × a utilisation factor by building type from the
  SERIS roadmap (depots treated as "Industrial", interchanges as "Others").
- **Layout.** Rows run east–west, modules face south. The row pitch is the smallest that avoids direct-beam
  shading within ±{{config.row_spacing.design_hour_angle_deg}}° hour angle of solar noon on the December solstice,
  capped at a ground coverage ratio of {{config.row_spacing.max_gcr}} for walkways. Capacity = usable area × GCR ×
  module efficiency ({{config.module.efficiency_stc | .1%}}) × one kW/m².
- **Weather.** PVGIS {{provenance.pvgis.version}} typical meteorological year ({{provenance.pvgis.database}},
  built from {{provenance.pvgis.year_min}}–{{provenance.pvgis.year_max}}) at each roof centroid; hourly values
  are evaluated at the half hour, as PVGIS's `irradiance_time_offset` indicates. Beam irradiance is derived from
  global minus diffuse at that same sun position; the file's own beam column fits only the sun at the full hour
  ([details](docs/sources.md)).
- **Energy (pvlib {{provenance.packages.pvlib}}).** Hay–Davies transposition; pvlib's infinite-sheds model for
  row-to-row shading and sky/ground view; physical IAM; SAPM cell temperature (open rack); PVWatts DC model with
  γ = {{config.module.gamma_pdc_per_c}} /°C; PVWatts fixed losses; PVWatts inverter with DC/AC ratio
  {{config.system.dc_ac_ratio}}.
- **Outputs.** Annual and monthly AC energy, specific yield, PR = final yield / reference yield, loss waterfall,
  cross-checks, avoided CO₂, illustrative LCOE and payback, sensitivity.

## Assumptions

All values are read from [`config/assumptions.yaml`](config/assumptions.yaml). `[A]` marks the author's screening
choices; other tags are explained, with URLs and retrieval dates, in [`docs/sources.md`](docs/sources.md).

{{table:assumptions}}

## Limitations

- OpenStreetMap outlines are not roof plans: roof slope and material, plant rooms, skylights, structural
  capacity, access, ownership and any **existing PV** are unknown. Some of these roofs may already carry panels.
- The SERIS utilisation factors are city-wide averages by building type. SERIS heads the column "Typical roof PV
  coverage ratio", so they may already include setbacks and row spacing; stacking them with the setback and the GCR makes the capacity estimate conservative.
- The PVGIS irradiance comes from a coarse-grid reanalysis and is higher than the ground-based long-term value
  SERIS uses (see cross-checks). A typical year hides year-to-year variation.
- Differences in specific yield between sites are not a ranking of sites: PVGIS picks different calendar years for
  each grid cell, and its multi-year figures for the same sites are much closer together.
- Open-rack cooling is assumed, the most favourable SAPM set for output; modules mounted close to the roof would run
  hotter and yield less. This is not in the sensitivity table. Row shading is counted by shaded area, without the
  extra electrical loss of partly shaded strings.
- Not modelled: parapets, neighbouring buildings and trees, spectral effects, downtime/availability, ageing in the
  annual figures (degradation enters only the LCOE), and soiling specific to bus exhaust (the sensitivity covers a
  wider soiling range).
- Avoided CO₂ uses an average grid factor and CO₂ only. Grid connection, structural checks, fire-safety access
  and approvals are out of scope.
- Economics use placeholder prices and are for orientation only.

## How to run

Python {{provenance.python}}. All modelling runs offline from the committed data:

```bash
python -m venv .venv
.venv/Scripts/pip install -r requirements.txt     # Linux/macOS: .venv/bin/pip
.venv/Scripts/python scripts/run_assessment.py     # rebuilds results/ and README.md
.venv/Scripts/python -m pytest                     # tests (offline)
.venv/Scripts/python scripts/mutation_test.py      # slow: mutation test of the test suite
```

Refreshing the inputs needs network access and changes the committed data:
`scripts/fetch_osm.py`, `scripts/fetch_pvgis.py`, `scripts/fetch_ema_gef.py`.

## Tests

`pytest` checks geometry, layout, the energy chain and the economics against hand-worked cases and physical
invariants (energy never exceeds in-plane irradiation × module area × efficiency; zero area gives zero energy;
capacity and energy scale linearly with area; PR plus losses equals one; night gives zero output), re-runs the
whole pipeline and compares it with `results/`, verifies the SHA-256 of every committed data file, and rebuilds
this README from the template and `results/`, so editing any number here fails CI.

The tests were themselves tested: [`scripts/mutation_test.py`](scripts/mutation_test.py) injects
{{mutation.mutants_total}} deliberate bugs into the code (geometry, layout, energy chain, economics, pipeline,
README renderer), one at a time, on a throw-away copy. The full suite ({{mutation.baseline_tests}} tests,
without the one that checks the mutation report itself) caught
**{{mutation.killed_full}} of {{mutation.mutants_total}}**. Because the golden tests ("results unchanged",
"README unchanged") catch almost any change, every mutant is also run against the physics and unit tests alone
({{mutation.invariant_tests}} tests), which caught **{{mutation.killed_invariant}} of {{mutation.mutants_total}}**
(missed: {{mutation.survivors_invariant | join}}; missed by every test: {{mutation.survivors_full | join}}).

Those counts come after the tests were improved in response to earlier rounds, so they flatter the suite. As a
check, mutants {{mutation_fresh.ids | join}} were written only after all earlier mutants were caught. Against the
tests as they stood then, the physics and unit tests caught **{{mutation_fresh.killed_invariant}} of
{{mutation_fresh.mutants_total}}** (missed: {{mutation_fresh.survivors_invariant | join}}); a test was then added
for each miss. Reports: [`results/mutation_report.json`](results/mutation_report.json) (final) and
[`results/mutation_report_fresh.json`](results/mutation_report_fresh.json); the git history keeps every round.

## Data sources and licences

| Data | Used for | Licence / terms | In this repo |
|---|---|---|---|
| OpenStreetMap via Overpass API | roof outlines | ODbL — {{config.attribution.osm}} | derived polygons only: [`data/osm/roofs.geojson`](data/osm/roofs.geojson) |
| PVGIS {{provenance.pvgis.version}} TMY and PVcalc (JRC) | weather, cross-check | free reuse with acknowledgement — {{config.attribution.pvgis}} | reduced TMY columns (`data/pvgis/tmy_*.csv.gz`), PVcalc replies; SHA-256 in [`data/pvgis/manifest.json`](data/pvgis/manifest.json) |
| ERA5 (Copernicus), inside the PVGIS data | weather | {{config.attribution.copernicus}} | as above |
| EMA, Singapore Energy Statistics {{config.carbon.ses_edition}} | grid emission factors | cited values only; the data file is not redistributed | two values in the config; URL and SHA-256 in [`data/ema/manifest.json`](data/ema/manifest.json) |
| SERIS, Solar PV Roadmap update | utilisation factors, reference PR/yield, financial assumptions | cited figures only; the report is not redistributed | values in the config |

Retrieval date for all external data: {{provenance.retrieval_date}}. Full citations: [`docs/sources.md`](docs/sources.md).

## Licence

Code and documentation: [MIT](LICENSE). The OpenStreetMap-derived file `data/osm/roofs.geojson` is under the
ODbL; PVGIS-derived files keep the PVGIS and Copernicus attribution above
(see [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md)).
