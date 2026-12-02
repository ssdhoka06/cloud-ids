/* Liquid glass refraction.
   Inspired by Apple's Liquid Glass and dashersw/liquid-glass-js (MIT). Instead of a page snapshot,
   it uses an SVG displacement map applied with backdrop-filter, so it refracts live content
   (the animated glow and TV) underneath. Supported in Chromium browsers; other browsers keep
   the plain frosted blur from the CSS. */
(function () {
  const defs = document.getElementById("glassDefs");
  const NS = "http://www.w3.org/2000/svg";
  const probe = document.createElement("div");
  probe.style.backdropFilter = "url(#x)";
  const supported = !!probe.style.backdropFilter && /Chrome|Edg/.test(navigator.userAgent) && !/Firefox/.test(navigator.userAgent);
  if (!supported) return;

  // Builds a normal map: pixels near the rounded edge push the backdrop inwards, like a lens rim.
  function makeMap(w, h, r, band) {
    const c = document.createElement("canvas"); c.width = w; c.height = h;
    const ctx = c.getContext("2d"), img = ctx.createImageData(w, h), d = img.data;
    for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
      // signed distance to a rounded rectangle
      const qx = Math.abs(x + 0.5 - w / 2) - (w / 2 - r), qy = Math.abs(y + 0.5 - h / 2) - (h / 2 - r);
      const ox = Math.max(qx, 0), oy = Math.max(qy, 0);
      const dist = Math.min(Math.max(qx, qy), 0) + Math.hypot(ox, oy) - r; // < 0 inside
      let nx = 0, ny = 0;
      const t = -dist;
      if (t >= 0 && t < band) {
        // direction of the edge normal
        let gx = 0, gy = 0;
        if (qx > 0 || qy > 0) { const L = Math.hypot(ox, oy) || 1; gx = ox / L; gy = oy / L; }
        else if (qx > qy) gx = 1; else gy = 1;
        gx *= Math.sign(x + 0.5 - w / 2); gy *= Math.sign(y + 0.5 - h / 2);
        const k = Math.pow(1 - t / band, 2);
        nx = gx * k; ny = gy * k;
      }
      const i = (y * w + x) * 4;
      d[i] = 128 + nx * 127; d[i + 1] = 128 + ny * 127; d[i + 2] = 128; d[i + 3] = 255;
    }
    ctx.putImageData(img, 0, 0);
    return c.toDataURL();
  }

  let n = 0;
  function apply(el) {
    const rect = el.getBoundingClientRect();
    const w = Math.max(8, Math.round(rect.width)), h = Math.max(8, Math.round(rect.height));
    if (el._lg && el._lg.w === w && el._lg.h === h) return;
    const r = Math.min(parseFloat(getComputedStyle(el).borderTopLeftRadius) || 0, w / 2, h / 2);
    const id = el._lg ? el._lg.id : "lg" + n++;
    let f = document.getElementById(id);
    if (!f) { f = document.createElementNS(NS, "filter"); f.id = id; defs.appendChild(f); }
    f.setAttribute("x", "0"); f.setAttribute("y", "0"); f.setAttribute("width", w); f.setAttribute("height", h);
    f.setAttribute("filterUnits", "userSpaceOnUse"); f.setAttribute("color-interpolation-filters", "sRGB");
    const band = Math.min(18, Math.min(w, h) / 2.5);
    f.innerHTML = `<feImage href="${makeMap(w, h, r, band)}" x="0" y="0" width="${w}" height="${h}" result="m" preserveAspectRatio="none"/>
      <feDisplacementMap in="SourceGraphic" in2="m" scale="${-Math.min(28, band * 1.6)}" xChannelSelector="R" yChannelSelector="G"/>`;
    el.style.backdropFilter = `url(#${id}) blur(5px) saturate(180%)`;
    el.style.webkitBackdropFilter = el.style.backdropFilter;
    el._lg = { id, w, h };
  }
  window.applyGlass = () => document.querySelectorAll(".glass").forEach(apply);
  addEventListener("load", window.applyGlass);
  let t; addEventListener("resize", () => { clearTimeout(t); t = setTimeout(window.applyGlass, 150); });
})();
