"""Baselines + gradient boosting, time-based validation, anomaly flags, next-day forecast.
Run: python -m src.model"""
import json
import holidays
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.inspection import permutation_importance

from src import config as C
from src.utils import robust_z

BASE = ["lag24", "lag168", "roll24", "hod", "dow", "is_weekend", "is_holiday", "occ_proxy", "meter_id"]
WITH_T = BASE + ["temp_c"]
HOL = set(holidays.country_holidays("PT", years=range(2010, 2017)).keys())


def naive(s):
    s = pd.to_datetime(s)
    return s.dt.tz_convert(None) if getattr(s.dt, "tz", None) is not None else s


def melt(df, name):
    return df.rename_axis("hour").reset_index().melt("hour", var_name="meter", value_name=name)


def build(W, temp, extend=0):
    """Features on a COMPLETE hourly grid (missing hours stay NaN, so lags are true time lags)."""
    if extend:
        W = W.reindex(W.index.append(pd.date_range(W.index[-1] + pd.Timedelta(hours=1), periods=extend, freq="h")))
    temp = temp.reindex(W.index)
    if extend:  # next-day temperature = mean of same hours over the last 7 days (stated proxy, not a forecast)
        hist = temp.iloc[-(extend + 168):-extend].to_numpy().reshape(7, extend) if extend == 24 else None
        if hist is not None and not np.all(np.isnan(hist)):
            temp.iloc[-extend:] = np.nanmean(hist, axis=0)
    lag24, lag168 = W.shift(24), W.shift(168)
    roll24 = lag24.rolling(24, min_periods=24).mean()
    d = melt(W, "kwh")
    for name, df in (("lag24", lag24), ("lag168", lag168), ("roll24", roll24)):
        d[name] = melt(df, name)[name].to_numpy()
    d["temp_c"] = d["hour"].map(temp)
    d["hod"], d["dow"] = d["hour"].dt.hour, d["hour"].dt.dayofweek
    d["is_weekend"] = (d["dow"] >= 5).astype(int)
    d["is_holiday"] = d["hour"].dt.date.isin(HOL).astype(int)
    d["occ_proxy"] = ((d.hod.between(8, 17)) & (d.is_weekend == 0) & (d.is_holiday == 0)).astype(int)
    codes = {m: i for i, m in enumerate(W.columns)}
    d["meter_id"] = d["meter"].map(codes)
    return d.sort_values(["meter", "hour"]).reset_index(drop=True)


def fit(df, feats):
    m = HistGradientBoostingRegressor(max_iter=300, learning_rate=0.08, categorical_features=[feats.index("meter_id")],
                                      random_state=0)
    return m.fit(df[feats], df["kwh"])


def metrics(y, p):
    e = y - p
    return {"MAE": float(np.mean(np.abs(e))), "RMSE": float(np.sqrt(np.mean(e ** 2))),
            "WAPE_pct": float(100 * np.sum(np.abs(e)) / np.sum(np.abs(y)))}


def flags(df, col):
    """Holiday-aware, persistent anomaly rule on a frame sorted by (meter, hour).
    1) residual = actual - forecast; 2) robust z-score within each (meter, holiday/non-holiday) group, because
    forecast errors on public holidays have a different scale; 3) |z| > ANOMALY_Z; 4) keep only runs of at least
    ANOMALY_MIN_HOURS consecutive flagged hours (single-hour blips are usually noise)."""
    r = df[col] - df["pred"]
    z = r.groupby([df["meter"], df["is_holiday"]]).transform(lambda s: pd.Series(robust_z(s.to_numpy()), index=s.index))
    raw = z.abs() > C.ANOMALY_Z
    brk = (df["meter"] != df["meter"].shift()) | (df["hour"].diff() != pd.Timedelta(hours=1)) | (raw != raw.shift())
    runlen = raw.groupby(brk.cumsum()).transform("size")
    return r, z, raw & (runlen >= C.ANOMALY_MIN_HOURS)


