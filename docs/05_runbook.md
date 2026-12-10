# 5. Runbook

| Task | Command |
|---|---|
| Setup | `python -m venv .venv`, activate, `pip install -r requirements.txt`, Java 17/21 installed |
| Get data | `python scripts/download_data.py` and `python scripts/fetch_weather.py` |
| Pipeline | `python -m src.pipeline` (writes curated Parquet + `outputs/quality_report.json`) |
| Model | `python -m src.model` (writes forecasts, next-day forecast, metrics) |
| App | `python -m app.server` then open http://127.0.0.1:5000 (landing page) or /dashboard |
| Tests | `pytest -q` (~2 min) |
| Refresh with new data | replace `data/raw/LD2011_2014.txt`, rerun pipeline, model; restart app |

## Troubleshooting
| Symptom | Cause / fix |
|---|---|
| `JAVA_HOME is not set` / Spark won't start | install JDK 17 or 21 and reopen the terminal |
| Pipeline: `LD2011_2014.txt not found` | run the download script or place the file manually |
| Pipeline: out of memory | `SPARK_MEM=6g` (or lower `MAX_METERS`) |
| App shows "Pipeline outputs not found" | run pipeline then model |
| `weather file missing` warning | run `fetch_weather.py`; without it the model drops temperature (still valid) |
| Windows: Spark warnings about winutils/Hadoop | harmless for local Parquet/CSV; ignore |
| Port 5000 busy | edit port in `app/server.py` |

## Failure modes and handling
| Failure | Handling |
|---|---|
| Bad file / delimiter | pipeline raises with clear message, exit code 1 |
| Missing/negative/duplicate readings | quarantined or deduplicated, counted in the quality report |
| Meter goes offline / zeros | zeros after activation are kept as real data (possible outage) and may be flagged as anomalies |
| Incomplete hours | dropped from hourly table; lags see NaN, never wrong shifts |
| Stale forecast | the status pill shows last pipeline run time; the forecast date is shown in the title |
| Weather unavailable | model trained without temperature; UI states it |
| Infeasible optimiser cap | message plus the lowest achievable peak |
