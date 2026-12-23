<!-- GENERATED FILE: edit docs/README.template.md and run `python scripts/run_assessment.py`.
     Every number below is filled in from results/ by src/sgsolar/readme.py; tests fail if they drift. -->

# Rooftop solar screening: Singapore bus depots and interchanges

> **Personal project on public data.** This is a self-directed, screening-level estimate built with open tools
> (pvlib) and open data (OpenStreetMap, PVGIS, published EMA and SERIS figures). It is **not** an official LTA,
> JTC or HDB design or study, it was not commissioned or reviewed by any agency or by a licensed engineer, and it
> does not replace a site survey or a PV system design.

**What it does.** For 8 real transport roofs mapped in OpenStreetMap it
estimates usable roof area, PV capacity, hourly energy (pvlib, typical meteorological year from PVGIS
5.3), performance ratio and a loss breakdown, cross-checks the yield against PVGIS's own
calculator and a published Singapore figure, converts energy to avoided CO₂ with EMA's grid emission factor, and
runs a one-at-a-time sensitivity. Every assumption is in [`config/assumptions.yaml`](config/assumptions.yaml);
every number in this README is generated from files in [`results/`](results/).

## Headline results

Low-tilt layout (`low_tilt`: 10° tilt, facing south): about
**8.3 MWp** on 8 roofs, producing
**11.5 GWh/yr** at a portfolio specific yield of
**1,388 kWh/kWp** (PR 0.791),
avoiding about **4,636 t CO₂/yr** at EMA's
2025 grid emission factor.

**Main limits.** Capacity and energy scale one-for-one with an assumed usable share of each roof
(60% for depots, 30% for interchanges, city-wide averages from SERIS); no roof was surveyed and
any PV already installed is unknown. The irradiation data is 8.3% above SERIS's long-term ground value, so the
yields are probably on the high side. The prices behind the cost and payback figures further down are placeholders.

| Site | Footprint (m²) | Usable (m²) | Capacity (kWp) | Energy (MWh/yr) | Specific yield (kWh/kWp) | PR | Avoided CO₂ (t/yr) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Bulim Bus Depot (main building) | 14,814 | 8,175 | 1,494 | 2,116 | 1,416 | 0.791 | 855 |
| Ulu Pandan Bus Depot (main building) | 14,578 | 8,195 | 1,498 | 2,076 | 1,386 | 0.790 | 839 |
| Seletar Bus Depot (main building) | 16,374 | 9,363 | 1,711 | 2,340 | 1,368 | 0.791 | 945 |
| Soon Lee Bus Depot | 21,093 | 12,114 | 2,214 | 3,086 | 1,394 | 0.791 | 1,247 |
| Bedok North Bus Depot (main building) | 8,014 | 4,300 | 786 | 1,084 | 1,380 | 0.792 | 438 |
| Tampines North Bus Interchange | 4,981 | 1,274 | 233 | 321 | 1,380 | 0.792 | 130 |
| Yio Chu Kang Bus Interchange | 3,538 | 905 | 165 | 226 | 1,368 | 0.791 | 91 |
| Punggol Bus Interchange | 3,849 | 913 | 167 | 225 | 1,348 | 0.786 | 91 |
| **Total / portfolio** | **87,241** | **45,240** | **8,268** | **11,474** | **1,388** | **0.791** | **4,636** |

Source: [`results/sites.csv`](results/sites.csv) (rows with `layout = low_tilt`) and
[`results/summary.json`](results/summary.json). Capacity is DC nameplate; energy is AC at the inverter output.

**Low tilt vs steeper tilt.** Near the equator the sun is high all year, so the steeper layout loses on both counts:
the row-spacing rule lowers the ground coverage ratio (capacity -5.9%)
and the tilt itself lowers the specific yield (-5.4%), for
-11.0% energy overall.

| Layout | Tilt (deg) | GCR | Capacity (kWp) | Energy (MWh/yr) | Specific yield (kWh/kWp) | PR |
|---|---:|---:|---:|---:|---:|---:|
| `low_tilt` | 10 | 0.85 | 8,268 | 11,474 | 1,388 | 0.791 |
| `tilted` | 20 | 0.80 | 7,777 | 10,213 | 1,313 | 0.777 |

## Cross-checks

