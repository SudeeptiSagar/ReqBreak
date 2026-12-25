import { h, note, dialog, confirmBox, pickFile, download, count, OPS, tip } from "./ui.js";
import { state, onChange, api, asForm, load, change, undo, background, setProject, refresh, nextNumber, readDocument, stopJob } from "./store.js";
import { moving, setMoving } from "./fx.js";
import start from "./start.js";
import overview from "./overview.js";
import requirements from "./requirements.js";
import budgets from "./budgets.js";
import map from "./map.js";
import compare from "./compare.js";

const VIEWS = { "": ["Overview", overview], requirements: ["Requirements", requirements], budgets: ["Budgets", budgets],
  map: ["Map", map], compare: ["Compare", compare] };
const main = document.getElementById("main");
let late = false;
let shown = null; // { name, update }

export const go = path => { location.hash = "#/" + path; };
export function route() {
  const [path, query] = location.hash.replace(/^#\/?/, "").split("?");
  const [name, ...rest] = path.split("/");
  return { name: name in VIEWS ? name : "", id: rest.map(decodeURIComponent).join("/"), query: new URLSearchParams(query) };
}

// Sections rise into place once, when a screen opens. Later changes never replay it.
let arriving = 0;
function arrive() {
  main.classList.remove("arrive"); void main.offsetWidth; main.classList.add("arrive");
  clearTimeout(arriving); arriving = setTimeout(() => main.classList.remove("arrive"), 1500);
}

function draw(why) {
  drawTop();
  if (!state.project) { if (shown?.name !== "start") { main.replaceChildren(); arrive(); start(main); shown = { name: "start" }; } document.title = "ReqBreak"; return; }
  if (!state.result) return;
  if (why === "route" && state.pending) { late = true; return; } // the results are on their way, draw once they match
  if (late) { why = "both"; late = false; }
  const at = route(), [title, view] = VIEWS[at.name];
  document.title = `${title} \u00b7 ReqBreak`;
  if (shown?.name === at.name && shown.update) return shown.update(at, why);
  main.replaceChildren();
  arrive();
  shown = { name: at.name, update: view(main, at) };
  if (why === "route") { main.focus({ preventScroll: true }); scrollTo(0, 0); }
}

// ---------- header ----------
let menu = null;
function closeMenu() { menu?.el.remove(); menu?.button.setAttribute("aria-expanded", "false"); menu = null; }
function openMenu(button, rows) {
  const again = menu?.button === button;
  closeMenu();
  if (again) return;
  const el = h("div", { className: "menu" }, rows.map(r => r ? h("button", { onclick: () => { closeMenu(); r[1](); } }, r[0]) : h("hr")));
  button.setAttribute("aria-expanded", "true");
  button.parentNode.append(el);
  menu = { el, button };
  el.querySelector("button").focus();
}
document.addEventListener("click", e => { if (menu && !menu.el.contains(e.target) && !menu.button.contains(e.target)) closeMenu(); });
document.addEventListener("keydown", e => {
  if (e.key === "Escape" && menu) { const b = menu.button; closeMenu(); b.focus(); }
  if ((e.ctrlKey || e.metaKey) && e.key === "z" && !/INPUT|TEXTAREA/.test(e.target.tagName) && !document.querySelector("dialog")) { e.preventDefault(); undo(); }
});

const fileMenu = () => [
  ...state.project ? [["Save project file", saveProject], ["Download report", saveReport], null] : [], ["Open a project file", openProject],
  null, [moving() ? "Turn motion off" : "Turn motion on", () => setMoving(!moving())], ...state.project ? [["Start over", startOver]] : []];
const brand = h("a", { className: "brand", href: "#/" }, "ReqBreak"), nav = h("nav", { "aria-label": "Main" });
const add = h("button", { className: "btn", "aria-haspopup": "true", onclick: () => openMenu(add, [["Read a PDF", addPdf], ["Type a value", addByHand], ["Import budgets from CSV", addCsv]]) }, "Add");
const fileButton = h("button", { className: "btn", "aria-haspopup": "true", onclick: () => openMenu(fileButton, fileMenu()) }, "File");
document.getElementById("top").replaceChildren(brand, nav, h("div", { className: "tools" }, add, fileButton));

// The buttons stay in place, so a refresh in the background never closes an open menu.
function drawTop() {
  const at = route().name;
  nav.hidden = add.hidden = !state.project;
  nav.replaceChildren(...Object.entries(VIEWS).map(([name, [title]]) => h("a", { href: "#/" + name, "aria-current": name === at ? "page" : null }, title)));
}

// ---------- adding and saving ----------
export async function addPdf(file) {
  file = file instanceof File ? file : await pickFile("application/pdf,.pdf");
  if (!file) return;
  if (state.job) return note("Another document is still being read. Wait for it, or stop it first.", { bad: true });
  if (state.project?.statements.some(s => s.doc === file.name))
    return note(`${file.name} is already in this project. To check a newer version, use Compare.`, { bad: true });
  const rough = new Map();
  try {
    state.job = { stage: "waiting", name: file.name };
    drawProgress();
    await readDocument(file, { onUpdate: (run, found, updates) => {
      state.job = run;
      drawProgress();
      if (found) {
        found.items.forEach(i => rough.set(i.id, i.name));
        rough.found = found;
        const add = p => { p.statements = [...p.statements, ...found.statements]; p.items = [...p.items, ...found.items]; p.groups = [...p.groups, ...found.groups]; };
        if (state.project) change(add, `${count(found.statements.length, "requirement")} added`);
        else { const p = { schema_version: 1, items: [], budgets: [], what_if: [], statements: [], groups: [] }; add(p); setProject(p); }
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
  state.job = null;
  drawProgress();
}

// Better groups from the model, unless the person already moved or renamed something.
function regroup({ groups, assign }, { found }) {
  const now = new Map(state.project.statements.map(s => [s.id, s.group])), names = new Map(state.project.groups.map(g => [g.id, g.name]));
  if (found.statements.some(s => now.get(s.id) !== s.group) || found.groups.some(g => names.get(g.id) !== g.name)) return;
  const old = new Set(found.groups.map(g => g.id));
  background(p => { p.groups = [...p.groups.filter(g => !old.has(g.id)), ...groups]; p.statements = p.statements.map(s => assign[s.id] ? { ...s, group: assign[s.id] } : s); });
}

function drawProgress() {
  const box = document.getElementById("progress"), job = state.job;
  if (!job) return box.replaceChildren();
  const share = job.total ? job.done / job.total : 0;
  const text = { waiting: `Opening ${job.name}`, reading: `Reading ${job.name}, page ${job.done} of ${job.total}`, grouping: job.ready ? "Finding better groups. You can start reviewing now." : "Sorting requirements into groups",
    naming: `Naming values, ${job.done} of ${job.total}. You can start reviewing now.` }[job.stage] || "Finishing";
  box.replaceChildren(h("span", { className: "track" }, h("i", { style: { width: 100 * share + "%" } })), h("span", {}, text),
    job.id && h("button", { className: "link", onclick: () => { stopJob(job); state.job = null; drawProgress(); note(job.stage === "naming" ? "Stopped. Remaining values keep their rough names." : "Stopped."); } }, "Stop"));
}

async function addCsv() {
  const file = await pickFile(".csv,text/csv");
  if (!file) return;
  try {
    const got = await api("/api/csv", asForm(file, { item: nextNumber(state.project.items), budget: nextNumber(state.project.budgets) }));
    change(p => { p.items = [...p.items, ...got.items]; p.budgets = [...p.budgets, ...got.budgets]; }, `${count(got.budgets.length, "budget")} imported. Accept the values, then confirm each budget.`);
    go("requirements?show=review");
  } catch (error) { note(error.message, { bad: true }); }
}

function addByHand() {
  dialog("Type a value", close => {
    const name = h("input", { type: "text", required: true, placeholder: "sensor response time" });
    const op = h("select", {}, OPS.map(([v, t]) => h("option", { value: v }, t)));
    const value = h("input", { type: "text", required: true, inputMode: "decimal", placeholder: "5" }), unit = h("input", { type: "text", required: true, placeholder: "ms" });
    const wrong = h("p", { className: "error", role: "alert" });
    return h("form", { onsubmit: async e => {
      e.preventDefault();
      try {
        const item = await api("/api/item", { name: name.value, op: op.value, value: value.value, unit: unit.value });
        item.id = `REQ-${String(nextNumber(state.project.items)).padStart(3, "0")}`;
        change(p => { p.items = [...p.items, item]; }, `${item.name} added`);
        close(true);
      } catch (error) { wrong.textContent = error.message; }
    } }, h("label", { className: "field" }, "Name", name), h("div", { className: "value-edit" }, h("div", { className: "nums" },
      h("label", { className: "field" }, "Rule", op), h("label", { className: "field" }, "Number", value), h("label", { className: "field" }, "Unit", unit))), wrong,
      h("div", { className: "ends" }, h("button", { type: "button", className: "btn", onclick: () => close() }, "Cancel"), h("button", { className: "btn main" }, "Add value")));
  });
}

export async function openProject() {
  const file = await pickFile(".json,application/json");
  if (!file) return;
  if (state.project && !await confirmBox("Open another project?", "It replaces the project that is open now. Save that one first if you want to keep it.", "Open it")) return;
  try { await setProject(await api("/api/open", asForm(file))); go(""); } catch (error) { note(error.message, { bad: true }); }
}
export async function openSample(name) {
  try { await setProject(await api("/api/sample?name=" + name)); go(""); } catch (error) { note(error.message, { bad: true }); }
}
const saveProject = () => download(JSON.stringify(state.project, null, 1), "project.reqbreak.json", "application/json");
async function saveReport() {
  try { download(await api("/api/report", state.project), "reqbreak-report.md", "text/markdown"); } catch (error) { note(error.message, { bad: true }); }
}
async function startOver() {
  if (await confirmBox("Start over?", "This removes the project from this browser. Save it first if you want to keep it.", "Remove it")) {
    if (state.job) { stopJob(state.job); state.job = null; drawProgress(); }
    setProject(null); go("");
  }
}

// ---------- start ----------
document.addEventListener("dragover", e => e.preventDefault());
document.addEventListener("drop", e => { e.preventDefault(); const f = [...e.dataTransfer.files].find(x => /\.pdf$/i.test(x.name)); if (f) addPdf(f); else if (e.dataTransfer.files.length) note("Drop a PDF here.", { bad: true }); });
addEventListener("hashchange", () => { tip(); closeMenu(); draw("route"); });
onChange(draw);
state.project = await load() || null;
api("/api/status").then(s => { state.status = s; if (!state.project) { shown = null; draw(); } }, error => note(error.message, { bad: true }));
if (state.project) await refresh(); else draw();
