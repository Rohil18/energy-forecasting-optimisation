# 2. KPIs and analytical questions

| # | KPI | Definition | Where |
|---|---|---|---|
| 1 | Total energy (kWh) | sum of hourly kWh over complete hours, selected meters/dates | Overview |
| 2 | Peak demand (kW) | max hourly system load (kWh in an hour = average kW); per-meter 15-min peak in tables | Overview |
| 3 | Peak time | timestamp of the peak hour | Overview |
| 4 | Load factor | mean load / peak load | Overview, meter table |
| 5 | Baseload (kW) | 10th percentile of hourly load (system); P10 of 15-min kW per day (Spark, per meter) | Overview |
| 6 | Weekday/weekend ratio | mean weekday load / mean weekend load | Overview |
| 7 | Forecast MAE / RMSE / WAPE | on a held-out time-ordered test period vs two baselines | Forecast |
| 8 | Daily peak error | MAE and % of the predicted vs actual daily system peak; peak hour within +/-1 h | Forecast |
| 9 | Peak-alert share | % of hours above the 95th percentile | Overview |
| 10 | Anomaly flags per meter | hours where the holiday-aware robust z of the forecast residual exceeds 6 for at least 2 consecutive hours | Anomalies |
| 11 | Anomaly precision/recall | **only on injected (simulated) spikes**; no labels exist in real data | Anomalies |
| 12 | Estimated energy cost (EUR) | kWh x hourly ERSE tri-hourly rate (energy-only, hypothetical) | Overview, What-if |
| 13 | Estimated emissions (tCO2e) | kWh x APA annual factor for that year | Overview, What-if |

## Business questions (5)
1. When do peaks occur and what may drive them? (hour, weekday, temperature, holidays, occupancy proxy)
2. Which meters show unusual consumption?
3. What is the forecast peak load for tomorrow, and does it breach the alert threshold?
4. Which meters contribute most to the system peak?
5. Which meters have the most always-on (baseload) consumption, i.e. out-of-hours review candidates?
(+ scenario question: what are the estimated kWh/cost/emissions effects of load shifting or efficiency actions, under stated assumptions?)

All are answered live in the app (Overview > "Business questions"), with meter and date filters.
