const SIGNS = { "<=": "\u2264", ">=": "\u2265", "<": "<", ">": ">", "==": "=" }, sign = op => SIGNS[op] || op;
const MOST_NODES = 12, W = 1120, BOX = 66, GAP = 18, TOP = 46;
const COLS = [{ x: 0, w: 290 }, { x: 395, w: 330 }, { x: 830, w: 290 }];
const cut = (s, n) => s.length > n ? s.slice(0, n - 1).trimEnd() + "\u2026" : s;

const count = (n, one) => `${n.toLocaleString("en")} ${n === 1 ? one : one + "s"}`;

// Works out what the map shows, without drawing it. Never more than 12 boxes in a column.
// snap is { project, rows, byId }, views are the calculated budgets. No id means the whole project.
export function mapModel({ project: p, rows, byId }, views, id, byRoom, rowOfItem) {
if (id === "links") return linked(p, rows); // requirements instead of budgets
if (rows.some(r => r.id && r.id === id && r.statement)) return around(p, rows, id);
const viewOf = b => views.find(v => v.id === b), state = { rows, byId };
const real = p.budgets.filter(b => b.confirmed && viewOf(b.id).total), budget = real.find(b => b.id === id);
if (!real.length) return null;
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
  return { title: "What feeds what", lead: "Budgets with the least room come first. Choose one to see its parts and limit.",
    ...draw([["Groups", tidy(left)], ["Budgets", middle], right.length ? ["Budgets they feed into", right.map(b => budgetNode(b))] : ["Limits", [...limits.values()]]], edges) };
}

function one(p, budget, real) {
  const v = viewOf(budget.id), parts = [...v.parts].sort((a, b) => b.number - a.number), bad = v.status === "break";
  const shown = parts.length > MOST_NODES ? parts.slice(0, MOST_NODES - 1) : parts, rest = parts.length - shown.length;
  const source = id => real.find(b => b.limit === id && b.id !== budget.id);
  const left = shown.map(x => { const from = source(x.id), item = state.byId.get(x.id); return from ? node(x.id, item.name, `${x.text}, from ${from.name}`, { to: "map/" + from.id, bad: viewOf(from.id).status === "break" }) : node(x.id, item.name, x.text, { to: "requirements/" + rowOfItem(x.id) }); });
  if (rest) left.push(node("rest", `${rest} smaller parts`, "", { plain: true, to: "budgets/" + budget.id }));
  const next = real.filter(b => b.id !== budget.id && (feeds(budget, b) || b.terms.some(t => budget.terms.includes(t)))).slice(0, MOST_NODES - 1);
  const edges = [...left.map(n => ({ from: n.id, to: budget.id, bad })), { from: budget.id, to: budget.limit, bad }, ...next.map(b => ({ from: budget.id, to: b.id, bad: viewOf(b.id).status === "break" }))];
  return { title: budget.name, bad, budget: budget.id, lead: `${v.total} in total, limit ${v.limit.replace(/^[<>=]+ /, "")}. ${v.message[0].toUpperCase() + v.message.slice(1)}.`,
    ...draw([["Parts, biggest first", left], ["Budget", [budgetNode(budget, { main: true, to: "budgets/" + budget.id })]], [next.length ? "Limit, then budgets linked to this one" : "Limit", [limitNode(budget), ...next.map(b => budgetNode(b))]]], edges) };
}

return budget ? one(p, budget, real) : whole(p, real);
}

const card = (r, before = "", extra = {}) => ({ id: r.id, title: r.ref, sub: before + r.text.replace(r.ref, "").trim(), bad: r.broken, to: "map/" + r.id, ...extra });
const agreed = p => (p.links || []).filter(x => x.status === "accepted");

