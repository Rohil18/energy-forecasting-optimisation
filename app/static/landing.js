const f0 = v => Number(v).toLocaleString(undefined, {maximumFractionDigits: 0}), f1 = v => Number(v).toLocaleString(undefined, {maximumFractionDigits: 1});
const dark = true;
(async function () {
  let s;
  try { const r = await fetch("/api/summary"); s = await r.json(); if (!r.ok) throw new Error(s.error); }
  catch (e) { document.getElementById("hcNote").textContent = "Run the pipeline and model to see live results here (see README)."; return; }
  document.getElementById("chips").innerHTML = [`${s.meters} smart meters`, `${s.min.slice(0, 4)}-${s.max.slice(0, 4)} real data`, `${f0(s.hourly_rows)} hourly records`].map(t => `<span>${t}</span>`).join("");
  document.getElementById("stats").innerHTML = [
    [s.meters, "meters analysed (of 370 in the dataset)"], [f1(s.total_gwh) + " GWh", "energy covered, " + s.min + " to " + s.max],
    [f1(s.improve_naive_pct) + "%", "lower forecast error than 'same hour last week'"], [f0(s.peak_within_1h) + "%", "of test days: peak hour predicted within 1 h"]
  ].map(a => `<div class="stat"><b>${a[0]}</b><span>${a[1]}</span></div>`).join("");
  document.getElementById("results-grid").innerHTML = [
    ["", f1(s.improve_naive_pct) + "%", "Lower error vs weekly baseline", `MAE ${s.mae.toFixed(2)} vs ${s.naive_mae.toFixed(2)} kWh per meter-hour on the last ${s.test_days} days (time-ordered hold-out). ${f1(s.improve_profile_pct)}% lower than the weekday-hour profile.`],
    ["fc", f1(s.peak_mape) + "%", "Daily peak error", `Average error of the predicted daily system peak; peak hour within 1 h on ${f0(s.peak_within_1h)}% of test days.`],
    ["sim", f0(s.flags), "Anomaly leads", `Meter-hours flagged in the test period by a holiday-aware, persistent rule. Leads for inspection, not faults.`],
    ["est", f0(s.quarantined), "Quarantined readings", `Clock-change hours removed by the Spark pipeline and recorded with a reason. Nothing is silently dropped.`]
  ].map(a => `<div class="res ${a[0]}"><b>${a[1]}</b><span>${a[2]}</span><small>${a[3]}</small></div>`).join("");
  const n = s.next, x = n.x.map(t => t.replace(" ", "T"));
  document.getElementById("hcTitle").textContent = "Next-day forecast, " + n.date;
  Plotly.newPlot("heroPlot", [
    {x, y: n.pred, mode: "lines+markers", name: "Forecast kW", line: {color: "#FB923C", width: 3, dash: "dash"}, marker: {size: 5}},
    ...(s.threshold <= 1.6 * Math.max(...n.pred) ? [{x: [x[0], x[x.length - 1]], y: [s.threshold, s.threshold], mode: "lines", name: "Alert threshold", line: {color: "#FCA5A5", dash: "dot", width: 2}}] : [])],
    {margin: {l: 48, r: 8, t: 6, b: 32}, paper_bgcolor: "rgba(0,0,0,0)", plot_bgcolor: "rgba(0,0,0,0)", font: {color: "#CFE3D8", size: 11},
     xaxis: {gridcolor: "rgba(255,255,255,.08)", tickformat: "%H:%M"}, yaxis: {gridcolor: "rgba(255,255,255,.08)", title: "kW", rangemode: "tozero"}, legend: {orientation: "h", y: 1.15}},
    {displayModeBar: false, responsive: true});
  const over = n.pred.filter(v => v > s.threshold).length;
  document.getElementById("hcNote").textContent = `Forecast peak ${f0(Math.max(...n.pred))} kW; ${over ? over + " hour(s) above" : "no hour above"} the alert threshold (${f0(s.threshold)} kW, 95th percentile of history).`;
})();
