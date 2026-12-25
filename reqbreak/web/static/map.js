import { h, count, sign } from "./ui.js";
import { state, byRoom, viewOf, rowOfItem } from "./store.js";
import { go, route } from "./app.js";

const MOST_NODES = 12, W = 1120, BOX = 46, GAP = 12, TOP = 34;
const COLS = [{ x: 0, w: 290 }, { x: 395, w: 330 }, { x: 830, w: 290 }];
const cut = (s, n) => s.length > n ? s.slice(0, n - 1).trimEnd() + "\u2026" : s;

// Never more than 12 boxes in a column. The whole project first, then one budget at a time.
export default function map(root) {
  const page = h("div", { className: "map-page" });
  root.append(page);
  const update = () => page.replaceChildren(...build());
  update();
  return update;
}

function build() {
  const p = state.project, budget = p.budgets.find(b => b.id === route().id);
  const real = p.budgets.filter(b => b.confirmed && viewOf(b.id).total);
  if (!real.length) return [h("div", { className: "empty", style: { padding: 0 } }, h("h2", {}, "Nothing to draw yet"), h("p", {}, "The map shows how values feed budgets, and how budgets feed each other. Confirm a budget first."), h("div", { className: "row" }, h("button", { className: "btn main", onclick: () => go("budgets") }, "Go to budgets")))];
  return budget && viewOf(budget.id).total ? one(p, budget, real) : whole(p, real);
}

const node = (id, title, sub, extra = {}) => ({ id, title, sub, ...extra });
const budgetNode = (b, extra) => { const v = viewOf(b.id); return node(b.id, b.name, v.message, { bad: v.status === "break", to: "map/" + b.id, ...extra }); };
const limitNode = b => { const [op, ...size] = viewOf(b.id).limit.split(" "); return node(b.limit, state.byId.get(b.limit).name, `${sign(op)} ${size.join(" ")}`, { bad: viewOf(b.id).status === "break", to: "requirements/" + rowOfItem(b.limit) }); };
// Budgets whose limit is itself a part of another budget sit one step earlier.
const feeds = (a, b) => b.terms.includes(a.limit);

function whole(p, real) {
  const rowOf = new Map(state.rows.flatMap(r => r.items.map(i => [i.id, r])));
  const last = real.filter(b => real.some(a => a !== b && feeds(a, b))), first = real.filter(b => !last.includes(b));
  const rank = new Map(byRoom(real.map(b => viewOf(b.id))).map((v, n) => [v.id, n])), sorted = list => [...list].sort((a, b) => rank.get(a.id) - rank.get(b.id));
  const mid = sorted(first).slice(0, MOST_NODES), right = sorted(last).slice(0, MOST_NODES), hidden = first.length - mid.length;
  const groups = new Map(), edges = [];
  const link = (from, to, bad) => { if (!edges.some(e => e.from === from && e.to === to)) edges.push({ from, to, bad }); };
  for (const b of mid) for (const t of b.terms) {
    const name = rowOf.get(t)?.groupName || "Missing", g = groups.get(name) || { n: new Set() };
    g.n.add(t); groups.set(name, g); link("g:" + name, b.id, viewOf(b.id).status === "break");
  }
  for (const a of mid) for (const b of right) if (feeds(a, b)) link(a.id, b.id, viewOf(b.id).status === "break");
  let left = [...groups].map(([name, g]) => node("g:" + name, name, count(g.n.size, "value"), { to: "requirements?show=values&group=" + encodeURIComponent(name) }));
  if (left.length > MOST_NODES) { // keep the busiest groups, and fold the rest into one box
    const busy = [...left].sort((a, b) => parseInt(b.sub) - parseInt(a.sub)).slice(0, MOST_NODES - 1).map(n => n.id), rest = left.filter(n => !busy.includes(n.id)).map(n => n.id);
    edges.forEach(e => { if (rest.includes(e.from)) e.from = "g:rest"; });
    left = [...left.filter(n => busy.includes(n.id)), node("g:rest", `${rest.length} more groups`, "", { plain: true })];
  }
  const middle = mid.map(b => budgetNode(b));
  if (hidden) middle.push(node("more", `${hidden} more with room to spare`, "Find them under Budgets", { plain: true, to: "budgets" }));
  // When no budget feeds another, the last column is free to show the limits.
  const limits = new Map();
  if (!right.length) for (const b of mid) {
    const n = limitNode(b), same = limits.get(n.id);
    limits.set(n.id, same ? { ...same, bad: same.bad || n.bad } : n);
    link(b.id, n.id, n.bad);
  }
  const tidy = nodes => nodes.map(n => { const ys = edges.filter(e => e.from === n.id).map(e => middle.findIndex(m => m.id === e.to)); return [n, ys.reduce((a, b) => a + b, 0) / (ys.length || 1)]; }).sort((a, b) => a[1] - b[1]).map(x => x[0]);
  return [h("div", { className: "map-top" }, h("div", {}, h("h1", {}, "What feeds what"), h("p", { className: "quiet" }, "Budgets with the least room come first. Choose one to see its parts and limit.")),), 
    draw([["Groups", tidy(left)], ["Budgets", middle], right.length ? ["Budgets they feed into", right.map(b => budgetNode(b))] : ["Limits", [...limits.values()]]], edges)];
}