// Requirements that others need, then the ones that feel a change first, then the next ones.
function linked(p, rows) {
  const by = new Map(rows.map(r => [r.id, r])), links = agreed(p).filter(x => x.kind === "depends" && by.has(x.a) && by.has(x.b));
  if (!links.length) return pairs(p, by);
  const needers = new Map(), needs = new Set();
  for (const x of links) { needers.set(x.b, [...needers.get(x.b) || [], x.a]); needs.add(x.a); }
  const most = ids => [...ids].sort((a, b) => (needers.get(b)?.length || 0) - (needers.get(a)?.length || 0)), taken = new Set();
  const take = ids => { const now = most(new Set(ids.filter(i => !taken.has(i)))).slice(0, MOST_NODES); now.forEach(i => taken.add(i)); return now; };
  const roots = [...needers.keys()].filter(i => !needs.has(i)), one = take(roots.length ? roots : [...needers.keys()]), two = take(one.flatMap(i => needers.get(i) || [])), three = take(two.flatMap(i => needers.get(i) || []));
  const edges = links.filter(x => one.includes(x.b) && two.includes(x.a) || two.includes(x.b) && three.includes(x.a)).map(x => ({ from: x.b, to: x.a, bad: false }));
  const total = new Set(links.flatMap(x => [x.a, x.b])).size, left = total - taken.size;
  return { all: true, title: "What needs what", lead: `${count(links.length, "confirmed link")} between ${count(total, "requirement")}. A change on the left travels to the right.${left ? ` The ${left} least connected are not drawn.` : ""}`,
    ...draw([["Others need these", one.map(i => card(by.get(i)))], ["They feel a change first", two.map(i => card(by.get(i)))], ["Then these", three.map(i => card(by.get(i)))]].map(([t, n]) => [n.length ? t : "", n]), edges) };
}
// No requirement needs another one yet, but some repeat or contradict each other.
function pairs(p, by) {
  const all = agreed(p).filter(x => by.has(x.a) && by.has(x.b)), used = new Set(), shown = [];
  for (const x of all) if (shown.length < MOST_NODES && !used.has(x.a) && !used.has(x.b)) { used.add(x.a); used.add(x.b); shown.push(x); }
  if (!shown.length) return null;
  const clash = x => x.kind === "conflict", left = all.length - shown.length;
  return { all: true, title: "Same or in conflict", lead: `${count(all.length, "confirmed pair")}. Change one side, and the other has to change too.${left ? ` ${left} more ${left === 1 ? "is" : "are"} not drawn.` : ""}`,
    ...draw([["Requirement", shown.map(x => card(by.get(x.a), "", { bad: clash(x) }))], ["", []], ["Its pair", shown.map(x => card(by.get(x.b), clash(x) ? "Conflicts: " : "Same: ", { bad: clash(x) }))]], shown.map(x => ({ from: x.a, to: x.b, bad: clash(x) }))) };
}
function around(p, rows, id) {
  const by = new Map(rows.map(r => [r.id, r])), me = by.get(id), mine = agreed(p).filter(x => (x.a === id || x.b === id) && by.has(x.a) && by.has(x.b));
  const left = mine.filter(x => x.kind === "depends" && x.a === id).slice(0, MOST_NODES).map(x => card(by.get(x.b))), other = x => by.get(x.a === id ? x.b : x.a);
  const right = [...mine.filter(x => x.kind !== "depends").map(x => card(other(x), x.kind === "conflict" ? "Conflicts: " : "Same: ", { bad: x.kind === "conflict" })), ...mine.filter(x => x.kind === "depends" && x.b === id).map(x => card(by.get(x.a)))].slice(0, MOST_NODES);
  return { requirement: id, all: true, title: me.ref, bad: false, lead: me.text.replace(me.ref, "").trim(),
    ...draw([[left.length ? "It needs" : "", left], ["Requirement", [card(me, "", { main: true, bad: false, to: "requirements/" + id })]], [right.length ? "These need it" : "", right]], [...left.map(n => ({ from: n.id, to: id })), ...right.map(n => ({ from: id, to: n.id, bad: n.bad }))]) };
}

function draw(columns, edges) {
  const tallest = Math.max(...columns.map(c => c[1].length)), height = TOP + tallest * (BOX + GAP) + 4, at = new Map(), boxes = [], heads = [], lines = [];
  columns.forEach(([title, nodes], c) => {
    const { x, w } = COLS[c], start = TOP + (tallest - nodes.length) * (BOX + GAP) / 2;
    if (title) heads.push({ title, x });
    nodes.forEach((n, i) => { const y = start + i * (BOX + GAP); at.set(n.id, { x, w, y }); boxes.push({ ...n, x, y, w, h: BOX, col: c, short: cut(n.title, Math.floor((w - 36) / 9.2)), shortSub: cut(n.sub, Math.floor((w - 36) / 7.8)) }); });
  });
  const spread = (list, e, end) => { const n = list.indexOf(e); return BOX * (n + 1) / (list.length + 1); };
  for (const e of [...edges].sort((a, b) => !!a.bad - !!b.bad)) {
    const a = at.get(e.from), b = at.get(e.to);
    if (!a || !b) continue;
    const outs = edges.filter(x => x.from === e.from).sort((p, q) => (at.get(p.to)?.y || 0) - (at.get(q.to)?.y || 0)), ins = edges.filter(x => x.to === e.to).sort((p, q) => (at.get(p.from)?.y || 0) - (at.get(q.from)?.y || 0));
    const x1 = a.x + a.w, y1 = a.y + spread(outs, e), x2 = b.x, y2 = b.y + spread(ins, e), bend = (x2 - x1) * .5;
    lines.push({ d: `M${x1},${y1}C${x1 + bend},${y1} ${x2 - bend},${y2} ${x2},${y2}`, bad: !!e.bad, from: e.from, to: e.to });
  }
  return { boxes, heads, lines, width: W, height };
}
