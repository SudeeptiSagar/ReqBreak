import { h, count, note, rule, dialog, confirmBox, later } from "./ui.js";
import { state, change, api, evaluateOnly, byRoom, rowOfItem, nextNumber, patchItems } from "./store.js";
import { go, route } from "./app.js";
import { stack, split, stepFor } from "./bar.js";
import { roll, latest } from "./fx.js";

const cap = s => s[0].toUpperCase() + s.slice(1);
const plain = limit => limit.replace("<=", "at most").replace(">=", "at least").replace("<", "less than").replace(">", "more than");

export default function budgets(root) {
  let views = state.result.budgets, trial = [...state.project.what_if], key = "", detail = null, query = "", turn = 0;
  const list = h("aside", { className: "list", "aria-label": "Budgets" }), box = h("section", { className: "detail" });
  const find = h("input", { type: "search", placeholder: "Search", "aria-label": "Search budgets", oninput: () => { query = find.value.toLowerCase(); drawList(); } });
  const rows = h("div", {});
  list.append(h("div", { className: "bar-tools" }, find, h("button", { className: "btn", onclick: () => editBudget() }, "New")), rows);
  root.append(h("div", { className: "budgets" }, list, box));

  const nameOf = id => state.byId.get(id)?.name || id;
  const budgetOf = id => state.project.budgets.find(b => b.id === id);

  function drawList() {
    const now = current(), ideas = state.result.ideas;
    const row = v => { const b = budgetOf(v.id); return h("a", { href: "#/budgets/" + v.id, className: v.status === "break" ? "bad" : "", "aria-current": v.id === now ? "true" : null }, h("span", { className: "name", title: b.name }, b.name), h("span", { className: "say" }, v.status === "incomplete" && !b.confirmed ? "to confirm" : v.message), v.used && v.side === "max" && h("i", { className: "used", "aria-hidden": "true", style: { width: Math.min(100, 100 * v.used) + "%" } })); };
    const shown = byRoom(views).filter(v => budgetOf(v.id).name.toLowerCase().includes(query)), wait = shown.filter(v => !budgetOf(v.id).confirmed), set = shown.filter(v => budgetOf(v.id).confirmed);
    rows.replaceChildren(...[wait.length > 0 && [h("h3", {}, "To confirm"), wait.map(row)], ideas.length > 0 && !query && [h("h3", {}, "Suggested"), ideas.map(i => h("a", { href: "#/budgets/idea-" + i.limit, "aria-current": "idea-" + i.limit === now ? "true" : null }, h("span", { className: "name" }, cap(nameOf(i.limit))), h("span", { className: "say" }, count(i.terms.length, "part"))))],
      set.length > 0 && [(wait.length > 0 || ideas.length > 0) && h("h3", {}, "Confirmed"), set.map(row)], !shown.length && query && h("p", { className: "quiet", style: { padding: "20px 32px" } }, "Nothing matches.")].flat(3).filter(Boolean));
  }
  function current() {
    const id = route().id;
    if (id && (budgetOf(id) || state.result.ideas.some(i => "idea-" + i.limit === id))) return id;
    return byRoom(views)[0]?.id || (state.result.ideas[0] ? "idea-" + state.result.ideas[0].limit : null);
  }

  // ---------- one budget ----------
  function drawDetail() {
    const id = current(), budget = budgetOf(id);
    const next = JSON.stringify([id, budget, budget && [...budget.terms, budget.limit].map(i => { const x = state.byId.get(i); return x && [x.name, x.value, x.unit, x.op, x.status]; }), !budget && state.result.ideas.length]);
    if (next === key && detail) return detail(); // same budget: refresh numbers, keep the inputs
    if (JSON.parse(key || "[]")[0] !== id) box.scrollTop = 0;
    key = next; detail = null;
    if (!id) return box.replaceChildren(nothing());
    if (!budget) return box.replaceChildren(...idea(state.result.ideas.find(i => "idea-" + i.limit === id)));
    const view = () => views.find(v => v.id === id);
    if (!view().total) return box.replaceChildren(...unfinished(budget, view()));

    const verdict = h("p", { className: "verdict", "aria-hidden": "true" }), told = h("p", { className: "sr", "aria-live": "polite" }), sum = h("p", { className: "sum" }), banner = h("div", {});
    const lines = new Map(), bar = stack(view(), nameOf, k => lines.forEach((l, i) => l.tr.classList.toggle("on", i === k || (k === "rest" && l.rest))), drag);
    const { rest } = split(view().parts), inRest = new Set(rest.map(p => p.id)), order = [...view().parts].sort((a, b) => b.number - a.number).map(p => p.id);
    const room = h("th", { className: "n" }), also = h("section", { className: "also" });
    const line = (itemId, isLimit) => {
      const item = state.byId.get(itemId), to = rowOfItem(itemId), row = state.rows.find(r => r.id === to);
      const input = h("input", { type: "text", inputMode: "decimal", "aria-label": `Try a new value for ${item.name}, in ${item.unit}`, oninput: () => type(item, input), onkeydown: e => step(e, item, input) });
      const unit = h("span", { className: "unit" }, " " + item.unit);
      const cells = { unit, size: h("td", { className: "n" }), room: h("td", { className: "n" }) };
      const tr = h("tr", { className: isLimit ? "limit-row" : "", onmouseenter: () => bar.light(inRest.has(itemId) ? "rest" : itemId), onmouseleave: () => bar.light(null) },
        h("td", {}, h("i", { className: "chip", style: { background: isLimit ? "none" : bar.colorOf(itemId) || "" } }), h("a", { className: "link", href: "#/requirements/" + to }, item.name)), h("td", { className: "n" }, rule(item)), h("td", { className: "n" }, input, unit), cells.size, cells.room,
        h("td", { className: "src small quiet nowrap" }, row?.statement ? `${row.ref}, page ${row.page}` : item.source === "pdf" ? `page ${item.page}` : item.source === "csv" ? "CSV" : "by hand"));
      lines.set(itemId, { tr, input, item, cells, rest: inRest.has(itemId) });
      return tr;
    };
    const body = h("tbody", {}, order.map(i => line(i)), line(budget.limit, true));
    detail = () => {
      const v = view();
      roll(verdict, cap(v.message)); told.textContent = cap(v.message); box.classList.toggle("broken", v.status === "break"); verdict.classList.toggle("bad", v.status === "break");
      sum.textContent = v.total ? `${v.total} of the ${v.limit.replace(/^[<>=]+ /, "")} ${v.side === "min" ? "needed" : "allowed"}` : "";
      bar.update(v);
      banner.replaceChildren(trial.length ? h("div", { className: "trial" }, h("span", {}, `Trying ${count(trial.length, "change")}. Your saved values are untouched.`), h("button", { className: "link", onclick: () => put([]) }, "Clear"), h("button", { className: "link", onclick: keepTrial }, "Keep as the new values")) : "");
      room.textContent = v.side === "min" ? (v.status === "break" ? "Must rise to" : "Can drop to") : v.status === "break" ? "Must drop to" : "Can go up to";
      const parts = new Map(v.parts.map(p => [p.id, p]));
      for (const [i, l] of lines) {
        const w = trial.find(x => x.req_id === i), p = parts.get(i);
        l.input.classList.toggle("changed", !!w);
        l.cells.unit.style.visibility = w && w.unit !== l.item.unit ? "hidden" : ""; // it was typed with its own unit
        if (document.activeElement !== l.input) { l.input.value = w ? w.new_value + (w.unit !== l.item.unit ? " " + w.unit : "") : l.item.value; l.input.classList.remove("wrong"); }
        l.cells.size.textContent = p && v.used !== null ? `${(100 * p.number / v.limit_number).toFixed(p.number / v.limit_number < .1 ? 1 : 0)}%` : i === budget.limit && v.total ? `${(100 * v.used || 0).toFixed(v.used > .985 && v.used < 1.015 && v.used !== 1 ? 1 : 0)}% used` : "";
        l.cells.room.textContent = p ? p.reach || "not enough alone" : "";
      }
      const others = views.filter(x => x.id !== id && x.total && x.before.message !== x.message);
      also.replaceChildren(...others.length ? [h("div", { className: "head" }, h("h2", {}, "Your changes also affect")), ...byRoom(others).map(x => h("a", { className: "margin-row", href: "#/budgets/" + x.id }, h("span", { className: "name" }, budgetOf(x.id).name), h("span", { className: "quiet" }, `was ${x.before.message}`), h("span", { className: "say" + (x.status === "break" ? " red" : "") }, x.message)))] : []);
    };
    box.replaceChildren(banner, h("h1", { className: "of" }, budget.name), verdict, told, sum, bar.el, h("p", { className: "quiet small hint" }, "Drag the edge of a part to change it, or type a number below."),
      h("div", { className: "table-wrap parts" }, h("table", {}, h("thead", {}, h("tr", {}, h("th", {}, "Part"), h("th", { className: "n" }, "Saved"), h("th", { className: "n" }, "Try"), h("th", { className: "n" }, "Share of limit"), room, h("th", {}, "Source"))), body)),
      also, tools(budget));
    detail();
  }
  const tools = budget => h("div", { className: "row foot" }, h("button", { className: "btn", onclick: () => editBudget(budget) }, "Edit budget"), h("a", { className: "btn", href: "#/map/" + budget.id }, "Show on map"),
    h("button", { className: "btn", onclick: () => { change(p => { p.budgets = p.budgets.filter(b => b.id !== budget.id); }, `${budget.name} deleted`); go("budgets"); } }, "Delete"));
  const formula = (terms, limit) => { const l = state.byId.get(limit); return h("p", { className: "formula" }, terms.map((t, n) => [n ? " + " : "", h("b", {}, nameOf(t))]), " must be ", l ? plain(l.op) : "within", " ", h("b", {}, l ? `${l.value} ${l.unit}` : limit), l ? ` (${l.name})` : ""); };
  function idea(i) {
    return [h("p", { className: "quiet" }, "Suggested budget"), h("h1", {}, cap(nameOf(i.limit))), h("p", { className: "sum" }, "These look like parts of one limit. Is this formula right?"), formula(i.terms, i.limit),
      h("div", { className: "row" }, h("button", { className: "btn main", onclick: () => { const id = newId(); change(p => { p.budgets = [...p.budgets, { id, name: cap(nameOf(i.limit)), terms: i.terms, limit: i.limit, confirmed: true }]; }, "Budget added"); go("budgets/" + id); } }, "Yes, use it"), h("button", { className: "btn", onclick: () => editBudget({ name: cap(nameOf(i.limit)), terms: i.terms, limit: i.limit }) }, "Change it first"))];
  }
  function unfinished(budget, v) {
    const waiting = [...budget.terms, budget.limit].map(i => state.byId.get(i)).filter(i => i && i.status !== "accepted");
    return [h("p", { className: "quiet" }, budget.confirmed ? "Cannot be calculated" : "Not confirmed yet"), h("h1", {}, budget.name), formula(budget.terms, budget.limit),
      waiting.length ? h("p", {}, `${count(waiting.length, "value")} in this budget still ${waiting.length === 1 ? "needs" : "need"} your review: `, waiting.map((i, n) => [n ? ", " : "", h("a", { className: "link", href: "#/requirements/" + rowOfItem(i.id) }, i.name)]), ".") : budget.confirmed && h("p", { className: "red" }, cap(v.message) + "."),
      h("div", { className: "row", style: { marginTop: "20px" } }, waiting.length > 0 && h("button", { className: "btn main", onclick: () => change(p => patchItems(p, waiting.map(i => i.id), { status: "accepted" }), `${count(waiting.length, "value")} accepted`) }, "Accept them"),
        !budget.confirmed && h("button", { className: "btn" + (waiting.length ? "" : " main"), onclick: () => change(p => { p.budgets = p.budgets.map(b => b.id === budget.id ? { ...b, confirmed: true } : b); }, "Budget confirmed") }, "Confirm this formula")), tools(budget)].filter(Boolean);
  }
  const nothing = () => h("div", { className: "empty", style: { padding: 0 } }, h("h2", {}, "No budgets yet"), h("p", {}, "A budget adds up values that share one limit, such as the mass of every part. Accept some values first, then make one here."),
    h("div", { className: "row" }, h("button", { className: "btn main", onclick: () => editBudget() }, "Make a budget"), h("button", { className: "btn", onclick: () => go("requirements?show=review") }, "Review values")));

  // ---------- trying numbers ----------
  const send = latest(async next => { views = await evaluateOnly(next); drawDetail(); drawList(); commit(); });
  function drag(id, size, was, v) { // size and was are in the limit's unit, the item may use another
    const item = state.byId.get(id), w = trial.find(x => x.req_id === id), own = Number(w ? w.new_value : item.value) / (was || 1);
    if (!was || !Number.isFinite(own)) return;
    const step = stepFor(v.limit_number * own), value = String(+(Math.round(size * own / step) * step).toFixed(6));
    if (Number(value) <= 0) return;
    ++turn;
    trial = [...trial.filter(x => x.req_id !== id), ...(Number(value) === Number(item.value) && (!w || w.unit === item.unit) ? [] : [{ req_id: id, new_value: value, unit: w ? w.unit : item.unit }])];
    send(trial);
  }
  const commit = later(() => { if (JSON.stringify(trial) !== JSON.stringify(state.project.what_if)) change(p => { p.what_if = trial; }); }, 450);
  async function type(item, input) {
    const m = /^([-+]?(?:\d[\d,]*\.?\d*|\.\d+))\s*(.*)$/.exec(input.value.trim()), mine = ++turn;
    input.classList.toggle("wrong", !m);
    if (!m) return;
    let w = { req_id: item.id, new_value: m[1].replaceAll(",", "").replace(/^\+/, "").replace(/\.$/, ""), unit: item.unit };
    if (m[2] && m[2] !== item.unit) {
      try { w = await api("/api/change", { req_id: item.id, value: w.new_value, unit: m[2] }); } catch { if (mine === turn) input.classList.add("wrong"); return; }
    }
    if (mine !== turn) return;
    put([...trial.filter(x => x.req_id !== item.id), ...(Number(w.new_value) === Number(item.value) && w.unit === item.unit ? [] : [w])]);
  }
  async function put(next) {
    const mine = ++turn;
    trial = next;
    try { const got = await evaluateOnly(trial); if (mine !== turn) return; views = got; drawDetail(); drawList(); commit(); } catch (error) { note(error.message, { bad: true }); }
  }
  function step(e, item, input) {
    const way = { ArrowUp: 1, ArrowDown: -1 }[e.key], m = way && /^(-?\d*\.?\d+)(.*)$/.exec(input.value.trim());
    if (!m) return;
    e.preventDefault();
    const places = (m[1].split(".")[1] || "").length, size = (e.shiftKey ? 10 : 1) / 10 ** places;
    input.value = (Number(m[1]) + way * size).toFixed(places) + m[2];
    type(item, input);
  }
  function keepTrial() {
    const map = new Map(trial.map(w => [w.req_id, w])), n = trial.length;
    trial = [];
    change(p => { patchItems(p, [...map.keys()], i => ({ value: map.get(i.id).new_value, unit: map.get(i.id).unit })); p.what_if = []; }, `${count(n, "value")} updated`);
  }

  // ---------- editing ----------
  const newId = () => `BUD-${String(nextNumber(state.project.budgets)).padStart(3, "0")}`;
  function editBudget(budget) {
    const ready = state.project.items.filter(i => i.status === "accepted"), limits = ready.filter(i => i.kind === "limit");
    if (ready.length < 2 || !limits.length) return note("Accept at least two values first. One must be a limit, such as \u201cat most 20 ms\u201d.", { bad: true });
    dialog(budget?.id ? "Edit budget" : "New budget", close => {
      const name = h("input", { type: "text", value: budget?.name || "", required: true, placeholder: "Total mass" }), chosen = new Set(budget?.terms || []), wrong = h("p", { className: "error", role: "alert" });
      const limit = h("select", { required: true }, h("option", { value: "" }, "Choose a limit"), limits.map(i => h("option", { value: i.id, selected: i.id === budget?.limit }, `${i.name}, ${rule(i)}`)));
      const pick = h("div", { className: "pick" }), many = h("span", { className: "small quiet" });
      const look = h("input", { type: "search", placeholder: "Search values", "aria-label": "Search values", oninput: () => show() });
      const show = () => {
        const q = look.value.toLowerCase(), hits = ready.filter(i => `${i.name} ${i.value} ${i.unit}`.toLowerCase().includes(q)).sort((a, b) => chosen.has(b.id) - chosen.has(a.id));
        pick.replaceChildren(...hits.slice(0, 150).map(i => h("label", {}, h("input", { type: "checkbox", checked: chosen.has(i.id), onchange: e => { e.target.checked ? chosen.add(i.id) : chosen.delete(i.id); tell(); } }), h("span", {}, i.name), h("span", { className: "quiet" }, rule(i)))));
        if (hits.length > 150) pick.append(h("p", { className: "small quiet", style: { padding: "8px 12px" } }, `${hits.length - 150} more. Search to narrow them down.`));
      };
      const tell = () => { many.textContent = `${chosen.size} chosen`; };
      show(); tell();
      return h("form", { onsubmit: e => {
        e.preventDefault();
        if (!chosen.size) return wrong.textContent = "Choose at least one part.";
        if (chosen.has(limit.value)) return wrong.textContent = "The limit cannot also be one of the parts.";
        const id = budget?.id || newId(), next = { id, name: name.value.trim(), terms: ready.filter(i => chosen.has(i.id)).map(i => i.id), limit: limit.value, confirmed: true };
        change(p => { p.budgets = budget?.id ? p.budgets.map(b => b.id === id ? next : b) : [...p.budgets, next]; }, "Budget saved");
        close(); go("budgets/" + id);
      } }, h("label", { className: "field" }, "Name", name), h("div", { style: { display: "grid", gap: "6px" } }, h("div", { className: "row" }, look, many), pick), h("label", { className: "field" }, "Must stay within", limit), wrong,
        h("div", { className: "ends" }, h("button", { type: "button", className: "btn", onclick: () => close() }, "Cancel"), h("button", { className: "btn main" }, budget?.id ? "Save" : "Add budget")));
    });
  }

  drawList(); drawDetail();
  return (at, why) => {
    if (why !== "route") { views = state.result.budgets; trial = [...state.project.what_if]; }
    drawList(); drawDetail();
  };
}