**Against PVGIS PVcalc** (same PVGIS-ERA5 irradiance source, so this checks the PV model and not the solar resource; same coordinates, 10° tilt, free-standing rack, PVGIS
`loss` = 12.33% derived from this model's non-weather losses, PVGIS averages
2005–2023). The comparison uses an isolated row (no row-to-row
effects) so that both tools see the same geometry. Mean difference in specific yield:
**-0.6%** (site range
-1.8% to +1.4%).
The close match partly comes from differences that cancel: this model's in-plane irradiation differs from
PVGIS's by -2.8% on average (typical-year file vs PVGIS's
multi-year mean), but it loses less to heat (5.6%
with the SAPM open-rack model vs PVGIS's 9.3% for
temperature plus low irradiance), so its PR is higher (0.796 vs
0.779).

| Site | This model (kWh/kWp) | PVGIS PVcalc (kWh/kWp) | Yield diff (%) | In-plane irradiation diff (%) | Temperature loss, model (%) | Temperature + low-light loss, PVGIS (%) |
|---|---:|---:|---:|---:|---:|---:|
| Bulim Bus Depot (main building) | 1,425 | 1,405 | +1.4 | -0.8 | 5.7 | 9.3 |
| Ulu Pandan Bus Depot (main building) | 1,395 | 1,395 | +0.0 | -2.1 | 5.6 | 9.3 |
| Seletar Bus Depot (main building) | 1,377 | 1,397 | -1.4 | -3.5 | 5.5 | 9.2 |
| Soon Lee Bus Depot | 1,403 | 1,408 | -0.3 | -2.3 | 5.6 | 9.2 |
| Bedok North Bus Depot (main building) | 1,389 | 1,400 | -0.8 | -2.8 | 5.5 | 9.0 |
| Tampines North Bus Interchange | 1,389 | 1,400 | -0.8 | -2.8 | 5.5 | 9.0 |
| Yio Chu Kang Bus Interchange | 1,377 | 1,397 | -1.4 | -3.5 | 5.5 | 9.2 |
| Punggol Bus Interchange | 1,358 | 1,382 | -1.8 | -4.2 | 6.1 | 10.2 |

**Against a published Singapore figure.** SERIS's *Update of the Solar PV Roadmap for Singapore*
([citation](docs/sources.md)) projects, for systems built in the base year of that report, PR 79%–82%
and 1,300–1,350 kWh/kWp,
based on a long-term horizontal irradiation of 1,644 kWh/m²
(NEA, Changi). This model's PR (0.791) sits inside that band, but its specific
yield is 6.8% above the lower SERIS figure because the
PVGIS typical-year irradiation at these sites (1,780 kWh/m²,
capacity-weighted) is 8.3% higher than the SERIS long-term value.
Rescaled to the SERIS irradiation, the yield would be
1,282 kWh/kWp
(-1.4% vs SERIS). So the gap in specific yield comes mainly
from the irradiance dataset, not the PV model. For total energy the usable roof share matters more (see Sensitivity).

## Loss breakdown

Share of the reference yield (unshaded in-plane irradiation × capacity) lost at each step, capacity-weighted over
all sites; the losses and the PR add up to one hundred per cent. Temperature is the largest loss, as SERIS also
reports for Singapore (about 7% of PR).

| Loss (share of reference yield, %) | `low_tilt` | `tilted` |
|---|---:|---:|
| Row-to-row shading and sky/ground view | 1.1 | 2.9 |
| Reflection (angle of incidence) | 2.9 | 2.9 |
| Soiling | 1.9 | 1.9 |
| Temperature | 5.5 | 5.2 |
| Module mismatch | 1.8 | 1.7 |
| DC wiring | 1.7 | 1.7 |
| Connections, LID, nameplate | 2.5 | 2.5 |
| Inverter (efficiency and clipping) | 3.4 | 3.4 |
| **Performance ratio** | **79.1** | **77.7** |

Source: `portfolio.*.losses` in [`results/summary.json`](results/summary.json); per site in
[`results/losses.csv`](results/losses.csv).

## Monthly profile

Portfolio AC energy, `low_tilt` layout, MWh per month (`portfolio.low_tilt.monthly_mwh` in
[`results/summary.json`](results/summary.json); per site in [`results/monthly.csv`](results/monthly.csv)):

| Jan | Feb | Mar | Apr | May | Jun | Jul | Aug | Sep | Oct | Nov | Dec |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1,008 | 956 | 1,079 | 1,003 | 929 | 865 | 929 | 987 | 940 | 1,071 | 860 | 847 |

## Sensitivity

One parameter at a time, `low_tilt` layout, change in portfolio energy against the base case of
11,474 MWh/yr ([`results/sensitivity.csv`](results/sensitivity.csv)). Tilt also
changes the row pitch; efficiency and utilisation change capacity, not specific yield. Flatter modules gain a
little in this model; the base tilt is an assumption, and how tilt affects rain run-off and soiling is not
modelled.

