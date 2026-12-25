// The one drawing that matters: how the parts of a budget use up its limit.
import { h } from "./ui.js";
import { PARTS, moving, shatter } from "./fx.js";
export const MOST = 8;

// The biggest parts, and the rest as one block, so a budget with 40 parts still reads cleanly.
export function split(parts) {
  const sorted = [...parts].sort((a, b) => b.number - a.number);
  if (parts.length <= MOST + 1) return { shown: sorted, rest: [] };
  return { shown: sorted.slice(0, MOST), rest: sorted.slice(MOST) };
}

// A round step for dragging, about a thirtieth of the limit.
export function stepFor(size) {
  const raw = Math.abs(size) / 30 || 1, ten = 10 ** Math.floor(Math.log10(raw));
  return [5, 2, 1].map(n => n * ten).find(n => n <= raw * 1.0001);
}

export function stack(view, nameOf, onHover = () => {}, onDrag = null) {
  const el = h("div", { className: "stack", role: "img" }), colors = new Map();
  let segments = new Map(), now = view, held = 0, broken = view.status === "break";
  // A part keeps its colour while numbers change, even when the order does not stay the same.
  const colorOf = key => { if (!colors.has(key)) colors.set(key, PARTS[colors.size % PARTS.length]); return colors.get(key); };
  split(view.parts).shown.forEach(p => colorOf(p.id));

  function grab(e, key) {
    const seg = segments.get(key), left = seg.getBoundingClientRect().left, perPixel = scaleOf(now) / el.clientWidth;
    e.preventDefault();
    held = scaleOf(now);
    e.target.setPointerCapture(e.pointerId);
    el.classList.add("dragging");
    const move = m => { const part = now.parts.find(p => p.id === key); if (part) onDrag(key, Math.max(0, (m.clientX - left) * perPixel), part.number, now); };
    const drop = () => { held = 0; el.classList.remove("dragging"); e.target.removeEventListener("pointermove", move); update(now); };
    e.target.addEventListener("pointermove", move);
    e.target.addEventListener("pointerup", drop, { once: true });
    e.target.addEventListener("pointercancel", drop, { once: true });
  }
  const scaleOf = v => held || Math.max(v.total_number * 1.02, v.limit_number * 1.14, v.before.total_number || 0) || 1;

  function update(v) {
    now = v;
    if (!v.total) { el.hidden = true; return; }
    el.hidden = false;
    const { shown, rest } = split(v.parts);
    const was = v.before.total !== v.total ? v.before.total_number ?? null : null;
    const scale = scaleOf(v), pc = n => Math.max(0, 100 * n / scale);
    const rows = shown.map(p => ({ key: p.id, size: p.number, name: nameOf(p.id), text: p.text }));
    if (rest.length) rows.push({ key: "rest", size: rest.reduce((n, p) => n + p.number, 0), name: `${rest.length} more`, text: "", more: true });
    const keep = new Map(), edge = v.side === "max" ? v.limit_number : Infinity; // red covers what lies past the limit
    let at = 0;
    // While a part is being dragged the order must not jump under the pointer.
    if (held) rows.sort((a, b) => [...segments.keys()].indexOf(a.key) - [...segments.keys()].indexOf(b.key));
    const kids = rows.filter(r => r.size > 0 || held).map(r => {
      const seg = segments.get(r.key) || h("div", { className: "seg" + (r.more ? " more" : ""), style: r.more ? {} : { background: colorOf(r.key) }, onmouseenter: () => onHover(r.key), onmouseleave: () => onHover(null) }, h("span"),
        onDrag && !r.more && h("i", { className: "grip", onpointerdown: e => grab(e, r.key) }));
      seg.style.left = pc(at) + "%";
      seg.style.width = `max(1px, calc(${pc(r.size)}% - 3px))`;
      seg.title = `${r.name}${r.text ? ": " + r.text : ""}`;
      seg.firstChild.replaceChildren(h("b", {}, r.text), r.name);
      const seen = Math.min(r.size, Math.max(0, edge - at));
      seg.firstChild.hidden = pc(seen) < 7;
      seg.firstChild.style.right = `${Math.max(4, 100 - 100 * seen / (r.size || 1))}%`;
      at += r.size;
      keep.set(r.key, seg);
      return seg;
    });
    segments = keep;
    const over = v.side === "max" && v.total_number > v.limit_number, limit = pc(v.limit_number);
    // Keep the same elements, so a drag holds on to its part and widths can glide.
    [...el.children].forEach(c => { if (!kids.includes(c)) c.remove(); });
    kids.forEach((k, i) => { if (el.children[i] !== k) el.insertBefore(k, el.children[i] || null); });
    el.append(...[
      v.side === "max" && !over && h("div", { className: "room", style: { left: pc(v.total_number) + "%", width: Math.max(0, limit - pc(v.total_number)) + "%" } }),
      over && h("div", { className: "past", style: { left: limit + "%", width: pc(v.total_number - v.limit_number) + "%" } }),
      h("div", { className: "limit", style: { left: `calc(${limit}% - 1px)` } }, h("span", {}, `${v.side === "max" ? "Limit" : "Needed"} ${v.limit.replace(/^[<>=]+\s*/, "")}`)),
      was !== null && h("div", { className: "was", style: { left: pc(was) + "%" } }, h("span", {}, `was ${v.before.total}`))].filter(Boolean));
    el.setAttribute("aria-label", `${v.total} used, limit ${v.limit}. ${v.message}.`);
    if (v.status === "break" && !broken) shatter(el);
    broken = v.status === "break";
  }
  update(view);
  return { el, update, colorOf: key => colors.get(key), light: key => { el.classList.toggle("lit", key !== null); segments.forEach((seg, k) => seg.classList.toggle("on", k === key)); } };
}

// The same idea on one line. All limits sit at the same place, so rows compare at a glance.
export function mini(view) {
  if (!view.used) return h("span", { className: "mini" });
  const line = 86, used = Math.min(view.used, 1.16) * line;
  return h("span", { className: "mini", "aria-hidden": "true" }, h("i", { style: { width: Math.min(used, view.side === "max" ? line : 100) + "%" } }),
    view.side === "max" && view.used > 1 && h("i", { className: "past", style: { left: line + "%", width: Math.max(1.5, used - line) + "%" } }), h("b", { style: { left: line + "%" } }));
}
