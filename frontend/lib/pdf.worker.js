// Takes the text out of a PDF, page by page, away from the animations.
import { PDFiumLibrary } from "@hyzyla/pdfium";
self.onmessage = async ({ data }) => {
  let lib, pdf;
  try { lib = await PDFiumLibrary.init({ wasmBinary: await (await fetch(new URL("@hyzyla/pdfium/pdfium.wasm", import.meta.url))).arrayBuffer() }); }
  catch { return self.postMessage({ failed: "reader" }); }
  try {
    pdf = await lib.loadDocument(new Uint8Array(data));
    const total = pdf.getPageCount(), pages = [];
    let told = 0;
    for (let i = 0; i < total; i++) {
      const page = pdf.getPage(i);
      pages.push(page.getText()); page.close();
      if (performance.now() - told > 80) { told = performance.now(); self.postMessage({ done: i + 1, total }); }
    }
    self.postMessage({ pages });
  } catch { self.postMessage({ failed: "file" }); }
};
