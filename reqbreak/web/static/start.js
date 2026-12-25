import { h, note } from "./ui.js";
import { state, api } from "./store.js";
import { addPdf, openProject, openSample } from "./app.js";
import { stack, stepFor } from "./bar.js";
import { ripple, roll, latest } from "./fx.js";

export default function start(root) {
  const { status } = state;
  const drop = h("div", { className: "drop", ondragenter: () => drop.classList.add("over"), ondragleave: e => { if (!drop.contains(e.relatedTarget)) drop.classList.remove("over"); }, ondrop: () => drop.classList.remove("over") },
    h("div", { className: "row" }, h("button", { className: "btn main big", onclick: () => addPdf() }, "Choose a PDF"), h("button", { className: "btn big", onclick: () => openSample("drone") }, "Open the drone example")),
    h("p", { className: "small quiet" }, `Or drop a PDF here. It needs selectable text, up to ${status.max_mb || 50} MB. `,
      status.hosted ? "The file is read in memory and never stored." : status.models?.length ? `Read on this computer. ${status.models[0]} improves the names.`
        : "Read on this computer. Without a local model, names are rougher."));
  const field = h("canvas", { className: "ripple", "aria-hidden": "true" }), live = h("div", { className: "try" });
  root.append(h("div", { className: "start" },
    h("section", { className: "hero" }, h("div", { className: "say-it" }, h("h1", {}, "Change one requirement. See what breaks."),
      h("p", { className: "lead" }, "ReqBreak reads a requirements document, finds the numbers that depend on each other, and shows how far one change travels."), drop), field),
    h("section", { className: "band" }, live),
    h("section", { className: "band ends-row" }, h("h2", {}, "Start with something smaller"), h("div", { className: "row" },
      h("button", { className: "btn big", onclick: () => openSample("demo") }, "Open a small example"), h("button", { className: "btn big", onclick: openProject }, "Open a saved project")))));
  ripple(field);
  tryIt(live).catch(error => note(error.message, { bad: true }));
}

// A working budget, calculated by the real engine.
async function tryIt(box) {
  const project = await api("/api/sample?name=demo");
  const budget = project.budgets[0], items = Object.fromEntries(project.items.map(i => [i.id, i])), short = id => items[id].name.replace(" latency", "");
  const tried = new Map();
  const ask = async () => (await api("/api/evaluate", { ...project, budgets: [budget], what_if: [...tried].map(([req_id, new_value]) => ({ req_id, new_value, unit: "ms" })) })).budgets[0];
  const verdict = h("p", { className: "verdict", "aria-hidden": "true" }), told = h("p", { className: "sr", "aria-live": "polite" }), sum = h("p", { className: "sum" });
  const show = v => {
    const text = v.message[0].toUpperCase() + v.message.slice(1);
    roll(verdict, text); told.textContent = text;
    verdict.classList.toggle("bad", v.status === "break"); box.classList.toggle("broken", v.status === "break");
    sum.textContent = `${v.total} of the ${v.limit.replace("<= ", "")} allowed`; bar.update(v);
  };
  const run = latest(async () => show(await ask()));
  const set = (id, value) => { value === items[id].value ? tried.delete(id) : tried.set(id, value); run(); };
  const input = h("input", { type: "text", inputMode: "decimal", value: "5", "aria-label": "Sensor response time in milliseconds",
    oninput: () => { const value = input.value.trim(); if (/^\d{1,6}(\.\d+)?$/.test(value)) set("REQ-001", value); },
    onkeydown: e => { const d = { ArrowUp: 1, ArrowDown: -1 }[e.key]; if (d) { e.preventDefault(); input.value = Math.max(0, +input.value + d) || 0; input.dispatchEvent(new Event("input")); } } });
  const first = await ask();
  const bar = stack(first, short, () => {}, (id, size) => { const step = stepFor(first.limit_number), value = String(+(Math.round(size / step) * step).toFixed(2)); if (id === "REQ-001") input.value = value; set(id, value); });
  box.append(h("div", { className: "try-top" }, h("div", {}, h("h2", {}, "Pull a part past its limit"), h("p", { className: "lead" }, "A valve controller must answer within 20 ms. Three parts share that time. Drag the edge of any part, or type a new number.")),
    h("div", {}, verdict, told, sum)), bar.el,
    h("div", { className: "row" }, h("label", { className: "row" }, "Sensor takes", input, "ms"), h("button", { className: "link", onclick: () => { input.value = "7"; set("REQ-001", "7"); } }, "Try 7"),
      h("button", { className: "link", onclick: () => { tried.clear(); input.value = "5"; run(); } }, "Reset")));
  show(first);
}
