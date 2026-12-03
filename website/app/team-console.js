/* Features adapted from the team console in frontend/index.html (Layer 3), restyled for this site:
   load balancer test, deployments (GitHub Actions), monitoring, settings, JSON input,
   record drawer, attack-rate history chart, model ranking + radar + result uploads,
   plot lightbox, command palette (Ctrl/Cmd K). Uses the bridge window.CIDS from app.js. */
(function () {
  const C = window.CIDS;
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const { esc, pct, fmtN, toast } = C;
  const ago = (t) => { const s = Math.max(0, Math.round((Date.now() - new Date(t)) / 1000)); return s < 60 ? s + "s ago" : s < 3600 ? Math.round(s / 60) + "m ago" : s < 86400 ? Math.round(s / 3600) + "h ago" : Math.round(s / 86400) + "d ago"; };
  const cap = (s) => String(s).replace(/_/g, " ").replace(/^./, (c) => c.toUpperCase());
  const EXPLAIN = {
    dos: "Denial of service traffic tries to exhaust a service so real users cannot reach it.",
    probe: "Probing traffic scans the network for open ports and services.",
    r2l: "Remote-to-local traffic tries to gain access to the machine from outside.",
    u2r: "User-to-root traffic tries to escalate a normal user to administrator rights.",
  };

  /* =============== record drawer =============== */
  function openRecord(row, input) {
    if (!row) return;
    const atk = row.label !== "normal", R = 34, CIRC = 2 * Math.PI * R;
    $("#drawer").innerHTML = `
      <div class="drawer-head"><div><p class="muted small">Record</p><h2>#${row.i + 1}</h2></div><button class="icon" id="drawerX" aria-label="Close">✕</button></div>
      <div class="drawer-body">
        <div class="gauge"><svg viewBox="0 0 84 84"><circle r="${R}" cx="42" cy="42" stroke="var(--line2)"/><circle id="gArc" r="${R}" cx="42" cy="42" stroke="${C.COLOR[row.label] || "var(--accent)"}" stroke-dasharray="${CIRC}" stroke-dashoffset="${CIRC}" transform="rotate(-90 42 42)"/></svg>
          <div><p class="muted small">Prediction</p><p class="lbl" style="--c:${C.COLOR[row.label]};font-size:15px;margin:4px 0 6px">${esc(row.label)}</p>
          <p><b class="gnum">${pct(row.conf)}</b> <span class="muted small">confidence</span></p>
          ${row.truth ? `<p class="small ${row.truth === row.label ? "ok" : "bad"}">Label in the file: ${esc(row.truth)} ${row.truth === row.label ? "✓" : "✕"}</p>` : ""}</div></div>
        ${atk ? `<div class="banner red">Flagged as <b>&nbsp;${esc(row.label)}</b>. ${EXPLAIN[row.label] || ""}</div>` : `<div class="banner green">Looks like ordinary traffic.</div>`}
        <h3 class="kv-h">Input features</h3>
        ${input ? `<div class="kv">${Object.entries(input).map(([k, v]) => `<div title="${esc(k)}">${esc(k)}</div><div title="${esc(v)}">${esc(v)}</div>`).join("")}</div>`
          : `<p class="note">Input values are kept only for the latest run in this tab. Run the analysis again to see them.</p>`}
      </div>`;
    $("#drawer").classList.add("show"); $("#scrim").classList.add("show");
    $("#drawerX").onclick = closeDrawer;
    requestAnimationFrame(() => requestAnimationFrame(() => { const g = $("#gArc"); if (g) g.style.strokeDashoffset = CIRC * (1 - row.conf); }));
  }
  function closeDrawer() { $("#drawer").classList.remove("show"); $("#scrim").classList.remove("show"); }
  $("#scrim").onclick = closeDrawer;

  /* =============== JSON input =============== */
  const jsonErr = (m) => { const e = $("#jsonErr"); e.textContent = m || ""; e.hidden = !m; };
  $("#tmplBtn").onclick = () => {
    const s = C.schema; if (!s) return jsonErr("The input schema is not loaded. Serve the site over http.");
    const rec = Object.fromEntries(s.features.map((f) => [f.name, f.type === "categorical" ? f.categories[0] : 0]));
    $("#jsonIn").value = JSON.stringify([rec], null, 2); jsonErr("");
  };
  $("#tmplEx").onclick = async () => {
    try {
      const t = await (await fetch("../assets/demo_traffic.csv")).text(); const lines = t.trim().split(/\r?\n/), h = lines[0].split(",");
      const pick = [1, 13, 23, 31, 37].map((i) => lines[i]).filter(Boolean).map((l) => { const v = l.split(","); return Object.fromEntries(h.map((k, i) => [k, isNaN(+v[i]) ? v[i] : +v[i]])); });
      $("#jsonIn").value = JSON.stringify(pick, null, 2); jsonErr("");
    } catch (_) { jsonErr("Could not load the example records."); }
  };
  $("#runJson").onclick = () => {
    let recs; try { recs = JSON.parse($("#jsonIn").value || ""); } catch (_) { return jsonErr("The JSON is not valid. It should be a list of objects, one per record."); }
    if (!Array.isArray(recs)) recs = [recs];
    if (!recs.length || typeof recs[0] !== "object") return jsonErr("Add at least one record object.");
    jsonErr(""); C.analyze(recs, `JSON input · ${recs.length} record${recs.length === 1 ? "" : "s"}`);
  };

  /* =============== history: attack rate per run =============== */
  function onHistory(runs) {
    const card = $("#histChartCard"), recent = runs.slice(0, 24).reverse();
    card.hidden = !recent.length; if (!recent.length) return;
    $("#histChartSub").textContent = `Last ${recent.length} run${recent.length === 1 ? "" : "s"}, oldest first`;
    $("#histChart").innerHTML = recent.map((r) => `<div class="rb" title="${esc(r.name)}: ${r.attacks} of ${r.n} records flagged">
      <i class="a" data-h="${r.n ? (r.attacks / r.n) * 100 : 0}"></i><i class="n" data-h="${r.n ? ((r.n - r.attacks) / r.n) * 100 : 0}"></i></div>`).join("");
    requestAnimationFrame(() => requestAnimationFrame(() => $$("#histChart [data-h]").forEach((e) => (e.style.height = e.dataset.h + "%"))));
  }
  function paintCount() {
    const atk = C.history.reduce((a, r) => a + r.attacks, 0), b = $("#navCount");
    if (b) { b.hidden = !atk; b.textContent = atk > 999 ? "999+" : atk; }
  }

  /* =============== models: ranking, radar, uploads, lightbox =============== */
  const METRICS = [["accuracy", "Accuracy"], ["precision", "Precision"], ["recall", "Recall"], ["f1_score", "F1"], ["roc_auc", "ROC-AUC"]];
  let metric = "f1_score", lastModels = null;
  const PAL = ["#0071e3", "#34c759", "#ff9f0a", "#af52de", "#5ac8fa", "#ff2d55", "#8e8e93"];
  function onModels(d, list) {
    lastModels = [d, list];
    const rs = list.filter(([k]) => d[k]).map(([k, name, type]) => ({ key: k, name, type, ...d[k] }));
    if (!rs.length) { $("#modelCompare").innerHTML = ""; return; }
    const sorted = rs.filter((x) => typeof x[metric] === "number").sort((a, b) => b[metric] - a[metric]);
    const lo = sorted.length ? Math.min(...sorted.map((x) => x[metric])) : 0, floor = Math.max(0, Math.floor((lo - 0.05) * 20) / 20);
    const top = sorted[0], label = METRICS.find((m) => m[0] === metric)[1];
    $("#modelCompare").innerHTML = `
      <div class="kpis">
        <div class="kpi"><p>Models evaluated</p><b>${rs.length}</b><span>${rs.filter((x) => x.type === "Deep learning").length} deep learning, ${rs.filter((x) => x.type !== "Deep learning").length} classical</span></div>
        <div class="kpi"><p>Best by ${label}</p><b style="font-size:26px;margin:14px 0 8px">${top ? esc(top.name) : "—"}</b><span>${top ? pct(top[metric], 2) : ""}</span></div>
        <div class="kpi"><p>Best ${label}</p><b>${top ? pct(top[metric], 1) : "—"}</b><span>on KDDTest+</span></div>
        <div class="kpi"><p>Lead over runner-up</p><b>${sorted.length > 1 ? "+" + ((sorted[0][metric] - sorted[1][metric]) * 100).toFixed(2) : "—"}</b><span>${sorted.length > 1 ? "points vs " + esc(sorted[1].name) : ""}</span></div>
      </div>
      <div class="grid2 wide-l">
        <div class="card"><div class="card-h"><h3>Ranking</h3><div class="seg small" id="metricSeg">${METRICS.map(([k, l]) => `<button data-m="${k}" class="${k === metric ? "on" : ""}">${l}</button>`).join("")}</div></div>
          ${sorted.map((x, i) => `<div class="hbar ${i === 0 ? "hl" : ""}"><span>${esc(x.name)}</span><div class="track"><i data-w="${((x[metric] - floor) / (1 - floor)) * 100}"></i></div><b>${pct(x[metric], 2)}</b></div>`).join("")}
          <p class="muted small" style="margin-top:8px">Axis starts at ${pct(floor, 0)} so small differences are visible.</p></div>
        <div class="card"><div class="card-h"><h3>All metrics</h3><span class="muted small">Best F1 highlighted</span></div>${radar(rs)}</div>
      </div>`;
    $$("#metricSeg button").forEach((b) => (b.onclick = () => { metric = b.dataset.m; onModels(...lastModels); }));
    requestAnimationFrame(() => requestAnimationFrame(() => $$("#modelCompare [data-w]").forEach((e) => (e.style.width = e.dataset.w + "%"))));
  }
  function radar(rs) {
    const cx = 160, cy = 150, R = 105, n = METRICS.length;
    const vals = rs.flatMap((x) => METRICS.map(([k]) => x[k]).filter((v) => typeof v === "number"));
    const lo = Math.max(0, Math.floor((Math.min(...vals) - 0.05) * 20) / 20);
    const ang = (i) => -Math.PI / 2 + (i * 2 * Math.PI) / n;
    const pt = (i, v) => { const k = Math.max(0, (v - lo) / (1 - lo)); return [cx + Math.cos(ang(i)) * R * k, cy + Math.sin(ang(i)) * R * k]; };
    const rings = [0.25, 0.5, 0.75, 1].map((f) => `<polygon points="${METRICS.map((_, i) => `${cx + Math.cos(ang(i)) * R * f},${cy + Math.sin(ang(i)) * R * f}`).join(" ")}" fill="none" stroke="var(--line2)"/>`).join("");
    const axes = METRICS.map(([, l], i) => `<line x1="${cx}" y1="${cy}" x2="${cx + Math.cos(ang(i)) * R}" y2="${cy + Math.sin(ang(i)) * R}" stroke="var(--line2)"/>
      <text x="${cx + Math.cos(ang(i)) * (R + 22)}" y="${cy + Math.sin(ang(i)) * (R + 15)}" text-anchor="middle" dominant-baseline="middle" font-size="11.5" font-weight="600" style="fill:var(--fg2)">${l}</text>`).join("");
    const best = [...rs].sort((a, b) => (b.f1_score || 0) - (a.f1_score || 0))[0];
    const polys = rs.map((x, j) => { const isB = x === best, c = PAL[j % PAL.length];
      return `<polygon points="${METRICS.map(([k], i) => pt(i, typeof x[k] === "number" ? x[k] : lo).join(",")).join(" ")}" fill="${c}" fill-opacity="${isB ? 0.2 : 0.05}" stroke="${c}" stroke-width="${isB ? 2.6 : 1.3}"><title>${esc(x.name)}</title></polygon>`; }).join("");
    return `<svg viewBox="0 0 320 300" class="radar">${rings}${axes}${polys}<text x="${cx}" y="${cy + 4}" text-anchor="middle" font-size="10" style="fill:var(--fg3)">${pct(lo, 0)}</text></svg>
      <div class="legend two-col">${rs.map((x, j) => `<div><i style="background:${PAL[j % PAL.length]}"></i><span>${esc(x.name)}${x === best ? " · best F1" : ""}</span><b></b></div>`).join("")}</div>`;
  }
  $("#resIn").onchange = async (e) => {
    let ok = 0;
    for (const f of e.target.files) {
      try { const d = JSON.parse(await f.text()); const key = (d.model || f.name.replace(/^results_|\.json$/g, "")).toLowerCase();
        d._name = { random_forest: "Random Forest", naive_bayes: "Naive Bayes" }[key] || key.toUpperCase().replace(/_/g, "-");
        C.addResult({ random_forest: "rf", naive_bayes: "nb" }[key] || key, d); ok++; }
      catch (_) { toast(`Could not read ${f.name}: not valid JSON`); }
    }
    if (ok) toast(`Added ${ok} result file${ok === 1 ? "" : "s"}`); e.target.value = "";
  };
  document.addEventListener("click", (e) => { const img = e.target.closest("#plots figure img"); if (img) { $("#lbImg").src = img.src; $("#lightbox").classList.add("show"); } });
  $("#lightbox").onclick = () => $("#lightbox").classList.remove("show");

  /* =============== load balancer =============== */
  let lbMode = "seq", lbBusy = false;
  $("#nReq").oninput = (e) => ($("#nVal").textContent = e.target.value);
  $$("#lbMode button").forEach((b) => (b.onclick = () => { lbMode = b.dataset.m; $$("#lbMode button").forEach((x) => x.classList.toggle("on", x === b)); }));
  const repCard = (id, i) => `<div class="rep" data-id="${esc(id)}"><span class="r-ico"><svg viewBox="0 0 24 24"><rect x="3" y="3" width="18" height="7" rx="2"/><rect x="3" y="14" width="18" height="7" rx="2"/><path d="M7 6.5h.01M7 17.5h.01"/></svg></span>
    <div class="r-mid"><b class="mono">${esc(id)}</b><div class="r-meta">api-${i + 1} · <span class="avg">—</span></div><div class="cbar wide"><i style="width:0"></i></div></div><b class="cnt">0</b></div>`;
  function drawWires() {
    const viz = $("#lbviz"), svg = $("#wires"); if (!viz || !viz.offsetParent) return;
    const vr = viz.getBoundingClientRect(), n = $("#lbNode").getBoundingClientRect(), x1 = n.right - vr.left, y1 = n.top + n.height / 2 - vr.top;
    svg.innerHTML = $$("#lbReps .rep").map((r) => { const b = r.getBoundingClientRect(), x2 = b.left - vr.left, y2 = b.top + b.height / 2 - vr.top, mx = (x1 + x2) / 2;
      return `<path d="M${x1} ${y1} C ${mx} ${y1}, ${mx} ${y2}, ${x2} ${y2}"/>`; }).join("");
  }
  addEventListener("resize", drawWires);
  $("#lbBtn").onclick = async () => {
    if (lbBusy) return; const err = $("#lbErr"); err.hidden = true;
    await C.checkApi();
    if (!C.apiLive) { err.textContent = "The API is not reachable, so there are no containers to balance. Start the Docker stack, or set the API URL in Settings."; err.hidden = false; return; }
    lbBusy = true; const btn = $("#lbBtn"), n = +$("#nReq").value; btn.disabled = true; btn.textContent = "Sending…";
    const reps = $("#lbReps"), viz = $("#lbviz"); reps.innerHTML = ""; const counts = {}, lat = {}, order = []; let ok = 0, fail = 0;
    const land = (id, ms) => {
      if (!(id in counts)) { counts[id] = 0; lat[id] = []; order.push(id); reps.insertAdjacentHTML("beforeend", repCard(id, order.length - 1)); drawWires(); }
      const card = reps.querySelector(`.rep[data-id="${CSS.escape(id)}"]`), vr = viz.getBoundingClientRect(), nb = $("#lbNode").getBoundingClientRect(), cb = card.getBoundingClientRect();
      const dot = document.createElement("i"); dot.className = "fly"; viz.appendChild(dot);
      const sx = nb.right - vr.left, sy = nb.top + nb.height / 2 - vr.top, ex = cb.left - vr.left + 18, ey = cb.top + cb.height / 2 - vr.top;
      dot.animate([{ transform: `translate(${sx}px,${sy}px) scale(.6)` }, { transform: `translate(${(sx + ex) / 2}px,${(sy + ey) / 2 - 10}px) scale(1.1)` }, { transform: `translate(${ex}px,${ey}px) scale(.8)`, opacity: 0.2 }],
        { duration: 520, easing: "cubic-bezier(.4,0,.2,1)" }).onfinish = () => {
        dot.remove(); counts[id]++; lat[id].push(ms);
        card.querySelector(".cnt").textContent = counts[id];
        card.querySelector(".avg").textContent = Math.round(lat[id].reduce((a, b) => a + b, 0) / lat[id].length) + " ms avg";
        const mx = Math.max(...Object.values(counts)); $$(".rep", reps).forEach((c) => ($(".cbar i", c).style.width = (counts[c.dataset.id] / mx) * 100 + "%"));
        card.classList.add("bump"); setTimeout(() => card.classList.remove("bump"), 140);
      };
    };
    const one = () => C.timed(`${C.API}/health?r=${Math.random()}`).then(async ({ r, ms }) => { if (!r.ok) throw 0; const h = await r.json(); ok++; land(h.instance || "api", ms); }).catch(() => { fail++; });
    const t0 = performance.now();
    if (lbMode === "par") await Promise.all(Array.from({ length: n }, one));
    else for (let i = 0; i < n; i++) { await one(); await new Promise((r) => setTimeout(r, 90)); }
    const total = performance.now() - t0;
    setTimeout(() => {
      const k = $$("#lbStats .kpi");
      $("b", k[0]).textContent = order.length; $("b", k[1]).textContent = `${ok}/${n}`; $("span", k[1]).textContent = fail ? `${fail} failed` : "no failures";
      $("b", k[2]).textContent = Math.round(ok / (total / 1000)); $("span", k[2]).textContent = `requests per second · ${Math.round(total)} ms total`;
      const vals = Object.values(counts);
      toast(`Load test finished: ${ok} requests across ${order.length} container${order.length === 1 ? "" : "s"}${vals.length > 1 ? `, spread ${Math.max(...vals) - Math.min(...vals)}` : ""}`);
    }, 600);
    btn.disabled = false; btn.textContent = "Send requests"; lbBusy = false;
  };

  /* =============== deployments (GitHub Actions) =============== */
  let gh = null, ghLoading = false;
  const STAGES = [["Source", "Push to main"], ["Test", "pytest on a GitHub runner"], ["Build", "Docker image to GHCR"], ["Deploy", "Oracle Cloud VM"]];
  const stCell = (k, t) => `<span class="st"><span class="dot ${k}"></span>${esc(t)}</span>`;
  function paintDeploy() {
    const repo = C.cfg.repo; $("#repoName").textContent = repo; $("#ghOpen").href = `https://github.com/${repo}/actions`;
    const latest = gh && gh.items && gh.items[0], jobs = (gh && gh.jobs) || null;
    // Stage state comes from the real per-job results of the latest run (test, build-and-push, deploy)
    const jobState = (name) => { const j = jobs && jobs.find((x) => x.name === name); return !j ? "" : j.status !== "completed" ? "run" : j.conclusion === "success" ? "ok" : j.conclusion === "skipped" ? "" : "fail"; };
    const runState = !latest ? "" : latest.status !== "completed" ? "run" : latest.conclusion === "success" ? "ok" : "fail";
    const states = [latest ? "ok" : "", jobState("test"), jobState("build-and-push"), jobState("deploy")];
    // The deploy job passes when no VM is configured, but its real steps are skipped. Do not show that as deployed.
    const depJob = jobs && jobs.find((x) => x.name === "deploy");
    const noVm = !!(depJob && depJob.conclusion === "success" && (depJob.steps || []).some((st) => /Pull the new image/.test(st.name) && st.conclusion === "skipped"));
    if (noVm) states[3] = "";
    if (latest && !jobs) { states[1] = states[2] = states[3] = runState === "ok" ? "ok" : ""; } // job details unavailable: only trust a fully green run
    const failedJob = jobs && jobs.find((x) => x.conclusion === "failure");
    $("#pipeSub").textContent = latest ? "Latest run: " + (latest.head_commit && latest.head_commit.message || latest.display_title || "").split("\n")[0] + (failedJob ? ` · ${failedJob.name} failed` : "") : ghLoading ? "Loading…" : "Waiting for run data";
    $("#pipe").innerHTML = STAGES.map(([b, s], i) => `<div class="stage ${states[i]}"><span class="s-num">${i + 1}</span><b>${b}</b><span>${s}</span></div>`).join('<i class="s-arrow"></i>');
    const hint = noVm ? `<div class="banner" style="margin:0 24px 16px">ℹ︎ <span>Tests and the image build passed. Deployment to the Oracle Cloud VM was skipped because no VM is configured yet (ORACLE_HOST and ORACLE_SSH_KEY secrets). The stack runs with Docker Compose. See deploy/oracle/README.md.</span></div>` : failedJob && failedJob.name === "deploy" ? `<div class="banner" style="margin:0 24px 16px">⚠︎ <span>Tests and the image build passed. The deploy job stopped because the Oracle VM secrets (ORACLE_HOST, ORACLE_USER, ORACLE_SSH_KEY) are not set yet. See deploy/oracle/README.md.</span></div>` : "";
    const box = $("#ghRuns");
    if (!gh) { box.innerHTML = `<div class="empty"><b>Loading runs…</b>Reading GitHub Actions for ${esc(repo)}</div>`; return; }
    if (gh.error) { box.innerHTML = `<div class="empty"><b>Could not load runs</b>${esc(gh.error)}</div>`; return; }
    if (!gh.items.length) { box.innerHTML = `<div class="empty"><b>No workflow runs yet</b>Runs appear after the first push.</div>`; return; }
    box.innerHTML = hint + `<div class="tbl-wrap" style="max-height:none"><table class="tbl"><thead><tr><th>Status</th><th>Commit</th><th>Workflow</th><th>Branch</th><th>Author</th><th>Duration</th><th>Started</th></tr></thead><tbody>
      ${gh.items.map((x) => {
        const s = x.status !== "completed" ? ["warn", cap(x.status)] : x.conclusion === "success" ? ["ok", "Success"] : ["bad", cap(x.conclusion || "failed")];
        const dur = x.run_started_at && x.updated_at && x.status === "completed" ? Math.round((new Date(x.updated_at) - new Date(x.run_started_at)) / 1000) : null;
        const msg = (x.head_commit && x.head_commit.message || x.display_title || "").split("\n")[0];
        return `<tr class="click" data-url="${esc(x.html_url)}"><td>${stCell(s[0], s[1])}</td><td><b style="font-weight:500">${esc(msg)}</b><div class="mono muted">${esc(x.head_sha.slice(0, 7))}</div></td>
          <td>${esc(x.name)}</td><td><span class="tagx">${esc(x.head_branch)}</span></td><td>${esc(x.actor ? x.actor.login : "")}</td>
          <td>${dur !== null ? (dur >= 60 ? Math.floor(dur / 60) + "m " : "") + (dur % 60) + "s" : "—"}</td><td class="muted">${ago(x.run_started_at || x.created_at)}</td></tr>`; }).join("")}</tbody></table></div>`;
    $$("#ghRuns tr[data-url]").forEach((tr) => (tr.onclick = () => window.open(tr.dataset.url, "_blank", "noopener")));
    $("#ghMeta").textContent = gh.at ? "Updated " + ago(gh.at) : "";
  }
  async function loadRuns(force) {
    if (ghLoading || (gh && !force)) return paintDeploy();
    ghLoading = true; gh = null; paintDeploy();
    try {
      const res = await fetch(`https://api.github.com/repos/${C.cfg.repo}/actions/runs?per_page=15`, { headers: { Accept: "application/vnd.github+json" } });
      if (res.status === 404) throw new Error("Repository not found. If it is private, its runs cannot be read without a token.");
      if (res.status === 403) throw new Error("GitHub rate limit reached. Try again in a few minutes.");
      if (!res.ok) throw new Error("GitHub returned HTTP " + res.status);
      gh = { items: (await res.json()).workflow_runs || [], at: Date.now() };
      try { // per-job results of the latest run, for the pipeline diagram
        if (gh.items[0]) { const jr = await fetch(`https://api.github.com/repos/${C.cfg.repo}/actions/runs/${gh.items[0].id}/jobs`, { headers: { Accept: "application/vnd.github+json" } }); if (jr.ok) gh.jobs = (await jr.json()).jobs; }
      } catch (_) { /* the diagram falls back to the overall run result */ }
    } catch (e) { gh = { error: e.message || "Network error" }; }
    ghLoading = false; paintDeploy();
  }
  $("#ghRefresh").onclick = () => loadRuns(true);

  /* =============== monitoring =============== */
  function refreshMonitoring() {
    if (!$("#v-monitor").classList.contains("on")) return;
    const L = C.latency, ms = L.map((x) => x.ms).sort((a, b) => a - b), q = (p) => (ms.length ? Math.round(ms[Math.min(ms.length - 1, Math.floor(p * ms.length))]) : 0);
    $("#monK").innerHTML = `
      <div class="kpi"><p>Median response</p><b>${ms.length ? q(0.5) + " ms" : "—"}</b><span>p50 of health checks</span></div>
      <div class="kpi"><p>p95 response</p><b class="${q(0.95) > 500 ? "bad" : ""}">${ms.length ? q(0.95) + " ms" : "—"}</b><span>slowest 5% of checks</span></div>
      <div class="kpi"><p>Checks</p><b>${fmtN(L.length)}</b><span>every 5 seconds while open</span></div>
      <div class="kpi"><p>Containers seen</p><b>${Object.keys(C.polled).length}</b><span>across all checks</span></div>`;
    $("#monSub").textContent = L.length ? `Last ${L.length} checks, in milliseconds` : "";
    $("#monChart").innerHTML = L.length > 1 ? lineChart(L) : `<div class="empty"><b>${C.apiLive ? "Collecting data" : "API not reachable"}</b>${C.apiLive ? "A point is added every 5 seconds." : "Start the Docker stack, or set the API URL in Settings. Points appear once health checks succeed."}</div>`;
    const reps = Object.entries(C.polled).sort((a, b) => b[1] - a[1]), mx = Math.max(1, ...reps.map((r) => r[1]));
    $("#monReps").innerHTML = reps.length ? reps.map(([i, c]) => `<div class="hbar"><span class="mono">${esc(i)}</span><div class="track"><i style="width:${(c / mx) * 100}%"></i></div><b>${c}</b></div>`).join("")
      : `<div class="empty"><b>No checks yet</b>Containers appear as they answer.</div>`;
  }
  function lineChart(L) {
    const W = 1000, H = 200, v = L.map((x) => x.ms), max = Math.max(...v) * 1.2 || 1;
    const pts = v.map((y, i) => [(i / (v.length - 1)) * W, H - (y / max) * H]);
    let d = `M${pts[0][0]} ${pts[0][1]}`; for (let i = 1; i < pts.length; i++) { const [x0, y0] = pts[i - 1], [x1, y1] = pts[i], mx = (x0 + x1) / 2; d += ` C ${mx} ${y0}, ${mx} ${y1}, ${x1} ${y1}`; }
    const grid = [0.25, 0.5, 0.75].map((f) => `<line x1="0" x2="${W}" y1="${H * f}" y2="${H * f}" stroke="var(--line2)" vector-effect="non-scaling-stroke"/>`).join("");
    return `<svg class="linechart" viewBox="0 0 ${W} ${H}" preserveAspectRatio="none">${grid}<path class="area" d="${d} L ${W} ${H} L 0 ${H} Z"/><path class="line" d="${d}" vector-effect="non-scaling-stroke"/></svg>
      <div class="lc-foot"><span>${Math.max(1, Math.round((Date.now() - L[0].t) / 60000))} min ago</span><span>latest ${Math.round(v[v.length - 1])} ms · max ${Math.round(Math.max(...v))} ms</span><span>now</span></div>`;
  }
  function probeStack() {
    const cfg = C.cfg;
    $("#promLink").href = cfg.prometheus; $("#grafLink").href = cfg.grafana;
    const items = [["Prometheus", cfg.prometheus], ["Grafana", cfg.grafana]];
    $("#stackList").innerHTML = items.map(([n, u], i) => `<div class="srow" id="ms${i}"><span class="dot"></span><div><p>${n}</p><span>${esc(u)}</span></div><span class="muted small">Checking…</span></div>`).join("");
    items.forEach(([, u], i) => {
      const done = (ok) => { const r = $("#ms" + i); if (!r) return; $(".dot", r).className = "dot " + (ok ? "ok" : "bad"); r.lastElementChild.textContent = ok ? "Reachable" : "Not running"; };
      const ctrl = new AbortController(); setTimeout(() => ctrl.abort(), 4000);
      fetch(u, { mode: "no-cors", cache: "no-store", signal: ctrl.signal }).then(() => done(true)).catch(() => done(false));
    });
  }
  setInterval(refreshMonitoring, 5000);

  /* =============== settings =============== */
  function paintSettings() {
    const f = $("#cfgForm"); ["api", "results", "repo", "grafana", "prometheus"].forEach((k) => (f.elements[k].value = C.cfg[k] || ""));
    $$("#themeSeg button").forEach((b) => b.classList.toggle("on", b.dataset.t === document.documentElement.dataset.theme));
  }
  $("#cfgForm").onsubmit = (e) => {
    e.preventDefault(); const f = e.target, D = C.DEFAULTS;
    C.setCfg({ api: f.elements.api.value.trim() || D.api, results: f.elements.results.value.trim(), repo: f.elements.repo.value.trim() || D.repo,
      grafana: f.elements.grafana.value.trim() || D.grafana, prometheus: f.elements.prometheus.value.trim() || D.prometheus });
    gh = null; toast("Settings saved");
  };
  $("#cfgReset").onclick = () => { C.setCfg({}); gh = null; paintSettings(); toast("Settings reset to defaults"); };
  $$("#themeSeg button").forEach((b) => (b.onclick = () => {
    const go = () => { document.documentElement.dataset.theme = b.dataset.t; localStorage.setItem("theme", b.dataset.t); paintSettings(); };
    document.startViewTransition ? document.startViewTransition(go) : go();
  }));

  /* =============== command palette =============== */
  const PAGES = [["overview", "Overview"], ["how", "How it works"], ["analyze", "Analyze traffic"], ["history", "History"], ["lb", "Load balancer"], ["deploy", "Deployments"],
    ["system", "System status"], ["models", "Models"], ["monitor", "Monitoring"], ["settings", "Settings"]];
  const CMDS = () => [
    ...PAGES.map(([id, t]) => ({ t, k: "Page", go: () => (location.hash = id) })),
    { t: "Run the sample traffic", k: "Action", go: () => { location.hash = "analyze"; setTimeout(() => $("#sample").click(), 50); } },
    { t: "Run a load test", k: "Action", go: () => (location.hash = "lb") },
    { t: "Refresh API status", k: "Action", go: () => { C.checkApi(); toast("Checking the API"); } },
    { t: "Switch light / dark", k: "Action", go: () => $("#themeBtn").click() },
    { t: "Open Grafana", k: "Link", go: () => window.open(C.cfg.grafana, "_blank", "noopener") },
    { t: "Open GitHub Actions", k: "Link", go: () => window.open(`https://github.com/${C.cfg.repo}/actions`, "_blank", "noopener") },
    { t: "Back to the website", k: "Link", go: () => (location.href = "../index.html") },
  ];
  let sel = 0, shown = [];
  const pal = $("#palette"), palIn = $("#palIn");
  function openPalette() { pal.classList.add("show"); palIn.value = ""; filterPal(); setTimeout(() => palIn.focus(), 30); }
  function closePalette() { pal.classList.remove("show"); }
  function filterPal() { const q = palIn.value.toLowerCase(); shown = CMDS().filter((c) => c.t.toLowerCase().includes(q)); sel = 0; paintPal(); }
  function paintPal() {
    $("#palList").innerHTML = shown.map((c, i) => `<li class="${i === sel ? "sel" : ""}" data-i="${i}">${esc(c.t)}<small>${c.k}</small></li>`).join("") || `<li class="muted">No matches</li>`;
    $$("#palList li[data-i]").forEach((li) => { li.onclick = () => { closePalette(); shown[+li.dataset.i].go(); }; li.onmouseenter = () => { sel = +li.dataset.i; $$("#palList li").forEach((x, j) => x.classList.toggle("sel", j === sel)); }; });
  }
  $("#openPalette").onclick = openPalette;
  $(".pal-scrim").onclick = closePalette;
  palIn.oninput = filterPal;
  palIn.onkeydown = (e) => {
    if (e.key === "ArrowDown") { sel = Math.min(shown.length - 1, sel + 1); paintPal(); e.preventDefault(); }
    if (e.key === "ArrowUp") { sel = Math.max(0, sel - 1); paintPal(); e.preventDefault(); }
    if (e.key === "Enter" && shown[sel]) { closePalette(); shown[sel].go(); }
  };
  $("#kbd").textContent = /Mac|iPhone|iPad/.test(navigator.platform) ? "⌘K" : "Ctrl K";
  document.addEventListener("keydown", (e) => {
    if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") { e.preventDefault(); pal.classList.contains("show") ? closePalette() : openPalette(); }
    if (e.key === "Escape") { closePalette(); closeDrawer(); $("#lightbox").classList.remove("show"); }
  });

  /* =============== hooks called by app.js =============== */
  window.CIDS_EXT = {
    openRecord, onHistory, onModels,
    onRun() { paintCount(); },
    onView(v) {
      closeDrawer(); paintCount();
      if (v === "lb") setTimeout(drawWires, 50);
      if (v === "deploy") loadRuns(false);
      if (v === "monitor") { refreshMonitoring(); probeStack(); }
      if (v === "settings") paintSettings();
    },
  };
  paintCount();
})();
