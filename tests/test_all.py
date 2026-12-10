"""Unit tests, data-quality tests and a pipeline -> model -> API integration test.
The integration part uses a tiny TEST-ONLY fixture in the UCI file layout (tests/fixture.py)."""
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from src import config as C
from src.optimiser import optimise
from src.utils import hourly_rates, kw_to_kwh, last_sunday, load_factor, robust_z


# ---------------- unit tests ----------------
def test_kwh_conversion():
    assert kw_to_kwh(100) == 25

def test_load_factor():
    assert load_factor(50, 100) == 0.5 and load_factor(5, 0) is None

def test_robust_z_flags_outlier():
    z = robust_z([10, 10.1, 9.9, 10, 10.2, 50]); assert abs(z[-1]) > 4 and abs(z[0]) < 2

def test_dst_dates_are_last_sundays():
    assert str(last_sunday(2013, 3)) == "2013-03-31" and str(last_sunday(2013, 10)) == "2013-10-27"

def test_hourly_rates_follow_periods():
    r = hourly_rates(C.ASSUMPTIONS["periods"], C.ASSUMPTIONS["tariff"]["prices_eur_per_kwh"]); P = C.ASSUMPTIONS["tariff"]["prices_eur_per_kwh"]
    assert len(r) == 24 and r[19] == P["ponta"] and r[12] == P["cheias"] and r[3] == P["vazio"]
    assert P["cheias"] < r[17] < P["ponta"]            # 17:00-18:00 straddles cheias/ponta

def test_optimiser_conserves_energy_and_respects_cap():
    load = np.array([50] * 8 + [80] * 4 + [120] * 4 + [100] * 4 + [60] * 4, float)
    rates = np.array([0.1] * 8 + [0.17] * 10 + [0.31] * 4 + [0.1] * 2)
    r = optimise(load, rates, flex=0.3, window=4, cap=110)
    assert r["feasible"] and abs(sum(r["optimised"]) - load.sum()) < 1e-6 and max(r["optimised"]) <= 110 + 1e-6
    assert r["cost_after"] <= r["cost_before"] + 1e-9
    assert not optimise(load, rates, flex=0.01, window=1, cap=60)["feasible"]     # impossible cap reported, not hidden


def test_anomaly_rule_is_persistent_and_holiday_aware():
    from src.model import flags
    n = 200; rng = np.random.default_rng(0)
    df = pd.DataFrame({"meter": "A", "hour": pd.date_range("2013-01-01", periods=n, freq="h"), "pred": 100.0, "is_holiday": 0})
    df["kwh"] = 100 + rng.normal(0, 1, n)
    df.loc[50:52, "kwh"] += 60          # 3-hour spike  -> flagged
    df.loc[120, "kwh"] += 60            # 1-hour blip   -> ignored by the persistence rule
    df.loc[150:173, "is_holiday"] = 1; df.loc[150:173, "kwh"] = 100 + rng.normal(0, 25, 24)   # noisy holiday: own error scale
    _, _, f = flags(df, "kwh")
    assert f[50:53].all() and not f[120] and not f[150:174].any()


# ---------------- integration + data quality (pipeline -> model -> API) ----------------
@pytest.fixture(scope="session")
def run(tmp_path_factory):
    from tests.fixture import write_fixture
    base = tmp_path_factory.mktemp("e2e"); data, out = base / "data", base / "out"
    write_fixture(data)
    env = {**os.environ, "DATA_DIR": str(data), "OUT_DIR": str(out), "START_DATE": "2013-03-01", "MAX_METERS": "5",
           "MIN_ACTIVE_FRACTION": "0.5", "TEST_DAYS": "14", "PYTHONPATH": str(ROOT)}
    for mod in ("src.pipeline", "src.model"):
        r = subprocess.run([sys.executable, "-m", mod], cwd=ROOT, env=env, capture_output=True, text=True)
        assert r.returncode == 0, r.stderr[-1500:]
    return data, out, env

def test_quality_report_catches_known_issues(run):
    q = json.loads((run[1] / "quality_report.json").read_text())
    r = q["quarantined_by_reason"]
    assert r["dst_ambiguous_hour"] > 0 and r["pre_activation_zero"] > 0 and r["negative_value"] == 1 and r["missing_value"] == 1
    assert q["duplicates_removed"] == 4 and q["weather_used"]

def test_curated_hourly_quality(run):
    h = pd.read_parquet(run[0] / "curated" / "hourly")
    assert not h.duplicated(["meter", "hour"]).any()                       # unique keys
    assert h[["meter", "hour", "kwh"]].notna().all().all() and (h.kwh >= 0).all()
    hrs = pd.to_datetime(h.hour).dt.tz_localize(None)
    assert not ((hrs.dt.date.astype(str) == "2013-03-31") & (hrs.dt.hour == 1)).any()   # DST hour excluded

def test_model_beats_seasonal_naive_and_no_leakage(run):
    m = json.loads((run[1] / "metrics.json").read_text())
    assert m["model_primary"]["MAE"] < m["baseline_seasonal_naive_168h"]["MAE"]
    assert pd.Timestamp(m["train_period"][1]) < pd.Timestamp(m["test_period"][0])         # strictly time-ordered
    assert "lag24" in m["primary_features"] and "kwh" not in m["primary_features"]

def test_api_end_to_end(run):
    os.environ.update(DATA_DIR=str(run[0]), OUT_DIR=str(run[1]))
    import importlib
    import src.config; importlib.reload(src.config)
    import app.analytics, app.server
    importlib.reload(app.analytics); importlib.reload(app.server)
    c = app.server.app.test_client(); m = c.get("/api/meta").get_json(); ms = ",".join(m["meters"])
    for ep in ("kpis", "load", "heatmap", "meters", "insights", "forecast", "anomalies"):
        r = c.get(f"/api/{ep}?meters={ms}&start={m['min']}&end={m['max']}"); assert r.status_code == 200, (ep, r.get_json())
    assert c.get("/").status_code == 200 and c.get("/dashboard").status_code == 200       # landing page + dashboard
    sm = c.get("/api/summary"); assert sm.status_code == 200 and sm.get_json()["meters"] == len(m["meters"])
    r = c.post("/api/optimise", json={"meters": m["meters"], "day": "nextday", "flex": 15, "window": 3, "cap": "", "mode": "cost"})
    assert r.get_json()["feasible"]
