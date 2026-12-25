import { h, pickFile, note } from "./ui.js";
import { state, api } from "./store.js";
import { addPdf, openProject, openSample } from "./app.js";
import { stack } from "./bar.js";

export default function start(root) {
  const { status } = state;
  const drop = h("div", { className: "drop", ondragenter: () => drop.classList.add("over"), ondragleave: e => { if (!drop.contains(e.relatedTarget)) drop.classList.remove("over"); }, ondrop: () => drop.classList.remove("over") },
    h("div", { className: "row" }, h("button", { className: "btn main", onclick: () => addPdf() }, "Choose a PDF"), h("span", { className: "quiet" }, "or drop it here")),
    h("p", { className: "small quiet" }, `Needs selectable text, up to ${status.max_mb || 50} MB. `,
      status.hosted ? "The file is read in memory and never stored." : status.models?.length ? `Read on this computer. ${status.models[0]} improves the names.`
        : "Read on this computer. Without a local model, names are rougher."));
  const live = h("div", { className: "try" });
  root.append(h("div", { className: "start" },
    h("div", {}, h("h1", {}, "Change one requirement. See what breaks."),
      h("p", { className: "lead" }, "ReqBreak reads a requirements document, finds the numbers that depend on each other, and flags wording nobody can test."),
      drop,
      h("div", { className: "others" },
        h("button", { className: "link", onclick: () => openSample("drone") }, "Open the drone example, 551 requirements"),
        h("button", { className: "link", onclick: () => openSample("demo") }, "Open a small example, 8 requirements"),
        h("button", { className: "link", onclick: openProject }, "Open a saved project"))),
    live));
  tryIt(live).catch(error => note(error.message, { bad: true }));
}

// A working budget, calculated by the real engine.
async function tryIt(box) {
  const project = await api("/api/sample?name=demo");
  const budget = project.budgets[0], names = Object.fromEntries(project.items.map(i => [i.id, i.name]));
  const ask = async what_if => (await api("/api/evaluate", { ...project, budgets: [budget], what_if })).budgets[0];
  let view = await ask([]), turn = 0;
  const verdict = h("p", { className: "verdict", "aria-live": "polite" }), sum = h("p", { className: "sum" });
  const bar = stack(view, id => names[id].replace(" latency", ""));
  const show = v => { view = v; verdict.textContent = v.message[0].toUpperCase() + v.message.slice(1); verdict.classList.toggle("bad", v.status === "break"); sum.textContent = `${v.total} of the ${v.limit.replace("<= ", "")} allowed`; bar.update(v); };
  const input = h("input", { type: "text", inputMode: "decimal", value: "5", "aria-label": "Sensor response time in milliseconds", oninput: async () => {
    const mine = ++turn, value = input.value.trim();
    if (!/^\d+(\.\d+)?$/.test(value)) return;
    const v = await ask(value === "5" ? [] : [{ req_id: "REQ-001", new_value: value, unit: "ms" }]);
    if (mine === turn) show(v);
  }, onkeydown: e => { const d = { ArrowUp: 1, ArrowDown: -1 }[e.key]; if (d) { e.preventDefault(); input.value = Math.max(0, +input.value + d) || 0; input.dispatchEvent(new Event("input")); } } });
  box.append(h("p", { className: "quiet" }, "A valve controller must answer within 20 ms. Three parts share that time."), bar.el,
    h("div", { className: "row", style: { marginTop: "34px" } }, h("label", { className: "row" }, "Sensor takes", input, "ms"), h("span", { className: "quiet small" }, "Try 7")),
    h("div", { style: { marginTop: "26px" } }, verdict, sum));
  show(view);
}
