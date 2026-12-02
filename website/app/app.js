/* Cloud IDS Console. Talks to the FastAPI service through Nginx (/api/...).
   When the API is unreachable it falls back to a transparent rule-based heuristic,
   clearly labelled in the UI, so the console can still be demonstrated. */
(function () {
  // Connection settings (editable on the Settings page, saved in this browser)
  const DEFAULTS = { api: "/api", results: "", repo: "ssdhoka06/cloud-ids", grafana: "http://localhost:3000", prometheus: "http://localhost:9090" };
  let cfg = { ...DEFAULTS }; try { cfg = { ...DEFAULTS, ...JSON.parse(localStorage.getItem("cids-cfg") || "{}") }; } catch (_) {}
  let API = cfg.api.replace(/\/$/, "");
  const ASSETS = "../assets/";
  let RESULT_BASES = [...(cfg.results ? [cfg.results.replace(/\/?$/, "/")] : []), "../../results/", "/results/"];
  const CLASSES = ["normal", "dos", "probe", "r2l", "u2r"];
  // Unknown labels (for example "attack" from the API's placeholder model) get a fallback colour and name
  const COLOR = new Proxy({ normal: "var(--c-normal)", dos: "var(--c-dos)", probe: "var(--c-probe)", r2l: "var(--c-r2l)", u2r: "var(--c-u2r)" },
    { get: (o, k) => (k in o ? o[k] : "var(--c-dos)") });
  const NAMES = new Proxy({ normal: "Normal", dos: "Denial of service", probe: "Probe / scan", r2l: "Remote to local", u2r: "User to root" },
    { get: (o, k) => (k in o ? o[k] : typeof k === "string" ? k.charAt(0).toUpperCase() + k.slice(1) : k) });
  const labelsIn = (counts) => [...CLASSES, ...Object.keys(counts).filter((k) => !CLASSES.includes(k))];
  const HIST_KEY = "cids-history", MAX_RUNS = 30, MAX_ROWS_STORED = 2000;

  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const pct = (v, d = 1) => (v * 100).toFixed(d) + "%";
  const fmtN = (n) => Number(n).toLocaleString("en-US");
  const when = (t) => new Date(t).toLocaleString(undefined, { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" });
  const toast = (msg) => { const t = $("#toast"); t.textContent = msg; t.classList.add("on"); clearTimeout(toast.t); toast.t = setTimeout(() => t.classList.remove("on"), 2200); };

  let schema = null, demoRows = [], apiLive = false, apiInfo = {}, lastLatency = null, lbHits = [], lastInput = null;
  let history = []; try { history = JSON.parse(localStorage.getItem(HIST_KEY) || "[]"); } catch (_) { history = []; }
  const saveHistory = () => { try { localStorage.setItem(HIST_KEY, JSON.stringify(history.slice(0, MAX_RUNS))); } catch (_) { toast("History is full, oldest runs were dropped"); history = history.slice(0, 10); localStorage.setItem(HIST_KEY, JSON.stringify(history)); } };

  /* ---------------- theme ---------------- */
  $("#themeBtn").addEventListener("click", () => {
    const r = document.documentElement, n = r.dataset.theme === "dark" ? "light" : "dark";
    const go = () => { r.dataset.theme = n; localStorage.setItem("theme", n); };
    document.startViewTransition ? document.startViewTransition(go) : go();
  });

  /* ---------------- router ---------------- */
  const VIEWS = ["overview", "how", "analyze", "history", "lb", "deploy", "system", "models", "monitor", "settings"];
  function route() {
    let v = location.hash.replace("#", "").split("/")[0]; if (!VIEWS.includes(v)) v = "overview";
    $$(".view").forEach((s) => s.classList.toggle("on", s.id === "v-" + v));
    $$(".side a").forEach((a) => a.classList.toggle("on", a.dataset.view === v));
    if (v === "overview") renderOverview();
    if (v === "history") renderHistory();
    if (v === "models") renderModels();
    if (v === "system" && !route.sysDone) { route.sysDone = true; runChecks(); }
    const id = location.hash.split("/")[1]; if (v === "history" && id) openRun(id);
    if (window.CIDS_EXT) window.CIDS_EXT.onView(v);
    window.scrollTo({ top: 0 });
  }
  addEventListener("hashchange", route);

  /* ---------------- API ---------------- */
  async function timed(url, opts) { const t = performance.now(); const r = await fetch(url, { cache: "no-store", ...opts }); return { r, ms: performance.now() - t }; }
  const latency = [], polled = {}; // response times and answering containers, for Monitoring
  async function checkApi() {
    const was = checkApi.done ? apiLive : null;
    try {
      const { r, ms } = await timed(`${API}/health`); if (!r.ok) throw 0;
      apiInfo = await r.json(); apiLive = true; lastLatency = ms;
      latency.push({ t: Date.now(), ms }); if (latency.length > 120) latency.shift();
      if (apiInfo.instance) polled[apiInfo.instance] = (polled[apiInfo.instance] || 0) + 1;
    } catch (_) { apiLive = false; }
    checkApi.done = true;
    if (was !== null && was !== apiLive) toast(apiLive ? "API is back online. Predictions use the model again." : "API unreachable. Switched to the offline heuristic.");
    const pill = $("#apiPill");
    pill.className = "api " + (apiLive ? "live" : "off");
    $("span", pill).textContent = apiLive ? `API online · ${apiInfo.model || "model"}` : "API offline · heuristic mode";
    $("#modeName").textContent = apiLive ? "Live API" : "Offline heuristic";
    $("#modeNote").textContent = apiLive ? `Served by ${apiInfo.instance || "API"}` : "Start the Docker stack to use the trained model.";
  }

  /* ---------------- offline heuristic (not the model) ---------------- */
  function heuristic(rec) {
    const n = (k) => Number(rec[k]) || 0, s = String(rec.service || "").toLowerCase();
    if (n("root_shell") > 0 || n("su_attempted") > 0 || (n("num_file_creations") > 0 && n("num_shells") > 0) || n("num_root") > 3) return ["u2r", 0.71];
    if (n("num_failed_logins") > 0 || n("is_guest_login") === 1 || (["ftp", "ftp_data", "imap4", "telnet", "pop_3"].includes(s) && n("hot") > 2)) return ["r2l", 0.68];
    const flag = String(rec.flag || "").toUpperCase();
    if (n("serror_rate") > 0.7 || n("srv_serror_rate") > 0.7 || n("dst_host_serror_rate") > 0.7 || n("wrong_fragment") > 0
      || (s === "ecr_i" && (n("count") > 100 || n("src_bytes") >= 1000))            // smurf: ICMP echo flood
      || (["S0", "REJ"].includes(flag) && n("count") > 50)) return ["dos", 0.86];    // neptune: SYN flood
    if (n("rerror_rate") > 0.6 || n("diff_srv_rate") > 0.5 || n("dst_host_diff_srv_rate") > 0.5 || n("dst_host_same_src_port_rate") > 0.9 && n("dst_host_srv_count") < 10) return ["probe", 0.74];
    return ["normal", 0.80];
  }

  /* ---------------- CSV ---------------- */
  function parseCSV(text) {
    const lines = text.replace(/\r/g, "").split("\n").filter((l) => l.trim());
    if (lines.length < 2) throw new Error("The file has no data rows.");
    const head = lines[0].split(",").map((h) => h.trim());
    return { head, rows: lines.slice(1).map((l) => { const v = l.split(","); const o = {}; head.forEach((h, i) => (o[h] = (v[i] ?? "").trim())); return o; }) };
  }
  const toCSV = (rows, cols) => [cols.join(","), ...rows.map((r) => cols.map((c) => r[c] ?? "").join(","))].join("\n");

  /* ---------------- run an analysis ---------------- */
  async function analyze(records, name, kind, file) {
    if (!records.length) return toast("No records to analyse");
    if (records.length > 10000) return toast("Limit is 10,000 records per run");
    const area = $("#resultArea");
    area.innerHTML = `<div class="card"><div class="empty"><b>Analysing ${fmtN(records.length)} record${records.length > 1 ? "s" : ""}…</b>Sending to ${apiLive ? "the model" : "the offline heuristic"}</div></div>`;
    await checkApi();
    const t0 = performance.now(); let preds, mode = "heuristic", instance = "browser", err = null;
    if (apiLive) {
      try {
        let r;
        if (file) { const fd = new FormData(); fd.append("file", file, name); r = await fetch(`${API}/predict`, { method: "POST", body: fd }); }
        else {
          const feats = schema.features.map((f) => f.name);
          const body = records.map((rec) => Object.fromEntries(feats.map((k) => [k, schema.features.find((f) => f.name === k).type === "categorical" ? rec[k] : Number(rec[k])])));
          r = await fetch(`${API}/predict/json`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
        }
        const j = await r.json();
        if (!r.ok) throw new Error(typeof j.detail === "string" ? j.detail : JSON.stringify(j.detail));
        preds = j.predictions.map((p) => [String(p.label).toLowerCase(), p.confidence]); mode = j.model || "model"; instance = j.instance || "api";
      } catch (e) { err = e.message || String(e); }
    }
    if (!preds) preds = records.map(heuristic);
    const ms = performance.now() - t0;
    const hasTruth = records.some((r) => r.label);
    const rows = records.slice(0, MAX_ROWS_STORED).map((r, i) => ({ i, label: preds[i][0], conf: preds[i][1], truth: hasTruth ? String(r.label || "").toLowerCase() : null,
      proto: r.protocol_type, service: r.service, bytes: (Number(r.src_bytes) || 0) + (Number(r.dst_bytes) || 0) }));
    const counts = Object.fromEntries(CLASSES.map((c) => [c, 0])); preds.forEach(([l]) => (counts[l] = (counts[l] || 0) + 1));
    const correct = hasTruth ? records.filter((r, i) => String(r.label).toLowerCase() === preds[i][0]).length : null;
    const run = { id: Date.now().toString(36), name, kind, time: Date.now(), mode, instance, ms: Math.round(ms), n: records.length,
      attacks: records.length - counts.normal, counts, acc: hasTruth ? correct / records.length : null, rows, err };
    history.unshift(run); saveHistory();
    lastInput = { id: run.id, records: records.slice(0, MAX_ROWS_STORED) }; // kept in memory only, for the record drawer
    if (window.CIDS_EXT) window.CIDS_EXT.onRun(run);
    renderRun(run, area); location.hash !== "#analyze" && (location.hash = "analyze");
  }

  /* ---------------- render a run ---------------- */
  function donut(counts, total, label) {
    const R = 66, C = 2 * Math.PI * R; let off = 0;
    const segs = labelsIn(counts).filter((c) => counts[c]).map((c) => {
      const len = (counts[c] / total) * C, s = `<circle r="${R}" cx="84" cy="84" stroke="${COLOR[c]}" stroke-dasharray="${len} ${C - len}" stroke-dashoffset="${-off}" transform="rotate(-90 84 84)"/>`;
      off += len; return s;
    }).join("");
    return `<svg class="donut" viewBox="0 0 168 168"><circle r="${R}" cx="84" cy="84" stroke="var(--line2)"/>${segs}
      <text x="84" y="80" text-anchor="middle" font-size="26" font-weight="700">${label}</text><text x="84" y="102" text-anchor="middle" font-size="11.5" fill="var(--fg2)" style="fill:var(--fg2)">attack rate</text></svg>
      <div class="legend">${labelsIn(counts).map((c) => `<div><i style="background:${COLOR[c]}"></i><span>${NAMES[c]}</span><b>${fmtN(counts[c] || 0)}</b></div>`).join("")}</div>`;
  }
  function renderRun(run, area) {
    const rate = run.n ? run.attacks / run.n : 0;
    const single = run.n === 1, top = run.rows[0];
    area.innerHTML = `
      <div class="res-head"><div><h2>${esc(run.name)}</h2><p class="meta">${when(run.time)} · ${fmtN(run.n)} record${run.n > 1 ? "s" : ""} · ${run.ms < 1 ? "under 1 ms" : run.ms + " ms"} · ${run.mode === "heuristic" ? "offline heuristic" : "model: " + esc(run.mode)} · served by ${esc(run.instance)}</p></div>
        <div class="row"><button class="btn small" data-exp="csv">Export CSV</button><button class="btn small" data-exp="json">Export JSON</button><button class="btn small primary" id="again">New analysis</button></div></div>
      ${run.mode === "heuristic" ? `<div class="banner">⚠︎ <span>The API was not reachable${run.err ? ` (${esc(run.err)})` : ""}, so these labels come from a simple rule-based heuristic, not the trained model. Start the Docker stack for real predictions.</span></div>` : ""}
      ${run.mode === "dummy" ? `<div class="banner">⚠︎ <span>The API is running with a placeholder model. Real predictions appear once the CNN-LSTM model file is deployed.</span></div>` : ""}
      ${single ? `<div class="card"><div class="verdict"><div><p class="muted small">Verdict</p><p class="big" style="color:${COLOR[top.label]}">${esc(top.label)}</p></div>
          <div><p class="muted small">${esc(NAMES[top.label] || top.label)}</p><p style="font-size:22px;font-weight:600">${pct(top.conf)} confidence</p>
          ${top.truth ? `<p class="small ${top.truth === top.label ? "ok" : "bad"}">${top.truth === top.label ? "Matches" : "Differs from"} the example label (${esc(top.truth)})</p>` : ""}</div></div></div>` : `
      <div class="kpis">
        <div class="kpi"><p>Records</p><b>${fmtN(run.n)}</b><span>${run.ms < 1 ? "under 1 ms" : run.ms + " ms"} total</span></div>
        <div class="kpi"><p>Attacks flagged</p><b>${fmtN(run.attacks)}</b><span>${pct(rate)} of traffic</span></div>
        <div class="kpi"><p>Accuracy vs labels</p><b>${run.acc == null ? "—" : pct(run.acc)}</b><span>${run.acc == null ? "no label column" : `${Math.round(run.acc * run.n)} of ${run.n} correct`}</span></div>
        <div class="kpi"><p>Avg confidence</p><b>${pct(run.rows.reduce((a, r) => a + r.conf, 0) / run.rows.length)}</b><span>across all records</span></div>
      </div>
      <div class="card"><div class="card-h"><h3>Class distribution</h3></div><div class="donut-wrap">${donut(run.counts, run.n, pct(rate, 0))}</div></div>`}
      <div class="card flush">
        <div class="toolbar"><input type="search" id="q" placeholder="Filter by service or protocol"><span class="grow"></span>
          <button class="chip on" data-f="all">All</button><button class="chip" data-f="attack">Attacks</button>${run.acc != null ? `<button class="chip" data-f="wrong">Mismatches</button>` : ""}</div>
        <div class="tbl-wrap"><table class="tbl" id="rt"><thead><tr><th data-sort="i">#</th><th data-sort="label">Prediction</th><th data-sort="conf">Confidence</th>${run.acc != null ? `<th data-sort="truth">Label</th>` : ""}<th data-sort="proto">Protocol</th><th data-sort="service">Service</th><th data-sort="bytes">Bytes</th></tr></thead><tbody></tbody></table></div>
      </div>`;
    let filter = "all", q = "", sortK = "i", dir = 1;
    const draw = () => {
      let rows = run.rows.filter((r) => (filter === "all" || (filter === "attack" && r.label !== "normal") || (filter === "wrong" && r.truth && r.truth !== r.label))
        && (!q || `${r.service} ${r.proto}`.toLowerCase().includes(q)));
      rows.sort((a, b) => (a[sortK] > b[sortK] ? 1 : a[sortK] < b[sortK] ? -1 : 0) * dir);
      $("#rt tbody", area).innerHTML = rows.length ? rows.map((r) => `<tr class="click" data-i="${r.i}" title="Show details"><td class="muted">${r.i + 1}</td><td><span class="lbl" style="--c:${COLOR[r.label]}">${esc(r.label)}</span></td>
        <td><span class="cbar"><i style="width:${(r.conf * 100).toFixed(0)}%"></i></span>${pct(r.conf)}</td>
        ${run.acc != null ? `<td class="${r.truth === r.label ? "ok" : "bad"}">${esc(r.truth)}${r.truth === r.label ? " ✓" : " ✕"}</td>` : ""}
        <td>${esc(r.proto)}</td><td>${esc(r.service)}</td><td>${fmtN(r.bytes)}</td></tr>`).join("")
        : `<tr><td colspan="7"><div class="empty"><b>No matching records</b>Try another filter.</div></td></tr>`;
      $$("#rt th", area).forEach((th) => { th.classList.remove("asc", "desc"); if (th.dataset.sort === sortK) th.classList.add(dir === 1 ? "asc" : "desc"); });
    };
    $("#rt tbody", area).addEventListener("click", (e) => {
      const tr = e.target.closest("tr[data-i]"); if (!tr || !window.CIDS_EXT) return;
      const i = +tr.dataset.i, inp = lastInput && lastInput.id === run.id ? lastInput.records[i] : null;
      window.CIDS_EXT.openRecord(run.rows.find((r) => r.i === i), inp);
    });
    $("#q", area).addEventListener("input", (e) => { q = e.target.value.toLowerCase(); draw(); });
    $$(".toolbar .chip", area).forEach((c) => c.addEventListener("click", () => { $$(".toolbar .chip", area).forEach((x) => x.classList.toggle("on", x === c)); filter = c.dataset.f; draw(); }));
    $$("#rt th", area).forEach((th) => th.addEventListener("click", () => { const k = th.dataset.sort; dir = sortK === k ? -dir : 1; sortK = k; draw(); }));
    $$("[data-exp]", area).forEach((b) => b.addEventListener("click", () => exportRun(run, b.dataset.exp)));
    $("#again", area).addEventListener("click", () => { area.innerHTML = ""; location.hash = "analyze"; scrollTo({ top: 0, behavior: "smooth" }); });
    draw();
  }
  function exportRun(run, type) {
    const cols = ["i", "label", "conf", "truth", "proto", "service", "bytes"];
    const data = type === "csv" ? toCSV(run.rows.map((r) => ({ ...r, i: r.i + 1, conf: r.conf.toFixed(4) })), cols)
      : JSON.stringify({ name: run.name, time: new Date(run.time).toISOString(), mode: run.mode, instance: run.instance, records: run.n, attacks: run.attacks, accuracy: run.acc, predictions: run.rows }, null, 2);
    const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([data], { type: type === "csv" ? "text/csv" : "application/json" }));
    a.download = `${run.name.replace(/\.[^.]+$/, "").replace(/[^\w-]+/g, "_")}_predictions.${type}`; a.click(); URL.revokeObjectURL(a.href);
    toast(`Exported ${type.toUpperCase()}`);
  }

  /* ---------------- analyze: inputs ---------------- */
  $$("#inputSeg button").forEach((b) => b.addEventListener("click", () => {
    $$("#inputSeg button").forEach((x) => x.classList.toggle("on", x === b));
    $("#pFile").hidden = b.dataset.t !== "file"; $("#pSingle").hidden = b.dataset.t !== "single"; $("#pJson").hidden = b.dataset.t !== "json";
  }));
  async function runFile(file) {
    try { const { rows } = parseCSV(await file.text()); analyze(rows, file.name, "file", file); }
    catch (e) { toast(e.message || "Could not read the file"); }
  }
  $("#pick").addEventListener("click", () => $("#file").click());
  $("#file").addEventListener("change", (e) => { e.target.files[0] && runFile(e.target.files[0]); e.target.value = ""; });
  $("#sample").addEventListener("click", async () => {
    try { const r = await fetch(ASSETS + "demo_traffic.csv"); const t = await r.text(); runFile(new File([t], "demo_traffic.csv", { type: "text/csv" })); }
    catch (_) { toast("Sample file not available. Serve the site over http (python -m http.server)."); }
  });
  const drop = $("#drop");
  ["dragenter", "dragover"].forEach((t) => drop.addEventListener(t, (e) => { e.preventDefault(); drop.classList.add("over"); }));
  ["dragleave", "drop"].forEach((t) => drop.addEventListener(t, (e) => { e.preventDefault(); drop.classList.remove("over"); }));
  drop.addEventListener("drop", (e) => e.dataTransfer.files[0] && runFile(e.dataTransfer.files[0]));

  // single-connection form, generated from the feature schema
  const KEY = ["duration", "protocol_type", "service", "flag", "src_bytes", "dst_bytes", "logged_in", "num_failed_logins", "root_shell",
    "count", "srv_count", "serror_rate", "rerror_rate", "same_srv_rate", "diff_srv_rate", "dst_host_count", "dst_host_srv_count", "dst_host_serror_rate"];
  const GROUPS = [["Connection", 0, 9], ["Content", 9, 22], ["Traffic (2 s window)", 22, 31], ["Host (100 connections)", 31, 41]];
  function buildForm() {
    const f = $("#form"); f.classList.add("compact");
    f.innerHTML = GROUPS.map(([g, a, b]) => `<fieldset><legend>${g}</legend>${schema.features.slice(a, b).map((x) => `
      <div class="fld ${KEY.includes(x.name) ? "" : "extra"}"><label for="f_${x.name}" title="${esc(x.description || "")}">${x.name}</label>
      ${x.type === "categorical" ? `<select id="f_${x.name}" name="${x.name}">${x.categories.map((c) => `<option>${esc(c)}</option>`).join("")}</select>`
        : `<input id="f_${x.name}" name="${x.name}" type="number" step="any" min="${x.min ?? 0}" value="0" inputmode="decimal">`}</div>`).join("")}</fieldset>`).join("");
    loadExample("normal");
  }
  function loadExample(lbl) {
    const row = demoRows.find((r) => r.label === lbl); if (!row) return;
    schema.features.forEach((x) => { const el = $(`#f_${x.name}`); if (el) el.value = row[x.name]; });
    $$("[data-ex]").forEach((c) => c.classList.toggle("on", c.dataset.ex === lbl)); $("#form").dataset.ex = lbl;
  }
  $$("[data-ex]").forEach((c) => c.addEventListener("click", () => loadExample(c.dataset.ex)));
  $("#showAll").addEventListener("click", (e) => { const f = $("#form"); f.classList.toggle("compact"); e.target.textContent = f.classList.contains("compact") ? "Show all 41 fields" : "Show key fields only"; });
  $("#runSingle").addEventListener("click", () => {
    const rec = Object.fromEntries(schema.features.map((x) => [x.name, $(`#f_${x.name}`).value]));
    const ex = $("#form").dataset.ex; const orig = demoRows.find((r) => r.label === ex);
    const unchanged = orig && schema.features.every((x) => String(orig[x.name]) === String(rec[x.name]));
    if (unchanged) rec.label = ex; // only score against the example label if nothing was edited
    analyze([rec], `Single connection · ${rec.protocol_type}/${rec.service}`, "single", null);
  });

  /* ---------------- overview ---------------- */
  function renderOverview() {
    const n = history.reduce((a, r) => a + r.n, 0), atk = history.reduce((a, r) => a + r.attacks, 0);
    const scored = history.filter((r) => r.acc != null), accN = scored.reduce((a, r) => a + r.n, 0);
    $("#kRecords").textContent = fmtN(n); $("#kRuns").textContent = `${history.length} run${history.length === 1 ? "" : "s"}`;
    $("#kAttacks").textContent = fmtN(atk); $("#kRate").textContent = n ? `${pct(atk / n)} of traffic` : "—";
    $("#kAcc").textContent = accN ? pct(scored.reduce((a, r) => a + r.acc * r.n, 0) / accN) : "—";
    $("#kLat").textContent = lastLatency != null ? Math.round(lastLatency) + " ms" : "—";
    $("#kInst").textContent = apiLive ? `health check · ${apiInfo.instance || ""}` : "API offline";
    const allLabels = [...new Set(history.flatMap((r) => Object.keys(r.counts)))];
    const counts = Object.fromEntries([...new Set([...CLASSES, ...allLabels])].map((c) => [c, history.reduce((a, r) => a + (r.counts[c] || 0), 0)]));
    $("#ovDonut").innerHTML = n ? donut(counts, n, pct(atk / n, 0)) : `<div class="empty" style="width:100%"><b>No runs yet</b><a class="lnk" href="#analyze">Analyse some traffic</a> to see the class mix.</div>`;
    $("#ovRecent").innerHTML = runsTable(history.slice(0, 5));
    $("#ovServe").textContent = apiLive ? `FastAPI · ${apiInfo.model || ""} · ${apiInfo.features || 41} features` : "FastAPI behind Nginx (offline)";
    bindRunRows($("#ovRecent"));
  }
  function runsTable(runs) {
    if (!runs.length) return `<div class="empty"><b>No runs yet</b>Results you analyse appear here.</div>`;
    return `<table class="tbl"><thead><tr><th>Run</th><th>When</th><th>Records</th><th>Attacks</th><th>Accuracy</th><th>Mode</th></tr></thead><tbody>${runs.map((r) => `
      <tr class="click" data-run="${r.id}"><td><b style="font-weight:500">${esc(r.name)}</b></td><td class="muted">${when(r.time)}</td><td>${fmtN(r.n)}</td>
      <td>${fmtN(r.attacks)} <span class="muted">(${pct(r.n ? r.attacks / r.n : 0, 0)})</span></td><td>${r.acc == null ? "—" : pct(r.acc)}</td>
      <td class="muted">${r.mode === "heuristic" ? "Heuristic" : esc(r.mode)}</td></tr>`).join("")}</tbody></table>`;
  }
  const bindRunRows = (root) => $$("[data-run]", root).forEach((tr) => tr.addEventListener("click", () => (location.hash = "history/" + tr.dataset.run)));

  /* ---------------- history ---------------- */
  function renderHistory() { $("#histTable").innerHTML = runsTable(history); bindRunRows($("#histTable")); if (window.CIDS_EXT) window.CIDS_EXT.onHistory(history); }
  function openRun(id) {
    const run = history.find((r) => r.id === id); if (!run) return;
    location.replace("#analyze"); setTimeout(() => renderRun(run, $("#resultArea")), 0);
  }
  $("#clearHist").addEventListener("click", () => { if (!history.length) return; if (confirm("Delete all saved runs from this browser?")) { history = []; saveHistory(); renderHistory(); toast("History cleared"); } });

  /* ---------------- models ---------------- */
  const MODELS = [["cnn_lstm", "CNN-LSTM", "Deep learning", "Hybrid, main model"], ["cnn", "CNN", "Deep learning", "1D convolutions"], ["lstm", "LSTM", "Deep learning", "Recurrent"],
    ["dnn", "DNN", "Deep learning", "Fully connected"], ["rf", "Random Forest", "Classical", "200 trees"], ["svm", "SVM", "Classical", "RBF kernel, 30k sample"], ["nb", "Naive Bayes", "Classical", "Gaussian"]];
  const FALLBACK = { cnn: [0.7436, 0.7476, 0.7436, 0.7174, 0.9317, 804.4], dnn: [0.7814, 0.8077, 0.7814, 0.7631, 0.916, 65.0], rf: [0.7385, 0.8005, 0.7385, 0.6911, 0.9455, 9.5],
    svm: [0.7597, 0.7304, 0.7597, 0.7256, 0.9286, 20.7], nb: [0.5605, 0.6729, 0.5605, 0.532, 0.6955, 0.1] };
  let modelData = null;
  function loadModels() {
    // cache the promise, so a second call while loading waits for the same data
    if (modelData) return modelData;
    modelData = Promise.all(MODELS.map(async ([k]) => {
      let got = null;
      for (const b of RESULT_BASES) { try { const r = await fetch(`${b}results_${k}.json`, { cache: "no-store" }); if (r.ok) { got = await r.json(); got._base = b; break; } } catch (_) {} }
      if (!got && FALLBACK[k]) { const f = FALLBACK[k]; got = { accuracy: f[0], precision: f[1], recall: f[2], f1_score: f[3], roc_auc: f[4], train_seconds: f[5] }; }
      return [k, got];
    })).then(Object.fromEntries);
    return modelData;
  }
  const uploaded = {}; // result files added by the user on the Models page
  async function renderModels() {
    const d = { ...(await loadModels()), ...uploaded };
    Object.keys(uploaded).forEach((k) => { if (!MODELS.some((m) => m[0] === k)) MODELS.push([k, uploaded[k]._name || k, "Uploaded", "from a results file"]); });
    const best = Math.max(...Object.values(d).filter(Boolean).map((m) => m.accuracy));
    const c = (v) => (v == null ? "—" : pct(v));
    $("#modelTable").innerHTML = `<div class="tbl-wrap" style="max-height:none"><table class="tbl"><thead><tr><th>Model</th><th>Type</th><th>Accuracy</th><th>Precision</th><th>Recall</th><th>F1</th><th>ROC-AUC</th><th>Train time</th></tr></thead><tbody>
      ${MODELS.map(([k, name, type, note]) => { const m = d[k]; return m ? `<tr class="${m.accuracy === best ? "best" : ""}"><td>${name}</td><td class="muted">${type} · ${note}</td><td><b>${c(m.accuracy)}</b></td><td>${c(m.precision)}</td><td>${c(m.recall)}</td><td>${c(m.f1_score)}</td><td>${m.roc_auc == null ? "—" : m.roc_auc.toFixed(3)}</td><td class="muted">${m.train_seconds != null ? m.train_seconds + " s" : "—"}</td></tr>`
        : `<tr class="pending"><td>${name}</td><td>${type} · ${note}</td><td colspan="6">Training in progress. Results appear when results_${k}.json is added.</td></tr>`; }).join("")}</tbody></table></div>`;
    const avail = MODELS.filter(([k]) => d[k]);
    $("#plotSeg").innerHTML = `<button class="on" data-p="all">Comparison</button>` + avail.map(([k, n]) => `<button data-p="${k}">${n}</button>`).join("");
    const show = (p) => {
      const base = (Object.values(d).find((m) => m && m._base) || {})._base || RESULT_BASES[0];
      const imgs = p === "all" ? [["model_comparison", "All models on KDDTest+"]] : [[`${p}_confusion_matrix`, "Confusion matrix"], [`${p}_roc_curve`, "ROC curve (one vs rest)"], [`${p}_training_curves`, "Training curves"]];
      $("#plots").innerHTML = imgs.map(([f, cap]) => `<figure><img src="${base}plots/${f}.png" alt="${cap}" loading="lazy" onerror="this.closest('figure').remove()"><figcaption>${cap}</figcaption></figure>`).join("");
    };
    $$("#plotSeg button").forEach((b) => b.addEventListener("click", () => { $$("#plotSeg button").forEach((x) => x.classList.toggle("on", x === b)); show(b.dataset.p); }));
    show("all");
    if (window.CIDS_EXT) window.CIDS_EXT.onModels(d, MODELS);
  }

  /* ---------------- system ---------------- */
  async function runChecks() {
    const list = $("#statusList"), btn = $("#ping"); btn.disabled = true;
    const items = [["Website", "Static files served", async () => ({ ok: true, msg: location.host || "local file" })],
      ["API health", "GET /api/health", async () => { const { r, ms } = await timed(`${API}/health`); const j = await r.json(); return { ok: r.ok, msg: `${Math.round(ms)} ms · ${j.instance || ""}` }; }],
      ["API status", "GET /api/status", async () => { const { r } = await timed(`${API}/status`); const j = await r.json(); return { ok: r.ok, warn: j.model === "dummy", msg: `model ${j.model} · ${j.features} features · S3 logging ${j.s3_logging ? "on" : "off"}` }; }],
      ["Input schema", "GET /api/schema", async () => { const { r } = await timed(`${API}/schema`); const j = await r.json(); return { ok: r.ok && j.features.length === 41, msg: `${j.features.length} columns` }; }]];
    list.innerHTML = items.map(([t, s], i) => `<div class="srow" id="s${i}"><span class="dot"></span><div><p>${t}</p><span>${s}</span></div><span class="muted small">Checking…</span></div>`).join("");
    for (const [i, [, , fn]] of items.entries()) {
      let res; try { res = await fn(); } catch (_) { res = { ok: false, msg: "Not reachable" }; }
      const row = $("#s" + i); $(".dot", row).className = "dot " + (res.ok ? (res.warn ? "warn" : "ok") : "bad"); row.lastElementChild.textContent = res.msg;
    }
    // load balancing: 12 quick health checks, coloured by the container that answered
    lbHits = [];
    for (let k = 0; k < 12; k++) { try { const { r, ms } = await timed(`${API}/health`); const j = await r.json(); lbHits.push({ inst: j.instance || "?", ms }); } catch (_) { lbHits.push({ inst: null, ms: 0 }); } }
    const insts = [...new Set(lbHits.map((h) => h.inst).filter(Boolean))], pal = ["#0071e3", "#d946ef", "#34c759", "#ff9f0a"];
    const max = Math.max(1, ...lbHits.map((h) => h.ms));
    const bars = lbHits.map((h) => `<div title="${esc(h.inst || "no answer")} · ${Math.round(h.ms)} ms" style="height:${Math.max(8, (h.ms / max) * 100)}%;background:${h.inst ? pal[insts.indexOf(h.inst) % 4] : "var(--line)"}"></div>`).join("");
    $("#lbChart").innerHTML = insts.length ? bars : `<div class="empty" style="width:100%"><b>API not reachable</b>Start the stack with docker compose up, then run the checks again.</div>`;
    $("#lbLegend").innerHTML = insts.map((s, i) => `<span><i style="background:${pal[i % 4]}"></i>${esc(s)} · ${lbHits.filter((h) => h.inst === s).length} of 12 requests</span>`).join("");
    btn.disabled = false; checkApi();
  }
  $("#ping").addEventListener("click", runChecks);

  /* ---------------- bridge for team-console.js ---------------- */
  window.CIDS = {
    get cfg() { return cfg; }, DEFAULTS,
    setCfg(next) {
      cfg = { ...DEFAULTS, ...next }; localStorage.setItem("cids-cfg", JSON.stringify(cfg));
      API = cfg.api.replace(/\/$/, ""); RESULT_BASES = [...(cfg.results ? [cfg.results.replace(/\/?$/, "/")] : []), "../../results/", "/results/"];
      modelData = null; checkApi();
    },
    get API() { return API; }, get apiLive() { return apiLive; }, get apiInfo() { return apiInfo; },
    latency, polled, get history() { return history; }, get schema() { return schema; },
    toast, esc, pct, fmtN, CLASSES, COLOR, NAMES, checkApi, timed,
    analyze: (records, name) => analyze(records, name, "json", null),
    addResult(key, data) { uploaded[key] = data; renderModels(); },
  };

  /* ---------------- boot ---------------- */
  (async () => {
    await checkApi();
    setInterval(() => { if (!document.hidden) checkApi(); }, 5000); // live status, like the team console
    try { schema = await (await fetch(ASSETS + "feature_schema.json")).json(); } catch (_) { schema = null; }
    try { demoRows = parseCSV(await (await fetch(ASSETS + "demo_traffic.csv")).text()).rows; } catch (_) { demoRows = []; }
    if (schema) buildForm(); else $("#form").innerHTML = `<p class="muted">Serve the site over http (python -m http.server) to load the input schema.</p>`;
    route();
    // demo helpers: ?run=sample runs the sample file, ?run=single&ex=dos opens the form with an example
    const qs = new URLSearchParams(location.search);
    if (qs.get("run") === "sample") $("#sample").click();
    if (qs.get("run") === "single" && schema) { $$("#inputSeg button")[1].click(); loadExample(qs.get("ex") || "dos"); }
  })();
})();
