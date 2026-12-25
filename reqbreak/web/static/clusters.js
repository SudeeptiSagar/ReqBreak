// Every requirement as one dot, gathered by group. Trouble sits in the middle of each group,
// so a red or amber heart shows where to look, with 8 requirements or 10,000.
import { h, tip } from "./ui.js";
import { go } from "./app.js";
import { moving, scene, seed } from "./fx.js";

const COLORS = { bad: "#ff4d40", flag: "#f2b63c", new: "#f4eee2", ok: "#2f6f6c" }, ORDER = ["bad", "flag", "new", "ok"];
export const look = r => r.broken || r.clash.length ? "bad" : r.flags.length ? "flag" : r.review ? "new" : "ok";

export function clusters(rows, enter) {
  const groups = new Map();
  for (const row of rows) groups.has(row.groupName) ? groups.get(row.groupName).push(row) : groups.set(row.groupName, [row]);
  const list = [...groups].map(([name, all]) => ({ name, all: [...all].sort((a, b) => ORDER.indexOf(look(a)) - ORDER.indexOf(look(b))) })), most = Math.max(...list.map(g => g.all.length));
  const canvas = h("canvas", { "aria-hidden": "true" });
  const names = list.map(({ name, all }) => { const n = all.filter(r => r.flags.length).length, bad = all.filter(r => look(r) === "bad").length;
    return h("button", { title: name, onclick: () => go("requirements?group=" + encodeURIComponent(name)) }, h("b", {}, name), h("span", {}, all.length.toLocaleString("en"), n > 0 && h("i", { className: "amber" }, `, ${n} unclear`), bad > 0 && h("i", { className: "red" }, `, ${bad} at risk`))); });
  const el = h("div", { className: "clusters" }, canvas, names);
  let dots = [], began = performance.now(), hover = null;
  const layout = w => {
    const cols = Math.min(list.length, Math.max(2, Math.min(5, Math.floor(w / 215)))), cw = w / cols, ch = Math.min(cw, 250) + 34, R = Math.min(cw * .43, (ch - 84) / 2, 96), even = Math.min(14, R / Math.sqrt(most));
    el.style.height = Math.ceil(list.length / cols) * ch + "px";
    dots = [];
    list.forEach((group, i) => {
      const last = Math.floor(i / cols) === Math.floor((list.length - 1) / cols), spare = last ? (cols * Math.ceil(list.length / cols) - list.length) / 2 : 0;
      const x = (i % cols + .5 + spare) * cw, top = Math.floor(i / cols) * ch, y = top + (ch - 58) / 2;
      Object.assign(names[i].style, { left: x - cw / 2 + 8 + "px", width: cw - 16 + "px", top: top + ch - 62 + "px" });
      const gap = group.all.length < 60 ? Math.max(even, 5) : even; // a group of one must stay visible beside a group of 2,000
      group.all.forEach((row, n) => { const [dx, dy] = seed(n, gap); dots.push({ row, kind: look(row), x: x + dx, y: y + dy, r: Math.max(.9, gap * .4), sx: Math.random() * w, sy: Math.random() * 500 - 120, wait: Math.random() * .35 }); });
    });
  };
  const wake = scene(canvas, layout, (g, w, tall, now) => {
    const t = enter && moving() ? (now - began) / 1500 : 2, reds = [];
    for (const kind of ORDER) {
      g.fillStyle = COLORS[kind]; g.beginPath();
      for (const d of dots) {
        if (d.kind !== kind) continue;
        const k = 1 - (1 - Math.max(0, Math.min(1, t * 1.35 - d.wait))) ** 4, x = d.sx + (d.x - d.sx) * k, y = d.sy + (d.y - d.sy) * k;
        g.moveTo(x + d.r, y); g.arc(x, y, d.r, 0, 6.2832);
        if (kind === "bad" && reds.length < 80) reds.push(d);
      }
      g.fill();
    }
    if (hover) { g.strokeStyle = "#fff"; g.lineWidth = 2; g.beginPath(); g.arc(hover.x, hover.y, hover.r + 4, 0, 7); g.stroke(); }
    if (moving() && t >= 1.2 && reds.length) { // a slow pulse on what is broken
      const p = now % 1900 / 1900; g.strokeStyle = `rgba(255,77,64,${.75 * (1 - p)})`; g.lineWidth = 1.5; g.beginPath();
      for (const d of reds) { const r = d.r + p * 11; g.moveTo(d.x + r, d.y); g.arc(d.x, d.y, r, 0, 7); }
      g.stroke();
    }
    return moving() && (t < 1.2 || reds.length > 0);
  });
  const near = e => { let best = null, far = 14; for (const d of dots) { const m = Math.hypot(d.x - e.offsetX, d.y - e.offsetY); if (m < far) { far = m; best = d; } } return best; };
  canvas.addEventListener("pointermove", e => {
    const d = near(e);
    if (d !== hover) { hover = d; wake(); }
    canvas.style.cursor = d ? "pointer" : "";
    const text = d?.row.text;
    tip(d ? [h("b", {}, d.row.ref), text.length > 180 ? text.slice(0, 180) + "\u2026" : text] : null, e);
  });
  canvas.addEventListener("pointerleave", () => { hover = null; tip(); wake(); });
  canvas.addEventListener("click", e => { const d = near(e); if (d) { tip(); go("requirements/" + d.row.id); } });
  return el;
}
