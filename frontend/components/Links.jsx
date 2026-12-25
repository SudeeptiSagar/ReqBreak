"use client";
// Links between requirements: finding, checking and adding them.
import { useState } from "react";
import { change, linksOf, samePair, go, state } from "../lib/store";
import { count, dialog, note } from "../lib/ui";
import { findLinks, setLink, swapLink } from "../lib/actions";

const cut = (s, n) => s.length > n ? s.slice(0, n - 1).trimEnd() + "\u2026" : s;
const own = r => r.statement?.ref && r.text.indexOf(r.ref) >= 0 && r.text.indexOf(r.ref) < 4 ? r.text.slice(r.text.indexOf(r.ref) + r.ref.length).replace(/^[\s\]):.]+/, "") : r.text;
export const relation = (link, id) => link.kind === "conflict" ? "Conflicts with" : link.kind === "duplicate" ? "Says the same as" : link.a === id ? "Needs" : "Needed by";

// The words that prove the link, marked where they stand.
export function Proof({ text, quote }) {
  const at = quote ? text.toLowerCase().indexOf(quote.toLowerCase()) : -1;
  return at < 0 ? text : <>{text.slice(0, at)}<mark>{text.slice(at, at + quote.length)}</mark>{text.slice(at + quote.length)}</>;
}

export function LinksOf({ row, snap }) {
  const link = () => addLink(row, snap);
  if (!row.statement) return null;
  return <section><h3>Linked requirements</h3>{row.links.map(x => { const other = snap.rowById.get(x.a === row.id ? x.b : x.a); return <div key={other.id} className="ask"><p className="small quiet">{relation(x, row.id)}{x.status === "suggested" && ", not confirmed"}</p><p><button className="link" onClick={() => go("requirements/" + other.id)}>{other.ref}</button> {cut(own(other), 170)}</p>
      <p className="row small">{x.status === "suggested" && <button className="link" onClick={() => setLink(x, "accepted")}>Accept</button>}<button className="link quiet" onClick={() => setLink(x, "rejected")}>{x.status === "suggested" ? "Reject" : "Remove"}</button>{x.kind === "depends" && <button className="link quiet" onClick={() => swapLink(x)}>Swap direction</button>}</p></div>; })}
    <div className="row"><button className="btn" onClick={link}>Add a link</button>{row.links.some(x => x.status === "accepted") && <a className="btn" href={"#/map/" + row.id}>Show on map</a>}</div></section>;
}

function addLink(row, snap) { dialog("Add a link", close => <Pick {...{ row, snap, close }} />); }
function Pick({ row, snap, close }) {
  const [look, setLook] = useState(""), [kind, setKind] = useState("needs"), [to, setTo] = useState(null), words = look.toLowerCase();
  const hits = words.length > 1 ? snap.rows.filter(r => r.statement && r.id !== row.id && r.find.includes(words)).slice(0, 40) : [];
  const save = e => { e.preventDefault(); if (!to) return; const [a, b] = kind === "needed" ? [to, row.id] : [row.id, to], link = { a, b, kind: { needs: "depends", needed: "depends" }[kind] || kind, quote: "", found_by: "person", status: "accepted" };
    change(p => { p.links = [...linksOf(p).filter(x => !samePair(x, link)), link]; }, "Link added"); close(); };
  return <form onSubmit={save}><label className="field">{row.ref}<select value={kind} onChange={e => setKind(e.target.value)}><option value="needs">needs</option><option value="needed">is needed by</option><option value="conflict">conflicts with</option><option value="duplicate">says the same as</option></select></label>
    <input type="search" placeholder="Search the other requirement" aria-label="Search the other requirement" value={look} onChange={e => { setLook(e.target.value); setTo(null); }} autoFocus />
    <div className="pick">{hits.map(r => <label key={r.id}><input type="radio" name="to" checked={to === r.id} onChange={() => setTo(r.id)} /><span>{r.ref}</span><span className="quiet">{cut(own(r), 90)}</span></label>)}</div>
    <div className="ends"><button type="button" className="btn" onClick={() => close()}>Cancel</button><button className="btn main" disabled={!to}>Add link</button></div></form>;
}

// Everything still waiting for a person, a screenful at a time.
export function ReviewLinks({ snap, busy, hosted }) {
  const wait = linksOf(snap.project).filter(x => x.status === "suggested" && snap.rowById.has(x.a) && snap.rowById.has(x.b)), shown = wait.slice(0, 12);
  const all = () => { const mine = new Set(shown); change(p => { p.links = linksOf(p).map(x => mine.has(x) ? { ...x, status: "accepted" } : x); }, `${count(shown.length, "link")} accepted`); };
  const Side = ({ id, quote }) => { const r = snap.rowById.get(id); return <p><a className="link small" href={"#/requirements/" + id}>{r.ref}</a><br /><Proof text={own(r)} quote={quote} /></p>; };
  return <section className="review-links">
    <div className="row"><h2>{wait.length ? `${count(wait.length, "link")} to check` : "Find links"}</h2><button className={"btn" + (wait.length ? "" : " main big")} disabled={busy} onClick={findLinks}>{busy ? "Looking" : wait.length || linksOf(snap.project).length ? "Look again" : "Find links"}</button>{shown.length > 1 && <button className="btn" onClick={all}>Accept these {shown.length}</button>}</div>
    {!wait.length && <p className="quiet">{hosted ? "Finds references such as \u201csee SRS-159\u201d and sentences that say the same thing. On your own computer, a local model also finds links that are only implied." : "Finds references, repeated sentences and requirements that need each other. The marked words show why."}</p>}
    {shown.map(x => <div key={x.a + x.b} className="pair"><Side id={x.a} quote={x.quote} /><span className="how">{{ depends: "needs", conflict: "conflicts with", duplicate: "says the same as" }[x.kind]}</span><Side id={x.b} quote={x.quote} /><div className="row"><button className="btn main" onClick={() => setLink(x, "accepted")}>Accept</button><button className="btn" onClick={() => setLink(x, "rejected")}>Reject</button>{x.kind === "depends" && <button className="btn" onClick={() => swapLink(x)}>Swap</button>}</div></div>)}
    {wait.length > shown.length && <p className="quiet">{(wait.length - shown.length).toLocaleString("en")} more after these.</p>}
  </section>;
}
