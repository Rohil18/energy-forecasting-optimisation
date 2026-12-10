const $ = id => document.getElementById(id);
const C = {obs:"#0F766E", fc:"#EA580C", sim:"#65A30D", base:"#94A3A0", bad:"#DC2626", est:"#CA8A04"};
const dark = matchMedia("(prefers-color-scheme: dark)").matches;
const ink = dark ? "#E7F0EB" : "#1B2A24", grid = dark ? "#1E3A2F" : "#E4E0D3";
const fmt = (v, d=0) => v == null ? "n/a" : Number(v).toLocaleString(undefined, {maximumFractionDigits: d});
let META = null, TAB = "overview", RATES = [];
const loaded = {};

function lay(extra={}) {
  return Object.assign({margin:{l:48,r:12,t:8,b:36}, paper_bgcolor:"rgba(0,0,0,0)", plot_bgcolor:"rgba(0,0,0,0)",
    font:{color:ink,size:12}, xaxis:{gridcolor:grid}, yaxis:{gridcolor:grid}, legend:{orientation:"h", y:1.15}}, extra);
}
const plot = (id, data, layout={}) => Plotly.react(id, data, lay(layout), {responsive:true, displaylogo:false});
function err(msg) { const e = $("err"); e.textContent = msg; e.classList.toggle("hidden", !msg); }

function q() {
  const sel = [...$("meters").selectedOptions].map(o => o.value);
  const p = new URLSearchParams({meters: sel.join(","), start: $("start").value, end: $("end").value, res: $("res").value});
  return {p, sel};
}
async function api(path, extra={}) {
  const {p} = q(); Object.entries(extra).forEach(([k,v]) => p.set(k, v));
  const r = await fetch(path + "?" + p); const j = await r.json();
  if (!r.ok) { err(j.error || "Request failed"); throw new Error(j.error); } err(""); return j;
}
async function post(path, body) {
  const r = await fetch(path, {method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify(body)});
  const j = await r.json(); if (!r.ok) { err(j.error || "Request failed"); throw new Error(j.error); } err(""); return j;
}
const kpi = (label, val, sub="", cls="") => `<div class="kpi ${cls}"><span>${label}</span><b>${val}</b><small>${sub}</small></div>`;

async function init() {
  META = await (await fetch("/api/meta")).json();
  if (META.error) { err(META.error); $("status").textContent = "no data"; return; }
  RATES = META.rates;
  $("meters").innerHTML = META.meters.map(m => `<option selected>${m}</option>`).join("");
  $("start").value = META.min; $("end").value = META.max; $("start").min = $("end").min = META.min; $("start").max = $("end").max = META.max;
  const qr = META.quality;
  $("status").className = "pill ok";
  $("status").textContent = `Data ${META.min} to ${META.max} | ${fmt(qr.valid_readings)} readings | ${qr.quarantined} quarantined | refreshed ${qr.generated_at}`;
  $("mcount").textContent = `(${META.meters.length})`;
  const ts = META.metrics_summary.test_period; 
  const days = []; let d = new Date(META.max + "T00:00"); for (let i = 1; i <= 21; i++) { days.push(new Date(d - i * 864e5).toISOString().slice(0,10)); }
  $("oday").innerHTML = `<option value="nextday">Next-day forecast</option>` + days.map(x => `<option>${x}</option>`).join("");
  document.querySelectorAll("#nav button").forEach(b => b.onclick = () => go(b.dataset.tab));
  ["meters","start","end","res"].forEach(i => $(i).onchange = () => { Object.keys(loaded).forEach(k => delete loaded[k]); render(); });
  $("mAll").onclick = () => { [...$("meters").options].forEach(o => o.selected = true); $("meters").onchange(); };
  $("mTop").onclick = async () => { const t = await api("/api/meters"); const top = new Set(t.slice(0,10).map(r => r.meter));
    [...$("meters").options].forEach(o => o.selected = top.has(o.value)); $("meters").onchange(); };
  $("thrBtn").onclick = () => { delete loaded.forecast; render(); };
  $("shift").oninput = () => $("shiftO").value = $("shift").value; $("eff").oninput = () => $("effO").value = $("eff").value;
  $("runWhat").onclick = runWhat; $("runOpt").onclick = runOpt;
  render();
}
const TITLES = {overview:"Overview", load:"Load curves", forecast:"Forecast & peak alerts", anomalies:"Anomaly investigation", whatif:"What-if & optimiser", data:"Data & limitations"};
function go(t) {
  TAB = t; $("title").textContent = TITLES[t];
  document.querySelectorAll("#nav button").forEach(b => b.classList.toggle("on", b.dataset.tab === t));
  document.querySelectorAll("main section").forEach(s => s.classList.toggle("hidden", s.id !== "tab-" + t)); render();
}
async function render() {
  if (loaded[TAB]) return; loaded[TAB] = true;
  try { await ({overview, load, forecast, anomalies, whatif, data}[TAB])(); } catch (e) { loaded[TAB] = false; }
  document.querySelectorAll(".plot").forEach(p => { if (p.offsetParent) Plotly.Plots.resize(p); });
}

