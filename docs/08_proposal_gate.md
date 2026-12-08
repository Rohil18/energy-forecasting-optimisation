# 8. Proposal approval gate (summary)
- **User/decision:** facility manager; peak preparation, meter inspection, scenario testing.
- **Dataset:** UCI ElectricityLoadDiagrams20112014, CC BY 4.0, ~140k rows x 370 meters (subset of 50), 15-min kW. Feasible: local Parquet + Spark.
- **Questions/KPIs:** see docs/02. **Pipeline/Spark/storage/ML/frontend:** see docs/04.
- **Evaluation:** time-ordered split, baselines, ablation, error analysis. **Leakage prevention:** lags >= 24 h, observed-temperature caveat. **Simulated data labelling:** only injected anomalies and scenarios, always badged SIMULATED.
- **Roles:** (1) Data engineering/Spark, (2) Analytics/ML, (3) Frontend/product, (4) Testing/documentation. Each member must be able to run and explain every part (viva).
- **Risks:** docs/07.
