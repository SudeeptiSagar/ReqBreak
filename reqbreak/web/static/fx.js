// Movement. Every effect shows something that happened, and all of it can be turned off.
import { h } from "./ui.js";

const quiet = matchMedia("(prefers-reduced-motion: reduce)");
export const PARTS = ["#22a594", "#dc8430", "#5c84ee", "#ab9a22", "#d6568e", "#3a9ed8", "#c07a2a", "#9d78e8"];
const RED = "255,77,64";

const saved = () => { try { return localStorage.getItem("motion"); } catch { return null; } };
export const moving = () => saved() ? saved() === "on" : !quiet.matches;
export function setMoving(on) {
  try { localStorage.setItem("motion", on ? "on" : "off"); } catch { /* private window: lasts until the page closes */ }
  document.documentElement.classList.toggle("still", !on);
}
document.documentElement.classList.toggle("still", !moving());

const ease = t => 1 - (1 - t) ** 4;

// "2 ms to spare" to "Over by 6 ms": the number rolls, and always ends on the exact text.
export function roll(el, text) {
  if (el.goal === text) return;
  const find = /\d+(?:\.\d+)?/, a = find.exec(el.textContent), b = find.exec(text), start = performance.now(), mine = el.goal = text;
  if (!moving() || !a || !b || a[0] === b[0] || !el.isConnected) { el.textContent = text; return; }
  const places = (b[0].split(".")[1] || "").length, from = +a[0], to = +b[0];
  const step = now => {
    if (el.goal !== mine) return;
    const t = Math.min(1, (now - start) / 420);
    el.textContent = t === 1 ? text : text.replace(find, (from + (to - from) * ease(t)).toFixed(places));
    if (t < 1) requestAnimationFrame(step);
  };
  requestAnimationFrame(step);
}

// The bar breaks where it passes the limit: pieces fall away and the bar shakes once.
export function shatter(bar) {
  const past = bar.querySelector(".past");
  if (!moving() || !past) return;
  bar.animate([0, -7, 6, -4, 3, 0].map(x => ({ transform: `translateX(${x}px)` })), { duration: 380, easing: "ease-out" });
  const box = past.getBoundingClientRect(), dpr = Math.min(devicePixelRatio, 2);
  const canvas = h("canvas", { className: "shards", width: innerWidth * dpr, height: innerHeight * dpr }), g = canvas.getContext("2d");
  document.body.append(canvas);
  const bits = Array.from({ length: 70 }, () => {
    const size = 4 + Math.random() * 13;
    return { x: box.left + Math.random() * Math.max(12, box.width), y: box.top + Math.random() * box.height, w: size, h: size * (.35 + Math.random() * .7),
      vx: (Math.random() - .32) * 9, vy: -2 - Math.random() * 8, a: Math.random() * 6, va: (Math.random() - .5) * .3, c: Math.random() < .75 ? "#ff4d40" : "#f4eee2" };
  });
  const began = performance.now();
  let last = began;
  const draw = now => {
    const t = (now - began) / 1300, k = Math.min(2.5, (now - last) / 16.7);
    last = now;
    if (t >= 1) return canvas.remove();
    g.setTransform(dpr, 0, 0, dpr, 0, 0);
    g.clearRect(0, 0, innerWidth, innerHeight);
    g.globalAlpha = Math.min(1, 2.2 * (1 - t));
    for (const b of bits) {
      b.vy += .42 * k; b.x += b.vx * k; b.y += b.vy * k; b.a += b.va * k;
      g.save(); g.translate(b.x, b.y); g.rotate(b.a); g.fillStyle = b.c; g.fillRect(-b.w / 2, -b.h / 2, b.w, b.h); g.restore();
    }
    requestAnimationFrame(draw);
  };
  requestAnimationFrame(draw);
}

// Runs fn with the newest arguments, one call at a time, so dragging never floods the server.
export function latest(fn) {
  let busy = false, next = null;
  return async (...args) => {
    next = args;
    if (busy) return;
    busy = true;
    while (next) { const now = next; next = null; try { await fn(...now); } catch { /* the next move tries again */ } }
    busy = false;
  };
}

// A canvas that fits its box and only draws while it is on screen. draw(g, w, h, now) returns true to keep going.
export function scene(canvas, layout, draw) {
  const g = canvas.getContext("2d");
  let w = 0, tall = 0, on = false, going = false;
  const frame = now => {
    going = false;
    if (!on || !canvas.isConnected || !w) return;
    const dpr = Math.min(devicePixelRatio, 2);
    g.setTransform(dpr, 0, 0, dpr, 0, 0);
    g.clearRect(0, 0, w, tall);
    if (draw(g, w, tall, now)) wake();
  };
  const wake = () => { if (!going) { going = true; requestAnimationFrame(frame); } };
  new ResizeObserver(() => {
    const dpr = Math.min(devicePixelRatio, 2);
    if (canvas.clientWidth === w && canvas.clientHeight === tall) return;
    w = canvas.clientWidth; tall = canvas.clientHeight;
    canvas.width = w * dpr; canvas.height = tall * dpr;
    layout(w, tall); wake();
  }).observe(canvas);
  new IntersectionObserver(seen => { on = seen.at(-1).isIntersecting; if (on) wake(); }).observe(canvas);
  return wake;
}

// Sunflower order: dot n of a group, so any number of dots fills a neat circle.
export const seed = (n, gap) => { const r = gap * Math.sqrt(n + .5), a = n * 2.39996; return [r * Math.cos(a), r * Math.sin(a)]; };

