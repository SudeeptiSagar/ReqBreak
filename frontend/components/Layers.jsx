"use client";
// Messages, dialogs and the pointer tip.
import { useEffect, useLayoutEffect, useReducer, useRef, useState } from "react";
import { layers, dialog } from "../lib/ui";

export function Layers() {
  const [, redraw] = useReducer(n => n + 1, 0), { note } = layers;
  layers.listen = redraw;
  const close = () => { layers.note = null; redraw(); };
  useEffect(() => { if (note && !note.bad) { const t = setTimeout(() => { if (layers.note === note) close(); }, 7000); return () => clearTimeout(t); } }, [note]);
  return <>
    <div id="notes" role="status" aria-live="polite">{note && <div key={note.key} className={"note glass" + (note.bad ? " bad" : "")}><span>{note.text}</span>
      {note.undo && <button className="link" onClick={() => { close(); note.undo(); }}>Undo</button>}{note.bad && <button className="link" onClick={close}>Close</button>}</div>}</div>
    {layers.dialogs.map(d => <Dialog key={d.key} {...d} />)}
  </>;
}
function Dialog({ title, render, resolve, key: _, ...d }) {
  const ref = useRef(null), answer = useRef(undefined);
  useEffect(() => { ref.current.showModal(); }, []);
  const done = () => { layers.dialogs = layers.dialogs.filter(x => x.resolve !== resolve); layers.listen(); resolve(answer.current); };
  return <dialog ref={ref} className="glass" aria-label={title} onClose={done}><h2>{title}</h2>{render(a => { answer.current = a; ref.current.close(); })}</dialog>;
}
export const confirmBox = (title, text, yes) => dialog(title, close => <div><p>{text}</p><div className="ends"><button className="btn" onClick={() => close(false)}>Cancel</button><button className="btn main" onClick={() => close(true)}>{yes}</button></div></div>);
export const ask = (title, value) => dialog(title, close => <form onSubmit={e => { e.preventDefault(); const v = e.target.elements[0].value.trim(); if (v) close(v); }}><input type="text" defaultValue={value} required aria-label={title} autoFocus />
  <div className="ends"><button type="button" className="btn" onClick={() => close()}>Cancel</button><button className="btn main">Save</button></div></form>);

export function Tip({ at, children }) {
  const ref = useRef(null), [place, setPlace] = useState({ left: 0, top: 0 });
  useLayoutEffect(() => { if (!at) return; const { width, height } = ref.current.getBoundingClientRect(); setPlace({ left: Math.max(8, Math.min(at.x + 16, innerWidth - width - 8)), top: at.y + height + 28 > innerHeight ? at.y - height - 14 : at.y + 20 }); }, [at?.x, at?.y]);
  return at ? <div id="tip" role="tooltip" ref={ref} style={place}>{children}</div> : null;
}