function one(p, budget, real) {
  const v = viewOf(budget.id), parts = [...v.parts].sort((a, b) => b.number - a.number), bad = v.status === "break";
  const shown = parts.length > MOST_NODES ? parts.slice(0, MOST_NODES - 1) : parts, rest = parts.length - shown.length;
  const source = id => real.find(b => b.limit === id && b.id !== budget.id);
  const left = shown.map(x => { const from = source(x.id), item = state.byId.get(x.id); return from ? node(x.id, item.name, `${x.text}, from ${from.name}`, { to: "map/" + from.id, bad: viewOf(from.id).status === "break" }) : node(x.id, item.name, x.text, { to: "requirements/" + rowOfItem(x.id) }); });
  if (rest) left.push(node("rest", `${rest} smaller parts`, "", { plain: true, to: "budgets/" + budget.id }));
  const next = real.filter(b => b.id !== budget.id && (feeds(budget, b) || b.terms.some(t => budget.terms.includes(t)))).slice(0, MOST_NODES - 1);
  const edges = [...left.map(n => ({ from: n.id, to: budget.id, bad })), { from: budget.id, to: budget.limit, bad }, ...next.map(b => ({ from: budget.id, to: b.id, bad: viewOf(b.id).status === "break" }))];
  return [h("div", { className: "map-top" }, h("div", {}, h("h1", {}, budget.name), h("p", { className: bad ? "red" : "quiet" }, `${v.total} in total, limit ${v.limit.replace(/^[<>=]+ /, "")}. ${v.message[0].toUpperCase() + v.message.slice(1)}.`)),
    h("div", { className: "row" }, h("a", { className: "btn", href: "#/map" }, "Whole map"), h("a", { className: "btn main", href: "#/budgets/" + budget.id }, "Try other numbers"))),
    draw([["Parts, biggest first", left], ["Budget", [budgetNode(budget, { main: true, to: "budgets/" + budget.id })]], [next.length ? "Limit, then budgets linked to this one" : "Limit", [limitNode(budget), ...next.map(b => budgetNode(b))]]], edges)];
}

function draw(columns, edges) {
  const tallest = Math.max(...columns.map(c => c[1].length)), height = TOP + tallest * (BOX + GAP) + 4, at = new Map(), lines = [], boxes = [];
  columns.forEach(([title, nodes], c) => {
    const { x, w } = COLS[c], start = TOP + (tallest - nodes.length) * (BOX + GAP) / 2;
    if (title) boxes.push(h("svg:text", { class: "col", x, y: 14 }, title));
    nodes.forEach((n, i) => {
      const y = start + i * (BOX + GAP);
      at.set(n.id, { x, w, y });
      const open = () => n.to && go(n.to);
      boxes.push(h("svg:g", { class: ["node", n.bad && "bad", n.main && "main", n.plain && "plain"].filter(Boolean).join(" "), "data-id": n.id, transform: `translate(${x},${y})`, tabindex: n.to ? 0 : null, role: n.to ? "link" : null, "aria-label": `${n.title}. ${n.sub}`, onclick: open, onkeydown: e => { if (e.key === "Enter") open(); },
        onmouseenter: () => light(n.id), onmouseleave: () => light(null), onfocus: () => light(n.id), onblur: () => light(null) },
        h("svg:title", {}, `${n.title}. ${n.sub}`), h("svg:rect", { width: w, height: BOX, rx: 3 }), h("svg:text", { x: 13, y: n.sub ? 19 : 28 }, cut(n.title, Math.floor(w / 7.6))), n.sub && h("svg:text", { class: "sub", x: 13, y: 36 }, cut(n.sub, Math.floor(w / 6.7)))));
    });
  });
  const spread = (list, e, end) => { const n = list.indexOf(e); return BOX * (n + 1) / (list.length + 1); };
  for (const e of [...edges].sort((a, b) => !!a.bad - !!b.bad)) {
    const a = at.get(e.from), b = at.get(e.to);
    if (!a || !b) continue;
    const outs = edges.filter(x => x.from === e.from).sort((p, q) => (at.get(p.to)?.y || 0) - (at.get(q.to)?.y || 0)), ins = edges.filter(x => x.to === e.to).sort((p, q) => (at.get(p.from)?.y || 0) - (at.get(q.from)?.y || 0));
    const x1 = a.x + a.w, y1 = a.y + spread(outs, e), x2 = b.x, y2 = b.y + spread(ins, e), bend = (x2 - x1) * .5;
    lines.push(h("svg:path", { d: `M${x1},${y1}C${x1 + bend},${y1} ${x2 - bend},${y2} ${x2},${y2}`, class: e.bad ? "bad" : "", "data-from": e.from, "data-to": e.to }));
  }
  const svg = h("svg:svg", { class: "map", viewBox: `-2 0 ${W + 4} ${height}`, "aria-label": "Dependency map" }, lines, boxes);
  function light(id) {
    svg.classList.toggle("hover", !!id);
    const near = new Set([id]);
    for (const l of lines) { const on = l.dataset.from === id || l.dataset.to === id; l.classList.toggle("lit", on); if (on) { near.add(l.dataset.from); near.add(l.dataset.to); } }
    boxes.forEach(b => b.dataset.id && b.classList.toggle("lit", near.has(b.dataset.id)));
  }
  return h("div", { className: "map-scroll" }, svg);
}
