# 4. System architecture

![architecture](architecture.png)

```mermaid
flowchart LR
  A[UCI raw file + Open-Meteo + holidays] --> B[PySpark validate / quarantine]
  B --> C[PySpark transform: kWh, hourly, daily, KPIs]
  C --> D[(Parquet curated layer)]
  D --> E[Model: baselines + gradient boosting + anomalies]
  E --> F[(outputs: forecasts, metrics, next-day)]
  D --> G[Flask API]
  F --> G
  H[LP optimiser] --> G
  G --> I[HTML/CSS + Plotly.js dashboard]
```

## Layers
| Layer | Tech | Output |
|---|---|---|
| Raw | file system | `data/raw/LD2011_2014.txt`, `weather_lisbon.csv` (never modified) |
| Validated | PySpark | rejected rows in `data/curated/quarantine` with reason |
| Curated | PySpark -> Parquet | `hourly`, `daily`, `meter_summary` |
| Analytics/ML | pandas + scikit-learn | `outputs/forecasts.parquet`, `nextday.parquet`, `metrics.json` |
| Optimisation | SciPy HiGHS LP | schedules on demand via API |
| Serving | Flask + Plotly.js | `http://127.0.0.1:5000` |

## Design decisions
- Spark does validation and aggregation (the heavy, scalable part); modelling runs in pandas on the hourly table (~0.9 M rows) because it fits in memory and keeps the ML code simple.
- Features are computed on a **complete hourly grid** so lags are true time lags even when hours are missing (DST, gaps).
- Temperature and holiday join happens in Spark so the curated table is self-describing.
