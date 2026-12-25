"use client";
import { useEffect, useMemo, useRef, useState } from "react";
import { useStore, state, change, api, evaluateOnly, byRoom, rowOfItem, nextNumber, patchItems, go, route } from "../lib/store";
import { count, note, rule, dialog, later, latest, stepFor, cap } from "../lib/ui";
import { arrange, setRows } from "../lib/field";
import { setMood, useEntrance, Roll } from "../lib/motion";
import { Tube, PARTS, split, colorsOf } from "./Tube";

const plain = limit => limit.replace("<=", "at most").replace(">=", "at least").replace("<", "less than").replace(">", "more than");
const NUMBER = /^([-+]?(?:\d[\d,]*\.?\d*|\.\d+))\s*(.*)$/;
const newId = () => `BUD-${String(nextNumber(state.project.budgets)).padStart(3, "0")}`;

export default function Budgets() {
  const { snap } = useStore(), [views, setViews] = useState(snap.result.budgets), [chain, setChain] = useState(snap.result.chain), [trial, setTrial] = useState(snap.project.what_if), [query, setQuery] = useState(""), turn = useRef(0), dirty = useRef(false), now = useRef(trial);
  now.current = trial;
  const box = useRef(null), page = useEntrance("budgets");
  // New results replace what is shown, unless a newer try is still on its way.
  useEffect(() => { if (dirty.current) return; setViews(snap.result.budgets); setChain(snap.result.chain); setTrial(snap.project.what_if); }, [snap]);
  useEffect(() => { setRows(snap.rows); }, [snap.rows]);
  const known = views.filter(v => snap.project.budgets.some(b => b.id === v.id)), nameOf = id => snap.byId.get(id)?.name || id, budgetOf = id => snap.project.budgets.find(b => b.id === id), ideas = snap.result.ideas;
  const asked = route().id, id = asked && (known.some(v => v.id === asked) || ideas.some(i => "idea-" + i.limit === asked)) ? asked : byRoom(known)[0]?.id || (ideas[0] ? "idea-" + ideas[0].limit : null);
  const budget = budgetOf(id), view = known.find(v => v.id === id), bad = view?.status === "break";
  useEffect(() => { arrange("sea", { alpha: .5 }); }, []);
  useEffect(() => { setMood(bad ? "broken" : "warm"); }, [bad]);
  useEffect(() => { if (box.current) box.current.scrollTop = 0; }, [id]);

  // ---------- trying numbers ----------
  const commit = useMemo(() => later(() => { dirty.current = false; const t = now.current; if (JSON.stringify(t) !== JSON.stringify(state.project.what_if)) change(p => { p.what_if = t; }); }, 450), []);
  const send = useMemo(() => latest(async next => { const got = await evaluateOnly(next); setViews(got.budgets); setChain(got.chain); commit(); }), []);
  const put = next => { turn.current++; dirty.current = true; now.current = next; setTrial(next); send(next).catch(e => note(e.message, { bad: true })); };
  const without = i => now.current.filter(x => x.req_id !== i);
  function drag(itemId, size, was, v) { // size and was are in the limit's unit, the item may use another
    const item = snap.byId.get(itemId), w = now.current.find(x => x.req_id === itemId), own = Number(w ? w.new_value : item.value) / (was || 1);
    if (!was || !Number.isFinite(own)) return;
    const s = stepFor(v.limit_number * own), value = String(+(Math.round(size * own / s) * s).toFixed(6));
    if (Number(value) > 0) put([...without(itemId), ...(Number(value) === Number(item.value) && (!w || w.unit === item.unit) ? [] : [{ req_id: itemId, new_value: value, unit: w ? w.unit : item.unit }])]);
  }
  async function type(item, text) { // answers false when it cannot be read
    const m = NUMBER.exec(text.trim()), mine = ++turn.current;
    if (!m) return false;
    let w = { req_id: item.id, new_value: m[1].replaceAll(",", "").replace(/^\+/, "").replace(/\.$/, ""), unit: item.unit };
    if (m[2] && m[2] !== item.unit) { try { w = await api("/api/change", { req_id: item.id, value: w.new_value, unit: m[2] }); } catch { return mine !== turn.current; } }
    if (mine === turn.current) put([...without(item.id), ...(Number(w.new_value) === Number(item.value) && w.unit === item.unit ? [] : [w])]);
    return true;
  }
  function keep() {
    const map = new Map(trial.map(w => [w.req_id, w])), n = trial.length;
    dirty.current = false; now.current = []; setTrial([]);
    change(p => { patchItems(p, [...map.keys()], i => ({ value: map.get(i.id).new_value, unit: map.get(i.id).unit })); p.what_if = []; }, `${count(n, "value")} updated`);
  }

  const shown = byRoom(known).filter(v => budgetOf(v.id).name.toLowerCase().includes(query.toLowerCase())), wait = shown.filter(v => !budgetOf(v.id).confirmed), set = shown.filter(v => budgetOf(v.id).confirmed);
  const row = v => <a key={v.id} href={"#/budgets/" + v.id} className={v.status === "break" ? "bad" : ""} aria-current={v.id === id ? "true" : undefined}>{v.used && v.side === "max" ? <i className="used" aria-hidden="true" style={{ width: Math.min(100, 100 * v.used) + "%" }} /> : null}<span className="name" title={budgetOf(v.id).name}>{budgetOf(v.id).name}</span><span className="say">{v.status === "incomplete" && !budgetOf(v.id).confirmed ? "to confirm" : v.message}</span></a>;
  return <div className="budgets" ref={page}>
    <aside className="list" aria-label="Budgets" data-in><div className="bar-tools"><input type="search" placeholder="Search" aria-label="Search budgets" value={query} onChange={e => setQuery(e.target.value)} /><button className="btn" onClick={() => editBudget()}>New</button></div>
      <div className="list-rows">{wait.length > 0 && <><h3>To confirm</h3>{wait.map(row)}</>}{ideas.length > 0 && !query && <><h3>Suggested</h3>{ideas.map(i => <a key={i.limit} href={"#/budgets/idea-" + i.limit} aria-current={"idea-" + i.limit === id ? "true" : undefined}><span className="name">{cap(nameOf(i.limit))}</span><span className="say">{count(i.terms.length, "part")}</span></a>)}</>}
        {set.length > 0 && <>{(wait.length > 0 || ideas.length > 0) && <h3>Confirmed</h3>}{set.map(row)}</>}{!shown.length && query && <p className="quiet">Nothing matches.</p>}</div></aside>
    <section className={"detail jolt" + (bad ? " broken" : "")} ref={box} data-in>
      {!id ? <Nothing /> : !budget ? <Idea idea={ideas.find(i => "idea-" + i.limit === id)} nameOf={nameOf} snap={snap} /> : !view.total ? <Unfinished budget={budget} view={view} snap={snap} nameOf={nameOf} />
        : <One key={id} {...{ budget, view, views: known, chain, trial, snap, nameOf, budgetOf, drag, type, keep }} clear={() => put([])} use={changes => put([...now.current.filter(w => !changes.some(c => c.req_id === w.req_id)), ...changes.map(({ old, ...c }) => c)])} />}
    </section>
  </div>;
}

