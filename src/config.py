"""Central configuration. Environment variables override defaults (used by tests)."""
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.environ.get("DATA_DIR", ROOT / "data"))
OUT_DIR = Path(os.environ.get("OUT_DIR", ROOT / "outputs"))
RAW_FILE = DATA_DIR / "raw" / "LD2011_2014.txt"
WEATHER_FILE = DATA_DIR / "raw" / "weather_lisbon.csv"
CURATED = DATA_DIR / "curated"

START_DATE = os.environ.get("START_DATE", "2013-01-01")   # many meters are zero before 2012/2013
MAX_METERS = int(os.environ.get("MAX_METERS", 50))
MIN_ACTIVE_FRACTION = float(os.environ.get("MIN_ACTIVE_FRACTION", 0.95))
TEST_DAYS = int(os.environ.get("TEST_DAYS", 60))
ANOMALY_Z = float(os.environ.get("ANOMALY_Z", 6.0))
ANOMALY_MIN_HOURS = int(os.environ.get("ANOMALY_MIN_HOURS", 2))   # a flag needs >= this many consecutive hours
SPARK_MEM = os.environ.get("SPARK_MEM", "4g")

LAT, LON, TZ = 38.7223, -9.1393, "Europe/Lisbon"
INTERVAL_HOURS = 0.25      # kW per 15 min -> kWh = kW / 4
INTERVALS_PER_HOUR = 4
TIMEZONE_NOTE = ("Timestamps are Portuguese local wall-clock time (as documented by UCI). Interval-end "
                 "stamps are shifted by 15 min into hour buckets; the DST hour 01:00-02:00 is excluded.")

ASSUMPTIONS = json.loads((ROOT / "config" / "assumptions.json").read_text(encoding="utf-8"))