| Parameter | Base | Low setting → energy change | High setting → energy change | Swing (pp) |
|---|---:|---:|---:|---:|
| Utilisation factor (scale) | 1 | 0.75 → -25.0% | 1.25 → +25.0% | 50.0 |
| Module efficiency | 0.215 | 0.195 → -9.3% | 0.23 → +7.0% | 16.3 |
| Tilt (deg) | 10 | 5 → +1.7% | 15 → -4.5% | 6.2 |
| Soiling loss | 0.02 | 0.01 → +1.0% | 0.05 → -3.1% | 4.1 |

## Carbon and illustrative economics

Avoided emissions = annual energy × EMA's Grid Emission Factor for 2025
(0.404 kg CO₂/kWh, Singapore Energy Statistics
2026): **4,636 t CO₂/yr** for the `low_tilt`
layout. With EMA's build-margin factor (0.389 kg CO₂/kWh) it is
4,464 t CO₂/yr. Both are CO₂ only, and neither is a
measured marginal factor for the generation that solar would actually displace.

**Illustrative only — the two prices below are placeholders, not quotes or tariffs.** With a capex of
SGD 1,000/kWp and SERIS's financial assumptions (O&M
1.0% and insurance 0.5%
of capex per year, 25 years, 0.8%/yr
degradation, 5% discount rate), the `low_tilt` LCOE is
SGD 0.069/kWh. At an assumed electricity value of
SGD 0.20/kWh the simple payback is
3.8 years. As a sanity check on the capex placeholder:
inverting the same LCOE formula on SERIS's large-rooftop LCOE of SGD
0.0757/kWh gives about
SGD 1,015/kWp (this ignores SERIS's loan structure and
inverter warranty costs, so it is approximate).

## Method

- **Roofs.** Building outlines from OpenStreetMap (Overpass API), projected to EPSG:3414.
  Usable area = outline shrunk by an edge setback of 1.5 m, pieces smaller than
  130 m² dropped, then × a utilisation factor by building type from the
  SERIS roadmap (depots treated as "Industrial", interchanges as "Others").
- **Layout.** Rows run east–west, modules face south. The row pitch is the smallest that avoids direct-beam
  shading within ±60° hour angle of solar noon on the December solstice,
  capped at a ground coverage ratio of 0.85 for walkways. Capacity = usable area × GCR ×
  module efficiency (21.5%) × one kW/m².
- **Weather.** PVGIS 5.3 typical meteorological year (PVGIS-ERA5,
  built from 2005–2023) at each roof centroid; hourly values
  are evaluated at the half hour, as PVGIS's `irradiance_time_offset` indicates. Beam irradiance is derived from
  global minus diffuse at that same sun position; the file's own beam column fits only the sun at the full hour
  ([details](docs/sources.md)).
- **Energy (pvlib 0.16.1).** Hay–Davies transposition; pvlib's infinite-sheds model for
  row-to-row shading and sky/ground view; physical IAM; SAPM cell temperature (open rack); PVWatts DC model with
  γ = -0.0035 /°C; PVWatts fixed losses; PVWatts inverter with DC/AC ratio
  1.2.
- **Outputs.** Annual and monthly AC energy, specific yield, PR = final yield / reference yield, loss waterfall,
  cross-checks, avoided CO₂, illustrative LCOE and payback, sensitivity.

## Assumptions

All values are read from [`config/assumptions.yaml`](config/assumptions.yaml). `[A]` marks the author's screening
choices; other tags are explained, with URLs and retrieval dates, in [`docs/sources.md`](docs/sources.md).

