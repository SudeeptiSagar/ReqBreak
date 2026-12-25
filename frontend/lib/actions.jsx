// Adding, opening and saving.
import { state, tell, api, asForm, change, background, setProject, nextNumber, readDocument, stopJob, go, linksOf, samePair, keepFile } from "./store";
import { note, pickFile, download, count, dialog, OPS } from "./ui";
import { confirmBox } from "../components/Layers";

const job = next => { state.job = next && { ...next }; tell(); };
export async function addPdf(file) {
  file = file instanceof File ? file : await pickFile("application/pdf,.pdf");
  if (!file) return;
  if (state.job) return note("Another document is still being read. Wait for it, or stop it first.", { bad: true });
  if (state.project?.statements.some(s => s.doc === file.name)) return note(`${file.name} is already in this project. To check a newer version, use Compare.`, { bad: true });
  const rough = new Map();
  try {
    job({ stage: "waiting", name: file.name });
    await readDocument(file, { onUpdate: (run, found, updates) => {
      job(run); state.job.run = run;
      if (found) {
        found.items.forEach(i => rough.set(i.id, i.name)); rough.found = found;
        const add = p => { p.statements = [...p.statements, ...found.statements]; p.items = [...p.items, ...found.items]; p.groups = [...p.groups, ...found.groups]; };
        if (state.project) change(add, `${count(found.statements.length, "requirement")} added`);
        else { const p = { schema_version: 1, items: [], budgets: [], what_if: [], statements: [], groups: [] }; add(p); setProject(p); }
        keepFile(file.name, file);
        if (!found.statements.length) note("No requirements were found in this document.", { bad: true });
      }
      if (updates.length && state.project) {
        const better = updates.find(u => u.groups);
        if (better) regroup(better, rough);
        const todo = new Map(updates.filter(u => u.id).map(u => [u.id, u]));
        if (!todo.size) return;
        // Leave anything a person already touched alone.
        const mine = i => { const u = todo.get(i.id); return u && i.status === "suggested" && i.name === rough.get(i.id) ? u : null; };
        background(p => { p.items = p.items.filter(i => !mine(i)?.drop).map(i => { const u = mine(i); return u ? { ...i, name: u.name } : i; }); });
      }
    } });
  } catch (error) { note(error.message, { bad: true }); }
  job(null);
}
// Better groups from the model, unless the person already moved or renamed something.
function regroup({ groups, assign }, { found }) {
  const now = new Map(state.project.statements.map(s => [s.id, s.group])), names = new Map(state.project.groups.map(g => [g.id, g.name]));
  if (found.statements.some(s => now.get(s.id) !== s.group) || found.groups.some(g => names.get(g.id) !== g.name)) return;
  const old = new Set(found.groups.map(g => g.id));
  background(p => { p.groups = [...p.groups.filter(g => !old.has(g.id)), ...groups]; p.statements = p.statements.map(s => assign[s.id] ? { ...s, group: assign[s.id] } : s); });
}
// ---------- links between requirements ----------
const BATCH = 24;
export async function findLinks() {
  if (state.job) return note("Something else is still running. Wait for it, or stop it first.", { bad: true });
  const run = { stopped: false, halt() {} }, began = state.project; let found = 0;
  const add = links => { const now = linksOf(state.project), fresh = links.filter(x => !now.some(y => samePair(x, y))).map(({ sure, ...x }) => x); found += fresh.length; if (fresh.length) background(p => { p.links = [...linksOf(p), ...fresh]; }); };
  try {
    job({ stage: "linking", done: 0, total: 0, run });
    const got = await api("/api/links", state.project);
    if (run.stopped) return;
    add(got.links);
    const text = new Map(began.statements.map(s => [s.id, { id: s.id, text: s.text, ref: s.ref }]));
    for (let i = 0; i < got.pairs.length && !run.stopped; i += BATCH) {
      job({ stage: "linking", done: i, total: got.pairs.length, run });
      const some = await api("/api/links/judge", { model: got.model, pairs: got.pairs.slice(i, i + BATCH).map(p => p.map(id => text.get(id))) });
      if (!run.stopped) add(some.links);
    }
    if (!run.stopped) note(found ? `${count(found, "possible link")} found. Accept the ones that are right.` : got.model ? "No new links were found." : "No references or repeated sentences were found. Finding other links needs the local model, on your own computer.");
  } catch (error) { note(error.message, { bad: true }); }
  if (state.job?.run === run) job(null);
}
export const setLink = (link, status) => change(p => { p.links = linksOf(p).map(x => samePair(x, link) ? { ...x, status } : x); }, { accepted: "Link accepted", rejected: "Link removed" }[status]);

