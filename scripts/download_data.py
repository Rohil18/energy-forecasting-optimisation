"""Download + unzip the UCI ElectricityLoadDiagrams20112014 dataset into data/raw/."""
import io
import sys
import urllib.request
import zipfile
from pathlib import Path

URL = "https://archive.ics.uci.edu/static/public/321/electricityloaddiagrams20112014.zip"
OUT = Path(__file__).resolve().parent.parent / "data" / "raw"

if (OUT / "LD2011_2014.txt").exists():
    print("LD2011_2014.txt already present - nothing to do."); sys.exit(0)
OUT.mkdir(parents=True, exist_ok=True)
print("Downloading", URL)
try:
    req = urllib.request.Request(URL, headers={"User-Agent": "Mozilla/5.0"})
    data = urllib.request.urlopen(req, timeout=180).read()
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        z.extractall(OUT)
except Exception as e:
    print(f"\nAutomatic download failed: {e}\nManual: open https://archive.ics.uci.edu/dataset/321/electricityloaddiagrams20112014 ,"
          "\nclick Download, unzip, and copy LD2011_2014.txt into data/raw/"); sys.exit(1)
if not (OUT / "LD2011_2014.txt").exists():
    print("Zip extracted but LD2011_2014.txt not found in", OUT, "- move it there manually."); sys.exit(1)
print("OK:", OUT / "LD2011_2014.txt")
