"""Data access + business analytics for the Flask app (no Flask imports here)."""
import json
import os
import numpy as np
import pandas as pd

from src import config as C
from src.model import naive
from src.optimiser import optimise
from src.utils import hourly_rates

A = C.ASSUMPTIONS
RATES = hourly_rates(A["periods"], A["tariff"]["prices_eur_per_kwh"])
EF = {int(k): v for k, v in A["emission_factor"]["by_year"].items()}
_S = {}


def L(x):
    return [None if (v is None or (isinstance(v, float) and np.isnan(v))) else (float(v) if isinstance(v, (int, float, np.floating, np.integer)) else v) for v in x]


def load():
    if _S.get("ok"):
        return _S
    h = pd.read_parquet(C.CURATED / "hourly"); h["hour"] = naive(h["hour"])
    fc = pd.read_parquet(C.OUT_DIR / "forecasts.parquet"); fc["hour"] = naive(fc["hour"])
    nd = pd.read_parquet(C.OUT_DIR / "nextday.parquet"); nd["hour"] = naive(nd["hour"])
    _S.update(h=h, daily=pd.read_parquet(C.CURATED / "daily"), summ=pd.read_parquet(C.CURATED / "meter_summary"),
              fc=fc, nd=nd, metrics=json.loads((C.OUT_DIR / "metrics.json").read_text()),
              qr=json.loads((C.OUT_DIR / "quality_report.json").read_text()), ok=True)
    return _S


def ef_for(year):
    ys = sorted(EF); return EF[min(ys, key=lambda y: abs(y - year))]


def totals(S, meters, start=None, end=None):
    """Hourly system total over selected meters, only for hours where ALL selected meters have data."""
    h = S["h"]; h = h[h.meter.isin(meters)]
    if start: h = h[h.hour >= pd.Timestamp(start)]
    if end: h = h[h.hour < pd.Timestamp(end) + pd.Timedelta(days=1)]
    g = h.groupby("hour").agg(kwh=("kwh", "sum"), n=("meter", "count"), temp=("temp_c", "first"),
                              hol=("is_holiday", "first"), occ=("occ_proxy", "first"))
    g = g[g.n == len(meters)].drop(columns="n")
    g["hod"], g["dow"], g["date"] = g.index.hour, g.index.dayofweek, g.index.date
    return g


def cost_emis(t):
    cost = float((t.kwh * t.hod.map(lambda x: RATES[x])).sum())
    em = float(sum(g.kwh.sum() * ef_for(y) for y, g in t.groupby(t.index.year)))
    return cost, em


def meta():
    S = load(); h = S["h"]
    return {"meters": sorted(h.meter.unique()), "min": str(h.hour.min().date()), "max": str(h.hour.max().date()),
            "quality": S["qr"], "metrics_summary": {k: S["metrics"][k] for k in ("model_primary", "weather_used", "test_period")},
            "assumptions": A, "rates": RATES}


def kpis(meters, start, end):
    S = load(); t = totals(S, meters, start, end)
    if t.empty: return {"empty": True}
    pk = t.kwh.idxmax(); wd, we = t[t.dow < 5].kwh.mean(), t[t.dow >= 5].kwh.mean()
    cost, em = cost_emis(t); M = S["metrics"]; fc = S["fc"]; fc = fc[fc.meter.isin(meters)]
    return {"total_kwh": float(t.kwh.sum()), "peak_kw": float(t.kwh.max()), "peak_time": str(pk),
            "load_factor": float(t.kwh.mean() / t.kwh.max()), "baseload_kw": float(t.kwh.quantile(0.10)),
            "wkday_wkend_ratio": float(wd / we) if we else None, "est_cost_eur": cost, "est_emissions_t": em / 1000,
            "hours": int(len(t)), "mae": M["model_primary"]["MAE"], "rmse": M["model_primary"]["RMSE"],
            "wape": M["model_primary"]["WAPE_pct"], "anomalies": int(fc.anomaly_flag.sum()),
            "anom_precision": M["anomaly_eval_simulated"]["precision"], "anom_recall": M["anomaly_eval_simulated"]["recall_events"],
            "peak_alert_hours_pct": float(100 * (t.kwh > t.kwh.quantile(0.95)).mean())}


