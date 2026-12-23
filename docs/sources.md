# Sources

Every external constant used by the model, with the URL and the date it was retrieved. Tags match the
comments in `config/assumptions.yaml` and the README assumptions table. All retrievals: **2026-11-06**
(Singapore time) unless stated.

## [OSM] OpenStreetMap building outlines

- Service: Overpass API, `https://overpass-api.de/api/interpreter` (POST). The exact query, the OSM database
  timestamp (`2026-11-06T09:23:06Z`), the retrieval time and the SHA-256 of the raw reply are in
  `data/osm/manifest.json`.
- Data: `© OpenStreetMap contributors`, Open Database License (ODbL) v1.0,
  https://www.openstreetmap.org/copyright and https://opendatacommons.org/licenses/odbl/1-0/.
- What is committed: only the eight building outlines (OSM way IDs listed in the config) and a few tags
  (`building`, `building:levels`, `name`, …) in `data/osm/roofs.geojson`. That file is a derived database
  under the ODbL. The depot area polygons (`osm_context_way`) were used only to identify which building
  belongs to which depot; their geometry is not stored.

## [PVGIS] JRC PVGIS 5.3 web API

- TMY endpoint: `https://re.jrc.ec.europa.eu/api/v5_3/tmy?lat=…&lon=…&usehorizon=1&outputformat=json`
- PVcalc endpoint: `https://re.jrc.ec.europa.eu/api/v5_3/PVcalc?…` with `peakpower=1`, `angle` = low-tilt layout
  tilt, `aspect=0` (south), `raddatabase=PVGIS-ERA5`, `mountingplace=free`, `pvtechchoice=crystSi`, and
  `loss` derived from the model's non-weather losses (`sgsolar.pvgis.pvgis_equivalent_loss_pct`).
- The full request URL, location, radiation database (`PVGIS-ERA5`, years 2005–2023), the months PVGIS
  selected for each TMY, the `irradiance_time_offset` (0.5 h), and SHA-256 hashes are recorded per site in
  `data/pvgis/manifest.json`.
- Beam irradiance: the PVGIS user manual says ERA5-based hourly values are hour averages centred on HH:30, although
  the TMY time stamps read HH:00. In the committed files Gb(n) satisfies G(h) = Gd(h) + Gb(n) cos(zenith) only with
  the sun at HH:00 (RMS residual over all hours under 0.4 W/m², against about 23 W/m² at HH:30). Used with the HH:30 sun it
  adds 1.0–1.3% to the horizontal irradiation, so the model derives the beam from G(h) − Gd(h) at HH:30 and
  does not use Gb(n). Manual:
  https://joint-research-centre.ec.europa.eu/photovoltaic-geographical-information-system-pvgis/getting-started-pvgis/pvgis-user-manual_en
- API documentation (parameter conventions, `aspect` 0 = south):
  https://joint-research-centre.ec.europa.eu/photovoltaic-geographical-information-system-pvgis/getting-started-pvgis/api-non-interactive-service_en
- Terms: the PVGIS data download page says the data are free for public use if the source is acknowledged,
  with the credit line "PVGIS © European Communities, 2001-2026":
  https://joint-research-centre.ec.europa.eu/photovoltaic-geographical-information-system-pvgis/pvgis-data-download_en
- What is committed: per site, the TMY reduced to five columns (G(h), Gb(n), Gd(h), T2m, WS10m) as a
  deterministic gzip CSV, and the PVcalc JSON reply byte-for-byte. The raw TMY replies (about 1.3 MB each)
  are not committed; their SHA-256 is.

## [ERA5] Copernicus reanalysis inside the PVGIS data

PVGIS builds the Singapore TMY from ERA5. Attribution used: "Contains modified Copernicus Climate Change
Service information [2026] (ERA5, via PVGIS). Neither the European Commission nor ECMWF is responsible for any
use that may be made of the Copernicus information or data it contains." Wording follows the Copernicus product
licence: https://apps.ecmwf.int/datasets/licences/copernicus/ (the licence page itself was not opened during this
work; the wording was checked against secondary copies of the licence).

## [EMA-SES-2026] Energy Market Authority, Singapore Energy Statistics 2026

- Page: Chapter 2 "Energy Transformation", section "Emission Factors",
  https://www.ema.gov.sg/resources/singapore-energy-statistics/chapter2 . The page states that its data are
  accurate as of Sep 2026 and describes the Grid Emission Factor (GEF) as average CO₂ emitted per unit of net
  electricity generation by all grid-connected units.
- Values: data file behind the chart,
  https://www.ema.gov.sg/content/dam/corporate/resources/singapore-energy-statistics/chapter-2/chart/GEFBMF.csv
  (SHA-256 and retrieval time in `data/ema/manifest.json`). **2025: Grid Emission Factor 0.404 kg CO₂/kWh;
  Build Margin emission factor 0.389 kg CO₂/kWh.** The CSV is not committed; `scripts/fetch_ema_gef.py`
  re-downloads it and checks the config.
