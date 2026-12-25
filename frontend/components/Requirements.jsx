"use client";
import { useEffect, useMemo, useRef, useState } from "react";
import { useStore, state, change, patchItems, api, rowOfItem, go, route } from "../lib/store";
import { count, OPS, rule, dialog, KINDS, TYPES } from "../lib/ui";
import { arrange, setRows } from "../lib/field";
import { setMood, useEntrance } from "../lib/motion";
import { ask } from "./Layers";
import { LinksOf } from "./Links";
import { showPage } from "./Page";

const HEIGHT = 60;
const SHOWS = [["all", "All", () => true], ["review", "To review", r => r.review], ["unclear", "Unclear", r => r.flags.length > 0], ["values", "With values", r => r.live.length > 0], ["conflict", "Conflicts", r => r.clash.length > 0], ["linked", "Linked", r => r.links.length > 0]];
const lead = r => { const at = r.statement?.ref ? r.text.indexOf(r.ref) : -1; return at < 0 || at > 3 ? 0 : at + r.ref.length + /^[\s\]):.]*/.exec(r.text.slice(at + r.ref.length))[0].length; };
const standing = r => r.broken ? ["In a broken budget", "Breaks", 1] : r.clash.length ? ["Possible conflict", "Conflict", 1] : r.review ? ["To review", "To review"] : r.live.length ? ["Accepted", "Accepted"] : r.items.length ? ["Rejected", "Rejected"] : ["", ""];
const fromRoute = at => { const get = k => at.query.get(k) || ""; return { show: get("show") || "all", kind: get("kind"), q: get("q"), group: get("group"), type: get("type") }; };

