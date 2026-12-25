"use client";
import { useEffect, useRef, useState } from "react";
import { useStore, api } from "../lib/store";
import { note, latest, stepFor, cap } from "../lib/ui";
import { arrange, setRows } from "../lib/field";
import { setMood, useEntrance, useReveal, Roll } from "../lib/motion";
import { addPdf, openProject, openSample } from "../lib/actions";
import { Tube, colorsOf } from "./Tube";
import { Headline, Magnet, Thread } from "./Bits";

export default function Start() {
  const { status } = useStore(), page = useEntrance("start"), second = useRef(null), [over, setOver] = useState(false);
  useReveal(page, "start");
  useEffect(() => {
    setRows([]);
    let now = "";
    const see = () => { const low = second.current.getBoundingClientRect().top < innerHeight * .55, next = low ? "low" : "top"; if (next === now) return; now = next; setMood(low ? "dusk" : "start"); low ? arrange("sea", { alpha: .8 }) : arrange("planet"); };
    see(); addEventListener("scroll", see, { passive: true });
    return () => removeEventListener("scroll", see);
  }, []);
  return <div className="start flow" ref={page}><Thread page={page} />
    <section className="hero">
      <Headline text="Change one requirement. See what breaks." />
      <p className="lead" data-in>ReqBreak reads a requirements document, finds the numbers that depend on each other, and shows how far one change travels.</p>
      <div className={"drop" + (over ? " over" : "")} data-in onDragEnter={() => setOver(true)} onDragLeave={e => { if (!e.currentTarget.contains(e.relatedTarget)) setOver(false); }} onDrop={() => setOver(false)}>
        <div className="row"><Magnet><button className="btn main huge" onClick={() => addPdf()}>Choose a PDF</button></Magnet><Magnet><button className="btn huge" onClick={() => openSample("drone")}>Open the drone example</button></Magnet></div>
        <p className="small quiet">Or drop a PDF anywhere. It needs selectable text, up to {status.max_mb || 50} MB. {status.hosted ? "It stays on your device. Only its text is sent, and it is not kept." : status.models?.length ? `Read on this computer. ${status.models[0]} improves the names.` : "Read on this computer. Without a local model, names are rougher."}</p>
      </div>
    </section>
    <section className="play" ref={second}><TryIt /></section>
    <section className="last"><h2 className="huge-text" data-show>Start with something smaller</h2><div className="row" data-show><Magnet><button className="btn huge" onClick={() => openSample("demo")}>Open a small example</button></Magnet><Magnet><button className="btn huge" onClick={openProject}>Open a saved project</button></Magnet></div></section>
  </div>;
}

// A working budget, calculated by the real engine.
function TryIt() {
  const [data, setData] = useState(null), [view, setView] = useState(null), [typed, setTyped] = useState("5"), tried = useRef(new Map()), run = useRef(null);
  useEffect(() => { (async () => {
    const project = await api("/api/sample?name=demo"), budget = project.budgets[0], items = Object.fromEntries(project.items.map(i => [i.id, i]));
    const ask = async () => (await api("/api/evaluate", { ...project, budgets: [budget], what_if: [...tried.current].map(([req_id, new_value]) => ({ req_id, new_value, unit: "ms" })) })).budgets[0];
    run.current = latest(async () => setView(await ask()));
    const first = await ask(); setData({ items, colors: colorsOf(first.parts), limit: first.limit_number }); setView(first);
  })().catch(e => note(e.message, { bad: true })); }, []);
  const set = (id, value) => { value === data.items[id].value ? tried.current.delete(id) : tried.current.set(id, value); if (id === "REQ-001") setTyped(value); run.current(); };
  const type = raw => { setTyped(raw); if (data && /^\d{1,6}(\.\d+)?$/.test(raw.trim())) set("REQ-001", raw.trim()); };
  const bad = view?.status === "break";
  return <div className={"try jolt" + (bad ? " broken" : "")}>
    <div className="try-top"><div><h2 className="huge-text" data-show>Pull a part past its limit</h2><p className="lead" data-show>A valve controller must answer within 20 ms. Three parts share that time. Drag the edge of any part, or type a new number.</p></div>
      {view && <div><Roll text={cap(view.message)} className={"verdict" + (bad ? " bad" : "")} /><p className="sum" aria-live="polite">{view.total} of the {view.limit.replace("<= ", "")} allowed</p></div>}</div>
    <div className="tube-space">{view && <Tube view={view} colors={data.colors} nameOf={id => data.items[id].name.replace(" latency", "")} onDrag={(id, size) => { const s = stepFor(data.limit); set(id, String(+(Math.round(size / s) * s).toFixed(2))); }} />}</div>
    <div className="row try-row"><label className="row">Sensor takes <input type="text" inputMode="decimal" value={typed} aria-label="Sensor response time in milliseconds" onChange={e => type(e.target.value)} onKeyDown={e => { const d = { ArrowUp: 1, ArrowDown: -1 }[e.key]; if (d) { e.preventDefault(); type(String(Math.max(0, (+typed || 0) + d))); } }} /> ms</label>
      <button className="btn" onClick={() => type("7")}>Try 7</button><button className="btn" onClick={() => { tried.current.clear(); setTyped("5"); run.current(); }}>Reset</button></div>
  </div>;
}