// Start page: change one dot and watch the break travel from group to group.
export function ripple(canvas) {
  const N = 13, groups = [];
  let links = [], wave = null, pointer = null, began = performance.now(), nextWave = began + 2200;
  const layout = (w, tall) => {
    const cols = w < 520 ? 3 : 4, rows = Math.ceil(N / cols), cw = w / cols, ch = tall / rows;
    groups.length = 0;
    for (let i = 0; i < N; i++) {
      const row = Math.floor(i / cols), inRow = row === rows - 1 ? N - cols * (rows - 1) : cols;
      const jig = n => { const s = Math.sin((i + 1) * n) * 43758.5; return s - Math.floor(s) - .5; };
      const x = (i % cols + .5 + (cols - inRow) / 2 + (row % 2 ? .22 : -.08)) * cw + jig(12.9) * cw * .3, y = (row + .5) * ch + jig(78.2) * ch * .34;
      const n = 18 + Math.floor((jig(37.7) + .5) * 40), gap = Math.min(cw, ch) * .049 + 1.4, r = gap * Math.sqrt(n) + gap;
      groups.push({ x: Math.max(r + 4, Math.min(w - r - 4, x)), y: Math.max(r + 4, Math.min(tall - r - 4, y)), n, gap, color: PARTS[i % PARTS.length], from: [Math.random() * w, Math.random() * tall] });
    }
    links = [];
    groups.forEach((a, i) => groups.map((b, j) => [Math.hypot(a.x - b.x, a.y - b.y), j]).filter(([, j]) => j !== i).sort((p, q) => p[0] - q[0]).slice(0, 2)
      .forEach(([, j]) => { if (!links.some(l => l.includes(i) && l.includes(j))) links.push([i, j]); }));
  };
  const start = (at, now) => {
    const hit = new Map([[at, 0]]), path = [], queue = [at];
    while (queue.length) { const i = queue.shift(); if (hit.get(i) >= 3) continue; for (const l of links) { const j = l[0] === i ? l[1] : l[1] === i ? l[0] : -1; if (j >= 0 && !hit.has(j)) { hit.set(j, hit.get(i) + 1); path.push([i, j]); queue.push(j); } } }
    wave = { at: now, hit, path }; nextWave = now + 7000;
  };
  const STEP = 850;
  const wake = scene(canvas, layout, (g, w, tall, now) => {
    const live = moving(), t = live ? (now - began) / 1500 : 9;
    if (live && now > nextWave && t > 1) start(Math.floor(Math.random() * N), now);
    const age = wave ? now - wave.at : 0;
    g.lineWidth = 1.2; g.strokeStyle = "rgba(244,238,226,.16)";
    if (t > .6) { g.globalAlpha = Math.min(1, (t - .6) * 2); g.beginPath(); for (const [a, b] of links) { g.moveTo(groups[a].x, groups[a].y); g.lineTo(groups[b].x, groups[b].y); } g.stroke(); g.globalAlpha = 1; }
    if (wave) for (const [a, b] of wave.path) {
      const p = (age - wave.hit.get(a) * STEP - 350) / 500, A = groups[a], B = groups[b];
      if (p <= 0) continue;
      const e = Math.min(1, p), fade = Math.max(0, Math.min(1, 1 - (age - 4200) / 900));
      g.strokeStyle = `rgba(${RED},${.8 * fade})`; g.lineWidth = 2; g.beginPath(); g.moveTo(A.x, A.y); g.lineTo(A.x + (B.x - A.x) * e, A.y + (B.y - A.y) * e); g.stroke();
      if (p < 1) { g.fillStyle = "#fff"; g.beginPath(); g.arc(A.x + (B.x - A.x) * e, A.y + (B.y - A.y) * e, 4, 0, 7); g.fill(); }
    }
    groups.forEach((c, i) => {
      const steps = wave?.hit.get(i), since = steps === undefined ? -1 : age - steps * STEP, heal = (age - 4200) / 900;
      const k = ease(Math.max(0, Math.min(1, t * 1.25 - i * .02)));
      for (let n = 0; n < c.n; n++) {
        const [dx, dy] = seed(n, c.gap), far = Math.hypot(dx, dy);
        let x = c.from[0] + (c.x + dx - c.from[0]) * k + (1 - k) * Math.sin(n * 7) * 190, y = c.from[1] + (c.y + dy - c.from[1]) * k + (1 - k) * Math.cos(n * 5) * 190, r = c.gap * .56;
        if (live && k === 1) { x += Math.sin(now / 1700 + i * 2) * 3; y += Math.cos(now / 1900 + i * 3) * 3; }
        if (pointer) { const px = x - pointer[0], py = y - pointer[1], d = Math.hypot(px, py); if (d < 62 && d > 0) { const f = (62 - d) / 62 * 15; x += px / d * f; y += py / d * f; } }
        const red = since > far * 9 && heal < Math.min(1, n / c.n);
        if (red && since - far * 9 < 260) r *= 1.6;
        g.fillStyle = red ? "#ff4d40" : c.color; g.beginPath(); g.arc(x, y, r, 0, 7); g.fill();
      }
    });
    if (wave && age > 5400) wave = null;
    return live;
  });
  canvas.addEventListener("pointermove", e => { pointer = [e.offsetX, e.offsetY]; wake(); });
  canvas.addEventListener("pointerleave", () => { pointer = null; wake(); });
  canvas.addEventListener("click", e => { if (!moving()) return; const d = groups.map(c => Math.hypot(c.x - e.offsetX, c.y - e.offsetY)); start(d.indexOf(Math.min(...d)), performance.now()); });
}
