// Small helpers with no page in them.
export const count = (n, one, many = one + "s") => `${n.toLocaleString("en")} ${n === 1 ? one : many}`;
export const cap = s => s[0].toUpperCase() + s.slice(1);
const SIGNS = { "<=": "\u2264", ">=": "\u2265", "<": "<", ">": ">", "==": "=" };
export const sign = op => SIGNS[op] || op;
export const rule = i => `${i.op === "==" ? "" : sign(i.op) + " "}${i.value} ${i.unit}`;
export const OPS = [["<=", "at most \u2264"], ["<", "less than <"], [">=", "at least \u2265"], [">", "more than >"], ["==", "exactly ="]];
export const KINDS = { vague: "Vague word", escape: "Escape clause", open: "Unfinished", several: "Several in one", unit: "Number without a unit" };
export const TYPES = { function: "Function", performance: "Performance", usability: "Look and use", security: "Security", reliability: "Reliability", operation: "Operation and upkeep", legal: "Rules and law" };
export const later = (fn, ms) => { let t; return (...a) => { clearTimeout(t); t = setTimeout(() => fn(...a), ms); }; };

// Messages and dialogs are drawn by <Layers>, which listens here.
export const layers = { note: null, dialogs: [], listen: () => {} };
let n = 0;
export function note(text, { undo, bad } = {}) { layers.note = { text, undo, bad, key: ++n }; layers.listen(); }
// render(close) returns the contents. Resolves with whatever close() was given.
export const dialog = (title, render) => new Promise(resolve => { layers.dialogs = [...layers.dialogs, { title, render, resolve, key: ++n }]; layers.listen(); });

export function pickFile(accept) {
  return new Promise(resolve => {
    const input = Object.assign(document.createElement("input"), { type: "file", accept, onchange: () => resolve(input.files[0]) });
    input.click();
  });
}
export function download(text, name, type) {
  const url = URL.createObjectURL(new Blob([text], { type }));
  Object.assign(document.createElement("a"), { href: url, download: name }).click();
  setTimeout(() => URL.revokeObjectURL(url), 5000);
}

// Runs fn with the newest arguments, one call at a time, so dragging never floods the server.
export function latest(fn) {
  let busy = false, next = null;
  return async (...args) => {
    next = args;
    if (busy) return;
    busy = true;
    while (next) { const now = next; next = null; try { await fn(...now); } catch { /* the next move tries again */ } }
    busy = false;
  };
}
// A round step for dragging, about a thirtieth of the limit.
export function stepFor(size) {
  const raw = Math.abs(size) / 30 || 1, ten = 10 ** Math.floor(Math.log10(raw));
  return [5, 2, 1].map(n => n * ten).find(n => n <= raw * 1.0001);
}