export default function Requirements() {
  const { snap } = useStore(), at = route(), [see, setSee] = useState(() => fromRoute(at)), [current, setCurrent] = useState(at.id || null), [checked, setChecked] = useState(() => new Set());
  const scroll = useRef(null), search = useRef(null), side = useRef(null), jump = useRef(at.id ? "middle" : ""), spot = useRef(0), [win, setWin] = useState([0, 20]), page = useEntrance("requirements"), [sheet, setSheet] = useState(!!at.id);
  useEffect(() => { setRows(snap.rows); }, [snap.rows]);
  useEffect(() => { setMood("dusk"); arrange("sea", { alpha: .28 }); }, []);
  // A link inside the app sets the filters, or picks one requirement.
  const seen = useRef(at.key);
  useEffect(() => { if (seen.current === at.key) return; seen.current = at.key; if (at.id) { if (!snap.rows.some(r => r.id === at.id && passes(r, see))) setSee({ show: "all", kind: "", q: "", group: "", type: "" }); jump.current = "middle"; setCurrent(at.id); setSheet(true); } else { setSheet(false); setSee(fromRoute(at)); setCurrent(null); setChecked(new Set()); if (scroll.current) scroll.current.scrollTop = 0; } }, [at.key]);

  const rows = useMemo(() => snap.rows.filter(r => passes(r, see)), [snap.rows, see]);
  const found = rows.findIndex(r => r.id === current), n = found >= 0 ? found : Math.min(spot.current, rows.length - 1), row = rows[n];
  if (found >= 0) spot.current = found;
  useEffect(() => { if (row && row.id !== current) setCurrent(row.id); }, [row?.id]);
  const picked = useMemo(() => checked.size ? rows.filter(r => checked.has(r.id)) : [], [rows, checked]);
  const look = () => { const s = scroll.current; if (s) { const next = [Math.max(0, Math.floor(s.scrollTop / HEIGHT) - 6), Math.ceil((s.scrollTop + s.clientHeight) / HEIGHT) + 6]; setWin(w => w[0] === next[0] && w[1] === next[1] ? w : next); } };
  useEffect(() => { look(); const eye = new ResizeObserver(look); eye.observe(scroll.current); return () => eye.disconnect(); }, []);
  useEffect(() => {
    const s = scroll.current, top = n * HEIGHT, how = jump.current; jump.current = "";
    if (how === "middle") s.scrollTop = Math.max(0, top - s.clientHeight / 2);
    else if (how === "near") { if (top < s.scrollTop) s.scrollTop = top; else if (top + HEIGHT > s.scrollTop + s.clientHeight) s.scrollTop = top + HEIGHT - s.clientHeight; }
    look();
  }, [current, rows]);
  useEffect(() => { if (side.current) side.current.scrollTop = 0; }, [current]);

  const filter = next => { setSee({ ...see, ...next }); scroll.current.scrollTop = 0; };
  const tick = id => { const next = new Set(checked); next.has(id) ? next.delete(id) : next.add(id); setChecked(next); };
  const pick = (id, how) => { jump.current = how || ""; setCurrent(id); if (!how) setSheet(true); };
  function keys(e) {
    if (e.ctrlKey || e.metaKey || e.altKey || e.target !== e.currentTarget) return;
    const step = { ArrowDown: 1, j: 1, ArrowUp: -1, k: -1, PageDown: 12, PageUp: -12 }[e.key];
    if (step || e.key === "Home" || e.key === "End") { e.preventDefault(); const next = step ? rows[Math.max(0, Math.min(rows.length - 1, n + step))] : rows.at(e.key === "Home" ? 0 : -1); if (next) pick(next.id, "near"); }
    else if (e.key === "/") { e.preventDefault(); search.current.focus(); }
    else if (row && (e.key === "x" || e.key === " ")) { e.preventDefault(); tick(row.id); }
    else if (row?.items.length && (e.key === "a" || e.key === "r")) { const status = e.key === "a" ? "accepted" : "rejected"; change(p => patchItems(p, row.items.map(i => i.id), { status }), `${row.ref} ${status}`); }
  }
  const groups = useMemo(() => [...new Set(snap.rows.map(r => r.groupName))], [snap.rows]), types = useMemo(() => Object.keys(TYPES).filter(t => snap.rows.some(r => r.type === t)), [snap.rows]), tally = useMemo(() => { const base = snap.rows.filter(r => passes(r, { ...see, show: "all", kind: "" })); return SHOWS.map(s => base.filter(s[2]).length); }, [snap.rows, see]);
  const values = picked.flatMap(r => r.items), act = (status, word) => { const ids = values.filter(i => i.status !== status).map(i => i.id); setChecked(new Set()); if (ids.length) change(p => patchItems(p, ids, { status }), `${count(ids.length, "value")} ${word}`); };
  const rename = async () => { const name = await ask("Rename group", see.group), old = see.group; if (name) { setSee({ ...see, group: name }); change(p => { p.groups = p.groups.map(g => g.name === old ? { ...g, name } : g); }, "Group renamed"); } };
  const done = see.show === "review" && !see.q && !see.group;
  return <div className="split" ref={page}>
    <section className="table-side" data-in>
      <div className="bar-tools">{picked.length ? <><b>{picked.length.toLocaleString("en")} selected</b><button className="btn main" disabled={!values.length} onClick={() => act("accepted", "accepted")}>Accept {count(values.length, "value")}</button><button className="btn" disabled={!values.length} onClick={() => act("rejected", "rejected")}>Reject</button><button className="btn" disabled={!picked.some(r => r.statement)} onClick={() => move(picked, () => setChecked(new Set()))}>Move to group</button><button className="link" onClick={() => setChecked(new Set())}>Clear selection</button></>
        : <><input ref={search} type="search" placeholder="Search" aria-label="Search requirements" value={see.q} onChange={e => filter({ q: e.target.value })} />
          <div className="filters" role="group" aria-label="Show">{SHOWS.map(([key, title], i) => <button key={key} aria-pressed={see.show === key} onClick={() => filter({ show: key, kind: "" })}>{title}<small>{tally[i].toLocaleString("en")}</small></button>)}</div>
          {see.show === "unclear" && <select aria-label="Kind of problem" value={see.kind} onChange={e => filter({ kind: e.target.value })}><option value="">Every problem</option>{Object.entries(KINDS).map(([k, t]) => <option key={k} value={k}>{t}</option>)}</select>}
          <select aria-label="Group" value={see.group} onChange={e => filter({ group: e.target.value })}><option value="">All groups</option>{groups.map(g => <option key={g} value={g}>{g}</option>)}</select>
          {types.length > 0 && <select aria-label="Type" value={see.type || ""} onChange={e => filter({ type: e.target.value })}><option value="">All types</option>{types.map(t => <option key={t} value={t}>{TYPES[t]}</option>)}</select>}
          {see.group && snap.project.groups.some(g => g.name === see.group) && <button className="link" onClick={rename}>Rename group</button>}</>}</div>
      <div className="grid header"><input type="checkbox" aria-label="Select every row shown" checked={picked.length > 0 && picked.length === rows.length} ref={el => { if (el) el.indeterminate = picked.length > 0 && picked.length < rows.length; }} onChange={e => setChecked(new Set(e.target.checked ? rows.map(r => r.id) : []))} /><span className="h-id">Number</span><span>Requirement</span><span>Value</span><span className="g-col h-words">Unclear words</span><span className="h-st">Status</span></div>
      <div className="scroll" ref={scroll} tabIndex={0} role="listbox" aria-label="Requirements" aria-activedescendant={row ? "row-" + row.id : undefined} onScroll={look} onKeyDown={keys}><div className="spacer" style={{ height: rows.length * HEIGHT }}>
        {!rows.length && <div className="empty"><h2>{done ? "Everything is reviewed" : "Nothing matches"}</h2><p>{done ? "Every value has been accepted or rejected." : "Try another word, or show all groups."}</p><div className="row">{done ? <button className="btn main" onClick={() => go("budgets")}>Go to budgets</button> : <button className="btn" onClick={() => filter({ show: "all", kind: "", q: "", group: "", type: "" })}>Show everything</button>}</div></div>}
        {rows.slice(win[0], win[1]).map((r, i) => { const st = standing(r); return <div key={r.id} className="grid line" id={"row-" + r.id} role="option" aria-selected={r.id === row?.id} aria-setsize={rows.length} aria-posinset={win[0] + i + 1} style={{ top: (win[0] + i) * HEIGHT }} onClick={e => { if (e.target.type !== "checkbox") pick(r.id); }}>
          <input type="checkbox" tabIndex={-1} checked={checked.has(r.id)} aria-label={`Select ${r.ref}`} onChange={() => tick(r.id)} /><span className="id">{r.ref}</span><span title={r.text}>{r.text.slice(lead(r))}</span><span className="val" title={r.value}>{r.value}</span><span className="g-col words-cell">{[...new Set(r.flags.map(f => f.kind === "several" ? "several in one" : f.words))].join(", ")}</span><span className={"st" + (st[2] ? " bad" : "")} title={st[0]}>{st[1]}</span></div>; })}
      </div></div>
    </section>
    {sheet && <div className="shade" onClick={() => setSheet(false)} />}
    <aside className={"side glass" + (sheet ? " up" : "")} aria-label="Selected requirement" ref={side} data-in><button className="btn shut" onClick={() => setSheet(false)}>Close</button>{row ? <Panel key={row.id} row={row} snap={snap} /> : <p className="quiet">Select a requirement to see its source.</p>}</aside>
  </div>;
}
const passes = (r, s) => SHOWS.find(x => x[0] === s.show)[2](r) && (!s.kind || r.flags.some(f => f.kind === s.kind)) && (!s.group || r.groupName === s.group) && (!s.type || r.type === s.type) && (!s.q || r.find.includes(s.q.toLowerCase()));