async function overview() {
  const k = await api("/api/kpis"); if (k.empty) { err("No complete hours for this selection."); return; }
  $("kpis").innerHTML = [
    kpi("Total energy", fmt(k.total_kwh) + " kWh", `${fmt(k.hours)} complete hours`),
    kpi("Peak demand", fmt(k.peak_kw) + " kW", k.peak_time.slice(0,16)),
    kpi("Load factor", k.load_factor.toFixed(2), "avg / peak"),
    kpi("Baseload", fmt(k.baseload_kw) + " kW", "10th pct. of hourly load"),
    kpi("Weekday / weekend", k.wkday_wkend_ratio ? k.wkday_wkend_ratio.toFixed(2) + "x" : "n/a", "mean load ratio"),
    kpi("Est. energy cost", "EUR " + fmt(k.est_cost_eur), "hypothetical ERSE tariff", "est"),
    kpi("Est. emissions", fmt(k.est_emissions_t, 1) + " tCO2e", "APA annual factor", "est"),
    kpi("Forecast MAE", k.mae.toFixed(2) + " kWh/h", `RMSE ${k.rmse.toFixed(2)} | WAPE ${k.wape.toFixed(1)}%`, "fc"),
    kpi("Anomaly flags", fmt(k.anomalies), `sim. precision ${(100*k.anom_precision).toFixed(0)}%, recall ${(100*k.anom_recall).toFixed(0)}%`, "fc"),
    kpi("Hours above P95", k.peak_alert_hours_pct.toFixed(1) + "%", "peak-alert share"),
  ].join("");
  const h = await api("/api/heatmap");
  plot("heat", [{z:h.z, x:h.x, y:h.y, type:"heatmap", colorscale:"YlOrRd", colorbar:{title:"kW"}}], {xaxis:{title:"Hour of day"}, yaxis:{autorange:"reversed"}});
  const ins = await api("/api/insights");
  $("insights").innerHTML = ins.map(i => `<div class="q"><b>${i.q} <span class="badge ${i.tag==='forecast'?'fc':i.tag==='flag'?'fc':'obs'}">${i.tag.toUpperCase()}</span></b><span>${i.a}</span></div>`).join("");
}

async function load() {
  const d = await api("/api/load"), res = $("res").value;
  const tr = [{x:d.x, y:d.kwh, name:res==="daily"?"kWh/day":"kW (hourly avg)", type:"scatter", mode:"lines", line:{color:C.obs, width:1.5}}];
  if (d.peak) tr.push({x:d.x, y:d.peak, name:"Peak hour kW", mode:"lines", line:{color:C.bad, width:1, dash:"dot"}, yaxis:"y"});
  if (d.temp && d.temp.some(v => v != null)) tr.push({x:d.x, y:d.temp, name:"Temp °C", mode:"lines", line:{color:C.base, width:1}, yaxis:"y2"});
  plot("loadplot", tr, {yaxis:{title:res==="daily"?"kWh/day":"kW", gridcolor:grid}, yaxis2:{overlaying:"y", side:"right", title:"°C", showgrid:false}, xaxis:{rangeslider:{visible:true}}, margin:{l:56,r:48,t:8,b:36}});
  const t = await api("/api/meters"), top = t.slice(0, 30);
  plot("bar", [{x:top.map(r => r.meter), y:top.map(r => r.kwh), type:"bar", marker:{color:C.obs}}], {yaxis:{title:"kWh", gridcolor:grid}});
  $("bar").on("plotly_click", ev => drill(ev.points[0].x));
  $("mtable").innerHTML = "<tr><th>Meter</th><th>kWh</th><th>Avg kW</th><th>Peak kW</th><th>Load factor</th><th>Baseload share</th></tr>" +
    t.map(r => `<tr class="click" data-m="${r.meter}"><td>${r.meter}</td><td>${fmt(r.kwh)}</td><td>${fmt(r.avg_kw,1)}</td><td>${fmt(r.peak_kw,1)}</td><td>${r.load_factor.toFixed(2)}</td><td>${(100*r.baseload_share).toFixed(0)}%</td></tr>`).join("");
  document.querySelectorAll("#mtable tr.click").forEach(tr => tr.onclick = () => drill(tr.dataset.m));
}
async function drill(m) {
  const d = await (await fetch("/api/meter/" + m)).json(); $("drillT").textContent = "Drill-down: " + m + " (held-out period)";
  plot("drill", [{x:d.x, y:d.obs, name:"Observed", mode:"lines", line:{color:C.obs}}, {x:d.x, y:d.pred, name:"Forecast", mode:"lines", line:{color:C.fc, dash:"dash"}},
    {x:d.x.filter((_,i)=>d.flag[i]), y:d.obs.filter((_,i)=>d.flag[i]), name:"Flag", mode:"markers", marker:{color:C.bad, size:7}}], {yaxis:{title:"kWh/h", gridcolor:grid}});
}

