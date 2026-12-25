// The one drawing that matters: how the parts of a budget use up its limit.
import { h } from "./ui.js";
export const MOST = 8;

// The biggest parts, and the rest as one block, so a budget with 40 parts still reads cleanly.
export function split(parts) {
  const sorted = [...parts].sort((a, b) => b.number - a.number);
  if (parts.length <= MOST + 1) return { shown: sorted, rest: [] };
  return { shown: sorted.slice(0, MOST), rest: sorted.slice(MOST) };
}

export function stack(view, nameOf, onHover = () => {}) {
  const el = h("div", { className: "stack", role: "img" });
  let segments = new Map();
  function update(v) {
    if (!v.total) { el.hidden = true; return; }
    el.hidden = false;
    const { shown, rest } = split(v.parts);
    const was = v.before.total !== v.total ? v.before.total_number ?? null : null;
    const scale = Math.max(v.total_number, v.limit_number, was || 0) * 1.0001 || 1, pc = n => Math.max(0, 100 * n / scale);
    const rows = shown.map(p => ({ key: p.id, size: p.number, name: nameOf(p.id), text: p.text }));
    if (rest.length) rows.push({ key: "rest", size: rest.reduce((n, p) => n + p.number, 0), name: `${rest.length} more`, text: "", more: true });
    const keep = new Map(), edge = v.side === "max" ? v.limit_number : Infinity; // red covers what lies past the limit
    let at = 0;
    const kids = rows.filter(r => r.size > 0).map(r => {
      const seg = segments.get(r.key) || h("div", { className: "seg" + (r.more ? " more" : ""), onmouseenter: () => onHover(r.key), onmouseleave: () => onHover(null) }, h("span"));
      seg.style.left = pc(at) + "%";
      seg.style.width = `max(1px, calc(${pc(r.size)}% - 2px))`;
      seg.title = `${r.name}${r.text ? ": " + r.text : ""}`;
      seg.firstChild.replaceChildren(r.name, h("br"), r.text);
      const seen = Math.min(r.size, Math.max(0, edge - at));
      seg.firstChild.hidden = pc(seen) < 7;
      seg.firstChild.style.right = `${100 - 100 * seen / r.size}%`;
      at += r.size;
      keep.set(r.key, seg);
      return seg;
    });
    segments = keep;
    const over = v.side === "max" && v.total_number > v.limit_number, limit = pc(v.limit_number);
    el.replaceChildren(...kids,
      over && h("div", { className: "past", style: { left: limit + "%", width: pc(v.total_number - v.limit_number) + "%" } }) || "",
      h("div", { className: "limit" + (limit > 88 ? " right" : ""), style: { left: `calc(${limit}% - 1px)` } }, h("span", {}, `${v.side === "max" ? "Limit" : "Needed"} ${v.limit.replace(/^[<>=]+\s*/, "")}`)),
      was !== null ? h("div", { className: "was", style: { left: pc(was) + "%" } }, h("span", {}, `was ${v.before.total}`)) : "");
    el.setAttribute("aria-label", `${v.total} used, limit ${v.limit}. ${v.message}.`);
  }
  update(view);
  return { el, update, light: key => segments.forEach((seg, k) => seg.classList.toggle("on", k === key)) };
}

// The same idea on one line. All limits sit at the same place, so rows compare at a glance.
export function mini(view) {
  if (!view.used) return h("span", { className: "mini" });
  const line = 86, used = Math.min(view.used, 1.16) * line;
  return h("span", { className: "mini", "aria-hidden": "true" }, h("i", { style: { width: Math.min(used, view.side === "max" ? line : 100) + "%" } }),
    view.side === "max" && view.used > 1 && h("i", { className: "past", style: { left: line + "%", width: Math.max(1.5, used - line) + "%" } }), h("b", { style: { left: line + "%" } }));
}
