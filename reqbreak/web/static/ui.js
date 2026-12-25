// Small helpers. h() only ever sets text, so words from a PDF can never become HTML.
export function h(tag, props = {}, ...children) {
  const svg = tag.startsWith("svg:");
  const el = svg ? document.createElementNS("http://www.w3.org/2000/svg", tag.slice(4)) : document.createElement(tag);
  for (const [key, value] of Object.entries(props || {})) {
    if (value === undefined || value === null || value === false) continue;
    if (key.startsWith("on")) el.addEventListener(key.slice(2), value);
    else if (key === "style") Object.assign(el.style, value);
    else if (key === "data") Object.assign(el.dataset, value);
    else if (!svg && key in el && !["list", "form", "type", "href"].includes(key)) el[key] = value;
    else el.setAttribute(key, value === true ? "" : value);
  }
  el.append(...children.flat(Infinity).filter(c => c !== null && c !== undefined && c !== false));
  return el;
}

export const count = (n, one, many = one + "s") => `${n.toLocaleString("en")} ${n === 1 ? one : many}`;
const SIGNS = { "<=": "\u2264", ">=": "\u2265", "<": "<", ">": ">", "==": "=" };
export const sign = op => SIGNS[op] || op;
export const rule = i => `${i.op === "==" ? "" : sign(i.op) + " "}${i.value} ${i.unit}`;
export const OPS = [["<=", "at most \u2264"], ["<", "less than <"], [">=", "at least \u2265"], [">", "more than >"], ["==", "exactly ="]];

export function note(text, { undo, bad } = {}) {
  const box = document.getElementById("notes");
  const el = h("div", { className: "note" + (bad ? " bad" : "") }, h("span", {}, text),
    undo && h("button", { className: "link", onclick: () => { el.remove(); undo(); } }, "Undo"),
    bad && h("button", { className: "link", onclick: () => el.remove() }, "Close"));
  box.replaceChildren(); // only the latest message shows
  box.append(el);
  if (!bad) setTimeout(() => el.remove(), 7000);
}

export function tip(target, event) {
  const box = document.getElementById("tip");
  if (!target) { box.hidden = true; return; }
  box.replaceChildren(...target);
  box.hidden = false;
  const { width, height } = box.getBoundingClientRect();
  box.style.left = Math.max(8, Math.min(event.clientX + 14, innerWidth - width - 8)) + "px";
  box.style.top = (event.clientY + height + 26 > innerHeight ? event.clientY - height - 12 : event.clientY + 18) + "px";
}

// Opens a dialog. build(close) returns its contents. Resolves with whatever close() was given.
export function dialog(title, build) {
  return new Promise(resolve => {
    const el = h("dialog", { "aria-label": title, onclose: () => { el.remove(); resolve(el.answer); } });
    const close = answer => { el.answer = answer; el.close(); };
    el.append(h("h2", {}, title), build(close));
    document.body.append(el);
    el.showModal();
  });
}

export const confirmBox = (title, text, yes) => dialog(title, close => h("div", {}, h("p", {}, text),
  h("div", { className: "ends", style: { marginTop: "22px" } }, h("button", { className: "btn", onclick: () => close(false) }, "Cancel"),
    h("button", { className: "btn main", onclick: () => close(true) }, yes))));

export function pickFile(accept) {
  return new Promise(resolve => {
    const input = h("input", { type: "file", accept, onchange: () => resolve(input.files[0]) });
    input.click();
  });
}

export function download(text, name, type) {
  const url = URL.createObjectURL(new Blob([text], { type }));
  h("a", { href: url, download: name }).click();
  setTimeout(() => URL.revokeObjectURL(url), 5000);
}

export const later = (fn, ms) => { let t; return (...a) => { clearTimeout(t); t = setTimeout(() => fn(...a), ms); }; };
