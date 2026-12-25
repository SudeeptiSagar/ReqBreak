// The project, everything worked out from it, and saving. The project never leaves this browser
// except to be calculated by the ReqBreak server that served this page.
import { useSyncExternalStore } from "react";
import { note, later } from "./ui.js";

// state.project is what the person has now. state.snap is the last project whose results are known,
// so a screen always draws numbers that belong together.
export const state = { project: null, snap: null, status: { models: [] }, job: null, comparison: null, pending: false, ready: false };
let version = 0;
const listeners = new Set();
export const tell = () => { version++; listeners.forEach(fn => fn()); };
const listen = fn => { listeners.add(fn); return () => listeners.delete(fn); };
export function useStore() { useSyncExternalStore(listen, () => version, () => 0); return state; }

// ---------- pages, kept in the address after # ----------
const NAMES = ["", "requirements", "budgets", "map", "compare"];
function parse() {
  const [path, query] = location.hash.replace(/^#\/?/, "").split("?");
  const [name, ...rest] = path.split("/");
  return { name: NAMES.includes(name) ? name : "", id: rest.map(decodeURIComponent).join("/"), query: new URLSearchParams(query), key: location.hash };
}
let at = typeof location === "undefined" ? null : parse();
export const route = () => at;
export const go = path => { location.hash = "#/" + path; };
// A new page waits until the results match the project, then both change together.
function arrive() { const next = parse(); if (next.key === at.key) return; if (next.name !== at.name) scrollTo(0, 0); at = next; }
if (typeof window !== "undefined") addEventListener("hashchange", () => { if (!state.pending) { arrive(); tell(); } });

// ---------- talking to the server ----------
// Hosts limit how much may be sent, and text packs to about a tenth.
async function pack(text) {
  if (text.length < 300000 || typeof CompressionStream === "undefined") return text;
  return new Response(new Blob([text]).stream().pipeThrough(new CompressionStream("gzip"))).blob();
}
export async function api(path, body, method) {
  const options = { method: method || (body ? "POST" : "GET") };
  if (body instanceof FormData) options.body = body;
  else if (body) { options.body = await pack(typeof body === "string" ? body : JSON.stringify(body)); options.headers = { "content-type": "application/json" }; }
  let reply;
  try { reply = await fetch(path, options); }
  catch { throw new Error("The ReqBreak server is not answering. Is it still running?"); }
  if (!reply.ok) {
    const problem = await reply.json().catch(() => ({}));
    throw new Error(problem.error || `Something went wrong (${reply.status}).`);
  }
  return reply.headers.get("content-type").includes("json") ? reply.json() : reply.text();
}
export const asForm = (file, fields = {}) => {
  const form = new FormData();
  for (const [k, v] of Object.entries(fields)) form.append(k, v);
  form.append("file", file);
  return form;
};

// ---------- saving in the browser ----------
const db = typeof indexedDB === "undefined" ? Promise.reject() : new Promise((resolve, reject) => {
  const open = indexedDB.open("reqbreak", 2);
  open.onupgradeneeded = () => { for (const name of ["projects", "files"]) if (!open.result.objectStoreNames.contains(name)) open.result.createObjectStore(name); };
  open.onsuccess = () => { open.result.onversionchange = () => open.result.close(); resolve(open.result); };
  open.onerror = () => reject(open.error);
});
db.catch(() => {});
async function keep(mode, use, name = "projects") {
  const store = (await db).transaction(name, mode).objectStore(name);
  return new Promise((resolve, reject) => { const r = use(store); r.onsuccess = () => resolve(r.result); r.onerror = () => reject(r.error); });
}
let warned = false;
const save = later(async () => {
  try { await keep("readwrite", s => state.project ? s.put(state.project, "current") : s.delete("current")); }
  catch { if (!warned) note("This browser cannot keep your project. Use File, then Save project file.", { bad: true }); warned = true; }
}, 250);
export const load = () => keep("readonly", s => s.get("current")).catch(() => null);

// The PDFs themselves, so a page can be shown again. They stay in this browser.
export const keepFile = (name, file) => keep("readwrite", s => s.put(file, name), "files").catch(() => {});
const forgetFiles = () => keep("readwrite", s => s.clear(), "files").catch(() => {});
const SAMPLES = ["drone.pdf", "demo.pdf", "drone_v2.pdf"];
export async function fileOf(name) {
  const mine = await keep("readonly", s => s.get(name), "files").catch(() => null);
  if (mine || !SAMPLES.includes(name)) return mine || null;
  const reply = await fetch("/samples/" + name).catch(() => null);
  return reply?.ok ? reply.blob() : null;
}

// ---------- changing the project ----------
const history = [];
export function change(edit, message) {
  const before = state.project;
  const next = { ...before };
  edit(next);
  state.project = next;
  history.push(before);
  if (history.length > 60) history.shift();
  if (message) note(message, { undo: () => undo() });
  return refresh();
}
export function undo() {
  if (!history.length) return;
  state.project = history.pop();
  return refresh();
}
// Background changes, such as better names from the model. Undo must not lose them.
export function background(edit) {
  const apply = p => { const next = { ...p }; edit(next); return next; };
  history.forEach((p, n) => { if (p) history[n] = apply(p); });
  state.project = apply(state.project);
  return refresh();
}
export function setProject(project) {
  history.length = 0; forgetFiles();
  state.project = project;
  state.comparison = null;
  return refresh();
}
export const patchItems = (p, ids, patch) => {
  const wanted = new Set(ids);
  p.items = p.items.map(i => wanted.has(i.id) ? { ...i, ...(typeof patch === "function" ? patch(i) : patch) } : i);
};

export const nextNumber = rows => rows.reduce((n, r) => Math.max(n, +(/(\d+)$/.exec(r.id) || [0, 0])[1]), 0) + 1;

let turn = 0;
export async function refresh() {
  save();
  const project = state.project, mine = ++turn;
  if (!project) { Object.assign(state, { pending: false, snap: null }); arrive(); return tell(); }
  state.pending = true; // until the results below match the project
  try {
    const result = await api("/api/analyse", project);
    if (mine !== turn) return; // a newer change is already on its way
    state.snap = { project, result, ...buildRows(project, result) };
  } catch (error) { if (mine !== turn) return; note(error.message, { bad: true }); }
  state.pending = false;
  arrive(); tell();
}

// Only the numbers used in budgets are sent, so typing stays instant in a huge project.
export async function evaluateOnly(whatIf) {
  const p = state.project, used = new Set(p.budgets.flatMap(b => [...b.terms, b.limit]));
  const links = linksOf(p).filter(x => x.status === "accepted"), ends = new Set(links.flatMap(x => [x.a, x.b]));
  return api("/api/evaluate", { items: p.items.filter(i => used.has(i.id)), budgets: p.budgets, what_if: whatIf, links, statements: [...ends].map(id => ({ id, doc: "-", page: 1, text: "" })) });
}
export const linksOf = p => p.links || []; // projects saved before links existed have none
export const samePair = (x, y) => x.a === y.a && x.b === y.b || x.a === y.b && x.b === y.a;

// One row per requirement sentence, plus one per number that has no sentence (typed or from CSV).
function buildRows(p, r) {
  const items = new Map(), groups = new Map(p.groups.map(g => [g.id, g.name]));
  for (const i of p.items) { const k = i.statement || i.id; items.has(k) ? items.get(k).push(i) : items.set(k, [i]); }
  const broken = new Set();
  for (const b of r.budgets) if (b.status === "break") { const x = p.budgets.find(y => y.id === b.id); [...x.terms, x.limit].forEach(i => broken.add(i)); }
  const clash = new Map();
  for (const c of r.conflicts) c.items.forEach((i, n) => clash.set(i, [...(clash.get(i) || []), { why: c.why, other: c.items[1 - n] }]));
  const make = (id, s, mine) => {
    const live = mine.filter(i => i.status !== "rejected"), first = mine[0];
    return { id, statement: s, items: mine, live, flags: s && r.flags[s.id] || [], ref: s ? s.ref || s.id : id,
      text: s ? s.text : first.quote || first.name, group: s ? s.group : null,
      groupName: s ? groups.get(s.group) || "No group" : first.source === "csv" ? "From CSV" : first.source === "pdf" ? "No group" : "Added by hand",
      doc: s ? s.doc : first.doc, page: s ? s.page : first.page,
      type: s ? s.type || r.types?.[s.id] || "" : "", review: mine.some(i => i.status === "suggested"), broken: live.some(i => broken.has(i.id)),
      clash: live.flatMap(i => clash.get(i.id) || []), value: live.map(i => `${i.op === "==" ? "" : ({ "<=": "\u2264 ", ">=": "\u2265 " })[i.op] || i.op + " "}${i.value} ${i.unit}`).join(", ") };
  };
  const known = new Set(p.statements.map(s => s.id)), near = new Map();
  for (const link of linksOf(p)) if (link.status !== "rejected" && known.has(link.a) && known.has(link.b)) for (const id of [link.a, link.b]) near.set(id, [...near.get(id) || [], link]);
  const rows = [...p.statements.map(s => make(s.id, s, items.get(s.id) || [])),
    ...p.items.filter(i => !known.has(i.statement)).map(i => make(i.id, null, [i]))];
  for (const row of rows) row.links = near.get(row.id) || [];
  const rowById = new Map(rows.map(r => [r.id, r]));
  for (const row of rows) row.find = `${row.ref} ${row.text} ${row.items.map(i => i.name).join(" ")} ${row.value}`.toLowerCase();
  return { rows, rowById, known, byId: new Map(p.items.map(i => [i.id, i])) };
}
export const viewOf = id => state.snap.result.budgets.find(b => b.id === id);
export const rowOfItem = id => { const i = state.snap.byId.get(id); return i && (state.snap.known.has(i.statement) ? i.statement : i.id); };
// Broken first, then the least room left.
export const byRoom = views => [...views].sort((a, b) => rank(a) - rank(b));
const rank = b => b.status === "break" ? -1e9 - Math.abs(b.margin_number / (b.limit_number || 1)) : b.status === "ok" ? Math.abs(b.margin_number / (b.limit_number || 1)) : 1e9;

// ---------- reading documents ----------
// Whether this is the public site decides if a PDF may be sent at all, so reading always waits for the answer.
let asked = null;
export const learnStatus = () => asked ||= api("/api/status").then(s => { state.status = s; tell(); }, e => { asked = null; throw e; });
export async function readDocument(source, { onUpdate, wait }) {
  await learnStatus();
  const p = state.project || { items: [], budgets: [], statements: [], groups: [] };
  const fields = wait ? {} : { statement: nextNumber(p.statements), item: nextNumber(p.items), group: "G" + (1 + new Set(p.statements.map(s => s.doc)).size) };
  if (state.status.hosted) return readHere(source, fields, onUpdate);
  fields.model = wait ? "" : state.status.models[0] || "";
  let job = await api("/api/jobs", asForm(source, fields));
  const run = { id: job.id, name: source.name, stage: job.stage, done: 0, total: 0, stopped: false };
  let after = 0, found = null;
  while (!run.stopped) {
    job = await api(`/api/jobs/${job.id}?after=${after}&found=${found ? 0 : 1}`);
    after = job.next;
    Object.assign(run, { ready: !!found || job.ready, stage: job.stage, done: job.done, total: job.total });
    if (job.error) throw new Error(job.error);
    const fresh = !found && job.found;
    if (fresh) found = job.found;
    onUpdate(run, fresh ? job.found : null, job.updates);
    if (job.stage === "done") { if (job.note) note(job.note, { bad: true }); return found; }
    await new Promise(r => setTimeout(r, job.stage === "naming" ? 900 : 200));
  }
  return found;
}
// On the public site this browser reads the PDF itself, with the same reader the Python side uses.
async function readHere(source, fields, onUpdate) {
  const run = { name: source.name, stage: "waiting", done: 0, total: 0, stopped: false }, most = state.status.max_mb;
  if (source.size > most * 1048576) throw new Error(`That is too big. The limit is ${most} MB.`);
  const data = await source.arrayBuffer();
  if (!new TextDecoder("latin1").decode(data.slice(0, 1024)).includes("%PDF")) throw new Error("That is not a PDF.");
  const worker = new Worker(new URL("./pdf.worker.js", import.meta.url), { type: "module" });
  let pages;
  try {
    pages = await new Promise((resolve, reject) => {
      run.halt = () => { worker.terminate(); resolve(null); };
      worker.onerror = () => reject(new Error("This browser could not start the PDF reader. Try a newer browser."));
      worker.onmessage = ({ data: m }) => {
        if (m.pages) return resolve(m.pages);
        if (m.failed) return reject(new Error(m.failed === "reader" ? "The PDF reader could not be loaded. Check your connection and try again." : `Cannot open ${source.name}. It may be damaged or need a password.`));
        Object.assign(run, { stage: "reading", done: m.done, total: m.total }); onUpdate(run, null, []);
      };
      onUpdate(run, null, []);
      worker.postMessage(data, [data]);
    });
  } finally { worker.terminate(); }
  if (run.stopped) return null;
  run.stage = "grouping"; onUpdate(run, null, []);
  const found = await api("/api/read", { ...fields, name: source.name, pages });
  if (run.stopped) return null;
  Object.assign(run, { stage: "done", ready: true }); onUpdate(run, found, []);
  return found;
}
export const stopJob = run => { run.stopped = true; if (run.halt) return run.halt(); return api(`/api/jobs/${run.id}`, null, "DELETE").catch(() => {}); };
