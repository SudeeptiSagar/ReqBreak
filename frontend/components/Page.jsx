"use client";
// The real page of the PDF, with the requirement marked on it.
import { useEffect, useRef, useState } from "react";
import { fileOf, keepFile } from "../lib/store";
import { dialog, note, pickFile } from "../lib/ui";
import { touch } from "../lib/motion";

let worker = null, turn = 0;
const waiting = new Map();
function draw(ask) {
  if (!worker) {
    worker = new Worker(new URL("../lib/page.worker.js", import.meta.url), { type: "module" });
    worker.onmessage = ({ data }) => { waiting.get(data.id)?.(data); waiting.delete(data.id); };
    worker.onerror = () => { waiting.forEach(done => done({ failed: true })); waiting.clear(); worker = null; };
  }
  return new Promise(done => { const id = ++turn; waiting.set(id, done); worker.postMessage({ ...ask, id }); });
}
export const showPage = ({ doc, page, text }) => dialog(doc, close => <Viewer {...{ doc, page, text, close }} />);

function Viewer({ doc, page, text, close }) {
  const [number, setNumber] = useState(page), [zoom, setZoom] = useState(1), [state, setState] = useState("opening"), [seen, setSeen] = useState(null), [again, setAgain] = useState(0), canvas = useRef(null), room = useRef(null), data = useRef(null);
  useEffect(() => {
    let live = true;
    (async () => {
      data.current ||= await fileOf(doc);
      if (!live) return;
      if (!data.current) return setState("missing");
      const width = Math.round(Math.min(room.current.clientWidth, 900) * zoom * Math.min(devicePixelRatio || 1, 2));
      const got = await draw({ name: `${doc} ${data.current.size}`, data: await data.current.arrayBuffer(), number, quote: number === page ? text : "", width });
      if (!live) return;
      if (got.failed) return setState("failed");
      canvas.current.width = got.width; canvas.current.height = got.height;
      canvas.current.getContext("2d").putImageData(new ImageData(got.pixels, got.width, got.height), 0, 0);
      setSeen(got); setState("ready");
    })().catch(() => live && setState("failed"));
    return () => { live = false; };
  }, [number, zoom, again]);
  useEffect(() => { const first = seen?.boxes[0], r = room.current; if (first) r.scrollTop = Math.max(0, first[1] / seen.height * canvas.current.clientHeight - r.clientHeight * .35); }, [seen]);
  const choose = async () => { const file = await pickFile("application/pdf,.pdf"); if (!file) return; if (file.name !== doc) return note(`Choose ${doc}. That was ${file.name}.`, { bad: true }); await keepFile(doc, file); data.current = file; setState("opening"); setAgain(again + 1); };
  const turnTo = n => setNumber(Math.max(1, Math.min(seen?.total || n, n)));
  return <div className="viewer">
    <div className="row viewer-bar"><button className="btn" disabled={number <= 1} onClick={() => turnTo(number - 1)}>Previous</button><span>Page {number}{seen ? ` of ${seen.total}` : ""}</span><button className="btn" disabled={!seen || number >= seen.total} onClick={() => turnTo(number + 1)}>Next</button>
      {number !== page && <button className="link" onClick={() => turnTo(page)}>Back to page {page}</button>}<button className="btn" onClick={() => setZoom(zoom === 1 ? (touch ? 2.2 : 1.6) : 1)}>{zoom === 1 ? "Zoom in" : "Zoom out"}</button><button className="btn main" onClick={() => close()}>Close</button></div>
    {state === "ready" && number === page && !seen.boxes.length && <p className="small quiet">The sentence is on this page, but its exact place could not be marked.</p>}
    <div className="sheet" ref={room} tabIndex={0} aria-label={`Page ${number} of ${doc}`}>
      {state === "missing" && <div className="empty"><p>{doc} is not stored in this browser. Choose the file once to see its pages.</p><button className="btn main" onClick={choose}>Choose {doc}</button></div>}
      {state === "failed" && <p className="empty">This page could not be drawn.</p>}
      <div className="paper" hidden={state === "missing" || state === "failed"} style={{ width: `${zoom * 100}%`, maxWidth: 900 * zoom }}><canvas ref={canvas} />{seen && number === page && seen.boxes.map((b, n) => <i key={n} style={{ left: 100 * b[0] / seen.width + "%", top: 100 * b[1] / seen.height + "%", width: 100 * b[2] / seen.width + "%", height: 100 * b[3] / seen.height + "%" }} />)}</div>
    </div></div>;
}
