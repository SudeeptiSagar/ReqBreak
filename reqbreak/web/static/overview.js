import { h, count, tip } from "./ui.js";
import { state, byRoom } from "./store.js";
import { go } from "./app.js";
import { mini } from "./bar.js";

export const KINDS = { vague: "Vague word", escape: "Escape clause", open: "Unfinished", several: "Several in one", unit: "Number without a unit" };
const cap = s => s[0].toUpperCase() + s.slice(1);

export default function overview(root) {
  const page = h("div", { className: "page" });
  root.append(page);
  const update = () => page.replaceChildren(...build());
  update();
  return update;
}

function build() {
  const { project: p, result: r, rows } = state;
  const real = r.budgets.filter(b => b.status === "ok" || b.status === "break"), broken = real.filter(b => b.status === "break");
  const open = r.budgets.filter(b => b.status === "incomplete").length;
  const unclear = rows.filter(x => x.flags.length).length, review = p.items.filter(i => i.status === "suggested").length;
  const required = rows.filter(x => x.statement).length;
  const title = broken.length ? `${broken.length} of ${count(real.length, "budget")} ${broken.length === 1 ? "breaks" : "break"}`
    : real.length ? (real.length === 1 ? "The budget holds" : real.length === 2 ? "Both budgets hold" : `All ${real.length} budgets hold`) : `${count(rows.length, "requirement")} read`;
  const fact = (n, one, many, to) => n > 0 && h("button", { className: "link", onclick: () => go(to) }, `${n.toLocaleString("en")} ${n === 1 ? one : many}`);
  const nameOf = id => p.budgets.find(b => b.id === id).name;

  const top = h("section", {}, h("h1", { className: broken.length ? "red" : "" }, title),
    h("div", { className: "facts" }, real.length > 0 && fact(rows.length, "requirement", "requirements", "requirements"),
      fact(review, "value to review", "values to review", "requirements?show=review"),
      fact(unclear, "with unclear wording", "with unclear wording", "requirements?show=unclear"),
      fact(r.conflicts.length, "possible conflict", "possible conflicts", "requirements?show=conflict"),
      fact(open, "budget to confirm", "budgets to confirm", "budgets"),
      fact(r.ideas.length, "suggested budget", "suggested budgets", "budgets")));

  const tight = byRoom(real).slice(0, 8);
  const left = h("section", {}, h("div", { className: "head" }, h("h2", {}, "Closest to the limit"), real.length > 8 && h("a", { className: "link", href: "#/budgets" }, `All ${real.length}`)),
    tight.length ? h("div", { className: "margins" }, tight.map(b => h("a", { className: "margin-row", href: "#/budgets/" + b.id },
      h("span", { className: "name" }, nameOf(b.id)), mini(b), h("span", { className: "say" + (b.status === "break" ? " red" : "") }, b.message))))
      : h("p", { className: "quiet", style: { padding: "14px 0", maxWidth: "52ch" } }, review ? "No budgets yet. Accept some values first, then add up the ones that share a limit." : "No budgets yet. A budget adds up values that share one limit.",
        h("span", { style: { display: "block", marginTop: "14px" } }, h("button", { className: "btn", onclick: () => go(review ? "requirements?show=review" : "budgets") }, review ? "Review values" : "Make a budget"))));

  const kinds = {}, words = {};
  for (const row of rows) for (const k of new Set(row.flags.map(f => f.kind))) kinds[k] = (kinds[k] || 0) + 1;
  for (const row of rows) for (const f of row.flags) if (f.kind === "vague") { const w = f.words.toLowerCase(); words[w] = (words[w] || 0) + 1; }
  const clear = required ? Math.floor(100 * (required - unclear) / required) : 100;
  const right = required > 0 && h("section", {}, h("div", { className: "head" }, h("h2", {}, "Wording"), h("span", {}, `${clear}% clear`)),
    unclear ? h("ul", { className: "kinds" }, Object.entries(KINDS).filter(([k]) => kinds[k]).map(([k, t]) => h("li", {}, h("button", { onclick: () => go("requirements?show=unclear&kind=" + k) }, h("span", {}, t), h("span", {}, kinds[k].toLocaleString("en"))))))
      : h("p", { className: "quiet", style: { padding: "14px 0" } }, "No unclear wording found."),
    Object.keys(words).length > 0 && h("div", { className: "words" }, h("p", { className: "small quiet" }, "Most used vague words"),
      Object.entries(words).sort((a, b) => b[1] - a[1]).slice(0, 8).map(([w, n]) => h("button", { className: "link", onclick: () => go("requirements?show=unclear&q=" + encodeURIComponent(w)) }, `${w} ${n}`))));

  return [top, h("div", { className: "two" }, left, right || ""), atlas(rows)];
}

const sized = (size, cells) => { const el = h("div", { className: "cells", "aria-hidden": "true" }, cells); el.style.setProperty("--size", size + "px"); return el; };

const MOST_CELLS = 1500;
const look = r => r.broken || r.clash.length ? "bad" : r.flags.length ? "flag" : r.review ? "new" : "";
// In a very long document squares turn into a wall, so each group becomes one bar instead.
function shares(list, most) {
  const n = { bad: 0, flag: 0, new: 0, "": 0 };
  list.forEach(r => n[look(r)]++);
  return h("div", { className: "shares", "aria-hidden": "true", style: { width: 100 * list.length / most + "%" } }, Object.entries(n).filter(([, v]) => v).map(([k, v]) => h("i", { className: k, title: `${v} of ${list.length}`, style: { flex: `${v} 0 0` } })));
}

// Every requirement as one small square, by group. Shows a 1,000-line document on one screen.
function atlas(rows) {
  const groups = new Map();
  for (const row of rows) groups.has(row.groupName) ? groups.get(row.groupName).push(row) : groups.set(row.groupName, [row]);
  const most = Math.max(...[...groups.values()].map(g => g.length)), size = Math.max(9, Math.min(17, Math.floor(850 / most) - 3));
  const cell = row => h("i", { data: { id: row.id }, className: [row.broken || row.clash.length ? "bad" : row.flags.length ? "flag" : "", row.review && !row.broken ? "new" : ""].join(" ").trim() });
  const find = new Map(rows.map(r => [r.id, r]));
  const over = e => {
    const row = e.target.dataset?.id && find.get(e.target.dataset.id);
    tip(row ? [h("b", {}, row.ref), row.text.length > 180 ? row.text.slice(0, 180) + "\u2026" : row.text] : null, e);
  };
  return h("section", { className: "atlas" }, h("div", { className: "head" }, h("h2", {}, "Every requirement"),
    h("div", { className: "key cells-key" }, [["", "Clear"], ["flag", "Unclear wording"], ["bad", "In a broken budget or conflict"], ["new", "To review"]].map(([c, t]) => h("span", {}, h("span", { className: "cells" }, h("i", { className: c })), t)))),
    h("div", { onmouseover: over, onmousemove: over, onmouseleave: () => tip(), onclick: e => { const id = e.target.dataset?.id; if (id) { tip(); go("requirements/" + id); } } },
      [...groups].map(([name, list]) => { const n = list.filter(r => r.flags.length).length; return h("div", { className: "atlas-row" },
        h("button", { className: "link", title: name, onclick: e => { e.stopPropagation(); go("requirements?group=" + encodeURIComponent(name)); } }, name),
        rows.length > MOST_CELLS ? shares(list, most) : sized(size, list.map(cell)),
        h("span", { className: "count" }, n ? `${list.length.toLocaleString("en")}, ${n} unclear` : list.length.toLocaleString("en"))); })));
}
