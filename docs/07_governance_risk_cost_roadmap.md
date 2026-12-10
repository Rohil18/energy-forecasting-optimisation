# 7. Privacy, responsible use, risks, cost and roadmap

## Privacy and security
- Only public, pseudonymised data; no personal or restricted data was used with AI tools.
- No credentials in the repo; `.gitignore` excludes data and outputs; the app binds to 127.0.0.1 and makes no outbound calls (Plotly is served locally).
- Weather download is the only network call (script, optional).

## Responsible use
- Anomaly flags are statistical leads, not faults; precision/recall come from injected spikes only.
- Scenario results are simulations, never causal savings; no ROI claim is made.
- The forecast uses observed temperature as a weather-forecast proxy (optimistic); stated in the UI.
- Annual emission factors cannot value hour-shifting; the UI says so.
- Tariff is a 2026 energy-only tariff applied to 2011-2014 load (hypothetical), with the table class to be confirmed (see `config/assumptions.json`).

## Risks and mitigations
| Risk | Mitigation |
|---|---|
| Spark/Java setup issues on laptops | runbook, `SPARK_MEM`, fixture tests |
| DST/time-zone errors | explicit DST-hour exclusion, complete-grid lags, unit tests |
| Data leakage | time split, lag >= 24 h, tests, ablation, leakage note |
| Over-claiming savings | SIMULATED/ESTIMATE badges, assumptions beside every number |
| Heavy meters dominate metrics | WAPE and per-meter error reported |
| Team members not understanding code | module-level docs; every member rehearses running the pipeline, reading a metric, spotting leakage and fixing a small bug |

## Compute and cost estimate
Runs on a laptop (8 GB RAM, no GPU, no paid services). The pipeline's measured runtime is logged in `outputs/quality_report.json`; the model fits three gradient-boosting models on ~0.9 M rows. Cloud cost: EUR 0. Production sketch: scheduled Spark job + object storage + small VM for the app, roughly tens of EUR/month at this scale (estimate, not measured).

## Roadmap
1. Replace Lisbon weather with per-site weather and real weather forecasts. 2. Real occupancy (badge/Wi-Fi counts). 3. Hierarchical forecasts per building. 4. Labelled maintenance logs to evaluate anomalies. 5. Time-varying emission factors (grid carbon intensity) to value load shifting. 6. Streaming ingestion (simulated replay first). 7. Authentication and multi-site support.
