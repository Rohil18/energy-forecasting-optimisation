"""TEST-ONLY tiny fixture in the exact UCI file layout (';' separator, decimal comma, 15-min kW,
zero DST hour, late-starting meter, duplicates, negative/missing values). Never used by the application."""
from pathlib import Path
import numpy as np
import pandas as pd


def write_fixture(data_dir, meters=5, start="2013-03-01 00:15:00", days=110):
    rng = np.random.default_rng(1)
    idx = pd.date_range(start, periods=days * 96, freq="15min")
    hour = np.asarray(idx.hour + idx.minute / 60); wk = np.asarray(idx.dayofweek >= 5).astype(float)
    temp_h = pd.date_range(idx[0].normalize() - pd.Timedelta(days=1), idx[-1].normalize() + pd.Timedelta(days=2), freq="h")
    cols = {}
    for m in range(1, meters + 1):
        v = rng.uniform(20, 100) * (1 + 0.6 * np.exp(-((hour - 14) ** 2) / 18) * (1 - 0.6 * wk)) * rng.normal(1, 0.03, len(idx))
        cols[f"MT_{m:03d}"] = v
    df = pd.DataFrame(cols, index=idx)
    df.iloc[:14 * 96, meters - 1] = 0.0                                    # meter starts late -> leading zeros
    spring = (df.index.date == pd.Timestamp("2013-03-31").date()) & (df.index.hour == 1)   # DST gap = zeros
    df.loc[spring, :] = 0.0
    df.iloc[500, 0] = np.nan; df.iloc[900, 1] = -3.0
    df = pd.concat([df, df.iloc[[700]]])                                    # duplicate timestamp
    df.index.name = ""
    raw = Path(data_dir) / "raw"; raw.mkdir(parents=True, exist_ok=True)
    df.to_csv(raw / "LD2011_2014.txt", sep=";", decimal=",", float_format="%.4f")
    w = pd.DataFrame({"hour": temp_h.strftime("%Y-%m-%d %H:%M:%S"),
                      "temp_c": 14 + 6 * np.sin(2 * np.pi * (np.arange(len(temp_h)) % 24 - 9) / 24)})
    w.to_csv(raw / "weather_lisbon.csv", index=False)
