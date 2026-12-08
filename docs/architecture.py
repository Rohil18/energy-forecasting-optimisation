"""Draw docs/architecture.png  (python docs/architecture.py)"""
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

fig, ax = plt.subplots(figsize=(13, 5.6)); ax.axis("off"); ax.set_xlim(0, 13); ax.set_ylim(0, 5.6)
def box(x, y, w, h, t, c):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.04", fc=c, ec="#334155", lw=1.2))
    ax.text(x + w / 2, y + h / 2, t, ha="center", va="center", fontsize=8.5)
def arrow(a, b): ax.annotate("", xy=b, xytext=a, arrowprops=dict(arrowstyle="->", lw=1.4, color="#334155"))
box(0.1, 3.6, 2.2, 1.3, "UCI ElectricityLoad\nDiagrams2011-2014\n(raw, untouched)\nweather: Open-Meteo\nholidays: PT calendar", "#dbeafe")
box(2.9, 3.6, 2.6, 1.3, "VALIDATE (PySpark)\nparse + schema checks\nDST hour, pre-start zeros,\nnegatives, missing, dupes\n-> quarantine", "#fde68a")
box(6.1, 3.6, 2.6, 1.3, "TRANSFORM (PySpark)\nwide->long, kW->kWh\nhourly / daily aggregates\nbaseload, peak, load factor\nweather + calendar join", "#fde68a")
box(9.3, 3.6, 3.5, 1.3, "CURATED (Parquet)\nhourly | daily | meter_summary\nquarantine | quality_report.json", "#bbf7d0")
box(0.1, 1.5, 3.4, 1.3, "MODEL (src/model.py)\nbaselines + gradient boosting\ntime-based split, ablation,\nanomaly flags, next-day forecast", "#fecaca")
box(4.1, 1.5, 3.2, 1.3, "OPTIMISER (scipy LP)\nload shifting under peak cap\ntariff + comfort window", "#fecaca")
box(7.9, 1.5, 4.9, 1.3, "FLASK API (app/server.py)\n/api/kpis /load /forecast /anomalies\n/whatif /optimise /meters /insights", "#e9d5ff")
box(3.4, 0.05, 6.2, 1.0, "FRONTEND: HTML/CSS + Plotly.js dashboard\nOverview | Load | Forecast & peaks | Anomalies | What-if & optimiser | Data", "#c7d2fe")
for a, b in [((2.3, 4.25), (2.9, 4.25)), ((5.5, 4.25), (6.1, 4.25)), ((8.7, 4.25), (9.3, 4.25)), ((11, 3.6), (2, 2.8)), ((3.5, 2.15), (4.1, 2.15)), ((7.3, 2.15), (7.9, 2.15)), ((10.3, 1.5), (8.5, 1.05))]: arrow(a, b)
ax.text(6.5, 5.3, "Energy forecasting & optimisation - architecture (all local)", ha="center", fontsize=12, weight="bold")
plt.savefig(__file__.replace("architecture.py", "architecture.png"), dpi=140, bbox_inches="tight")