- Access note: the HTML page shows a bot check to scripted clients, which was not bypassed. The edition label
  and the definition were read from the Internet Archive capture of 22 Oct 2026:
  https://web.archive.org/web/20261022132953/https://www.ema.gov.sg/resources/singapore-energy-statistics/chapter2
- Revision note: the National Climate Change Secretariat page
  https://www.nccs.gov.sg/singapores-climate-action/mitigation-efforts/power/ quotes 0.402 kg CO₂/kWh for 2024
  (earlier edition), while the SES 2026 file lists 0.401 for 2024. This project uses the 2025 value from the
  latest edition.

## [SERIS-2020] SERIS, Update of the Solar PV Roadmap for Singapore

- Solar Energy Research Institute of Singapore (SERIS)-led consortium, lead author Dr Thomas Reindl, prepared for
  NCCS, EDB and EMA/NETO, *UPDATE of the Solar Photovoltaic (PV) Roadmap for Singapore*, March 2020.
  https://www.seris.nus.edu.sg/wp-content/uploads/2023/07/Update-of-the-Solar-Roadmap-for-Singapore-March-2020.pdf
- Page numbers below are the report's printed page numbers (PDF page = printed page + 1). All rows of this table
  were compared again with the PDF on 2026-12-23 and match.

| Used for | Figure | Where |
|---|---|---|
| Minimum continuous roof area | > 130 m² | p.19, §5.1.2.1, criterion (c) |
| Utilisation factor, depots | 0.6 ("Industrial") | p.19, Table 5.1 |
| Utilisation factor, interchanges | 0.3 ("Others") | p.19, Table 5.1 |
| Temperature coefficient range (for the `[A]` value) | −0.26 to −0.41 %/K | p.37, Table 5.5 |
| PR context | well-designed systems initial PR above 80%; SolarNova minimum ~75%; temperature is the largest PR loss (~7%) | p.36, §5.3 |
| Cross-check irradiation | long-term average 1,644 kWh/(m²·yr) (P50, NEA Changi station, 1991–2000 and 2010–2018) | p.37, Table 5.6 caption; p.70, Table B.1 |
| Cross-check yield (2020, BAS) | PR 79%, 1.30 MWh/(kWp·yr) | p.37, Table 5.6 |
| Cross-check yield (2020, ACC) | PR 82%, 1.35 MWh/(kWp·yr) | p.37, Table 5.6 |
| O&M cost | 1% of capex per year (large rooftop) | p.69, Table B.1 |
| Insurance | 0.4–0.6% of capex per year (mid-point 0.5% used) | p.69, Table B.1 |
| OPEX inflation | 1.7% | p.70, Table B.1 |
| Degradation | 0.8%/yr (rooftop) | p.70, Table B.1 (also p.36) |
| System lifetime | 25 years | p.70, Table B.1 |
| Starting PR used in SERIS LCOE | 78% | p.70, Table B.1 |
| Discount rate | WACC 5% case | p.39, §5.4.1 |
| LCOE, large rooftop (1 MWp+), 2019, WACC 5% | 7.57 SGD cents/kWh (0.0757 SGD/kWh) | p.72, Table B.3 |

## [PVWATTS] PVWatts v5 default losses (via pvlib)

- Values as implemented in `pvlib.pvsystem.pvwatts_losses` (pvlib 0.16.1) defaults: soiling 2%, shading 3%,
  snow 0%, mismatch 2%, wiring 2%, connections 0.5%, light-induced degradation 1.5%, nameplate 1%, age 0%,
  availability 3%. pvlib cites A. P. Dobos, *PVWatts Version 5 Manual*, NREL/TP-6A20-62641, 2014,
  https://doi.org/10.2172/1158421 . This project uses the soiling, mismatch, wiring, connections, LID and
  nameplate values; it replaces the generic shading allowance with an explicit row model and does not model
  availability.
- Inverter: `pvlib.inverter.pvwatts` default nominal efficiency 0.96 (reference efficiency 0.9637).

## [SAPM] Cell temperature model

`pvlib.temperature.sapm_cell` with the `open_rack_glass_polymer` parameters shipped in pvlib 0.16.1
(a = −3.56, b = −0.075, ΔT = 3 °C); pvlib cites King, D. et al., 2004, *Sandia Photovoltaic Array
Performance Model*, SAND2004-3535, Sandia National Laboratories.

## Software

pvlib python 0.16.1 (BSD-3-Clause), https://github.com/pvlib/pvlib-python ; full pinned environment in
`requirements.txt`.

## [A] Author's assumptions

Values the author chose for a screening study, not taken from a source: edge setback, module efficiency,
temperature coefficient (chosen inside the SERIS range), module slant length and mounting height, DC/AC ratio,
roof albedo, layout tilts, row-spacing design window and walkway cap, and the two illustrative prices (capex,
electricity value). The sensitivity table in the README shows how much the main ones matter.
