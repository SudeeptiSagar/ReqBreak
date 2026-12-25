import { h, count } from "./ui.js";
import { state, byRoom } from "./store.js";
import { go } from "./app.js";
import { mini } from "./bar.js";
import { clusters } from "./clusters.js";

export const KINDS = { vague: "Vague word", escape: "Escape clause", open: "Unfinished", several: "Several in one", unit: "Number without a unit" };
const cap = s => s[0].toUpperCase() + s.slice(1);

export default function overview(root) {
  const page = h("div", { className: "page" });
  root.append(page);
  const update = (at, why) => page.replaceChildren(...build(!why));
  update();
  return update;
}

function build(enter) {
  const { project: p, result: r, rows } = state;
  const real = r.budgets.filter(b => b.status === "ok" || b.status === "break"), broken = real.filter(b => b.status === "break");
  const open = r.budgets.filter(b => b.status === "incomplete").length;
  const unclear = rows.filter(x => x.flags.length).length, review = p.items.filter(i => i.status === "suggested").length;
  const required = rows.filter(x => x.statement).length;
  const title = broken.length ? `${broken.length} of ${count(real.length, "budget")} ${broken.length === 1 ? "breaks" : "break"}`
    : real.length ? (real.length === 1 ? "The budget holds" : real.length === 2 ? "Both budgets hold" : `All ${real.length} budgets hold`) : `${count(rows.length, "requirement")} read`;
  const fact = (n, one, many, to, tone) => n > 0 && h("button", { className: "fact " + (tone || ""), onclick: () => go(to) }, h("b", {}, n.toLocaleString("en")), h("span", {}, n === 1 ? one : many));
  const nameOf = id => p.budgets.find(b => b.id === id).name;

  const worst = broken.length ? byRoom(broken)[0] : null;
  const top = h("section", { className: "headline" }, h("h1", { className: broken.length ? "red" : "" }, title),
    h("p", { className: "lead" }, worst ? [h("a", { className: "link", href: "#/budgets/" + worst.id }, nameOf(worst.id)), ` is ${worst.message}`, broken.length > 1 ? `, and ${count(broken.length - 1, "other")} ${broken.length === 2 ? "is" : "are"} broken too.` : ". Everything else is within its limit."]
      : real.length ? "Nothing is over its limit. Change a number under Budgets to see what would break." : review ? "Next, accept the values that were read correctly. Then add up the ones that share a limit." : "Add a budget to see which parts share a limit."),
    h("div", { className: "facts" }, fact(rows.length, "requirement", "requirements", "requirements"),
      fact(review, "value to review", "values to review", "requirements?show=review"),
      fact(unclear, "with unclear wording", "with unclear wording", "requirements?show=unclear", "amber"),
      fact(r.conflicts.length, "possible conflict", "possible conflicts", "requirements?show=conflict", "red"),
      fact(open, "budget to confirm", "budgets to confirm", "budgets"),
      fact(r.ideas.length, "suggested budget", "suggested budgets", "budgets")));

  const tight = byRoom(real).slice(0, 6);
  const left = h("section", { className: "chapter" }, h("div", { className: "head" }, h("h2", {}, "Closest to the limit"), real.length > 6 && h("a", { className: "link", href: "#/budgets" }, `See all ${real.length}`)),
    tight.length ? h("div", { className: "margins" }, tight.map(b => h("a", { className: "margin-row", href: "#/budgets/" + b.id },
      h("span", { className: "name" }, nameOf(b.id)), mini(b), h("span", { className: "say" + (b.status === "break" ? " red" : "") }, b.message))))
      : h("p", { className: "quiet", style: { padding: "14px 0", maxWidth: "52ch" } }, review ? "No budgets yet. Accept some values first, then add up the ones that share a limit." : "No budgets yet. A budget adds up values that share one limit.",
        h("span", { style: { display: "block", marginTop: "14px" } }, h("button", { className: "btn", onclick: () => go(review ? "requirements?show=review" : "budgets") }, review ? "Review values" : "Make a budget"))));

  const kinds = {}, words = {};
  for (const row of rows) for (const k of new Set(row.flags.map(f => f.kind))) kinds[k] = (kinds[k] || 0) + 1;
  for (const row of rows) for (const f of row.flags) if (f.kind === "vague") { const w = f.words.toLowerCase(); words[w] = (words[w] || 0) + 1; }
  const clear = required ? Math.floor(100 * (required - unclear) / required) : 100;
  const right = required > 0 && h("section", { className: "chapter" }, h("div", { className: "head" }, h("h2", {}, "Wording nobody can test"), h("span", { className: "quiet" }, `${clear}% of requirements are clear`)),
    unclear ? h("div", { className: "wording" }, h("ul", { className: "kinds" }, Object.entries(KINDS).filter(([k]) => kinds[k]).map(([k, t]) => h("li", {}, h("button", { onclick: () => go("requirements?show=unclear&kind=" + k) },
        h("span", {}, t), h("span", { className: "tally", "aria-hidden": "true" }, h("i", { style: { width: 100 * kinds[k] / Math.max(...Object.values(kinds)) + "%" } })), h("b", {}, kinds[k].toLocaleString("en")))))),
      Object.keys(words).length > 0 && h("div", { className: "words" }, h("h3", {}, "Most used vague words"), h("p", {}, Object.entries(words).sort((a, b) => b[1] - a[1]).slice(0, 8).map(([w, n], i, all) => h("button", { className: "link", style: { fontSize: 17 + 15 * n / all[0][1] + "px" }, title: `Used ${n} times`, onclick: () => go("requirements?show=unclear&q=" + encodeURIComponent(w)) }, w)))))
      : h("p", { className: "quiet", style: { padding: "14px 0" } }, "No unclear wording found."));

  const key = h("div", { className: "key" }, [["ok", "Clear"], ["new", "To review"], ["flag", "Unclear wording"], ["bad", "In a broken budget or conflict"]].map(([c, t]) => h("span", {}, h("i", { className: c }), t)));
  const all = h("section", { className: "chapter" }, h("div", { className: "head" }, h("h2", {}, "Every requirement"), key), h("p", { className: "lead" }, "Each dot is one requirement. Trouble gathers in the middle of its group. Point at a dot to read it, or click to open it."), clusters(rows, enter));
  return [top, all, left, right || ""];
}