function One({ budget, view: v, views, chain, trial, snap, nameOf, budgetOf, drag, type, keep, clear, use }) {
  const [lit, setLit] = useState(null), colors = useRef(null), order = useRef(null);
  if (!colors.current) { colors.current = colorsOf(v.parts); order.current = [...v.parts].sort((a, b) => b.number - a.number).map(p => p.id); }
  const ids = [...order.current.filter(i => budget.terms.includes(i)), ...budget.terms.filter(i => !order.current.includes(i))], inRest = new Set(split(v.parts).rest.map(p => p.id)), parts = new Map(v.parts.map(p => [p.id, p])), bad = v.status === "break";
  const share = n => `${(100 * n).toFixed(n < .1 || (n > .985 && n < 1.015 && n !== 1) ? 1 : 0)}%`;
  const line = (itemId, isLimit) => {
    const item = snap.byId.get(itemId), to = rowOfItem(itemId), row = snap.rows.find(r => r.id === to), w = trial.find(x => x.req_id === itemId), p = parts.get(itemId), key = inRest.has(itemId) ? "rest" : itemId, c = colors.current.get(itemId);
    return <tr key={itemId} className={(isLimit ? "limit-row" : "") + (lit === key ? " on" : "")} onMouseEnter={() => setLit(isLimit ? null : key)} onMouseLeave={() => setLit(null)}>
      <td><i className="chip" style={{ background: isLimit ? "none" : c === undefined ? "#2A3E5F" : PARTS[c][0] }} /><a className="link" href={"#/requirements/" + to}>{item.name}</a></td><td className="n">{rule(item)}</td>
      <td className="n"><Try item={item} change={w} type={type} /></td><td className="n">{p && v.used !== null ? share(p.number / v.limit_number) : isLimit && v.total ? `${share(v.used || 0)} used` : ""}</td><td className="n">{p ? p.reach || "not enough alone" : ""}</td>
      <td className="src small quiet nowrap">{row?.statement ? `${row.ref}, page ${row.page}` : item.source === "pdf" ? `page ${item.page}` : item.source === "csv" ? "CSV" : "by hand"}</td></tr>;
  };
  return <>
    {trial.length > 0 && <div className="trial glass"><span>Trying {count(trial.length, "change")}. Your saved values are untouched.</span><button className="link" onClick={clear}>Clear</button><button className="link" onClick={keep}>Keep as the new values</button></div>}
    <h1 className="of">{budget.name}</h1><Roll text={cap(v.message)} className={"verdict" + (bad ? " bad" : "")} />
    <p className="sum" aria-live="polite">{v.total} of the {v.limit.replace(/^[<>=]+ /, "")} {v.side === "min" ? "needed" : "allowed"}</p>
    <div className="tube-space"><Tube view={v} nameOf={nameOf} colors={colors.current} onDrag={drag} lit={lit} onHover={setLit} /></div>
    <p className="quiet hint">Drag the edge of a part to change it, or type a number below.</p>
    <div className="table-wrap parts"><table><thead><tr><th>Part</th><th className="n">Saved</th><th className="n">Try</th><th className="n">Share of limit</th><th className="n">{v.side === "min" ? (bad ? "Must rise to" : "Can drop to") : bad ? "Must drop to" : "Can go up to"}</th><th>Source</th></tr></thead><tbody>{ids.map(i => line(i))}{line(budget.limit, true)}</tbody></table></div>
    {bad && <Fixes {...{ budget, trial, nameOf, budgetOf, use }} />}
    {trial.length > 0 && <Chain {...{ budget, views, chain, snap, nameOf, budgetOf }} />}
    <Tools budget={budget} />
  </>;
}
// Small repairs, worked out and checked by the engine. Parts that cannot change are left alone.
function Fixes({ budget, trial, nameOf, budgetOf, use }) {
  const [found, setFound] = useState(null), [fixed, setFixed] = useState(() => new Set()), mine = useRef(0);
  useEffect(() => {
    const turn = ++mine.current, p = state.project, used = new Set(p.budgets.flatMap(b => [...b.terms, b.limit]));
    api("/api/fixes", { items: p.items.filter(i => used.has(i.id)), budgets: p.budgets, what_if: trial, budget: budget.id, fixed: [...fixed] }).then(r => { if (turn === mine.current) setFound(r.fixes); }, () => { if (turn === mine.current) setFound([]); });
  }, [trial, budget, fixed]);
  const lock = id => { const next = new Set(fixed); next.has(id) ? next.delete(id) : next.add(id); setFixed(next); };
  const title = w => w.kind === "all" ? "Share it between all parts" : w.kind === "limit" ? "Move the limit" : w.kind === "two" ? "Share it between the two biggest" : `Change only ${nameOf(w.changes[0].req_id)}`;
  if (!found) return null;
  return <section className="also fixes"><h2>Ways to fix it</h2>
    {found.map(w => <div key={w.kind + w.changes.map(c => c.req_id)} className="fix"><div><b>{title(w)}</b><p>{w.changes.slice(0, 4).map((c, n) => <span key={c.req_id}>{n > 0 && ", "}{w.changes.length > 1 && nameOf(c.req_id) + " "}{c.old} to <strong>{c.new_value} {c.unit}</strong></span>)}{w.changes.length > 4 && `, and ${w.changes.length - 4} more`}</p></div>
      <span className="say">{w.percent < .1 ? "under 0.1" : w.percent.toFixed(1)}% change</span><span className={"say" + (w.also.length ? " warn" : "")}>{w.also.length ? `Breaks ${w.also.map(b => budgetOf(b).name).join(", ")}` : "Nothing else breaks"}</span><button className="btn" onClick={() => use(w.changes)}>Try it</button></div>)}
    {!found.length && <p className="quiet">No single small change repairs this with the parts that may change.</p>}
    <details><summary>Keep some parts as they are</summary><div className="locks">{[...new Set(budget.terms), budget.limit].map(id => <label key={id}><input type="checkbox" checked={fixed.has(id)} onChange={() => lock(id)} />{nameOf(id)}</label>)}</div></details>
  </section>;
}

