"""Fetch hourly temperature (Open-Meteo Historical Weather API, CC BY 4.0) -> data/raw/weather_lisbon.csv"""
import csv
import json
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src import config as C

url = ("https://archive-api.open-meteo.com/v1/archive?latitude=%s&longitude=%s&start_date=%s&end_date=2014-12-31"
       "&hourly=temperature_2m&timezone=Europe%%2FLisbon" % (C.LAT, C.LON, C.START_DATE))
print("Fetching", url)
try:
    d = json.loads(urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=120).read())
except Exception as e:
    print("Weather download failed:", e, "\nThe pipeline still runs without weather (temperature feature is dropped)."); sys.exit(1)
C.WEATHER_FILE.parent.mkdir(parents=True, exist_ok=True)
with open(C.WEATHER_FILE, "w", newline="") as f:
    w = csv.writer(f); w.writerow(["hour", "temp_c"])
    for t, v in zip(d["hourly"]["time"], d["hourly"]["temperature_2m"]):
        w.writerow([t.replace("T", " ") + ":00", "" if v is None else v])
print("OK:", C.WEATHER_FILE, len(d["hourly"]["time"]), "rows")
