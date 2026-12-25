import { h, count, note, OPS, rule, dialog, later } from "./ui.js";
import { state, change, patchItems, api, rowOfItem } from "./store.js";
import { go, route } from "./app.js";
import { KINDS } from "./overview.js";

const HEIGHT = 42;
const SHOWS = [["all", "All", () => true], ["review", "To review", r => r.review], ["unclear", "Unclear", r => r.flags.length > 0],
  ["values", "With values", r => r.live.length > 0], ["conflict", "Conflicts", r => r.clash.length > 0]];

export default function requirements(root, at) {
  const view = { show: "all", kind: "", q: "", group: "", current: null, checked: new Set(), rows: [] };
  let panelKey = "";
  const tools = h("div", { className: "bar-tools" });
  const all = h("input", { type: "checkbox", "aria-label": "Select every row shown", onchange: () => { view.checked = new Set(all.checked ? view.rows.map(r => r.id) : []); drawTools(); drawLines(); } });
  const header = h("div", { className: "grid header" }, all, h("span", { className: "h-id" }, "Number"), h("span", {}, "Requirement"), h("span", {}, "Value"), h("span", { className: "g-col h-words" }, "Unclear words"), h("span", { className: "h-st" }, "Status"));
  const spacer = h("div", { className: "spacer" });
  const scroll = h("div", { className: "scroll", tabIndex: 0, role: "listbox", "aria-label": "Requirements", onscroll: () => requestAnimationFrame(drawLines), onkeydown: keys });
  const side = h("aside", { className: "side", "aria-label": "Selected requirement" });
  scroll.append(spacer);
  root.append(h("div", { className: "split" }, h("section", { className: "table-side" }, tools, header, scroll), side));
  const search = h("input", { type: "search", placeholder: "Search", "aria-label": "Search requirements", oninput: later(() => { view.q = search.value; filter(true); }, 120) });

  function read(at) {
    if (at.id) {
      view.current = at.id;
      if (!state.rows.filter(passes).some(r => r.id === at.id)) Object.assign(view, { show: "all", kind: "", q: "", group: "" });
    } else {
      const get = k => at.query.get(k) || "";
      Object.assign(view, { show: get("show") || "all", kind: get("kind"), q: get("q"), group: get("group"), current: null, checked: new Set() });
    }
    search.value = view.q;
  }
  const passes = r => SHOWS.find(s => s[0] === view.show)[2](r) && (!view.kind || r.flags.some(f => f.kind === view.kind))
    && (!view.group || r.groupName === view.group) && (!view.q || r.find.includes(view.q.toLowerCase()));

  function filter(top) {
    const old = view.rows.findIndex(r => r.id === view.current);
    view.rows = state.rows.filter(passes);
    if (!view.rows.some(r => r.id === view.current)) view.current = (view.rows[Math.min(Math.max(old, 0), view.rows.length - 1)] || {}).id || null;
    const here = new Set(view.rows.map(r => r.id));
    view.checked = new Set([...view.checked].filter(id => here.has(id)));
    spacer.style.height = view.rows.length * HEIGHT + "px";
    if (top) scroll.scrollTop = 0;
    drawTools(); drawLines(true); drawPanel();
  }

  // ---------- tools ----------
  function drawTools() {
    const n = view.checked.size, had = document.activeElement === search;
    all.checked = n > 0 && n === view.rows.length; all.indeterminate = n > 0 && n < view.rows.length;
    if (n) {
      const picked = state.rows.filter(r => view.checked.has(r.id)), values = picked.flatMap(r => r.items);
      const act = (status, word) => { const ids = values.filter(i => i.status !== status).map(i => i.id); view.checked = new Set(); ids.length ? change(p => patchItems(p, ids, { status }), `${count(ids.length, "value")} ${word}`) : (drawTools(), drawLines()); };
      return tools.replaceChildren(h("b", {}, `${n.toLocaleString("en")} selected`),
        h("button", { className: "btn main", disabled: !values.length, onclick: () => act("accepted", "accepted") }, `Accept ${count(values.length, "value")}`),
        h("button", { className: "btn", disabled: !values.length, onclick: () => act("rejected", "rejected") }, "Reject"),
        h("button", { className: "btn", disabled: !picked.some(r => r.statement), onclick: () => move(picked) }, "Move to group"),
        h("button", { className: "link", onclick: () => { view.checked = new Set(); drawTools(); drawLines(); } }, "Clear selection"));
    }
    const groups = [...new Set(state.rows.map(r => r.groupName))];
    const base = state.rows.filter(r => (!view.group || r.groupName === view.group) && (!view.q || r.find.includes(view.q.toLowerCase())));
    tools.replaceChildren(search,
      h("div", { className: "filters", role: "group", "aria-label": "Show" }, SHOWS.map(([key, title, test]) => h("button", { "aria-pressed": String(view.show === key), onclick: () => { view.show = key; view.kind = ""; filter(true); } }, title, h("small", {}, base.filter(test).length.toLocaleString("en"))))),
      view.show === "unclear" && h("select", { "aria-label": "Kind of problem", onchange: e => { view.kind = e.target.value; filter(true); } }, h("option", { value: "" }, "Every problem"), Object.entries(KINDS).map(([k, t]) => h("option", { value: k, selected: view.kind === k }, t))) || "",
      h("select", { "aria-label": "Group", onchange: e => { view.group = e.target.value; filter(true); } }, h("option", { value: "" }, "All groups"), groups.map(g => h("option", { value: g, selected: view.group === g }, g))),
      view.group && state.project.groups.some(g => g.name === view.group) ? h("button", { className: "link", onclick: rename }, "Rename group") : "");
    if (had) search.focus();
  }
  function rename() {
    ask("Rename group", view.group, name => { const old = view.group; view.group = name; change(p => { p.groups = p.groups.map(g => g.name === old ? { ...g, name } : g); }, "Group renamed"); });
  }
  function move(picked) {
    const ids = new Set(picked.filter(r => r.statement).map(r => r.id)), p = state.project;
    dialog("Move to group", close => {
      const pick = h("select", {}, p.groups.map(g => h("option", { value: g.id }, g.name)), h("option", { value: "" }, "New group")), name = h("input", { type: "text", placeholder: "Name of the new group", hidden: p.groups.length > 0 });
      pick.onchange = () => { name.hidden = pick.value !== ""; if (!name.hidden) name.focus(); };
      return h("form", { onsubmit: e => {
        e.preventDefault();
        if (!pick.value && !name.value.trim()) return name.focus();
        view.checked = new Set();
        const id = pick.value || `P-${Date.now().toString(36)}`;
        change(next => { if (!pick.value) next.groups = [...next.groups, { id, name: name.value.trim() }]; next.statements = next.statements.map(s => ids.has(s.id) ? { ...s, group: id } : s); }, `${count(ids.size, "requirement")} moved`);
        close();
      } }, h("label", { className: "field" }, "Group", pick), name, h("div", { className: "ends" }, h("button", { type: "button", className: "btn", onclick: () => close() }, "Cancel"), h("button", { className: "btn main" }, "Move")));
    });
  }

  // ---------- table: only the rows on screen exist ----------
  let drawn = "";
  function drawLines(force) {
    const from = Math.max(0, Math.floor(scroll.scrollTop / HEIGHT) - 6), to = Math.min(view.rows.length, Math.ceil((scroll.scrollTop + scroll.clientHeight) / HEIGHT) + 6);
    const key = `${from}-${to}-${view.current}-${[...view.checked].length}`;
    if (!force && key === drawn && !view.checked.size) return;
    drawn = key;
    if (!view.rows.length) return spacer.replaceChildren(h("div", { className: "empty" }, h("h2", {}, view.show === "review" && !view.q && !view.group ? "Everything is reviewed" : "Nothing matches"),
      h("p", {}, view.show === "review" && !view.q && !view.group ? "Every value has been accepted or rejected." : "Try another word, or show all groups."),
      h("div", { className: "row" }, view.show === "review" && !view.q && !view.group ? h("button", { className: "btn main", onclick: () => go("budgets") }, "Go to budgets") : h("button", { className: "btn", onclick: () => { Object.assign(view, { show: "all", kind: "", q: "", group: "" }); search.value = ""; filter(true); } }, "Show everything"))));
    spacer.replaceChildren(...view.rows.slice(from, to).map((r, n) => {
      const st = r.broken ? ["In a broken budget", "Breaks", 1] : r.clash.length ? ["Possible conflict", "Conflict", 1] : r.review ? ["To review", "To review"] : r.live.length ? ["Accepted", "Accepted"] : r.items.length ? ["Rejected", "Rejected"] : ["", ""];
      return h("div", { className: "grid line", id: "row-" + r.id, role: "option", "aria-selected": String(r.id === view.current), "aria-setsize": view.rows.length, "aria-posinset": from + n + 1, style: { top: (from + n) * HEIGHT + "px" }, onclick: e => { if (e.target.type !== "checkbox") select(r.id); } },
        h("input", { type: "checkbox", tabIndex: -1, checked: view.checked.has(r.id), "aria-label": `Select ${r.ref}`, onchange: () => tick(r.id) }),
        h("span", { className: "id" }, r.ref), h("span", { title: r.text }, body(r)), h("span", { className: "val", title: r.value }, r.value),
        h("span", { className: "g-col words-cell" }, [...new Set(r.flags.map(f => f.kind === "several" ? "several in one" : f.words))].join(", ")), h("span", { className: "st" + (st[2] ? " bad" : ""), title: st[0] }, st[1]));
    }));
    if (view.current) scroll.setAttribute("aria-activedescendant", "row-" + view.current);
  }
  const lead = r => { const at = r.statement?.ref ? r.text.indexOf(r.ref) : -1; return at < 0 || at > 3 ? 0 : at + r.ref.length + /^[\s\]):.]*/.exec(r.text.slice(at + r.ref.length))[0].length; };
  const body = r => r.text.slice(lead(r));
  function tick(id) { view.checked.has(id) ? view.checked.delete(id) : view.checked.add(id); drawTools(); drawLines(true); }
  function select(id, reveal) {
    view.current = id;
    if (reveal) {
      const n = view.rows.findIndex(r => r.id === id), top = n * HEIGHT;
      if (top < scroll.scrollTop) scroll.scrollTop = top;
      else if (top + HEIGHT > scroll.scrollTop + scroll.clientHeight) scroll.scrollTop = top + HEIGHT - scroll.clientHeight;
    }
    drawLines(true); drawPanel();
  }
  function keys(e) {
    if (e.ctrlKey || e.metaKey || e.altKey) return;
    const n = view.rows.findIndex(r => r.id === view.current), row = view.rows[n], step = { ArrowDown: 1, j: 1, ArrowUp: -1, k: -1, PageDown: 12, PageUp: -12 }[e.key];
    if (step) { e.preventDefault(); const next = view.rows[Math.max(0, Math.min(view.rows.length - 1, n + step))]; if (next) select(next.id, true); }
    else if (e.key === "Home" || e.key === "End") { e.preventDefault(); const next = view.rows.at(e.key === "Home" ? 0 : -1); if (next) select(next.id, true); }
    else if (e.key === "/") { e.preventDefault(); search.focus(); }
    else if (row && (e.key === "x" || e.key === " ")) { e.preventDefault(); tick(row.id); }
    else if (row?.items.length && (e.key === "a" || e.key === "r")) { const status = e.key === "a" ? "accepted" : "rejected"; change(p => patchItems(p, row.items.map(i => i.id), { status }), `${row.ref} ${status}`); }
  }

  // ---------- panel ----------
  function drawPanel(force) {
    const row = view.rows.find(r => r.id === view.current);
    if (!row) { panelKey = ""; return side.replaceChildren(h("p", { className: "quiet" }, "Select a requirement to see its source.")); }
    const uses = state.project.budgets.filter(b => row.items.some(i => b.limit === i.id || b.terms.includes(i.id)));
    const key = JSON.stringify([row.id, row.items, row.flags, row.group, row.clash, uses.map(b => [b, state.result.budgets.find(v => v.id === b.id).message]), state.project.groups]);
    if (!force && key === panelKey) return; // nothing about this row changed, so keep what is being typed
    if (JSON.parse(panelKey || "[]")[0] !== row.id) side.scrollTop = 0;
    panelKey = key;
    side.replaceChildren(...[
      h("p", { className: "small quiet" }, h("b", {}, row.ref), row.doc ? ` \u00b7 ${row.doc}, page ${row.page}` : ` \u00b7 ${row.groupName}`),
      h("p", { className: "quote" }, marked(row)),
      row.statement && state.project.groups.length > 0 && h("label", { className: "field", style: { marginTop: "18px" } }, "Group", h("select", { onchange: e => change(p => { p.statements = p.statements.map(s => s.id === row.id ? { ...s, group: e.target.value } : s); }, "Moved") }, state.project.groups.map(g => h("option", { value: g.id, selected: g.id === row.group }, g.name)))),
      row.flags.length > 0 && h("section", {}, h("h3", {}, "Unclear wording"), row.flags.map(f => h("div", { className: "ask" }, h("b", {}, f.kind === "several" ? KINDS.several : `\u201c${f.words}\u201d`), h("p", {}, f.ask),
        h("button", { className: "link small quiet", onclick: () => change(p => { p.statements = p.statements.map(s => s.id === row.id ? { ...s, ignored: [...s.ignored, `${f.kind}:${f.words.toLowerCase()}`] } : s); }, "Flag dismissed") }, "Dismiss")))),
      row.items.length > 0 && h("section", {}, h("h3", {}, row.items.length === 1 ? "Value" : "Values"), row.items.map(edit)),
      row.clash.length > 0 && h("section", {}, h("h3", {}, "Possible conflict"), row.clash.map(c => { const other = state.byId.get(c.other), to = rowOfItem(c.other), r = state.rows.find(x => x.id === to); return h("div", { className: "ask" }, h("b", { className: "red" }, c.why), h("p", {}, h("button", { className: "link", onclick: () => go("requirements/" + to) }, `${r.ref}: ${rule(other)}`), ". ", r.text)); })),
      uses.length > 0 && h("section", {}, h("h3", {}, "Used in"), uses.map(b => { const v = state.result.budgets.find(x => x.id === b.id); return h("p", {}, h("a", { className: "link", href: "#/budgets/" + b.id }, b.name), h("span", { className: v.status === "break" ? "red" : "quiet" }, "  " + v.message)); })),
    ].filter(Boolean));
  }
  function marked(row) {
    const out = []; let from = lead(row);
    for (const f of row.flags) { if (f.start < from) continue; out.push(row.text.slice(from, f.start), h("mark", {}, row.text.slice(f.start, f.end))); from = f.end; }
    return [...out, row.text.slice(from)];
  }
  function edit(item) {
    const name = h("input", { type: "text", value: item.name }), op = h("select", {}, OPS.map(([v, t]) => h("option", { value: v, selected: v === item.op }, t)));
    const value = h("input", { type: "text", value: item.value, inputMode: "decimal" }), unit = h("input", { type: "text", value: item.unit }), wrong = h("p", { className: "error small", role: "alert" });
    const same = item.value === item.original_value.replaceAll(",", "") && item.unit === item.original_unit;
    return h("form", { className: "value-edit", onsubmit: async e => {
      e.preventDefault();
      try {
        const next = await api("/api/item", { item, name: name.value, op: op.value, value: value.value, unit: unit.value });
        change(p => patchItems(p, [item.id], next), `${next.name} ${item.status === "accepted" ? "saved" : "accepted"}`);
      } catch (error) { wrong.textContent = error.message; }
    } }, h("label", { className: "field" }, "Name", name),
      h("div", { className: "nums" }, h("label", { className: "field" }, "Rule", op), h("label", { className: "field" }, "Number", value), h("label", { className: "field" }, "Unit", unit)),
      !same && h("p", { className: "small quiet" }, `Written as ${item.original_value} ${item.original_unit}`), wrong,
      h("div", { className: "row" }, h("button", { className: "btn" + (item.status === "suggested" ? " main" : "") }, item.status === "accepted" ? "Save" : "Accept"),
        item.status !== "rejected" ? h("button", { type: "button", className: "btn", onclick: () => change(p => patchItems(p, [item.id], { status: "rejected" }), `${item.name} rejected`) }, "Reject") : h("span", { className: "small quiet" }, "Rejected")));
  }

  read(at);
  filter();
  if (view.current && at.id) requestAnimationFrame(() => { const n = view.rows.findIndex(r => r.id === view.current); scroll.scrollTop = Math.max(0, n * HEIGHT - scroll.clientHeight / 2); drawLines(true); });
  new ResizeObserver(() => drawLines(true)).observe(scroll);
  return (next, why) => {
    if (why === "project") return filter();
    const jump = next.id && next.id !== view.current;
    read(next); filter(!next.id);
    if (jump) select(next.id, true);
  };
}

export function ask(title, value, done) {
  return dialog(title, close => {
    const input = h("input", { type: "text", value, required: true, "aria-label": title });
    return h("form", { onsubmit: e => { e.preventDefault(); if (input.value.trim()) { done(input.value.trim()); close(); } } }, input,
      h("div", { className: "ends" }, h("button", { type: "button", className: "btn", onclick: () => close() }, "Cancel"), h("button", { className: "btn main" }, "Save")));
  });
}
