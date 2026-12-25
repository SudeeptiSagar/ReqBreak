import { h, count, note, pickFile, sign } from "./ui.js";
import { state, api, change, readDocument, stopJob, rowOfItem } from "./store.js";
import { go } from "./app.js";

const say = ([op, value, unit]) => `${op === "==" ? "" : sign(op) + " "}${value} ${unit}`;
let busy = null;

export default function compare(root) {
  const page = h("div", { className: "page" });
  root.append(page);
  const update = () => page.replaceChildren(...build(update));
  update();
  return update;
}

function build(update) {
  const docs = [...new Set(state.project.statements.map(s => s.doc))], done = state.comparison;
  if (!docs.length) return [h("div", { className: "empty", style: { padding: 0 } }, h("h2", {}, "Nothing to compare yet"), h("p", {}, "Read a PDF first. Then you can check a newer version of it here."))];
  const pick = h("select", {}, docs.map(d => h("option", { value: d, selected: done?.doc === d }, d)));
  const run = async (file, doc = pick.value) => {
    if (!file || busy) return;
    if (state.job) return note("Wait until the other document has been read.", { bad: true });
    try {
      busy = { stage: "waiting" }; update();
      const found = await readDocument(file, { wait: true, onUpdate: r => { busy = r; const t = page.querySelector("#busy"); if (t) t.textContent = r.stage === "reading" ? `Reading page ${r.done} of ${r.total}` : "Comparing"; } });
      if (busy?.stopped) return;
      state.comparison = { doc, name: file.name, ...await api("/api/compare", { project: state.project, statements: found.statements, items: found.items, doc }) };
    } catch (error) { note(error.message, { bad: true }); } finally { busy = null; update(); }
  };
  const page = { querySelector: s => document.querySelector(s) };
  const head = [h("h1", {}, "Compare two versions"), h("p", { className: "sum" }, "Add the newer PDF to see what changed, and which budgets it would break. Your project stays as it is."),
    h("div", { className: "versions" }, h("label", { className: "field" }, "In this project", pick), h("button", { className: "btn main", disabled: !!busy, onclick: async () => run(await pickFile("application/pdf,.pdf")) }, "Choose the newer PDF"),
      docs.includes("drone.pdf") && h("button", { className: "btn", disabled: !!busy, onclick: async () => run(new File([await (await fetch("/samples/drone_v2.pdf")).blob()], "drone_v2.pdf", { type: "application/pdf" }), "drone.pdf") }, "Use issue 2 of the drone example")),
    busy && h("p", { className: "row" }, h("span", { id: "busy" }, "Opening the document"), h("button", { className: "link", onclick: () => { if (busy.id) stopJob(busy); } }, "Stop"))];
  return [...head, done && !busy && results(done)].filter(Boolean);
}

function results(c) {
  const named = id => state.project.budgets.find(b => b.id === id), broken = c.budgets.filter(b => b.newly_broken && named(b.id)), moved = c.budgets.filter(b => !b.newly_broken && b.before.message !== b.message && named(b.id));
  const total = c.numbers.length + c.reworded.length + c.added.length + c.removed.length;
  const block = (title, rows, line) => rows.length > 0 && h("section", { className: "block" }, h("div", { className: "head" }, h("h2", {}, title), h("span", {}, rows.length.toLocaleString("en"))), more(rows, line));
  return h("div", { className: "result" }, h("h1", { className: broken.length ? "red" : "" }, broken.length ? `${c.name} breaks ${count(broken.length, "budget")}` : total ? `${c.name} breaks nothing` : "Nothing changed"),
    h("div", { className: "facts" }, h("span", {}, `${c.same.toLocaleString("en")} unchanged`), h("span", {}, count(c.numbers.length, "changed value")), h("span", {}, `${c.reworded.length} reworded`), h("span", {}, `${c.added.length} added`), h("span", {}, `${c.removed.length} removed`)),
    (broken.length > 0 || moved.length > 0) && h("section", { className: "block" }, h("div", { className: "head" }, h("h2", {}, "Effect on budgets")), [...broken, ...moved].map(b => h("div", { className: "margin-row" }, h("span", { className: "name" }, named(b.id).name), h("span", { className: "quiet" }, `now ${b.before.message}`), h("span", { className: "say" + (b.status === "break" ? " red" : "") }, b.message))),
      c.what_if.length > 0 && h("div", { className: "row", style: { marginTop: "20px" } }, h("button", { className: "btn main", onclick: () => { const ids = new Set(state.project.items.map(i => i.id)); change(p => { p.what_if = c.what_if.filter(w => ids.has(w.req_id)); }, "The new numbers are on trial. Saved values are untouched."); go("budgets/" + ([...broken, ...moved][0]?.id || "")); } }, "Try these numbers in your budgets"))),
    c.numbers.length > 0 && h("section", { className: "block" }, h("div", { className: "head" }, h("h2", {}, "Changed values"), h("span", {}, c.numbers.length)), h("div", { className: "table-wrap" }, h("table", { className: "changed" }, h("tbody", {}, c.numbers.map(n => h("tr", {}, h("td", {}, h("a", { className: "link", href: "#/requirements/" + rowOfItem(n.item) }, n.name)), h("td", { className: "nowrap" }, h("span", { className: "quiet" }, say(n.before)), h("span", { className: "arrow", "aria-label": "becomes" }, "\u2192"), h("b", {}, say(n.after))), h("td", { className: "small quiet" }, n.text), h("td", { className: "small quiet nowrap" }, `page ${n.page}`))))))),
    block("Reworded", c.reworded, r => h("div", { className: "diff" }, h("span", { className: "id" }, `page ${r.page}`), h("p", {}, diff(r.before, r.after)))),
    block("Added", c.added, r => h("div", { className: "diff" }, h("span", { className: "id" }, `page ${r.page}`), h("p", {}, r.text))),
    block("Removed", c.removed, r => h("div", { className: "diff" }, h("span", { className: "id" }, `page ${r.page}`), h("p", {}, r.text))));
}

function more(rows, line, size = 25) {
  const box = h("div", {}), button = h("button", { className: "btn", style: { marginTop: "14px" }, onclick: () => add() });
  let n = 0;
  const add = () => { rows.slice(n, n + size).forEach(r => box.append(line(r))); n += size; if (n >= rows.length) button.remove(); else button.textContent = `Show ${Math.min(size, rows.length - n)} more`; };
  add();
  return [box, n < rows.length && button];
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
  return out.flatMap(o => [o.tag ? h(o.tag, {}, o.words.join(" ")) : o.words.join(" "), " "]);
}
