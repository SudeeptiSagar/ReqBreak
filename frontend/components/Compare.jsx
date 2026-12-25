"use client";
import { useEffect, useRef, useState } from "react";
import { useStore, state, tell, api, change, readDocument, stopJob, rowOfItem, go } from "../lib/store";
import { count, note, pickFile, sign } from "../lib/ui";
import { arrange, setRows } from "../lib/field";
import { setMood, useEntrance, useReveal } from "../lib/motion";
import { Headline, Magnet } from "./Bits";

const say = ([op, value, unit]) => `${op === "==" ? "" : sign(op) + " "}${value} ${unit}`;
export default function Compare() {
  const { snap, comparison: done } = useStore(), docs = [...new Set(snap.project.statements.map(s => s.doc))], [doc, setDoc] = useState(done?.doc || docs[0]), [busy, setBusy] = useState(null), job = useRef(null), page = useEntrance("compare"), result = useRef(null);
  useEffect(() => { setRows(snap.rows); }, []);
  // The two planets make way once there are words behind them.
  useEffect(() => { let was = ""; const see = () => { const next = scrollY > innerHeight * .35 ? "sea" : "twins"; if (next !== was) arrange(was = next, { alpha: .45 }); }; see(); addEventListener("scroll", see, { passive: true }); return () => removeEventListener("scroll", see); }, []);
  const breaks = done?.budgets.some(b => b.newly_broken);
  useEffect(() => { setMood(breaks ? "broken" : "hero"); }, [breaks]);
  if (!docs.length) return <div className="page" ref={page}><div className="empty"><h2 className="huge-text">Nothing to compare yet</h2><p className="lead">Read a PDF first. Then you can check a newer version of it here.</p></div></div>;
  const run = async (file, from = doc) => {
    if (!file || busy) return;
    if (state.job) return note("Wait until the other document has been read.", { bad: true });
    try {
      setBusy("Opening the document"); job.current = null;
      const found = await readDocument(file, { wait: true, onUpdate: r => { job.current = r; setBusy(r.stage === "reading" ? `Reading page ${r.done} of ${r.total}` : "Comparing"); } });
      if (job.current?.stopped) return;
      state.comparison = { doc: from, name: file.name, ...await api("/api/compare", { project: state.project, statements: found.statements, items: found.items, doc: from }) }; tell();
      setTimeout(() => result.current?.scrollIntoView({ behavior: "smooth", block: "start" }), 120);
    } catch (error) { note(error.message, { bad: true }); } finally { setBusy(null); }
  };
  return <div className="page flow" ref={page}><section className="hero short"><Headline text="Compare two versions" /><p className="lead" data-in>Add the newer PDF to see what changed, and which budgets it would break. Your project stays as it is.</p>
    <div className="versions" data-in><label className="field">In this project<select value={doc} onChange={e => setDoc(e.target.value)}>{docs.map(d => <option key={d}>{d}</option>)}</select></label><Magnet><button className="btn main huge" disabled={!!busy} onClick={async () => run(await pickFile("application/pdf,.pdf"))}>Choose the newer PDF</button></Magnet>
      {docs.includes("drone.pdf") && <Magnet><button className="btn huge" disabled={!!busy} onClick={async () => run(new File([await (await fetch("/samples/drone_v2.pdf")).blob()], "drone_v2.pdf", { type: "application/pdf" }), "drone.pdf")}>Use issue 2 of the drone example</button></Magnet>}</div>
    {busy && <p className="row busy"><i className="spin" />{busy}<button className="link" onClick={() => { if (job.current) stopJob(job.current); }}>Stop</button></p>}</section>
    {done && !busy && <div ref={result}><Results key={done.name + done.doc} c={done} project={snap.project} /></div>}</div>;
}

