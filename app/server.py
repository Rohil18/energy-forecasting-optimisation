"""Flask server.  Run: python -m app.server   ->  http://127.0.0.1:5000"""
import json
from flask import Flask, jsonify, render_template, request, Response
import plotly.offline

from app import analytics as an
from src import config as C

app = Flask(__name__)
_PLOTLY = None


def args():
    ms = request.args.get("meters"); S = an.load()
    meters = ms.split(",") if ms else sorted(S["h"].meter.unique())
    return meters, request.args.get("start"), request.args.get("end")


def team_info():
    f = C.ROOT / "docs" / "team.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {"team": []}


@app.route("/")
def landing():
    return render_template("landing.html", t=team_info())


@app.route("/dashboard")
def dashboard():
    return render_template("index.html")


@app.route("/vendor/plotly.min.js")          # served locally -> works offline
def plotly_js():
    global _PLOTLY
    _PLOTLY = _PLOTLY or plotly.offline.get_plotlyjs()
    return Response(_PLOTLY, mimetype="application/javascript")


def guard(fn):
    def w(*a, **k):
        try:
            return jsonify(fn(*a, **k))
        except FileNotFoundError:
            return jsonify({"error": "Pipeline outputs not found. Run: python -m src.pipeline && python -m src.model"}), 503
        except Exception as e:
            app.logger.exception("API error"); return jsonify({"error": str(e)}), 500
    w.__name__ = fn.__name__; return w


@app.get("/api/meta")
@guard
def meta(): return an.meta()


@app.get("/api/summary")
@guard
def summary(): return an.summary()


@app.get("/api/kpis")
@guard
def kpis(): return an.kpis(*args())


@app.get("/api/load")
@guard
def load(): m, s, e = args(); return an.load_series(m, s, e, request.args.get("res", "hourly"))


@app.get("/api/heatmap")
@guard
def heatmap(): return an.heatmap(*args())


@app.get("/api/meters")
@guard
def meters(): return an.meter_table(*args())


@app.get("/api/insights")
@guard
def insights(): return an.insights(*args())


@app.get("/api/forecast")
@guard
def forecast(): return an.forecast(args()[0], request.args.get("thr"))


@app.get("/api/anomalies")
@guard
def anomalies(): return an.anomalies(args()[0])


@app.get("/api/meter/<m>")
@guard
def meter(m): return an.meter_detail(m)


@app.post("/api/whatif")
@guard
def whatif(): return an.whatif(request.get_json())


@app.post("/api/optimise")
@guard
def optimise(): return an.optimise_day(request.get_json())


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
