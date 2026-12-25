// Copies the finished page to where the Python app serves it from.
import { cpSync, rmSync } from "node:fs";
import { fileURLToPath } from "node:url";
const from = fileURLToPath(new URL("../out", import.meta.url)), to = fileURLToPath(new URL("../../reqbreak/web/static", import.meta.url));
rmSync(to, { recursive: true, force: true });
cpSync(from, to, { recursive: true, filter: p => !/\.(txt|map)$/.test(p) });
console.log("Published to reqbreak/web/static");
