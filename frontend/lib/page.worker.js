// Draws one page of a PDF, and finds where a sentence stands on it.
import { PDFiumLibrary } from "@hyzyla/pdfium";
import { place } from "./find-text.mjs";
let lib, pdf, open = null;
async function load(name, data) {
  lib ||= await PDFiumLibrary.init({ wasmBinary: await (await fetch(new URL("@hyzyla/pdfium/pdfium.wasm", import.meta.url))).arrayBuffer() });
  if (open === name) return;
  pdf?.destroy(); open = null;
  pdf = await lib.loadDocument(new Uint8Array(data)); open = name;
}
// Boxes around some characters, in pixels of the drawn page. One box per line of text.
function boxes(page, start, count, width, height) {
  const m = page.module, text = page.loadTextPage(), a = m._FPDFText_GetCharIndexFromTextIndex(text, start), b = m._FPDFText_GetCharIndexFromTextIndex(text, start + count - 1), found = [], at = m._malloc(40);
  try {
    const n = m._FPDFText_CountRects(text, a, b - a + 1), spot = (x, y) => { m._FPDF_PageToDevice(page.pageIdx, 0, 0, width, height, 0, x, y, at + 32, at + 36); return [m.HEAP32[(at + 32) >> 2], m.HEAP32[(at + 36) >> 2]]; };
    for (let i = 0; i < n; i++) {
      if (!m._FPDFText_GetRect(text, i, at, at + 8, at + 16, at + 24)) continue;
      const [left, top, right, bottom] = m.HEAPF64.slice(at >> 3, (at >> 3) + 4), [x1, y1] = spot(left, top), [x2, y2] = spot(right, bottom);
      found.push([Math.min(x1, x2), Math.min(y1, y2), Math.abs(x2 - x1), Math.abs(y2 - y1)]);
    }
  } finally { m._free(at); }
  return found;
}
let line = Promise.resolve(); // one page at a time
self.onmessage = ({ data: ask }) => { line = line.then(() => work(ask)); };
async function work({ id, name, data, number, quote, width }) {
  try {
    await load(name, data);
    const total = pdf.getPageCount(), page = pdf.getPage(Math.max(0, Math.min(total - 1, number - 1)));
    try {
      const { originalWidth } = page.getOriginalSize(), drawn = await page.render({ scale: Math.min(4, width / originalWidth), render: "bitmap" });
      const at = quote ? place(page.getText(), quote) : null, pixels = new Uint8ClampedArray(drawn.data);
      self.postMessage({ id, total, width: drawn.width, height: drawn.height, pixels, boxes: at ? boxes(page, at[0], at[1], drawn.width, drawn.height) : [] }, [pixels.buffer]);
    } finally { page.close(); }
  } catch { self.postMessage({ id, failed: true }); }
}