function Results({ c, project }) {
  const box = useRef(null); useReveal(box, c.name);
  const named = id => project.budgets.find(b => b.id === id), broken = c.budgets.filter(b => b.newly_broken && named(b.id)), moved = c.budgets.filter(b => !b.newly_broken && b.before.message !== b.message && named(b.id)), hit = [...broken, ...moved], total = c.numbers.length + c.reworded.length + c.added.length + c.removed.length;
  const block = (title, rows, line) => rows.length > 0 && <section className="block"><h2 className="huge-text" data-show>{title} <small>{rows.length.toLocaleString("en")}</small></h2><More rows={rows} line={line} /></section>;
  return <div className="result" ref={box}><h1 className={"big mid" + (broken.length ? " red" : "")} data-show>{broken.length ? `${c.name} breaks ${count(broken.length, "budget")}` : total ? `${c.name} breaks nothing` : "Nothing changed"}</h1>
    <div className="facts line-facts" data-show><span>{c.same.toLocaleString("en")} unchanged</span><span>{count(c.numbers.length, "changed value")}</span><span>{c.reworded.length} reworded</span><span>{c.added.length} added</span><span>{c.removed.length} removed</span></div>
    {hit.length > 0 && <section className="block"><h2 className="huge-text" data-show>Effect on budgets</h2>{hit.map(b => <div key={b.id} className={"margin-row" + (b.status === "break" ? " bad" : "")} data-show><span className="name">{named(b.id).name}</span><span className="quiet">now {b.before.message}</span><span className="say">{b.message}</span></div>)}
      {c.what_if.length > 0 && <button className="btn main big" data-show onClick={() => { const ids = new Set(state.project.items.map(i => i.id)); change(p => { p.what_if = c.what_if.filter(w => ids.has(w.req_id)); }, "The new numbers are on trial. Saved values are untouched."); go("budgets/" + (hit[0]?.id || "")); }}>Try these numbers in your budgets</button>}</section>}
    {c.numbers.length > 0 && <section className="block"><h2 className="huge-text" data-show>Changed values</h2>{c.numbers.map(n => <div key={n.item} className="changed" data-show><div className="swap"><span>{say(n.before)}</span><i aria-label="becomes">{"\u2192"}</i><b>{say(n.after)}</b></div><p><a className="link" href={"#/requirements/" + rowOfItem(n.item)}>{n.name}</a><br /><span className="quiet">{n.text} Page {n.page}.</span></p></div>)}</section>}
    {block("Reworded", c.reworded, r => <><span className="id">page {r.page}</span><p>{diff(r.before, r.after)}</p></>)}
    {block("Added", c.added, r => <><span className="id">page {r.page}</span><p>{r.text}</p></>)}
    {block("Removed", c.removed, r => <><span className="id">page {r.page}</span><p>{r.text}</p></>)}</div>;
}
function More({ rows, line, size = 25 }) {
  const [n, setN] = useState(size);
  return <>{rows.slice(0, n).map((r, i) => <div key={i} className="diff">{line(r)}</div>)}{n < rows.length && <button className="btn" onClick={() => setN(n + size)}>Show {Math.min(size, rows.length - n)} more</button>}</>;
}
// Word by word, from the longest run of words both versions share.
function diff(before, after) {
  const a = before.split(/\s+/), b = after.split(/\s+/), t = Array.from({ length: a.length + 1 }, () => new Uint16Array(b.length + 1));
  for (let i = a.length - 1; i >= 0; i--) for (let j = b.length - 1; j >= 0; j--) t[i][j] = a[i] === b[j] ? t[i + 1][j + 1] + 1 : Math.max(t[i + 1][j], t[i][j + 1]);
  const out = []; let i = 0, j = 0;
  const put = (tag, word) => { const last = out.at(-1); if (last && last.tag === tag) last.words.push(word); else out.push({ tag, words: [word] }); };
  while (i < a.length || j < b.length) {
    if (i < a.length && j < b.length && a[i] === b[j]) { put("", a[i++]); j++; }
    else if (i < a.length && (j >= b.length || t[i + 1][j] >= t[i][j + 1])) put("del", a[i++]);
    else put("ins", b[j++]);
  }
  return out.map((o, n) => { const T = o.tag || "span"; return <span key={n}><T>{o.words.join(" ")}</T> </span>; });
}