async function forecast() {
  const thr = $("thr").value, f = await api("/api/forecast", thr ? {thr} : {});
  $("thr").value = Math.round(f.threshold); $("ndT").innerHTML = `Next-day forecast (${f.next.date}) <span class="badge fc">FORECAST</span>`;
  plot("nd", [{x:f.next.x, y:f.next.pred, name:"Forecast kW", mode:"lines+markers", line:{color:C.fc, dash:"dash"}},
    {x:[f.next.x[0], f.next.x.at(-1)], y:[f.threshold, f.threshold], name:"Alert threshold", mode:"lines", line:{color:C.bad, dash:"dot"}}], {yaxis:{title:"kW", gridcolor:grid}});
  $("alerts").innerHTML = f.alerts.length ? `<div class="alert">${f.alerts.length} forecast hour(s) exceed the threshold: ` + f.alerts.map(a => `${a.hour.slice(11,16)} (+${fmt(a.over_by)} kW)`).join(", ") + "</div>" : `<div class="alert info">No forecast hour exceeds the threshold.</div>`;
  $("ndNote").textContent = f.next.note;
  plot("test", [{x:f.test.x, y:f.test.obs, name:"Observed", mode:"lines", line:{color:C.obs}}, {x:f.test.x, y:f.test.pred, name:"Model forecast", mode:"lines", line:{color:C.fc, dash:"dash"}},
    {x:f.test.x, y:f.test.naive, name:"Baseline: same hour last week", mode:"lines", line:{color:C.base, width:1}}],
    {yaxis:{title:"kW", gridcolor:grid}, xaxis:{gridcolor:grid, range:[new Date(+new Date(f.test.x.at(-1)) - 14*864e5).toISOString(), f.test.x.at(-1)]}});
  const m = f.metrics, row = (n, o) => `<tr><td>${n}</td><td>${o.MAE.toFixed(2)}</td><td>${o.RMSE.toFixed(2)}</td><td>${o.WAPE_pct.toFixed(1)}%</td></tr>`;
  $("mtab").innerHTML = "<tr><th>Model</th><th>MAE</th><th>RMSE</th><th>WAPE</th></tr>" + row("Gradient boosting" + (m.weather_used ? " + weather" : ""), m.model_primary) +
    (m.weather_used ? row("Gradient boosting (no weather)", m.model_no_weather) : "") + row("Baseline: same hour last week", m.baseline_seasonal_naive_168h) + row("Baseline: weekday-hour profile", m.baseline_weekday_hour_profile);
  plot("errh", [{x:m.error_by_hour.map(r => r.hod), y:m.error_by_hour.map(r => r.abs_err), name:"Model", type:"bar", marker:{color:C.fc}},
    {x:m.error_by_hour.map(r => r.hod), y:m.error_by_hour.map(r => r.abs_err_b), name:"Baseline", type:"bar", marker:{color:C.base}}], {barmode:"group", xaxis:{title:"Hour", gridcolor:grid}});
  const imp = m.permutation_importance_mae.slice().reverse();
  plot("imp", [{y:imp.map(r => r.feature), x:imp.map(r => r.importance), type:"bar", orientation:"h", marker:{color:C.obs}}], {margin:{l:80,r:12,t:8,b:36}, xaxis:{title:"MAE increase when shuffled", gridcolor:grid}});
  const pf = m.peak_forecast;
  $("valid").innerHTML = `<li>Time-based split: train ${m.train_period[0].slice(0,10)} to ${m.train_period[1].slice(0,10)}, test ${m.test_period[0].slice(0,10)} to ${m.test_period[1].slice(0,10)}. No random splits.</li>
    <li>Daily peak: MAE ${pf.daily_peak_MAE_kwh.toFixed(1)} kW (${pf.daily_peak_MAPE_pct.toFixed(1)}%); peak hour within +/-1h on ${pf.peak_hour_within_1h_pct.toFixed(0)}% of ${pf.days} test days.</li><li>${m.leakage_note}</li>`;
}