export const swapLink = link => change(p => { p.links = linksOf(p).map(x => samePair(x, link) ? { ...x, a: x.b, b: x.a } : x); }, "Direction changed");

export function stopReading() { const j = state.job; if (j.run) stopJob(j.run); job(null); note(j.stage === "linking" ? "Stopped. The links found so far are kept." : j.stage === "naming" ? "Stopped. Remaining values keep their rough names." : "Stopped."); }
export const progressText = j => ({ linking: j.total ? `Comparing requirements, ${j.done.toLocaleString("en")} of ${j.total.toLocaleString("en")} pairs` : "Looking for likely links", waiting: `Opening ${j.name}`, reading: `Reading ${j.name}, page ${j.done} of ${j.total}`, grouping: j.ready ? "Finding better groups. You can start reviewing now." : "Sorting requirements into groups", naming: `Naming values, ${j.done} of ${j.total}. You can start reviewing now.` })[j.stage] || "Finishing";

export async function addCsv() {
  const file = await pickFile(".csv,text/csv");
  if (!file) return;
  try {
    const got = await api("/api/csv", asForm(file, { item: nextNumber(state.project.items), budget: nextNumber(state.project.budgets) }));
    change(p => { p.items = [...p.items, ...got.items]; p.budgets = [...p.budgets, ...got.budgets]; }, `${count(got.budgets.length, "budget")} imported. Accept the values, then confirm each budget.`);
    go("requirements?show=review");
  } catch (error) { note(error.message, { bad: true }); }
}
export function addByHand() {
  dialog("Type a value", close => {
    const submit = async e => {
      e.preventDefault();
      const f = e.target, wrong = f.querySelector(".error"), v = Object.fromEntries(new FormData(f));
      try {
        const item = await api("/api/item", v);
        item.id = `REQ-${String(nextNumber(state.project.items)).padStart(3, "0")}`;
        change(p => { p.items = [...p.items, item]; }, `${item.name} added`);
        close(true);
      } catch (error) { wrong.textContent = error.message; }
    };
    return <form onSubmit={submit}><label className="field">Name<input type="text" name="name" required placeholder="sensor response time" /></label>
      <div className="nums"><label className="field">Rule<select name="op">{OPS.map(([v, t]) => <option key={v} value={v}>{t}</option>)}</select></label><label className="field">Number<input type="text" name="value" required inputMode="decimal" placeholder="5" /></label><label className="field">Unit<input type="text" name="unit" required placeholder="ms" /></label></div>
      <p className="error" role="alert" /><div className="ends"><button type="button" className="btn" onClick={() => close()}>Cancel</button><button className="btn main">Add value</button></div></form>;
  });
}
export async function openProject() {
  const file = await pickFile(".json,application/json");
  if (!file) return;
  if (state.project && !await confirmBox("Open another project?", "It replaces the project that is open now. Save that one first if you want to keep it.", "Open it")) return;
  try { await setProject(await api("/api/open", await file.text())); go(""); } catch (error) { note(error.message, { bad: true }); }
}
export async function openSample(name) { try { await setProject(await api("/api/sample?name=" + name)); go(""); scrollTo(0, 0); } catch (error) { note(error.message, { bad: true }); } }
export const saveProject = () => download(JSON.stringify(state.project, null, 1), "project.reqbreak.json", "application/json");
export async function saveReport() { try { download(await api("/api/report", state.project), "reqbreak-report.md", "text/markdown"); } catch (error) { note(error.message, { bad: true }); } }
export async function startOver() {
  if (await confirmBox("Start over?", "This removes the project from this browser. Save it first if you want to keep it.", "Remove it")) { if (state.job) stopReading(); setProject(null); go(""); scrollTo(0, 0); }
}