// Everything the changes on trial reach: budgets through the numbers, requirements through accepted links.
function Chain({ budget, views, chain, snap, nameOf, budgetOf }) {
  const here = chain.budgets.find(x => x.budget === budget.id), rest = chain.budgets.filter(x => x.budget !== budget.id && budgetOf(x.budget)), view = id => views.find(v => v.id === id), texts = chain.texts.filter(t => snap.rowById.has(t.id)), [all, setAll] = useState(false);
  if (!rest.length && !texts.length && !here?.needs) return null;
  return <section className="also"><h2>Chain reaction</h2>
    {here?.needs && <p className="lead">To keep this change, {nameOf(here.limit)} would have to move to {here.needs}.</p>}
    {rest.map(x => <a key={x.budget} className={"margin-row" + (x.broken ? " bad" : "")} href={"#/budgets/" + x.budget}><span className="name">{budgetOf(x.budget).name}</span><span className="quiet">{x.step > 1 ? `if ${nameOf(x.because)} moves with it` : view(x.budget) ? `was ${view(x.budget).before.message}` : ""}</span><span className="say">{x.message}</span></a>)}
    {texts.length > 0 && <><h3>{count(texts.length, "linked requirement")} to check again</h3><ul className="reached">{(all ? texts : texts.slice(0, 8)).map(t => { const r = snap.rowById.get(t.id); return <li key={t.id} style={{ "--step": Math.min(t.step, 5) - 1 }}><a className="link" href={"#/requirements/" + t.id}>{r.ref}</a> {r.text.replace(r.ref, "").trim()} <span className="quiet small">through {snap.rowById.get(t.from).ref}</span></li>; })}</ul>{texts.length > 8 && !all && <button className="btn" onClick={() => setAll(true)}>Show all {texts.length}</button>}</>}
  </section>;
}
// Keeps exactly what is typed while it has the focus. Otherwise it follows the value on trial.
function Try({ item, change: w, type }) {
  const live = w ? w.new_value + (w.unit !== item.unit ? " " + w.unit : "") : item.value, [draft, setDraft] = useState(null), [wrong, setWrong] = useState(false);
  const enter = async text => { setDraft(text); const ok = await type(item, text); setWrong(!ok); };
  const step = e => {
    const way = { ArrowUp: 1, ArrowDown: -1 }[e.key], m = way && /^(-?\d*\.?\d+)(.*)$/.exec((draft ?? live).trim());
    if (!m) return;
    e.preventDefault();
    const places = (m[1].split(".")[1] || "").length; enter((Number(m[1]) + way * (e.shiftKey ? 10 : 1) / 10 ** places).toFixed(places) + m[2]);
  };
  return <><input type="text" inputMode="decimal" className={(w ? "changed" : "") + (wrong && draft !== null ? " wrong" : "")} aria-label={`Try a new value for ${item.name}, in ${item.unit}`} value={draft ?? live} onFocus={() => setDraft(live)} onBlur={() => { setDraft(null); setWrong(false); }} onChange={e => enter(e.target.value)} onKeyDown={step} /><span className="unit" style={{ visibility: w && w.unit !== item.unit ? "hidden" : "" }}> {item.unit}</span></>;
}
const Tools = ({ budget }) => <div className="row foot"><button className="btn" onClick={() => editBudget(budget)}>Edit budget</button><a className="btn" href={"#/map/" + budget.id}>Show on map</a><button className="btn" onClick={() => { change(p => { p.budgets = p.budgets.filter(b => b.id !== budget.id); }, `${budget.name} deleted`); go("budgets"); }}>Delete</button></div>;
const Formula = ({ terms, limit, snap, nameOf }) => { const l = snap.byId.get(limit); return <p className="formula">{terms.map((t, n) => <span key={t}>{n > 0 && " + "}<b>{nameOf(t)}</b></span>)} must be {l ? plain(l.op) : "within"} <b>{l ? `${l.value} ${l.unit}` : limit}</b>{l && ` (${l.name})`}</p>; };
const Idea = ({ idea: i, nameOf, snap }) => <><p className="of">Suggested budget</p><h1 className="huge-text">{cap(nameOf(i.limit))}</h1><p className="sum">These look like parts of one limit. Is this formula right?</p><Formula {...i} {...{ snap, nameOf }} />
  <div className="row"><button className="btn main big" onClick={() => { const id = newId(); change(p => { p.budgets = [...p.budgets, { id, name: cap(nameOf(i.limit)), terms: i.terms, limit: i.limit, confirmed: true }]; }, "Budget added"); go("budgets/" + id); }}>Yes, use it</button><button className="btn big" onClick={() => editBudget({ name: cap(nameOf(i.limit)), terms: i.terms, limit: i.limit })}>Change it first</button></div></>;
