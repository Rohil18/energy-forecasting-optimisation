"""Load-shifting optimiser (stretch goal): linear program under an optional peak cap.

Given a 24h load profile L (kWh/h), hourly prices and comfort constraints, choose how much load s[i,j] to move
from hour i to hour j so that energy is conserved, at most `flex` of each hour's load moves, moves are limited to
+/- `window` hours (comfort/occupancy proxy), no load moves into `blocked` hours, and every hour stays <= cap.
Objective: minimise energy cost (mode 'cost') or the daily peak (mode 'peak')."""
import numpy as np
from scipy.optimize import linprog


def optimise(load, rates, flex=0.15, window=3, cap=None, blocked=(), mode="cost"):
    L = np.asarray(load, float); r = np.asarray(rates, float); n = 24
    pairs = [(i, j) for i in range(n) for j in range(n) if i != j and abs(i - j) <= window and j not in set(blocked)]
    k = len(pairs); peak_mode = mode == "peak"
    nv = k + (1 if peak_mode else 0)
    c = np.zeros(nv)
    for idx, (i, j) in enumerate(pairs):
        c[idx] = (r[j] - r[i]) * (0.001 if peak_mode else 1.0) + 1e-5 * abs(i - j)
    if peak_mode:
        c[k] = 1.0
    A, b = [], []
    for i in range(n):                                     # outflow limit
        row = np.zeros(nv)
        for idx, (a, _) in enumerate(pairs):
            if a == i: row[idx] = 1
        A.append(row); b.append(flex * L[i])
    for j in range(n):                                     # y_j <= cap (or <= P)
        row = np.zeros(nv)
        for idx, (a, bb) in enumerate(pairs):
            if bb == j: row[idx] += 1
            if a == j: row[idx] -= 1
        if peak_mode:
            row[k] = -1; A.append(row); b.append(-L[j])
        elif cap is not None:
            A.append(row); b.append(cap - L[j])
    res = linprog(c, A_ub=np.array(A), b_ub=np.array(b), bounds=[(0, None)] * nv, method="highs")
    if not res.success:
        return {"feasible": False, "message": "No feasible schedule under these constraints (cap too low for the allowed flexibility/window)."}
    s = res.x[:k]; y = L.copy()
    for idx, (i, j) in enumerate(pairs):
        y[i] -= s[idx]; y[j] += s[idx]
    moves = [{"from": i, "to": j, "kwh": float(s[idx])} for idx, (i, j) in enumerate(pairs) if s[idx] > 1e-6]
    return {"feasible": True, "optimised": y.tolist(), "moved_kwh": float(s.sum()),
            "cost_before": float((L * r).sum()), "cost_after": float((y * r).sum()),
            "peak_before": float(L.max()), "peak_after": float(y.max()), "moves": moves}