async function anomalies() {
  const a = await api("/api/anomalies");
  $("atable").innerHTML = "<tr><th>Meter</th><th>Hour</th><th>kWh</th><th>Forecast</th><th>z</th></tr>" +
    a.rows.map(r => `<tr class="click" data-m="${r.meter}" data-h="${r.hour}"><td>${r.meter}</td><td>${r.hour.slice(0,16)}</td><td>${r.kwh}</td><td>${r.pred}</td><td>${r.z}</td></tr>`).join("");
  document.querySelectorAll("#atable tr.click").forEach(tr => tr.onclick = async () => {
    const d = await (await fetch("/api/meter/" + tr.dataset.m)).json(); $("aT").textContent = `Investigation: ${tr.dataset.m} around ${tr.dataset.h.slice(0,16)}`;
    plot("aplot", [{x:d.x, y:d.obs, name:"Observed", mode:"lines", line:{color:C.obs}}, {x:d.x, y:d.pred, name:"Forecast", mode:"lines", line:{color:C.fc, dash:"dash"}},
      {x:d.x.filter((_,i)=>d.flag[i]), y:d.obs.filter((_,i)=>d.flag[i]), name:"Flag", mode:"markers", marker:{color:C.bad, size:7}}],
      {xaxis:{range:[new Date(new Date(tr.dataset.h) - 3*864e5).toISOString(), new Date(+new Date(tr.dataset.h) + 3*864e5).toISOString()], gridcolor:grid}, yaxis:{title:"kWh/h", gridcolor:grid}}); });
  const e = a.eval;
  $("aeval").innerHTML = `<p>${e.label}. ${e.events} injected events (${e.injected_rows} hours), threshold |z| &gt; ${e.threshold_robust_z}.</p><div class="kpis small">` +
    kpi("Precision", (100*e.precision).toFixed(0) + "%", "hour level", "sim") + kpi("Recall (hours)", (100*e.recall_rows).toFixed(0) + "%", "", "sim") + kpi("Recall (events)", (100*e.recall_events).toFixed(0) + "%", "", "sim") + `</div><p class="hint">${e.note}</p>`;
}

