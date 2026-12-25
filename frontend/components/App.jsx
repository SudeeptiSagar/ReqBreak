"use client";
import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { useStore, state, tell, api, load, refresh, undo, route } from "../lib/store";
import { note } from "../lib/ui";
import { addPdf, addByHand, addCsv, openProject, saveProject, saveReport, startOver, stopReading, progressText } from "../lib/actions";
import { moving, setMoving, touch, useMoving } from "../lib/motion";
import ClickSpark from "../reactbits/ClickSpark";
import Background from "./Background";
import { Layers } from "./Layers";
import Start from "./Start";
import Overview from "./Overview";
import Requirements from "./Requirements";
import Budgets from "./Budgets";
import MapView from "./MapView";
import Compare from "./Compare";

const VIEWS = { "": ["Overview", Overview], requirements: ["Requirements", Requirements], budgets: ["Budgets", Budgets], map: ["Map", MapView], compare: ["Compare", Compare] };
export default function App() {
  const { snap, job, ready } = useStore(), name = snap ? route().name : "", [title, View] = VIEWS[name], main = useRef(null), first = useRef(true);
  useMoving();
  useEffect(() => {
    api("/api/status").then(s => { state.status = s; tell(); }, e => note(e.message, { bad: true }));
    load().then(p => { state.project = p || null; state.ready = true; return p ? refresh() : tell(); });
    const over = e => e.preventDefault(), drop = e => { e.preventDefault(); const f = [...e.dataTransfer.files].find(x => /\.pdf$/i.test(x.name)); if (f) addPdf(f); else if (e.dataTransfer.files.length) note("Drop a PDF here.", { bad: true }); };
    const key = e => { if ((e.ctrlKey || e.metaKey) && e.key === "z" && !/INPUT|TEXTAREA/.test(e.target.tagName) && !document.querySelector("dialog")) { e.preventDefault(); undo(); } };
    document.addEventListener("dragover", over); document.addEventListener("drop", drop); document.addEventListener("keydown", key);
    return () => { document.removeEventListener("dragover", over); document.removeEventListener("drop", drop); document.removeEventListener("keydown", key); };
  }, []);
  useEffect(() => { document.title = snap ? `${title} \u00b7 ReqBreak` : "ReqBreak"; if (first.current) first.current = !snap; else main.current?.focus({ preventScroll: true }); }, [name, !snap]);
  const waiting = !ready || (state.project && !snap);
  return <ClickSpark sparkColor={["#EAF0FA", "#E5702D", "#F39A5E"]} sparkSize={12} sparkRadius={34} sparkCount={10} duration={520} disabled={touch || !moving()} className="spark">
    <Background /><a className="skip" href="#main" onClick={e => { e.preventDefault(); main.current.focus(); }}>Skip to content</a>
    <Top name={name} open={!!snap} />
    <div id="progress" role="status" aria-live="polite">{job && <div className="glass"><span className="track"><i style={{ width: 100 * (job.total ? job.done / job.total : 0) + "%" }} /></span><span>{progressText(job)}</span>{job.run && <button className="link" onClick={stopReading}>Stop</button>}</div>}</div>
    <main id="main" ref={main} tabIndex={-1} className={"on-" + (snap ? name || "overview" : "start")}>{waiting ? null : snap ? <View key={name} /> : <Start />}</main>
    <Layers />
  </ClickSpark>;
}

function Top({ name, open }) {
  const nav = useRef(null), [blob, setBlob] = useState(null), [menu, setMenu] = useState("");
  useLayoutEffect(() => {
    const place = () => { const a = nav.current?.querySelector("[aria-current]"); setBlob(a ? { left: a.offsetLeft, width: a.offsetWidth } : null); };
    place(); document.fonts?.ready.then(place); addEventListener("resize", place); return () => removeEventListener("resize", place);
  }, [name, open]);
  useEffect(() => {
    if (!menu) return;
    const out = e => { if (!e.target.closest(".tools")) setMenu(""); }, esc = e => { if (e.key === "Escape") { setMenu(""); document.getElementById("menu-" + menu)?.focus(); } }, away = () => setMenu("");
    document.querySelector(".menu button")?.focus();
    document.addEventListener("pointerdown", out); document.addEventListener("keydown", esc); addEventListener("hashchange", away);
    return () => { document.removeEventListener("pointerdown", out); document.removeEventListener("keydown", esc); removeEventListener("hashchange", away); };
  }, [menu]);
  const rows = { Add: [["Read a PDF", addPdf], ["Type a value", addByHand], ["Import budgets from CSV", addCsv]],
    File: [...open ? [["Save project file", saveProject], ["Download report", saveReport]] : [], ["Open a project file", openProject], [moving() ? "Turn motion off" : "Turn motion on", () => setMoving(!moving())], ...open ? [["Start over", startOver]] : []] };
  return <header id="top"><a className="brand" href="#/">ReqBreak</a>
    {open && <nav className="glass" aria-label="Main" ref={nav}>{blob && <i className="blob" style={blob} />}{Object.entries(VIEWS).map(([n, [t]]) => <a key={n} href={"#/" + n} aria-current={n === name ? "page" : undefined}>{t}</a>)}</nav>}
    <div className="tools">{(open ? ["Add", "File"] : ["File"]).map(m => <button key={m} id={"menu-" + m} className="btn glass" aria-haspopup="true" aria-expanded={menu === m} onClick={() => setMenu(menu === m ? "" : m)}>{m}</button>)}
      {menu && <div className="menu glass">{rows[menu].map(([t, f]) => <button key={t} onClick={() => { setMenu(""); f(); }}>{t}</button>)}</div>}</div></header>;
}
