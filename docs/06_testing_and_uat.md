# 6. Testing and user acceptance

Automated (`pytest -q`, 11 tests): unit tests (kWh conversion, load factor, robust z, DST dates, tariff hour mapping, optimiser energy conservation/cap/infeasible, holiday-aware persistent anomaly rule), data-quality tests (unique meter-hour keys, no nulls in key columns, no negative kWh, DST hour excluded, quarantine reasons), model-validity tests (beats seasonal-naive baseline, train period strictly before test, no target in features), and an integration test pipeline -> model -> every API endpoint -> optimiser.
The integration tests run on a tiny test-only fixture in the UCI file layout (`tests/fixture.py`); the application itself uses only the real dataset.

## User acceptance scenarios
| ID | Scenario (facility manager) | Steps | Expected result | Maps to |
|---|---|---|---|---|
| S1 | Prepare for tomorrow's peak | Forecast tab, read next-day chart, set threshold to 90% of historical peak, Apply | Hours above threshold are listed with kW over | US1, FR7 |
| S2 | Understand peaks | Overview heatmap + insight 1 | Peak hour/weekday pattern, temperature correlation, holiday effect shown | US2 |
| S3 | Inspect unusual meters | Anomalies tab, click top row | Chart shows observed vs forecast with flags; banner says flags are not faults | US3, FR5 |
| S4 | Focus on one building area | Select 3 meters, narrow dates, Overview | All KPIs and charts update to the selection | FR6 |
| S5 | Test load shifting | What-if tab: shift 15%, window 18-21, Run | Peak/cost/kWh/CO2e change shown with SIMULATED/ESTIMATE badges and assumptions | US4, FR8, FR9 |
| S6 | Optimise under cap | Optimise next day with cap below original peak | Feasible schedule respects cap; infeasible cap reports minimum achievable peak | US5, FR8 |
| S7 | Check trust | Data & limitations tab | Quarantine counts by reason, weather status, sources, limitations visible | US6 |