function sel() { return [...$("meters").selectedOptions].map(o => o.value); }
async function whatif() { await runWhat(); await runOpt(); }
async function runWhat() {
  const hrs = []; for (let h = +$("pk0").value; h <= +$("pk1").value; h++) hrs.push(h);
  const r = await post("/api/whatif", {meters:sel(), start:$("start").value, end:$("end").value, shift_pct:+$("shift").value, eff_pct:+$("eff").value, peak_hours:hrs});
  if (r.empty) return;
  const dc = r.cost_after - r.cost_before;
  $("wk").innerHTML = kpi("kWh shifted", fmt(r.moved_kwh), "", "sim") + kpi("Peak change", fmt(r.peak_after - r.peak_before, 1) + " kW", `${fmt(r.peak_before)} to ${fmt(r.peak_after)}`, "sim") +
    kpi("Cost change", "EUR " + fmt(dc), "estimate", "est") + kpi("kWh change", fmt(r.kwh_after - r.kwh_before), "", "sim") + kpi("CO2e change", fmt(r.em_after_t - r.em_before_t, 2) + " t", "annual factor", "est");
  plot("wplot", [{x:[...Array(24).keys()], y:r.profile_before, name:"Baseline (observed avg)", mode:"lines", line:{color:C.obs}},
    {x:[...Array(24).keys()], y:r.profile_after, name:"Scenario (simulated)", mode:"lines", line:{color:C.sim, dash:"dot", width:3}}], {xaxis:{title:"Hour of day", gridcolor:grid}, yaxis:{title:"Avg kW", gridcolor:grid}});
  $("wass").innerHTML = r.assumptions.map(a => `<li>${a}</li>`).join("");
}
async function runOpt() {
  const r = await post("/api/optimise", {meters:sel(), day:$("oday").value, flex:+$("flex").value, window:+$("win").value, cap:$("cap").value, mode:$("omode").value});
  const m = $("omsg"); m.classList.toggle("hidden", r.feasible); if (!r.feasible) { m.textContent = r.message; $("ok").innerHTML = ""; Plotly.purge("oplot"); return; }
  $("ok").innerHTML = kpi("Peak", `${fmt(r.peak_before)} to ${fmt(r.peak_after)}`, "kW", "sim") + kpi("Cost", `${fmt(r.cost_before)} to ${fmt(r.cost_after)}`, "EUR/day, estimate", "est") + kpi("Energy moved", fmt(r.moved_kwh), "kWh", "sim");
  const x = [...Array(24).keys()];
  plot("oplot", [{x, y:r.original, name:"Original", type:"bar", marker:{color:C.obs}}, {x, y:r.optimised, name:"Optimised (simulated)", type:"bar", marker:{color:C.sim}},
    {x, y:r.rates, name:"EUR/kWh", mode:"lines", yaxis:"y2", line:{color:C.fc, shape:"hv"}}], {barmode:"group", yaxis2:{overlaying:"y", side:"right", title:"EUR/kWh", showgrid:false}, yaxis:{title:"kWh/h", gridcolor:grid}, xaxis:{title:r.label}});
}

async function data() {
  const qr = META.quality, rs = Object.entries(qr.quarantined_by_reason).map(([k,v]) => `<tr><td>&nbsp;&nbsp;${k}</td><td>${fmt(v)}</td></tr>`).join("");
  $("qtab").innerHTML = `<tr><td>Raw rows in file</td><td>${fmt(qr.raw_rows)}</td></tr><tr><td>Meters in file / selected</td><td>${qr.meters_in_file} / ${qr.meters_selected.length}</td></tr>
   <tr><td>Window start</td><td>${qr.start_date}</td></tr><tr><td>Valid 15-min readings</td><td>${fmt(qr.valid_readings)}</td></tr><tr><td>Duplicates removed</td><td>${fmt(qr.duplicates_removed)}</td></tr>
   <tr><td>Quarantined</td><td>${fmt(qr.quarantined)}</td></tr>${rs}<tr><td>Hourly rows (complete hours)</td><td>${fmt(qr.hourly_rows)}</td></tr>
   <tr><td>Weather joined</td><td>${qr.weather_used ? "yes (Open-Meteo, assumed Lisbon)" : "NO - temperature feature disabled"}</td></tr><tr><td>Pipeline runtime</td><td>${qr.runtime_s}s</td></tr><tr><td>Last run</td><td>${qr.generated_at}</td></tr>`;
  const A = META.assumptions;
  $("assump").innerHTML = `<p><b>Tariff:</b> ${A.tariff.name}. EUR/kWh: ponta ${A.tariff.prices_eur_per_kwh.ponta}, cheias ${A.tariff.prices_eur_per_kwh.cheias}, vazio ${A.tariff.prices_eur_per_kwh.vazio}. <a href="${A.tariff.source_url}" target="_blank">source</a><br><span class="hint">${A.tariff.note}</span></p>
   <p><b>Hourly rate profile (EUR/kWh):</b> <span class="hint">${RATES.map((r,i) => i + "h:" + r.toFixed(3)).join("  ")}</span></p>
   <p><b>Emission factors:</b> ${JSON.stringify(A.emission_factor.by_year)} kgCO2e/kWh. <a href="${A.emission_factor.source_url}" target="_blank">APA source</a><br><span class="hint">${A.emission_factor.note}</span></p>
   <p><b>Weather:</b> ${A.weather.provider}, ${A.weather.location}. <span class="hint">${A.weather.note}</span></p><p class="hint">${A.scope_note}</p><p class="hint">${qr.timezone_note}</p>`;
}
init();
