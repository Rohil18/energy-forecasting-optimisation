"""Small pure functions (unit-tested)."""
import numpy as np


def kw_to_kwh(kw, interval_hours=0.25):
    return kw * interval_hours


def load_factor(avg_kw, peak_kw):
    """Average load / peak load in [0, 1]; None when peak is 0/None."""
    if peak_kw is None or peak_kw <= 0:
        return None
    return avg_kw / peak_kw


def robust_z(x):
    """Median/MAD z-score, robust to the outliers we want to detect."""
    x = np.asarray(x, dtype=float)
    med = np.nanmedian(x)
    mad = np.nanmedian(np.abs(x - med)) or 1e-9
    return 0.6745 * (x - med) / mad


def hourly_rates(periods, prices):
    """24 hourly EUR/kWh rates from half-hour period windows (hours that straddle a boundary are averaged)."""
    def mins(t):
        h, m = t.split(":"); return int(h) * 60 + int(m)
    slot = {}
    for name in ("ponta", "cheias", "vazio"):
        for a, b in periods[name]:
            for s in range(mins(a), mins(b), 30):
                slot[s] = prices[name]
    return [float(np.mean([slot[h * 60], slot[h * 60 + 30]])) for h in range(24)]


def last_sunday(year, month):
    from datetime import date, timedelta
    d = (date(year, month + 1, 1) if month < 12 else date(year + 1, 1, 1)) - timedelta(days=1)
    while d.weekday() != 6:
        d -= timedelta(days=1)
    return d
