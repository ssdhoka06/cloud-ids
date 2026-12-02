/* Page behaviour. Content comes from data.js. */
(function () {
  const S = window.SITE;
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const esc = (v) => String(v).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const STATUS = { done: "Done", progress: "In progress", template: "Coming soon" };

  /* ---------- theme ---------- */
  $("#themeBtn").addEventListener("click", () => {
    const root = document.documentElement, next = root.dataset.theme === "dark" ? "light" : "dark";
    const go = () => { root.dataset.theme = next; localStorage.setItem("theme", next); window.setGlowTheme && window.setGlowTheme(next); };
    document.startViewTransition ? document.startViewTransition(go) : go();
  });

  /* ---------- phone menu ---------- */
  const menuBtn = $("#menuBtn"), navEl = $("#nav");
  const setMenu = (open) => { navEl.classList.toggle("open", open); menuBtn.setAttribute("aria-expanded", String(open)); };
  menuBtn.addEventListener("click", () => setMenu(!navEl.classList.contains("open")));
  navEl.addEventListener("click", (e) => { if (e.target.closest("a")) setMenu(false); });
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") setMenu(false); });
  document.addEventListener("click", (e) => { if (!e.target.closest("#nav, #menuBtn")) setMenu(false); });

  /* ---------- nav: active section ---------- */
  const links = $$("#nav a");
  const spy = new IntersectionObserver((es) => es.forEach((e) => {
    if (e.isIntersecting) links.forEach((a) => a.classList.toggle("on", a.hash === "#" + e.target.id));
  }), { rootMargin: "-40% 0px -55% 0px" });
  $$("main > section").forEach((s) => spy.observe(s));

  /* ---------- works (shelves) ---------- */
  function screenHTML(w) {
    if (w.status === "template" || !w.screen) return `<div class="stat"><canvas data-static></canvas><b>NO SIGNAL</b></div>`;
    if (w.screen.img) return `<img src="${esc(w.screen.img)}" alt="${esc(w.title)} result" loading="lazy" onerror="this.replaceWith(Object.assign(document.createElement('div'),{className:'big',innerHTML:'<b>✓</b><span>RESULT PENDING</span>'}))">`;
    return `<div class="big"><b>${esc(w.screen.big)}</b><span>${esc(w.screen.label || "")}</span></div>`;
  }
  $("#worksList").innerHTML = S.works.map((w, i) => `
    <article class="work ${i % 2 ? "flip" : ""}" id="w-${w.id}">
      <div class="stage reveal" style="--halo:${w.halo || "rgba(25,255,122,.2)"}">
        <div class="unit">
          <div class="monitor ${i % 3 === 1 ? "dark" : ""}">
            <div class="scr">${screenHTML(w)}</div>
            <div class="chin"><span>CLOUD·IDS</span><i class="${w.status === "template" ? "off" : ""}"></i></div>
          </div>
          <div class="shelf"></div>
          <div class="shelf-glass"></div>
        </div>
      </div>
      <div class="info reveal" style="--d:.1s">
        <h3 class="wt">${esc(w.title)}</h3>
        <div class="meta"><span>${esc(w.owner)}</span><span class="dot"></span><span>${esc(w.kind)}</span><span class="pill ${w.status}">${STATUS[w.status]}</span></div>
        <p class="d">${esc(w.text)}</p>
        ${w.kpis.length ? `<div class="kpis">${w.kpis.map(([k, v]) => `<div>${esc(k)}<b>${esc(v)}</b></div>`).join("")}</div>`
          : `<div class="slotnote">Slot ready. When this is finished, set <code>status: "done"</code> and add results in <code>js/data.js</code>.</div>`}
        <div class="actions">
          ${w.status === "template" ? `<span class="muted" style="font-size:13px">Breakdown coming soon</span>` : `<button class="btn ghost" data-open="${w.id}">See breakdown <span class="arr">→</span></button>`}
          <a class="btn solid" href="#${i + 1 < S.works.length ? "w-" + S.works[i + 1].id : "demo"}">${i + 1 < S.works.length ? "Next" : "Try the live demo"} <span class="arr">→</span></a>
        </div>
      </div>
    </article>`).join("");

  // animated static for NO SIGNAL screens
  const statics = $$("canvas[data-static]");
  statics.forEach((c) => { c.width = 160; c.height = 120; });
  let tick = 0;
  (function noise() {
    if (tick++ % 3 === 0) statics.forEach((c) => {
      const r = c.getBoundingClientRect(); if (r.bottom < 0 || r.top > innerHeight) return;
      const x = c.getContext("2d"), img = x.createImageData(160, 120), d = img.data;
      for (let i = 0; i < d.length; i += 4) { const v = Math.random() * 200; d[i] = v * 0.3; d[i + 1] = v; d[i + 2] = v * 0.5; d[i + 3] = 255; }
      x.putImageData(img, 0, 0);
    });
    requestAnimationFrame(noise);
  })();

  // breakdown dialog
  const dlg = $("#dlg");
  document.addEventListener("click", (e) => {
    const b = e.target.closest("[data-open]"); if (!b) return;
    const w = S.works.find((x) => x.id === b.dataset.open);
    $("#dlgBody").innerHTML = `
      <span class="pill ${w.status}">${STATUS[w.status]}</span>
      <h3>${esc(w.title)}</h3><p>${esc(w.text)}</p>
      <p class="muted" style="margin-top:10px;font-size:13px">${esc(w.owner)} · ${esc(w.kind)}</p>
      ${w.kpis.length ? `<div class="kpis">${w.kpis.map(([k, v]) => `<div>${esc(k)}<b>${esc(v)}</b></div>`).join("")}</div>` : ""}
      ${w.images.length ? `<div class="imgs">${w.images.map((s) => `<img src="${esc(s)}" alt="" loading="lazy" onerror="this.remove()">`).join("")}</div>` : ""}
      ${w.links.length ? `<div class="links">${w.links.map(([t, u]) => `<a class="btn ghost" href="${esc(u)}" target="_blank" rel="noopener">${esc(t)} <span class="arr">↗</span></a>`).join("")}</div>` : ""}`;
    dlg.showModal();
  });
  $("#dlgX").addEventListener("click", () => dlg.close());
  dlg.addEventListener("click", (e) => { if (e.target === dlg) dlg.close(); });

  /* ---------- results ---------- */
  let results = { ...S.fallbackResults }, metric = "accuracy", live = false;
  const fmt = (v) => (v * 100).toFixed(1) + "%";
  function drawBars() {
    const vals = S.models.map((m) => results[m.key]?.[metric]).filter((v) => v != null);
    const best = Math.max(...vals), lo = 0.4; // axis from 40% so differences are visible
    $("#bars").innerHTML = S.models.map((m) => {
      const v = results[m.key]?.[metric];
      if (v == null) return `<div class="bar pending"><div class="nm">${m.label}<small>${m.kind === "deep" ? "deep learning" : "classical"}</small></div><div class="track"></div><div class="v muted">soon</div></div>`;
      const w = Math.max(2, ((v - lo) / (1 - lo)) * 100);
      return `<div class="bar ${v === best ? "best" : ""}"><div class="nm">${m.label}<small>${m.kind === "deep" ? "deep learning" : "classical"}</small></div>
        <div class="track glass"><div class="fill ${m.kind === "deep" ? "" : "cl"}" data-w="${w.toFixed(1)}"></div></div><div class="v">${fmt(v)}</div></div>`;
    }).join("");
    requestAnimationFrame(() => requestAnimationFrame(() => $$(".fill").forEach((f) => (f.style.width = f.dataset.w + "%"))));
    window.applyGlass && window.applyGlass();
    const bestModel = S.models.find((m) => results[m.key]?.accuracy === Math.max(...S.models.map((x) => results[x.key]?.accuracy ?? 0)));
    if (bestModel) { $("#bestN").textContent = fmt(results[bestModel.key].accuracy); $("#bestS").textContent = `${bestModel.label} accuracy on unseen attacks`; }
    $("#resultsSource").textContent = live ? "Live values from results/results_*.json · scale starts at 40%"
      : "CNN-LSTM and LSTM appear automatically once their results files exist · scale starts at 40%";
  }
  const seg = $("#seg"), pill = $("#segPill");
  function movePill() { const b = $("button.on", seg); pill.style.width = b.offsetWidth + "px"; pill.style.transform = `translateX(${b.offsetLeft - 4}px)`; }
  seg.addEventListener("click", (e) => {
    const b = e.target.closest("button"); if (!b) return;
    $$("button", seg).forEach((x) => x.classList.toggle("on", x === b)); metric = b.dataset.m; movePill(); drawBars();
  });
  addEventListener("load", movePill); addEventListener("resize", movePill);
  let barsShown = false;
  new IntersectionObserver(([e]) => { if (e.isIntersecting && !barsShown) { barsShown = true; drawBars(); } }, { threshold: 0.3 }).observe($("#bars"));
  (async () => {
    for (const m of S.models) for (const base of ["../results/", "/results/"]) {
      try { const r = await fetch(`${base}results_${m.key}.json`, { cache: "no-store" }); if (r.ok) { results[m.key] = await r.json(); live = true; break; } } catch (_) {}
    }
    if (barsShown) drawBars();
  })();

  /* ---------- demo ---------- */
  const status = $("#apiStatus"), out = $("#out");
  let apiUp = false;
  fetch(`${S.apiBase}/health`, { cache: "no-store" }).then((r) => r.json()).then((j) => {
    apiUp = true; status.textContent = `Live · ${j.model || "model"} · ${j.instance || ""}`; status.className = "status live";
  }).catch(() => { status.textContent = "Simulation"; status.className = "status sim"; });

  function simulate(text) {
    const n = Math.max(1, text.trim().split(/\r?\n/).length - 1);
    const preds = Array.from({ length: Math.min(n, 80) }, (_, i) => {
      const r = Math.random(), label = r < 0.45 ? "normal" : r < 0.72 ? "dos" : r < 0.86 ? "probe" : r < 0.97 ? "r2l" : "u2r";
      return { row: i, label, confidence: 0.7 + Math.random() * 0.29, is_attack: label !== "normal" };
    });
    return { instance: "browser", model: "simulation", count: preds.length, attacks: preds.filter((p) => p.is_attack).length, predictions: preds, sim: true };
  }
  async function run(file) {
    out.innerHTML = `<p class="muted">Analysing ${esc(file.name)}…</p>`;
    let data;
    try {
      if (!apiUp) throw 0;
      const fd = new FormData(); fd.append("file", file, file.name);
      const r = await fetch(`${S.apiBase}/predict`, { method: "POST", body: fd }); if (!r.ok) throw 0;
      data = await r.json();
    } catch (_) { data = simulate(await file.text()); }
    const rate = data.count ? Math.round((data.attacks / data.count) * 100) : 0;
    out.innerHTML = `<div class="sum"><div>Records<b>${data.count}</b></div><div>Attacks<b class="atk">${data.attacks}</b></div><div>Attack rate<b>${rate}%</b></div><div>Served by<b style="font-size:20px;margin-top:10px">${esc(data.instance)}</b></div></div>
      ${data.predictions.map((p, i) => `<div class="prow" style="animation-delay:${Math.min(i, 30) * 22}ms"><span class="muted">#${p.row}</span>
        <span class="lab ${p.is_attack ? "atk" : ""}">${esc(String(p.label).toUpperCase())}</span><span class="conf"><i style="width:${(p.confidence * 100).toFixed(0)}%"></i></span><span>${(p.confidence * 100).toFixed(0)}%</span></div>`).join("")}
      ${data.sim ? `<p class="note">The API is offline, so these labels are simulated. Start the stack with docker compose to see real predictions.</p>` : ""}`;
  }
  $("#sample").addEventListener("click", async () => {
    try { const r = await fetch("assets/demo_traffic.csv"); if (!r.ok) throw 0; run(new File([await r.text()], "demo_traffic.csv", { type: "text/csv" })); }
    catch (_) { run(new File(["h\n" + "x\n".repeat(40)], "demo_traffic.csv")); }
  });
  $("#pick").addEventListener("click", () => $("#file").click());
  $("#file").addEventListener("change", (e) => e.target.files[0] && run(e.target.files[0]));
  const drop = $("#drop");
  ["dragenter", "dragover"].forEach((t) => drop.addEventListener(t, (e) => { e.preventDefault(); drop.classList.add("over"); }));
  ["dragleave", "drop"].forEach((t) => drop.addEventListener(t, (e) => { e.preventDefault(); drop.classList.remove("over"); }));
  drop.addEventListener("drop", (e) => e.dataTransfer.files[0] && run(e.dataTransfer.files[0]));

  /* ---------- team, flow, contact ---------- */
  $("#team").innerHTML = S.team.map((m, i) => `
    <article class="member glass-card reveal" style="--d:${i * 0.08}s">
      <div class="av">${esc(m.initials)}</div><h3>${esc(m.name)}</h3><p class="r">${esc(m.role)}</p>
      <ul>${m.focus.map((f) => `<li>${esc(f)}</li>`).join("")}</ul></article>`).join("");
  $("#flow").innerHTML = S.pipeline.map((p) => `<li><span>${esc(p)}</span></li>`).join("");
  $("#mailText").textContent = S.email; $("#gh").href = S.github; $("#year").textContent = new Date().getFullYear();
  $("#mail").addEventListener("click", async () => {
    try { await navigator.clipboard.writeText(S.email); } catch (_) {}
    const b = $("#mail"); b.classList.add("copied"); $("#mailHint").textContent = "Copied!";
    setTimeout(() => { b.classList.remove("copied"); $("#mailHint").textContent = "Copy"; }, 1800);
  });

  /* ---------- reveal on scroll ---------- */
  const io = new IntersectionObserver((es) => es.forEach((e) => { if (e.isIntersecting) { e.target.classList.add("in"); io.unobserve(e.target); } }), { threshold: 0.15, rootMargin: "0px 0px -8% 0px" });
  $$(".reveal").forEach((n) => io.observe(n));
  // screenshot helpers: ?shot shows everything, ?y=1200 jumps to a scroll position
  const qs = new URLSearchParams(location.search);
  if (qs.has("shot")) $$(".reveal").forEach((n) => n.classList.add("in"));
  if (qs.has("menu")) setMenu(true);
  if (qs.has("only")) { // ?only=works,results renders just those sections
    const keep = qs.get("only").split(",");
    $$("main > section").forEach((s) => { if (!keep.includes(s.id)) s.style.display = "none"; });
    if (!keep.includes("home")) $$("main > section")[0].style.display = "none";
    drawBars();
  }
})();
