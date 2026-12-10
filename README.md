# Building Energy Forecasting & Optimisation (PySpark + ML + Flask/Plotly.js)

Decision-support app for a **facility manager**: forecast tomorrow's demand and peak, flag unusual meters, and test load-shifting / efficiency scenarios under a peak cap.
Data: **UCI ElectricityLoadDiagrams20112014** (CC BY 4.0, A. Trindade 2015, doi 10.24432/C58C86) + Open-Meteo weather + Portuguese holidays. No synthetic data is used by the application.

## Prerequisites
Python 3.10+ and **Java 17 or 21** (Spark needs it; check `java -version`). About 8 GB RAM.

## Order to run (first time)
```bash
# 0. environment
python -m venv .venv
source .venv/bin/activate              # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# 1. get the dataset (see "Get the dataset" below if this fails)
python scripts/download_data.py

# 2. hourly weather (optional but recommended; needs internet)
python scripts/fetch_weather.py

# 3. Spark pipeline: raw -> validated -> curated (a few minutes)
python -m src.pipeline

# 4. forecasting, baselines, anomalies, next-day forecast
python -m src.model

# 5. dashboard
python -m app.server                   # landing page: http://127.0.0.1:5000  |  dashboard: http://127.0.0.1:5000/dashboard

# 6. tests (about 2 minutes)
pytest -q

# 7. Word report (fills every number, table and chart from YOUR run)
pip install python-docx
python scripts/build_report.py         # -> outputs/Energy_Forecasting_Report.docx
```
Re-running 3 and 4 is safe (curated layers are overwritten; raw data is never modified).

## Get the dataset (manual route)
1. Open https://archive.ics.uci.edu/dataset/321/electricityloaddiagrams20112014 and click **Download**.
2. Unzip and copy **`LD2011_2014.txt`** into `data/raw/` (final path: `data/raw/LD2011_2014.txt`, about 250 MB).
3. Continue with step 2 of the run order. If weather download fails, skip it: the model then runs without temperature and the UI says so.

## Laptop tuning (`src/config.py`, or environment variables)
`MAX_METERS` (default 50), `START_DATE` (2013-01-01), `SPARK_MEM` (4g), `TEST_DAYS` (60). Out of memory: `SPARK_MEM=6g python -m src.pipeline` or `MAX_METERS=25`.

## Project map
```
config/assumptions.json   sourced tariff, hourly periods, emission factors, weather source
src/pipeline.py           PySpark validation + transformation
src/model.py              baselines, gradient boosting, ablation, anomalies, next-day forecast
src/optimiser.py          load-shifting LP under a peak cap (stretch goal)
app/                      Flask API (server.py, analytics.py) + landing page and dashboard (HTML/CSS/Plotly.js)
                          palette 'Evergreen & Solar' is defined once in app/static/theme.css
scripts/                  download_data.py, fetch_weather.py
tests/                    unit, data-quality, integration tests (tiny test-only fixture)
docs/                     business case, requirements, KPIs, dataset card, architecture, runbook,
                          UAT, governance/risk/cost/roadmap, proposal summary, AI disclosure
```

## Where to edit before submission
| File | What to change |
|---|---|
| `docs/team.json` | member names and institution (used on the report cover and contributions table) |
| `docs/screenshots/` | optional: save dashboard screenshots as PNG files here; the report embeds them in Section 7 |
| `docs/08_proposal_gate.md`, `docs/09_ai_use_disclosure.md` | add team member names and role assignment |
| `config/assumptions.json` | confirm the ERSE tariff class for your site (see its note); edit prices if different |
| `docs/03_dataset_card.md` | confirm licence/citation on the UCI page when you download |
| `docs/07_governance_risk_cost_roadmap.md` | paste the measured `runtime_s` from `outputs/quality_report.json` |

## Honest-use notes
Anomaly flags are leads, not faults. Scenario outputs are simulations, never causal savings. The forecast uses observed temperature as a proxy for a weather forecast. Details: `docs/07`.