def evaluate_injection(te, seed=42):
    """No fault labels exist, so inject SIMULATED spikes (x1.8-3.0 for 3 consecutive hours) and measure detection."""
    rng = np.random.default_rng(seed)
    ev = te.sort_values(["meter", "hour"]).reset_index(drop=True)
    starts = rng.choice(len(ev) - 3, size=max(20, len(ev) // 1000), replace=False)
    ev["injected"] = False; ev["ev_id"] = -1; ev["kwh_inj"] = ev["kwh"]
    for k, i in enumerate(starts):
        sl = ev.iloc[i:i + 3]
        if sl.meter.nunique() == 1 and not ev.loc[sl.index, "injected"].any():
            ev.loc[sl.index, "kwh_inj"] = ev.loc[sl.index, "kwh"] * rng.uniform(1.8, 3.0)
            ev.loc[sl.index, "injected"] = True; ev.loc[sl.index, "ev_id"] = k
    _, _, fi = flags(ev.assign(kwh=ev.kwh_inj), "kwh")
    tp_, fp_, fn_ = int((fi & ev.injected).sum()), int((fi & ~ev.injected).sum()), int((~fi & ev.injected).sum())
    det = ev[ev.injected].assign(f=fi[ev.injected]).groupby("ev_id")["f"].any()
    return {"seed": seed, "injected_rows": int(ev.injected.sum()), "events": int(len(det)), "precision": tp_ / max(tp_ + fp_, 1),
            "recall_rows": tp_ / max(tp_ + fn_, 1), "recall_events": float(det.mean())}


def main():
    C.OUT_DIR.mkdir(parents=True, exist_ok=True)
    h = pd.read_parquet(C.CURATED / "hourly"); h["hour"] = naive(h["hour"])
    W = h.pivot(index="hour", columns="meter", values="kwh")
    W = W.reindex(pd.date_range(W.index.min(), W.index.max(), freq="h"))
    temp = h.groupby("hour")["temp_c"].first().reindex(W.index)
    weather = bool(temp.notna().any())
    d = build(W, temp)
    ok = d.dropna(subset=["kwh", "lag24", "lag168", "roll24"])
    cut = ok["hour"].max() - pd.Timedelta(days=C.TEST_DAYS)
    tr, te = ok[ok.hour <= cut].copy(), ok[ok.hour > cut].copy()      # strictly time-ordered split
    if len(tr) < 1000 or te.empty:
        raise ValueError("Not enough history for the time split; lower TEST_DAYS or use more data.")

    primary = WITH_T if weather else BASE
    m_nw = fit(tr, BASE); te["pred_noweather"] = m_nw.predict(te[BASE])
    m_p = fit(tr, primary) if weather else m_nw
    te["pred"] = m_p.predict(te[primary])
    te["base_naive"] = te["lag168"]
    prof = tr.groupby(["meter", "dow", "hod"])["kwh"].mean().rename("base_profile").reset_index()
    te = te.merge(prof, on=["meter", "dow", "hod"], how="left").sort_values(["meter", "hour"]).reset_index(drop=True)

    M = {"model_primary": metrics(te.kwh, te.pred), "model_no_weather": metrics(te.kwh, te.pred_noweather),
         "baseline_seasonal_naive_168h": metrics(te.kwh, te.base_naive.fillna(te.pred)),
         "baseline_weekday_hour_profile": metrics(te.kwh, te.base_profile.fillna(te.pred))}
    M.update({"weather_used": weather, "primary_features": primary, "n_meters": int(W.shape[1]),
              "train_period": [str(tr.hour.min()), str(tr.hour.max())], "test_period": [str(te.hour.min()), str(te.hour.max())],
              "n_train_rows": int(len(tr)), "n_test_rows": int(len(te)),
              "leakage_note": ("Features use only values >=24h old plus calendar. The temperature feature is OBSERVED "
                               "temperature used as a proxy for a weather forecast, so weather-model accuracy is optimistic.")})

    # error analysis
    te["abs_err"] = (te.kwh - te.pred).abs(); te["abs_err_b"] = (te.kwh - te.base_naive).abs()
    te["daytype"] = np.where(te.is_holiday == 1, "holiday", np.where(te.is_weekend == 1, "weekend", "weekday"))
    M["error_by_hour"] = te.groupby("hod")[["abs_err", "abs_err_b"]].mean().round(3).reset_index().to_dict("records")
    M["error_by_daytype"] = te.groupby("daytype")[["abs_err", "abs_err_b"]].mean().round(3).reset_index().to_dict("records")
    pm = te.groupby("meter").apply(lambda g: 100 * g.abs_err.sum() / g.kwh.abs().sum(), include_groups=False)
    M["worst_meters_wape"] = pm.sort_values(ascending=False).head(10).round(2).rename("wape_pct").reset_index().to_dict("records")

    # explainability: permutation importance on a test sample
    s = te.sample(min(20000, len(te)), random_state=0)
    pi = permutation_importance(m_p, s[primary], s["kwh"], scoring="neg_mean_absolute_error", n_repeats=3, random_state=0)
    M["permutation_importance_mae"] = [{"feature": f, "importance": float(v)} for f, v in
                                       sorted(zip(primary, pi.importances_mean), key=lambda x: -x[1])]

    # peak forecast quality (system total over all meters, complete hours only)
    a = te.pivot(index="hour", columns="meter", values="kwh"); p = te.pivot(index="hour", columns="meter", values="pred")
    full = a.notna().all(axis=1) & p.notna().all(axis=1)
    ta, tp = a[full].sum(axis=1), p[full].sum(axis=1)
    day = pd.DataFrame({"a": ta, "p": tp}); day["d"] = day.index.date
    g = day.groupby("d"); keep = g["a"].transform("count") >= 22
    pk = day[keep].groupby("d").agg(a_max=("a", "max"), p_max=("p", "max"), a_h=("a", lambda s: s.idxmax().hour), p_h=("p", lambda s: s.idxmax().hour))
    M["peak_forecast"] = {"days": int(len(pk)), "daily_peak_MAE_kwh": float((pk.a_max - pk.p_max).abs().mean()),
                          "daily_peak_MAPE_pct": float(100 * ((pk.a_max - pk.p_max).abs() / pk.a_max).mean()),
                          "peak_hour_within_1h_pct": float(100 * ((pk.a_h - pk.p_h).abs() <= 1).mean())}

    # anomaly flags on real data (leads to investigate - NOT confirmed faults)
    te["resid"], te["z"], te["anomaly_flag"] = flags(te, "kwh")

    # anomaly evaluation with INJECTED (simulated) spikes - no labels exist in the real data
    e1, e2 = evaluate_injection(te, 42), evaluate_injection(te, 7)
    M["anomaly_eval_simulated"] = {**e1, "label": "SIMULATED - spikes of x1.8-3.0 injected for 3 consecutive hours",
        "threshold_robust_z": C.ANOMALY_Z, "min_consecutive_hours": C.ANOMALY_MIN_HOURS,
        "check_other_seed": {k: e2[k] for k in ("seed", "precision", "recall_rows", "recall_events")},
        "note": "Precision is measured against injected events only, so genuine irregularities in the real data count as false positives; it is a lower bound."}
    M["anomalies_flagged_real"] = int(te.anomaly_flag.sum())

    cols = ["meter", "hour", "kwh", "pred", "pred_noweather", "base_naive", "base_profile", "resid", "z", "anomaly_flag", "temp_c", "is_holiday"]
    te[cols].to_parquet(C.OUT_DIR / "forecasts.parquet", index=False)

    # next-day forecast: refit on ALL history, predict the 24h after the last data hour
    last = W.index[-1]
    if last.hour != 23:
        W = W.loc[:W.index[W.index.hour == 23][-1]]; temp = temp.reindex(W.index)
    m_f = fit(ok, primary)
    nd = build(W, temp, extend=24)
    nd = nd[nd.hour > W.index[-1]].copy()
    nd["pred"] = m_f.predict(nd[primary])
    nd[["meter", "hour", "pred", "temp_c"]].to_parquet(C.OUT_DIR / "nextday.parquet", index=False)
    M["nextday"] = {"for_date": str((W.index[-1] + pd.Timedelta(hours=1)).date()),
                    "note": "Day after the last observed day; temperature = mean of same hours over previous 7 days (proxy)."}

    (C.OUT_DIR / "metrics.json").write_text(json.dumps(M, indent=2))
    print(json.dumps({k: M[k] for k in ("model_primary", "model_no_weather", "baseline_seasonal_naive_168h",
                                         "baseline_weekday_hour_profile", "peak_forecast", "anomaly_eval_simulated")}, indent=2))


if __name__ == "__main__":
    main()
