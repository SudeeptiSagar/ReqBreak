"use client";
// The one drawing that matters: how the parts of a budget fill the glass up to its limit.
import { useEffect, useRef, useState } from "react";
import ElectricBorder from "../reactbits/ElectricBorder";
import { shatter, moving } from "../lib/motion";

export const MOST = 8;
export const PARTS = [["#FFBB94", "#FFA06C"], ["#DC586D", "#C93F58"], ["#FB9590", "#F4766F"], ["#A33757", "#8C2748"]];
const REST = ["#852E4E", "#6E2140"];
const paint = ([a, b]) => `linear-gradient(180deg, ${a}, ${b})`;

// The biggest parts, and the rest as one block, so a budget with 40 parts still reads cleanly.
export function split(parts) {
  const sorted = [...parts].sort((a, b) => b.number - a.number);
  return parts.length <= MOST + 1 ? { shown: sorted, rest: [] } : { shown: sorted.slice(0, MOST), rest: sorted.slice(MOST) };
}
export const colorsOf = parts => new Map(split(parts).shown.map((p, i) => [p.id, i % PARTS.length]));

export function Tube({ view: v, nameOf, onDrag, onHover = () => {}, lit = null, colors }) {
  const box = useRef(null), now = useRef(v), held = useRef(0), order = useRef([]), broken = useRef(v.status === "break"), [dragging, setDragging] = useState(null);
  now.current = v;
  const over = v.side === "max" && v.total_number > v.limit_number;
  useEffect(() => { const bad = v.status === "break"; if (bad && !broken.current) shatter(box.current); broken.current = bad; }, [v.status]);
  const scaleOf = x => held.current || Math.max(x.total_number * 1.02, x.limit_number * 1.14, x.before.total_number || 0) || 1;
  const { shown, rest } = split(v.parts), scale = scaleOf(v), pc = n => Math.max(0, 100 * n / scale);
  const rows = shown.map(p => ({ key: p.id, size: p.number, name: nameOf(p.id), text: p.text }));
  if (rest.length) rows.push({ key: "rest", size: rest.reduce((n, p) => n + p.number, 0), name: `${rest.length} more`, text: "" });
  if (held.current) rows.sort((a, b) => order.current.indexOf(a.key) - order.current.indexOf(b.key)); else order.current = rows.map(r => r.key); // nothing jumps under the pointer
  const was = v.before.total !== v.total ? v.before.total_number ?? null : null, edge = v.side === "max" ? v.limit_number : Infinity, limit = pc(v.limit_number);

  function grab(e, key) {
    const el = e.currentTarget, left = el.parentNode.getBoundingClientRect().left, per = scaleOf(now.current) / box.current.clientWidth;
    e.preventDefault();
    held.current = scaleOf(now.current); el.setPointerCapture(e.pointerId); setDragging(key);
    const move = m => { const part = now.current.parts.find(p => p.id === key); if (part) onDrag(key, Math.max(0, (m.clientX - left) * per), part.number, now.current); };
    const drop = () => { held.current = 0; setDragging(null); el.removeEventListener("pointermove", move); el.removeEventListener("pointerup", drop); el.removeEventListener("pointercancel", drop); };
    el.addEventListener("pointermove", move); el.addEventListener("pointerup", drop); el.addEventListener("pointercancel", drop);
  }
  let at = 0;
  return <ElectricBorder color="#FFF1E4" glowColor="#FB9590" active={over && moving()} speed={1.1} chaos={.5} intensity={.9} borderRadius={34} className="tube-wrap">
    <div ref={box} className={"stack" + (dragging ? " dragging" : "") + (lit !== null ? " lit" : "") + (over ? " over" : "")} role="img" aria-label={`${v.total} used, limit ${v.limit}. ${v.message}.`}>
      <div className="glassfill">{rows.filter(r => r.size > 0 || held.current).map(r => {
        const left = pc(at), seen = Math.min(r.size, Math.max(0, edge - at)), c = r.key === "rest" ? null : colors.get(r.key) ?? 0; at += r.size;
        return <div key={r.key} className={"seg" + (lit === r.key ? " on" : "") + (c === 3 || c === null ? " deep" : "")} title={`${r.name}${r.text ? ": " + r.text : ""}`} onMouseEnter={() => onHover(r.key)} onMouseLeave={() => onHover(null)}
          style={{ left: left + "%", width: `max(1px, calc(${pc(r.size)}% - 4px))`, background: paint(c === null ? REST : PARTS[c]) }}>
          <span hidden={pc(seen) < 10} style={{ right: `${Math.max(6, 100 - 100 * seen / (r.size || 1))}%` }}><b>{r.text}</b>{r.name}</span>
          {onDrag && c !== null && <i className="grip" onPointerDown={e => grab(e, r.key)} />}
        </div>;
      })}
      {over && <div className="past" style={{ left: limit + "%", width: pc(v.total_number - v.limit_number) + "%" }} />}</div>
      <div className="limit" style={{ left: limit + "%" }}><span>{v.side === "max" ? "Limit" : "Needed"} {v.limit.replace(/^[<>=]+\s*/, "")}</span></div>
      {was !== null && <div className="was" style={{ left: pc(was) + "%" }}><span>was {v.before.total}</span></div>}
    </div>
  </ElectricBorder>;
}

// The same idea on one line. All limits sit at the same place, so rows compare at a glance.
export function Mini({ view }) {
  if (!view.used) return <span className="mini" />;
  const line = 86, used = Math.min(view.used, 1.16) * line;
  return <span className="mini" aria-hidden="true"><i style={{ width: Math.min(used, view.side === "max" ? line : 100) + "%" }} />
    {view.side === "max" && view.used > 1 && <i className="past" style={{ left: line + "%", width: Math.max(1.8, used - line) + "%" }} />}<b style={{ left: line + "%" }} /></span>;
}