def load_series(meters, start, end, res):
    S = load(); t = totals(S, meters, start, end)
    if res == "daily":
        d = t.groupby("date").agg(kwh=("kwh", "sum"), n=("kwh", "count"), peak=("kwh", "max")); d = d[d.n >= 23]
        return {"x": [str(i) for i in d.index], "kwh": L(d.kwh), "peak": L(d.peak)}
    return {"x": [str(i) for i in t.index], "kwh": L(t.kwh), "temp": L(t.temp)}


def heatmap(meters, start, end):
    t = totals(load(), meters, start, end)
    z = t.pivot_table(index="dow", columns="hod", values="kwh", aggfunc="mean").reindex(index=range(7), columns=range(24))
    return {"z": [L(r) for r in z.to_numpy()], "y": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"], "x": list(range(24))}


def meter_table(meters, start, end):
    S = load(); h = S["h"]; h = h[h.meter.isin(meters) & (h.hour >= pd.Timestamp(start)) & (h.hour < pd.Timestamp(end) + pd.Timedelta(days=1))]
    g = h.groupby("meter").agg(kwh=("kwh", "sum"), avg_kw=("kwh", "mean"), peak_kw=("peak_kw", "max"),
                               base=("kwh", lambda s: s.quantile(0.1))).reset_index()
    g["load_factor"] = g.avg_kw / g.peak_kw; g["baseload_share"] = g.base / g.avg_kw
    return g.sort_values("kwh", ascending=False).round(3).to_dict("records")


def insights(meters, start, end):
    S = load(); t = totals(S, meters, start, end); h = S["h"]; fc = S["fc"]; fc = fc[fc.meter.isin(meters)]
    out = []
    dpk = t.groupby("date").kwh.idxmax().map(lambda x: x.hour)
    top = dpk.mode().iloc[0] if len(dpk) else None
    wk = float((t.loc[t.groupby("date").kwh.idxmax()].dow < 5).mean() * 100) if len(t) else 0
    txt = f"Daily peaks most often occur at {top:02d}:00; {wk:.0f}% of daily peaks fall on weekdays."
    if t.temp.notna().sum() > 100:
        txt += f" Correlation of hourly load with temperature: {t.kwh.corr(t.temp):+.2f}."
    wd = t[(t.dow < 5) & (t.hol == 0)].kwh.mean(); hol = t[(t.hol == 1) & (t.dow < 5)].kwh.mean()
    if not np.isnan(hol): txt += f" Weekday holidays run at {100 * hol / wd:.0f}% of normal weekday load."
    txt += f" Occupied-proxy hours average {t[t.occ == 1].kwh.mean():.0f} kW vs {t[t.occ == 0].kwh.mean():.0f} kW otherwise."
    out.append({"q": "When do peak periods occur and what may drive them?", "a": txt, "tag": "observed"})
    an = fc[fc.anomaly_flag].groupby("meter").size().sort_values(ascending=False).head(5)
    out.append({"q": "Which meters show unusual consumption?", "tag": "flag",
                "a": ("Most flagged hours (test period): " + ", ".join(f"{m} ({n})" for m, n in an.items()) if len(an) else "No hours flagged.")
                     + " Flags are leads for inspection, not confirmed faults."})
    nd = S["nd"]; nd = nd[nd.meter.isin(meters)].groupby("hour").pred.sum()
    out.append({"q": "What is the forecast peak load?", "tag": "forecast",
                "a": f"Forecast peak for {nd.index[0].date()}: {nd.max():.0f} kW at {nd.idxmax().hour:02d}:00 (history max {t.kwh.max():.0f} kW)."})
    if len(t):
        ph = t.kwh.idxmax(); hh = S["h"]; c = hh[(hh.hour == ph) & hh.meter.isin(meters)].set_index("meter").kwh
        c = (100 * c / c.sum()).sort_values(ascending=False).head(5)
        out.append({"q": "Which meters contribute most to the system peak?", "tag": "observed",
                    "a": f"At the peak hour ({ph}): " + ", ".join(f"{m} {v:.0f}%" for m, v in c.items()) + "."})
    mt = pd.DataFrame(meter_table(meters, start, end)).sort_values("baseload_share", ascending=False).head(5)
    out.append({"q": "Which meters have the most always-on (baseload) consumption?", "tag": "observed",
                "a": ", ".join(f"{r.meter} ({100 * r.baseload_share:.0f}% of average)" for r in mt.itertuples()) + " - candidates for an out-of-hours review."})
    return out


def forecast(meters, thr=None):
    S = load(); fc = S["fc"]; fc = fc[fc.meter.isin(meters)]
    g = fc.groupby("hour").agg(kwh=("kwh", "sum"), pred=("pred", "sum"), nw=("pred_noweather", "sum"), nv=("base_naive", "sum"), n=("meter", "count"))
    g = g[g.n == len(meters)]
    nd = S["nd"]; nd = nd[nd.meter.isin(meters)].groupby("hour").agg(pred=("pred", "sum"), temp=("temp_c", "first"))
    hist = totals(S, meters).kwh; thr = float(thr) if thr else float(hist.quantile(0.95))
    al = nd[nd.pred > thr]
    return {"test": {"x": [str(i) for i in g.index], "obs": L(g.kwh), "pred": L(g.pred), "noweather": L(g.nw), "naive": L(g.nv)},
            "next": {"x": [str(i) for i in nd.index], "pred": L(nd.pred), "temp": L(nd.temp), "date": S["metrics"]["nextday"]["for_date"],
                     "note": S["metrics"]["nextday"]["note"]},
            "threshold": thr, "alerts": [{"hour": str(i), "pred_kw": float(v), "over_by": float(v - thr)} for i, v in al.pred.items()],
            "metrics": {k: S["metrics"][k] for k in ("model_primary", "model_no_weather", "baseline_seasonal_naive_168h",
                        "baseline_weekday_hour_profile", "peak_forecast", "error_by_hour", "error_by_daytype", "worst_meters_wape",
                        "permutation_importance_mae", "weather_used", "leakage_note", "train_period", "test_period")}}


def anomalies(meters):
    S = load(); fc = S["fc"]; fc = fc[fc.meter.isin(meters) & fc.anomaly_flag].copy()
    fc["absz"] = fc.z.abs(); fc = fc.sort_values("absz", ascending=False).head(300)
    return {"rows": [{"meter": r.meter, "hour": str(r.hour), "kwh": round(r.kwh, 2), "pred": round(r.pred, 2),
                      "resid": round(r.resid, 2), "z": round(r.z, 1)} for r in fc.itertuples()],
            "eval": S["metrics"]["anomaly_eval_simulated"], "total": int(len(fc))}


def meter_detail(meter):
    S = load(); f = S["fc"][S["fc"].meter == meter].sort_values("hour")
    return {"x": [str(i) for i in f.hour], "obs": L(f.kwh), "pred": L(f.pred), "flag": [bool(v) for v in f.anomaly_flag]}


def whatif(p):
    S = load(); meters = p["meters"]; t = totals(S, meters, p["start"], p["end"]).copy()
    if t.empty: return {"empty": True}
    pct, eff = float(p.get("shift_pct", 10)) / 100, float(p.get("eff_pct", 0)) / 100
    pk_h, tg_h = set(p.get("peak_hours", [18, 19, 20, 21])), set(p.get("target_hours", list(range(0, 8)) + [22, 23]))
    new = t.kwh.copy()
    moved = new.where(t.hod.isin(pk_h), 0) * pct
    add = moved.groupby(t.date).transform("sum") / max(len(tg_h), 1)
    new = new - moved + add.where(t.hod.isin(tg_h), 0)
    unocc = (t.occ == 0) & (~t.hod.isin(pk_h))
    new = new.where(~unocc, new * (1 - eff))                    # efficiency action on unoccupied hours
    t2 = t.assign(kwh=new); c0, e0 = cost_emis(t); c1, e1 = cost_emis(t2)
    prof = lambda x: x.groupby(t.hod).mean()
    return {"label": "SIMULATED scenario - not measured or causal savings", "hours": int(len(t)),
            "kwh_before": float(t.kwh.sum()), "kwh_after": float(new.sum()), "moved_kwh": float(moved.sum()),
            "peak_before": float(t.kwh.max()), "peak_after": float(new.max()),
            "cost_before": c0, "cost_after": c1, "em_before_t": e0 / 1000, "em_after_t": e1 / 1000,
            "profile_before": L(prof(t.kwh)), "profile_after": L(prof(new)),
            "assumptions": [f"Tariff: {A['tariff']['name']} ({A['tariff']['source_url']}).", A["scope_note"],
                            f"Emission factor by year: {A['emission_factor']['by_year']} kgCO2e/kWh (APA). {A['emission_factor']['note']}",
                            "Shifted load is spread evenly over the target hours of the same day; comfort/occupancy effects are NOT modelled.",
                            "Efficiency action reduces non-peak unoccupied-proxy hours by the given %, an assumption, not a measured effect."]}


def optimise_day(p):
    S = load(); meters = p["meters"]
    if p.get("day") == "nextday":
        nd = S["nd"]; nd = nd[nd.meter.isin(meters)].groupby("hour").pred.sum(); load24 = nd.to_numpy(); label = f"forecast {nd.index[0].date()}"
    else:
        t = totals(S, meters); d = t[t.date == pd.Timestamp(p["day"]).date()]
        if len(d) != 24: return {"feasible": False, "message": "Selected day does not have 24 complete hours."}
        load24 = d.kwh.to_numpy(); label = f"observed {p['day']}"
    cap = float(p["cap"]) if p.get("cap") not in (None, "") else None
    if cap is None and p.get("mode", "cost") == "cost":
        cap = float(np.max(load24))    # default comfort/safety rule: never create a new daily peak
    r = optimise(load24, RATES, flex=float(p.get("flex", 15)) / 100, window=int(p.get("window", 3)), cap=cap,
                 blocked=p.get("blocked", []), mode=p.get("mode", "cost"))
    r["original"] = L(load24); r["label"] = f"SIMULATED optimised schedule for {label}"; r["rates"] = RATES
    if not r["feasible"] and cap is not None:
        m = optimise(load24, RATES, flex=float(p.get("flex", 15)) / 100, window=int(p.get("window", 3)), blocked=p.get("blocked", []), mode="peak")
        if m["feasible"]: r["message"] += f" Lowest achievable peak with these constraints: {m['peak_after']:.1f} kWh/h."
    return r


def summary():
    """Headline numbers for the landing page (all read from real outputs)."""
    S = load(); M = S["metrics"]; h = S["h"]; meters = sorted(h.meter.unique())
    k = kpis(meters, str(h.hour.min().date()), str(h.hour.max().date())); f = forecast(meters)
    mp, nv, pr = M["model_primary"]["MAE"], M["baseline_seasonal_naive_168h"]["MAE"], M["baseline_weekday_hour_profile"]["MAE"]
    tp = M["test_period"]
    return {"meters": len(meters), "hourly_rows": S["qr"]["hourly_rows"], "min": str(h.hour.min().date()), "max": str(h.hour.max().date()),
            "total_gwh": k["total_kwh"] / 1e6, "peak_kw": k["peak_kw"], "mae": mp, "naive_mae": nv, "improve_naive_pct": 100 * (nv - mp) / nv,
            "improve_profile_pct": 100 * (pr - mp) / pr, "peak_within_1h": M["peak_forecast"]["peak_hour_within_1h_pct"],
            "peak_mape": M["peak_forecast"]["daily_peak_MAPE_pct"], "quarantined": S["qr"]["quarantined"], "flags": M["anomalies_flagged_real"],
            "test_days": (pd.Timestamp(tp[1]) - pd.Timestamp(tp[0])).days + 1, "weather_used": M["weather_used"], "next": f["next"], "threshold": f["threshold"]}
