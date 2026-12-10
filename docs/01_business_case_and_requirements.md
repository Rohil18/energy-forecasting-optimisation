# 1. Business case and requirements

## Business case
- **Target user:** facility manager of a multi-meter site (campus, office park, or commercial estate).
- **Pain point:** peak demand and out-of-hours consumption drive cost and emissions, but demand is only reviewed after the fact on monthly bills; unusual meters are noticed late.
- **Current workflow:** export meter data to spreadsheets, eyeball charts, react to utility bills.
- **Decision to improve:** (a) which hours to shift or curtail load in tomorrow, (b) which meters to inspect first, (c) how much a load-shifting or efficiency action could save, as an *estimate*.
- **Scope:** hourly/daily analytics, day-ahead forecast, anomaly flags, scenario and optimisation tools, local dashboard.
- **Non-goals:** real-time control of equipment, confirming equipment faults, billing-grade cost, causal savings claims, occupancy sensing.

## Stakeholders
Facility manager (primary), sustainability officer (emissions), finance (cost estimate), maintenance team (anomaly follow-up), course assessors.

## User stories
| ID | Story |
|---|---|
| US1 | As a facility manager, I want tomorrow's hourly forecast with peak alerts so I can pre-schedule load shifting. |
| US2 | As a facility manager, I want to see when peaks happen and what correlates with them so I know where to act. |
| US3 | As a maintenance lead, I want a ranked list of unusual meter-hours with drill-down so I know where to inspect first. |
| US4 | As a sustainability officer, I want kWh, cost and CO2e estimates with their assumptions visible so I can report responsibly. |
| US5 | As a facility manager, I want to test a load-shift under a peak cap so I can see the cost and peak effect before acting. |
| US6 | As any user, I want to see data status and limitations so I know what to trust. |

## Functional requirements (with measurable acceptance criteria)
| ID | Requirement | Acceptance criterion |
|---|---|---|
| FR1 | Ingest UCI 15-min meter data, parse decimal commas, preserve raw file | Pipeline runs end to end; raw file hash unchanged after run |
| FR2 | Validate: missing, negative, duplicates, DST hour, pre-start zeros -> quarantine with reason | `quality_report.json` lists counts per reason; tests T3/T4 pass |
| FR3 | Spark aggregation per meter/hour/day with baseload, peak, load factor | `hourly`, `daily`, `meter_summary` Parquet tables exist; load factor in (0,1] |
| FR4 | Day-ahead forecast per meter with baselines | Model MAE < seasonal-naive MAE on held-out test period |
| FR5 | Anomaly flags with drill-down | Flag table sorted by absolute z-score; clicking a row shows observed vs forecast |
| FR6 | Dashboard with filters (meters, dates, resolution) and drill-downs | Filter change refreshes all views in < 3 s on the 50-meter dataset |
| FR7 | Peak alert for next-day forecast above adjustable threshold | Alert lists exact hours and kW over threshold |
| FR8 | Load-shifting what-if and LP optimiser under peak cap | Optimised profile conserves energy and respects cap (unit test) |
| FR9 | Cost/emissions estimates only from sourced tariff and factors | Sources shown in the Data tab and under every scenario |
| FR10 | Visibly separate observed, forecast, simulated and estimated values | Badges + colour/line style on every chart and KPI |

## Non-functional requirements
| ID | Requirement | Acceptance criterion |
|---|---|---|
| NFR1 | Runs locally on a laptop (8 GB RAM) | Documented setup works; Spark driver memory configurable (`SPARK_MEM`) |
| NFR2 | Reproducible | Same raw data + same commands give same curated tables and metrics (fixed seeds, pinned Spark) |
| NFR3 | Transparent failure handling | Pipeline exits non-zero with a clear message on missing file/bad format; API returns 503 with fix instructions |
| NFR4 | Privacy/security | No credentials or personal data in Git; only public data; no external calls at runtime (Plotly served locally) |
| NFR5 | Usability | A new user completes UAT scenarios S1-S6 without help |
| NFR6 | Explainability | Feature importance, ablation and error-by-hour shown beside forecasts |
