"use client";
import { useEffect, useRef, useState } from "react";
import { animate, stagger } from "animejs";
import { useStore, byRoom, rowOfItem, go, route } from "../lib/store";
import { mapModel } from "../lib/map-model.mjs";
import { arrange, setRows } from "../lib/field";
import { setMood, moving, useEntrance } from "../lib/motion";
import { Headline } from "./Bits";
import { ReviewLinks } from "./Links";

export default function MapView() {
  const { snap, job, status } = useStore(), id = route().id, links = id === "links" || snap.known.has(id), m = mapModel(snap, snap.result.budgets, id, byRoom, rowOfItem), [near, setNear] = useState(null), art = useRef(null), page = useEntrance("map" + id);
  useEffect(() => { setRows(snap.rows); arrange("sea", { alpha: .45 }); }, []);
  useEffect(() => { setMood(m?.bad ? "broken" : "dusk"); setNear(null); }, [m?.bad, id]);
  useEffect(() => {
    if (!moving() || !art.current) return;
    const a = animate(art.current.querySelectorAll(".pop"), { opacity: [0, 1], scale: [.7, 1], duration: 900, delay: stagger(38), ease: "outElastic(1, .7)" }), b = animate(art.current.querySelectorAll(".wire"), { opacity: [0, 1], duration: 900, delay: stagger(22, { start: 350 }), ease: "outQuad" });
    return () => { a.revert(); b.revert(); };
  }, [id]);
  const tabs = snap.project.statements.length > 0 && <div className="filters map-tabs" role="group" aria-label="Map of"><button aria-pressed={!links} onClick={() => go("map")}>Budgets</button><button aria-pressed={links} onClick={() => go("map/links")}>Linked requirements</button></div>;
  const review = id === "links" && <ReviewLinks snap={snap} busy={!!job} hosted={status.hosted} />;
  if (!m && links) return <div className="page map-page" ref={page}>{tabs}<div className="map-top"><div><h1 className="mid">What needs what</h1><p className="lead">Some requirements only work if another one is met. Confirm those links once, and ReqBreak can show how far a change travels.</p></div></div>{review}</div>;
  if (!m && snap.project.statements.length > 0 && !snap.result.adds_up) return <div className="page map-page" ref={page}>{tabs}<div className="empty"><h2 className="huge-text">No budgets to draw</h2><p className="lead">No values in this document clearly share one limit. That is normal when it describes what a system does, rather than its mass, power or timing. The map can show which requirements depend on each other instead.</p><div className="row"><button className="btn main big" onClick={() => go("map/links")}>Find links</button><button className="btn big" onClick={() => go("budgets")}>Go to budgets</button></div></div></div>;
  if (!m) return <div className="page map-page" ref={page}>{tabs}<div className="empty"><h2 className="huge-text">Nothing to draw yet</h2><p className="lead">The map shows how values feed budgets, and how budgets feed each other. Confirm a budget first.</p><button className="btn main big" onClick={() => go("budgets")}>Go to budgets</button></div></div>;
  const lit = new Set([near]); if (near) m.lines.forEach(l => { if (l.from === near || l.to === near) { lit.add(l.from); lit.add(l.to); } });
  return <div className="page map-page" ref={page}>{tabs}
    <div className="map-top"><div><Headline key={m.title} text={m.title} className="mid" /><p className="lead" data-in>{m.lead}</p></div>{m.budget && <div className="row" data-in><a className="btn big" href="#/map">Whole map</a><a className="btn main big" href={"#/budgets/" + m.budget}>Try other numbers</a></div>}{m.requirement && <div className="row" data-in><a className="btn big" href="#/map/links">All links</a><a className="btn main big" href={"#/requirements/" + m.requirement}>Open requirement</a></div>}</div>
    <MapList m={m} />
    <div className="map-scroll"><svg ref={art} className={"map" + (near ? " hover" : "")} viewBox={`-14 0 ${m.width + 28} ${m.height + 14}`} aria-label="Dependency map">
      <defs><linearGradient id="wire" x1="0" x2="1"><stop offset="0" stopColor="#7C9BCB" /><stop offset="1" stopColor="#E5702D" /></linearGradient><linearGradient id="pane" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stopColor="#EAF0FA" stopOpacity=".26" /><stop offset="1" stopColor="#F39A5E" stopOpacity=".1" /></linearGradient><linearGradient id="hot" x1="0" x2="1"><stop offset="0" stopColor="#FFFFFF" /><stop offset="1" stopColor="#E5702D" /></linearGradient></defs>
      {m.lines.map(l => <g key={l.from + ">" + l.to} className={"wire" + (l.bad ? " bad" : "") + (l.from === near || l.to === near ? " lit" : "")}><path className="rail" d={l.d} /><path className="pulse" d={l.d} /></g>)}
      {m.heads.map(h => <text key={h.title} className="col" x={h.x} y={18}>{h.title}</text>)}
      {m.boxes.map(n => <g key={n.id} transform={`translate(${n.x},${n.y})`}><g className={"node pop" + (n.bad ? " bad" : "") + (n.main ? " main" : "") + (n.plain ? " plain" : "") + (lit.has(n.id) ? " lit" : "")} data-id={n.id} tabIndex={n.to ? 0 : undefined} role={n.to ? "link" : undefined} aria-label={`${n.title}. ${n.sub}`} onClick={() => n.to && go(n.to)} onKeyDown={e => { if (e.key === "Enter" && n.to) go(n.to); }} onMouseEnter={() => setNear(n.id)} onMouseLeave={() => setNear(null)} onFocus={() => setNear(n.id)} onBlur={() => setNear(null)}>
        <title>{`${n.title}. ${n.sub}`}</title><rect width={n.w} height={n.h} rx={22} /><text x={22} y={n.sub ? 29 : 39}>{n.short}</text>{n.sub && <text className="sub" x={22} y={50}>{n.shortSub}</text>}</g></g>)}
    </svg></div>{review}
  </div>;
}

// Three columns do not fit a phone. The same map reads from top to bottom there.
function MapList({ m }) {
  const name = new Map(m.boxes.map(b => [b.id, b]));
  const card = b => { const from = m.lines.filter(l => l.to === b.id).map(l => name.get(l.from)), to = m.lines.filter(l => l.from === b.id).map(l => name.get(l.to));
    return <a key={b.id} className={"card" + (b.bad ? " bad" : "")} href={b.to ? "#/" + b.to : undefined}><b>{b.title}</b>{b.sub && <span>{b.sub}</span>}{!m.budget && !m.all && b.col === 1 && (from.length > 0 || to.length > 0) && <small>{from.length > 0 && `From ${from.map(x => x.title).join(", ")}`}{from.length > 0 && to.length > 0 && <br />}{to.length > 0 && `Into ${to.map(x => x.title).join(", ")}`}</small>}</a>; };
  return <div className={"map-list" + (m.budget || m.all ? " chain" : "")}>{m.heads.filter(h => h.title).map((h, c) => { const mine = m.boxes.filter(b => b.x === h.x); return !m.budget && !m.all && c === 0 || !mine.length ? null : <section key={h.title}><h2>{h.title}</h2>{mine.map(card)}</section>; })}</div>;
}
