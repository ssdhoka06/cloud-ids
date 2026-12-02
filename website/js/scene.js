/* Hero scene: shader glow behind the TV, ASCII logo on the CRT, power button, scroll effect. */
(function () {
  const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;

  /* ---------- shared logo: a cloud with a shield cut out ---------- */
  window.drawCloudLogo = function (ctx, w, h, opts = {}) {
    const s = Math.min(w, h) * (opts.scale || 0.82), cx = w / 2, cy = h / 2 + s * 0.04;
    ctx.save(); ctx.fillStyle = opts.color || "#fff";
    ctx.beginPath();
    const blob = (x, y, r) => { ctx.moveTo(cx + x * s + r * s, cy + y * s); ctx.arc(cx + x * s, cy + y * s, r * s, 0, Math.PI * 2); };
    blob(-0.24, 0.06, 0.20); blob(0.02, -0.08, 0.27); blob(0.27, 0.07, 0.19);
    ctx.fill();
    ctx.beginPath(); ctx.roundRect(cx - 0.42 * s, cy + 0.02 * s, 0.86 * s, 0.24 * s, 0.12 * s); ctx.fill();
    if (opts.shield !== false) {
      ctx.globalCompositeOperation = "destination-out";
      const sw = 0.24 * s, sh = 0.29 * s, sx = cx + 0.01 * s, sy = cy - 0.08 * s;
      ctx.beginPath();
      ctx.moveTo(sx, sy - sh / 2);
      ctx.quadraticCurveTo(sx + sw * 0.25, sy - sh * 0.36, sx + sw / 2, sy - sh * 0.38);
      ctx.lineTo(sx + sw / 2, sy + sh * 0.02);
      ctx.quadraticCurveTo(sx + sw * 0.45, sy + sh * 0.34, sx, sy + sh / 2);
      ctx.quadraticCurveTo(sx - sw * 0.45, sy + sh * 0.34, sx - sw / 2, sy + sh * 0.02);
      ctx.lineTo(sx - sw / 2, sy - sh * 0.38);
      ctx.quadraticCurveTo(sx - sw * 0.25, sy - sh * 0.36, sx, sy - sh / 2);
      ctx.fill();
      // tick inside the shield (drawn back in)
      ctx.globalCompositeOperation = "source-over";
      ctx.lineWidth = s * 0.035; ctx.lineCap = "round"; ctx.lineJoin = "round"; ctx.strokeStyle = opts.color || "#fff";
      ctx.beginPath(); ctx.moveTo(sx - sw * 0.2, sy + sh * 0.0); ctx.lineTo(sx - sw * 0.03, sy + sh * 0.16); ctx.lineTo(sx + sw * 0.24, sy - sh * 0.14); ctx.stroke();
    }
    ctx.restore();
  };

  /* ---------- glow: animated shader gradient behind the hero ---------- */
  (function glow() {
    const c = document.getElementById("glow");
    const gl = c.getContext("webgl", { premultipliedAlpha: false, antialias: false });
    if (!gl) { c.style.background = "radial-gradient(45% 55% at 50% 52%, #0b6b45, transparent 70%)"; return; }
    const vs = "attribute vec2 p;void main(){gl_Position=vec4(p,0.,1.);}";
    const fs = `precision highp float;
      uniform vec2 R; uniform float T; uniform vec3 C1, C2, BG; uniform float K;
      // simplex-ish smooth noise
      vec3 h3(vec3 p){p=vec3(dot(p,vec3(127.1,311.7,74.7)),dot(p,vec3(269.5,183.3,246.1)),dot(p,vec3(113.5,271.9,124.6)));return -1.+2.*fract(sin(p)*43758.5453);}
      float n3(vec3 p){vec3 i=floor(p),f=fract(p),u=f*f*(3.-2.*f);
        return mix(mix(mix(dot(h3(i),f),dot(h3(i+vec3(1,0,0)),f-vec3(1,0,0)),u.x),mix(dot(h3(i+vec3(0,1,0)),f-vec3(0,1,0)),dot(h3(i+vec3(1,1,0)),f-vec3(1,1,0)),u.x),u.y),
                   mix(mix(dot(h3(i+vec3(0,0,1)),f-vec3(0,0,1)),dot(h3(i+vec3(1,0,1)),f-vec3(1,0,1)),u.x),mix(dot(h3(i+vec3(0,1,1)),f-vec3(0,1,1)),dot(h3(i+vec3(1,1,1)),f-vec3(1,1,1)),u.x),u.y),u.z);}
      void main(){
        vec2 uv=gl_FragCoord.xy/R; vec2 p=(gl_FragCoord.xy-.5*R)/R.y;
        p.y+=.06;                                   // centre the glow on the TV
        float t=T*.12;
        // soft flowing waves (shader-gradient style)
        float w=n3(vec3(p*1.6,t))*.5+n3(vec3(p*3.2+4.,t*1.3))*.25;
        float r=length(p*vec2(.82,1.0))+w*.16;
        float core=smoothstep(.62,.0,r);             // main radial glow
        float band=smoothstep(.2,.9,n3(vec3(p*2.2-vec2(0.,t),t*.6))*.5+.5)*core;
        vec3 col=mix(BG,C1,core*.95);
        col=mix(col,C2,band*.55*K);
        col+=C2*pow(core,3.)*.35*K;
        // dither to avoid banding
        col+= (fract(sin(dot(gl_FragCoord.xy,vec2(12.9898,78.233)))*43758.5453)-.5)/255.;
        gl_FragColor=vec4(col,1.);
      }`;
    const sh = (t, s) => { const o = gl.createShader(t); gl.shaderSource(o, s); gl.compileShader(o); return o; };
    const pr = gl.createProgram(); gl.attachShader(pr, sh(gl.VERTEX_SHADER, vs)); gl.attachShader(pr, sh(gl.FRAGMENT_SHADER, fs)); gl.linkProgram(pr); gl.useProgram(pr);
    gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
    const a = gl.getAttribLocation(pr, "p"); gl.enableVertexAttribArray(a); gl.vertexAttribPointer(a, 2, gl.FLOAT, false, 0, 0);
    const U = (n) => gl.getUniformLocation(pr, n);
    const PAL = {
      dark:  { BG: [0, 0, 0], C1: [0.02, 0.36, 0.22], C2: [0.10, 0.85, 0.52], K: 1.0 },
      light: { BG: [0.961, 0.961, 0.969], C1: [0.80, 0.72, 1.00], C2: [1.00, 0.55, 0.82], K: 1.0 },  // lavender core, pink waves
    };
    let pal = PAL.dark, visible = true;
    window.setGlowTheme = (t) => { pal = PAL[t] || PAL.dark; };
    window.setGlowTheme(document.documentElement.dataset.theme);
    const size = () => { const d = Math.min(devicePixelRatio || 1, 1.5) * 0.6; c.width = c.clientWidth * d; c.height = c.clientHeight * d; gl.viewport(0, 0, c.width, c.height); };
    addEventListener("resize", size); size();
    new IntersectionObserver(([e]) => (visible = e.isIntersecting)).observe(c);
    const t0 = performance.now();
    (function draw(now) {
      if (visible) {
        gl.uniform2f(U("R"), c.width, c.height); gl.uniform1f(U("T"), reduce ? 0 : (now - t0) / 1000);
        gl.uniform3fv(U("BG"), pal.BG); gl.uniform3fv(U("C1"), pal.C1); gl.uniform3fv(U("C2"), pal.C2); gl.uniform1f(U("K"), pal.K);
        gl.drawArrays(gl.TRIANGLES, 0, 3);
      }
      requestAnimationFrame(draw);
    })(t0);
  })();

  /* ---------- ASCII logo on the CRT ---------- */
  const screen = document.getElementById("screen");
  const cv = document.getElementById("ascii"), ctx = cv.getContext("2d");
  const COLS = 46, ROWS = 26;
  let grid = [], on = true, bootAt = performance.now(), visible = true;

  function buildGrid() {
    const m = document.createElement("canvas"); m.width = COLS * 4; m.height = ROWS * 7;
    const mc = m.getContext("2d");
    window.drawCloudLogo(mc, m.width, m.height, { scale: 0.92 });
    const px = mc.getImageData(0, 0, m.width, m.height).data;
    const cov = (c, r) => { let s = 0; for (let y = 0; y < 7; y++) for (let x = 0; x < 4; x++) s += px[((r * 7 + y) * m.width + c * 4 + x) * 4 + 3]; return s / (28 * 255); };
    grid = [];
    for (let r = 0; r < ROWS; r++) for (let c = 0; c < COLS; c++) {
      const v = cov(c, r);
      if (v > 0.06) {
        // edge cells get lighter glyphs, solid cells use '#' and '=' like the reference style
        const edge = v < 0.6;
        grid.push({ c, r, ch: edge ? (v < 0.3 ? "-" : "=") : (Math.random() < 0.2 ? "=" : "#"), d: Math.random() });
      }
    }
  }
  function size() {
    const r = cv.getBoundingClientRect(), d = Math.min(devicePixelRatio || 1, 2);
    cv.width = r.width * d; cv.height = r.height * d;
  }
  function draw(now) {
    if (visible && on) {
      const W = cv.width, H = cv.height, cw = W / (COLS + 8), rh = H / (ROWS + 6);
      const ox = (W - cw * COLS) / 2, oy = (H - rh * ROWS) / 2 - rh * 0.3;
      ctx.clearRect(0, 0, W, H);
      ctx.font = `700 ${rh * 0.95}px "JetBrains Mono", monospace`; ctx.textBaseline = "top";
      const since = (now - bootAt) / 1000;
      ctx.shadowColor = "rgba(25,255,122,.85)"; ctx.shadowBlur = rh * 0.6;
      for (const g of grid) {
        // boot: cells appear in a top-to-bottom wipe; then they shimmer slightly
        const appear = (g.r / ROWS) * 0.7 + g.d * 0.25;
        if (since < appear) continue;
        const fresh = since - appear < 0.12;
        const flick = 0.82 + 0.18 * Math.sin(now / 260 + g.d * 40);
        ctx.fillStyle = fresh ? "#e9fff1" : `rgba(25,255,122,${flick})`;
        let ch = g.ch; if (Math.random() < 0.002) ch = "%"; // occasional glitch glyph
        ctx.fillText(ch, ox + g.c * cw, oy + g.r * rh);
      }
      ctx.shadowBlur = 0;
      // status line
      if (since > 1.2) {
        ctx.font = `500 ${rh * 0.8}px "JetBrains Mono", monospace`; ctx.fillStyle = "rgba(25,255,122,.75)";
        const cur = Math.floor(now / 500) % 2 ? "_" : " ";
        ctx.fillText("> monitoring traffic · 0 threats" + cur, ox, H - rh * 2.2);
      }
    }
    requestAnimationFrame(draw);
  }
  document.getElementById("power").addEventListener("click", () => {
    if (on) { screen.classList.remove("on"); screen.classList.add("off"); setTimeout(() => (on = false), 550); }
    else { on = true; bootAt = performance.now(); screen.classList.remove("off"); void screen.offsetWidth; screen.classList.add("on"); }
  });
  new IntersectionObserver(([e]) => (visible = e.isIntersecting)).observe(cv);
  addEventListener("resize", size);
  (document.fonts ? document.fonts.ready : Promise.resolve()).then(() => { size(); buildGrid(); bootAt = performance.now(); requestAnimationFrame(draw); });

  /* ---------- Apple-style scroll: hero recedes as you scroll ---------- */
  const inner = document.getElementById("heroInner");
  if (!reduce) addEventListener("scroll", () => {
    const y = scrollY, h = innerHeight; if (y > h * 1.2) return;
    const p = Math.min(1, y / h);
    inner.style.transform = `translateY(${p * 90}px) scale(${1 - p * 0.06})`;
    inner.style.opacity = String(1 - p * 0.85);
  }, { passive: true });
})();