| Parameter | Value | Source |
|---|---|---|
| `geometry.edge_setback_m` | 1.5 | [A] |
| `geometry.min_continuous_area_m2` | 130 | [SERIS-2020] p.19, criterion (c) |
| `geometry.utilisation_factor.depot` | 0.6 | [SERIS-2020] Table 5.1, Industrial |
| `geometry.utilisation_factor.interchange` | 0.3 | [SERIS-2020] Table 5.1, Others |
| `module.efficiency_stc` | 0.215 | [A] |
| `module.gamma_pdc_per_c` | -0.0035 | [A], inside [SERIS-2020] Table 5.5 range |
| `module.slant_length_m` | 2.28 | [A] |
| `module.row_centre_height_m` | 0.6 | [A] |
| `module.temperature_model` | open_rack_glass_polymer | [SAPM] parameters in pvlib |
| `system.dc_ac_ratio` | 1.2 | [A] |
| `system.eta_inv_nom` | 0.96 | [PVWATTS] pvlib default |
| `system.roof_albedo` | 0.2 | [A] |
| `losses.soiling` | 0.02 | [PVWATTS] default |
| `losses.mismatch` | 0.02 | [PVWATTS] default |
| `losses.dc_wiring` | 0.02 | [PVWATTS] default (wiring) |
| `losses.connections` | 0.005 | [PVWATTS] default |
| `losses.lid` | 0.015 | [PVWATTS] default |
| `losses.nameplate` | 0.01 | [PVWATTS] default |
| `layouts.low_tilt.tilt_deg` | 10 | [A] |
| `layouts.tilted.tilt_deg` | 20 | [A] |
| `row_spacing.design_hour_angle_deg` | 60 | [A] |
| `row_spacing.max_gcr` | 0.85 | [A] |
| `carbon.grid_emission_factor_kg_per_kwh` | 0.404 | [EMA-SES-2026] GEF |
| `carbon.build_margin_kg_per_kwh` | 0.389 | [EMA-SES-2026] BM |
| `economics.capex_sgd_per_kwp` | 1000 | [A] illustrative placeholder |
| `economics.electricity_value_sgd_per_kwh` | 0.2 | [A] illustrative placeholder |
| `economics.om_fraction_of_capex` | 0.01 | [SERIS-2020] Table B.1 |
| `economics.insurance_fraction_of_capex` | 0.005 | [SERIS-2020] Table B.1 |
| `economics.opex_inflation` | 0.017 | [SERIS-2020] Table B.1 |
| `economics.discount_rate` | 0.05 | [SERIS-2020] p.39 |
| `economics.lifetime_years` | 25 | [SERIS-2020] Table B.1 |
| `economics.degradation_per_year` | 0.008 | [SERIS-2020] Table B.1 |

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

Python 3.11. All modelling runs offline from the committed data:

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
32 deliberate bugs into the code (geometry, layout, energy chain, economics, pipeline,
README renderer), one at a time, on a throw-away copy. The full suite (92 tests,
without the one that checks the mutation report itself) caught
**32 of 32**. Because the golden tests ("results unchanged",
"README unchanged") catch almost any change, every mutant is also run against the physics and unit tests alone
(82 tests), which caught **32 of 32**
(missed: none; missed by every test: none).

Those counts come after the tests were improved in response to earlier rounds, so they flatter the suite. As a
check, mutants M26, M27, M28, M29, M30, M31 were written only after all earlier mutants were caught. Against the
tests as they stood then, the physics and unit tests caught **3 of
6** (missed: M28, M29, M30); a test was then added
for each miss. Reports: [`results/mutation_report.json`](results/mutation_report.json) (final) and
[`results/mutation_report_fresh.json`](results/mutation_report_fresh.json); the git history keeps every round.

## Data sources and licences

| Data | Used for | Licence / terms | In this repo |
|---|---|---|---|
| OpenStreetMap via Overpass API | roof outlines | ODbL — © OpenStreetMap contributors | derived polygons only: [`data/osm/roofs.geojson`](data/osm/roofs.geojson) |
| PVGIS 5.3 TMY and PVcalc (JRC) | weather, cross-check | free reuse with acknowledgement — PVGIS © European Communities, 2001-2026 | reduced TMY columns (`data/pvgis/tmy_*.csv.gz`), PVcalc replies; SHA-256 in [`data/pvgis/manifest.json`](data/pvgis/manifest.json) |
| ERA5 (Copernicus), inside the PVGIS data | weather | Contains modified Copernicus Climate Change Service information [2026] (ERA5, via PVGIS). Neither the European Commission nor ECMWF is responsible for any use that may be made of the Copernicus information or data it contains. | as above |
| EMA, Singapore Energy Statistics 2026 | grid emission factors | cited values only; the data file is not redistributed | two values in the config; URL and SHA-256 in [`data/ema/manifest.json`](data/ema/manifest.json) |
| SERIS, Solar PV Roadmap update | utilisation factors, reference PR/yield, financial assumptions | cited figures only; the report is not redistributed | values in the config |

Retrieval date for all external data: 2026-11-06. Full citations: [`docs/sources.md`](docs/sources.md).

## Licence

Code and documentation: [MIT](LICENSE). The OpenStreetMap-derived file `data/osm/roofs.geojson` is under the
ODbL; PVGIS-derived files keep the PVGIS and Copernicus attribution above
(see [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md)).