function Unfinished({ budget, view: v, snap, nameOf }) {
  const waiting = [...budget.terms, budget.limit].map(i => snap.byId.get(i)).filter(i => i && i.status !== "accepted");
  return <><p className="of">{budget.confirmed ? "Cannot be calculated" : "Not confirmed yet"}</p><h1 className="huge-text">{budget.name}</h1><Formula {...budget} {...{ snap, nameOf }} />
    {waiting.length ? <p>{count(waiting.length, "value")} in this budget still {waiting.length === 1 ? "needs" : "need"} your review: {waiting.map((i, n) => <span key={i.id}>{n > 0 && ", "}<a className="link" href={"#/requirements/" + rowOfItem(i.id)}>{i.name}</a></span>)}.</p> : budget.confirmed && <p>{cap(v.message)}.</p>}
    <div className="row" style={{ marginTop: 22 }}>{waiting.length > 0 && <button className="btn main" onClick={() => change(p => patchItems(p, waiting.map(i => i.id), { status: "accepted" }), `${count(waiting.length, "value")} accepted`)}>Accept them</button>}
      {!budget.confirmed && <button className={"btn" + (waiting.length ? "" : " main")} onClick={() => change(p => { p.budgets = p.budgets.map(b => b.id === budget.id ? { ...b, confirmed: true } : b); }, "Budget confirmed")}>Confirm this formula</button>}</div><Tools budget={budget} /></>;
}
const Nothing = () => state.snap.project.statements.length > 0 && !state.snap.result.adds_up ? <div className="empty"><h2 className="huge-text">Nothing to add up</h2><p className="lead">No values in this document clearly share one limit. That is normal when it describes what a system does, rather than its mass, power or timing. You can still see which requirements depend on each other.</p><div className="row"><button className="btn main big" onClick={() => go("map/links")}>Find links</button><button className="btn big" onClick={() => editBudget()}>Make a budget by hand</button></div></div> : <div className="empty"><h2 className="huge-text">No budgets yet</h2><p className="lead">A budget adds up values that share one limit, such as the mass of every part. Accept some values first, then make one here.</p><div className="row"><button className="btn main big" onClick={() => editBudget()}>Make a budget</button><button className="btn big" onClick={() => go("requirements?show=review")}>Review values</button></div></div>;