function move(picked, after) {
  const ids = new Set(picked.filter(r => r.statement).map(r => r.id)), groups = state.project.groups;
  dialog("Move to group", close => {
    const submit = e => {
      e.preventDefault();
      const f = e.target.elements, name = f.name.value.trim(), to = f.group.value;
      if (!to && !name) return f.name.focus();
      const id = to || `P-${Date.now().toString(36)}`; after();
      change(p => { if (!to) p.groups = [...p.groups, { id, name }]; p.statements = p.statements.map(s => ids.has(s.id) ? { ...s, group: id } : s); }, `${count(ids.size, "requirement")} moved`); close();
    };
    return <form onSubmit={submit}><label className="field">Group<select name="group" onChange={e => { e.target.form.elements.name.hidden = e.target.value !== ""; }}>{groups.map(g => <option key={g.id} value={g.id}>{g.name}</option>)}<option value="">New group</option></select></label><input type="text" name="name" placeholder="Name of the new group" hidden={groups.length > 0} /><div className="ends"><button type="button" className="btn" onClick={() => close()}>Cancel</button><button className="btn main">Move</button></div></form>;
  });
}

// ---------- the chosen requirement ----------
function Panel({ row, snap }) {
  const p = snap.project, uses = p.budgets.filter(b => row.items.some(i => b.limit === i.id || b.terms.includes(i.id))), text = []; let from = lead(row);
  for (const f of row.flags) { if (f.start < from) continue; text.push(row.text.slice(from, f.start), <mark key={f.start}>{row.text.slice(f.start, f.end)}</mark>); from = f.end; }
  text.push(row.text.slice(from));
  const own = fn => p => { p.statements = p.statements.map(s => s.id === row.id ? fn(s) : s); };
  return <div className="panel">
    <p className="small quiet"><b>{row.ref}</b>{row.doc ? ` \u00b7 ${row.doc}, page ${row.page}` : ` \u00b7 ${row.groupName}`}</p><p className="quote">{text}</p>
    {row.doc && row.page && <button className="btn" onClick={() => showPage({ doc: row.doc, page: row.page, text: row.text })}>See it on page {row.page}</button>}
    {row.statement && p.groups.length > 0 && <label className="field">Group<select value={row.group || ""} onChange={e => { const group = e.target.value; change(own(s => ({ ...s, group })), "Moved"); }}>{p.groups.map(g => <option key={g.id} value={g.id}>{g.name}</option>)}</select></label>}
    {row.statement && <label className="field">{row.type && !row.statement.type ? "Type, a guess" : "Type"}<select value={row.type} onChange={e => { const type = e.target.value || null; change(own(s => ({ ...s, type })), "Type changed"); }}><option value="">Not sure</option>{Object.entries(TYPES).map(([k, t]) => <option key={k} value={k}>{t}</option>)}</select></label>}
    {row.flags.length > 0 && <section><h3>Unclear wording</h3>{row.flags.map(f => <div key={f.kind + f.start} className="ask"><b>{f.kind === "several" ? KINDS.several : `\u201c${f.words}\u201d`}</b><p>{f.ask}</p><button className="link small quiet" onClick={() => change(own(s => ({ ...s, ignored: [...s.ignored, `${f.kind}:${f.words.toLowerCase()}`] })), "Flag dismissed")}>Dismiss</button></div>)}</section>}
    {row.items.length > 0 && <section><h3>{row.items.length === 1 ? "Value" : "Values"}</h3>{row.items.map(i => <Value key={[i.id, i.name, i.op, i.value, i.unit].join()} item={i} />)}</section>}
    {row.clash.length > 0 && <section><h3>Possible conflict</h3>{row.clash.map(c => { const other = snap.byId.get(c.other), to = rowOfItem(c.other), r = snap.rows.find(x => x.id === to); return <div key={c.other} className="ask"><b>{c.why}</b><p><button className="link" onClick={() => go("requirements/" + to)}>{r.ref}: {rule(other)}</button>. {r.text}</p></div>; })}</section>}
    <LinksOf row={row} snap={snap} />
    {uses.length > 0 && <section><h3>Used in</h3>{uses.map(b => <p key={b.id}><a className="link" href={"#/budgets/" + b.id}>{b.name}</a> <span className="quiet">{snap.result.budgets.find(x => x.id === b.id).message}</span></p>)}</section>}
  </div>;
}
function Value({ item }) {
  const [wrong, setWrong] = useState(""), same = item.value === item.original_value.replaceAll(",", "") && item.unit === item.original_unit;
  const submit = async e => { e.preventDefault(); try { const next = await api("/api/item", { item, ...Object.fromEntries(new FormData(e.target)) }); setWrong(""); change(p => patchItems(p, [item.id], next), `${next.name} ${item.status === "accepted" ? "saved" : "accepted"}`); } catch (error) { setWrong(error.message); } };
  return <form className="value-edit" onSubmit={submit}><label className="field">Name<input type="text" name="name" defaultValue={item.name} /></label>
    <div className="nums"><label className="field">Rule<select name="op" defaultValue={item.op}>{OPS.map(([v, t]) => <option key={v} value={v}>{t}</option>)}</select></label><label className="field">Number<input type="text" name="value" inputMode="decimal" defaultValue={item.value} /></label><label className="field">Unit<input type="text" name="unit" defaultValue={item.unit} /></label></div>
    {!same && <p className="small quiet">Written as {item.original_value} {item.original_unit}</p>}{wrong && <p className="error small" role="alert">{wrong}</p>}
    <div className="row"><button className={"btn" + (item.status === "suggested" ? " main" : "")}>{item.status === "accepted" ? "Save" : "Accept"}</button>{item.status !== "rejected" ? <button type="button" className="btn" onClick={() => change(p => patchItems(p, [item.id], { status: "rejected" }), `${item.name} rejected`)}>Reject</button> : <span className="small quiet">Rejected</span>}</div></form>;
}