// ---------- editing ----------
export function editBudget(budget) {
  const ready = state.project.items.filter(i => i.status === "accepted"), limits = ready.filter(i => i.kind === "limit");
  if (ready.length < 2 || !limits.length) return note("Accept at least two values first. One must be a limit, such as \u201cat most 20 ms\u201d.", { bad: true });
  dialog(budget?.id ? "Edit budget" : "New budget", close => <Edit {...{ budget, ready, limits, close }} />);
}
function Edit({ budget, ready, limits, close }) {
  const [chosen, setChosen] = useState(() => new Set(budget?.terms || [])), [look, setLook] = useState(""), [wrong, setWrong] = useState("");
  const first = useRef(chosen).current, hits = useMemo(() => ready.filter(i => `${i.name} ${i.value} ${i.unit}`.toLowerCase().includes(look.toLowerCase())).sort((a, b) => first.has(b.id) - first.has(a.id)), [look]);
  const submit = e => {
    e.preventDefault();
    const limit = e.target.elements.limit.value, name = e.target.elements.name.value.trim();
    if (!chosen.size) return setWrong("Choose at least one part.");
    if (chosen.has(limit)) return setWrong("The limit cannot also be one of the parts.");
    const id = budget?.id || newId(), next = { id, name, terms: ready.filter(i => chosen.has(i.id)).map(i => i.id), limit, confirmed: true };
    change(p => { p.budgets = budget?.id ? p.budgets.map(b => b.id === id ? next : b) : [...p.budgets, next]; }, "Budget saved"); close(); go("budgets/" + id);
  };
  return <form onSubmit={submit}><label className="field">Name<input type="text" name="name" defaultValue={budget?.name || ""} required placeholder="Total mass" /></label>
    <div className="field"><div className="row"><input type="search" placeholder="Search values" aria-label="Search values" value={look} onChange={e => setLook(e.target.value)} /><span className="small quiet">{chosen.size} chosen</span></div>
      <div className="pick">{hits.slice(0, 150).map(i => <label key={i.id}><input type="checkbox" checked={chosen.has(i.id)} onChange={e => { const n = new Set(chosen); e.target.checked ? n.add(i.id) : n.delete(i.id); setChosen(n); }} /><span>{i.name}</span><span className="quiet">{rule(i)}</span></label>)}{hits.length > 150 && <p className="small quiet">{hits.length - 150} more. Search to narrow them down.</p>}</div></div>
    <label className="field">Must stay within<select name="limit" required defaultValue={budget?.limit || ""}><option value="">Choose a limit</option>{limits.map(i => <option key={i.id} value={i.id}>{i.name}, {rule(i)}</option>)}</select></label><p className="error" role="alert">{wrong}</p>
    <div className="ends"><button type="button" className="btn" onClick={() => close()}>Cancel</button><button className="btn main">{budget?.id ? "Save" : "Add budget"}</button></div></form>;
}
