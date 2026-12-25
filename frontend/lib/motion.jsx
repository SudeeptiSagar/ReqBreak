// Movement helpers. Everything here can be turned off from the File menu.
import { useEffect, useRef, useSyncExternalStore } from "react";
import { animate, stagger } from "animejs";
import { shock } from "./field.js";

const quiet = typeof matchMedia === "undefined" ? { matches: false } : matchMedia("(prefers-reduced-motion: reduce)");
const saved = () => { try { return localStorage.getItem("motion"); } catch { return null; } };
let on = saved() ? saved() === "on" : !quiet.matches;
export const moving = () => on;
// Phones and tablets scroll the page apart from any drawing, and get hot. They get a calmer version.
export const touch = typeof matchMedia !== "undefined" && matchMedia("(hover: none) and (pointer: coarse)").matches;
if (typeof document !== "undefined") document.documentElement.classList.toggle("touch", touch);

// ---------- the mood of the background: which colours, how fast ----------
const P = { black: "#000000", ink: "#10182B", navy: "#2A3E5F", orange: "#E5702D" };
export const MOODS = {
  start: { colors: [P.ink, P.ink, P.navy, P.navy, P.navy, P.orange, P.orange], angle: 142, speed: 1.4, flow: 1.25, scale: 1.15, veil: 0 },
  hero: { colors: [P.black, P.ink, P.ink, P.navy, P.navy, P.navy, P.orange], angle: 158, speed: 1.2, flow: 1.3, scale: 1.1, veil: .06 },
  deep: { colors: [P.black, P.black, P.ink, P.ink, P.ink, P.navy, P.navy], angle: 200, speed: .8, flow: 1.4, scale: 1.3, veil: .25 },
  warm: { colors: [P.black, P.ink, P.ink, P.ink, P.navy, P.navy, P.navy], angle: 128, speed: 1, flow: 1.3, scale: 1.2, veil: .16 },
  dusk: { colors: [P.black, P.ink, P.ink, P.ink, P.navy, P.navy, P.navy], angle: 186, speed: 1, flow: 1.3, scale: 1.25, veil: .2 },
  broken: { colors: [P.black, P.ink, P.ink, P.navy, P.navy, P.navy, P.orange], angle: 112, speed: 2.4, flow: 1.7, scale: .95, veil: .16 },
};
const hear = new Set(), tell = () => hear.forEach(f => f());
const listen = f => { hear.add(f); return () => hear.delete(f); };
const hex = c => [1, 3, 5].map(i => parseInt(c.slice(i, i + 2), 16));
const mix = (a, b, t) => "#" + hex(a).map((v, i) => Math.round(v + (hex(b)[i] - v) * t).toString(16).padStart(2, "0")).join("");
let mood = { ...MOODS.start, name: "start", heat: 0 }, trip = null, heat = null, ticks = 0;
export function setMood(name) {
  if (mood.name === name) return;
  const a = mood, b = MOODS[name], go = { t: 0 };
  trip?.cancel();
  const put = () => { const t = go.t, n = k => a[k] + (b[k] - a[k]) * t; mood = { name, heat: mood.heat, colors: b.colors.map((c, i) => mix(a.colors[i], c, t)), angle: n("angle"), speed: n("speed"), flow: n("flow"), scale: n("scale"), veil: n("veil") }; ticks++; tell(); };
  if (!on) { go.t = 1; put(); return; }
  trip = animate(go, { t: 1, duration: 1500, ease: "inOutSine", onUpdate: put });
}
export const useMood = () => { useSyncExternalStore(listen, () => ticks, () => 0); return mood; };
export const useMoving = () => useSyncExternalStore(listen, () => on, () => true); // redraws only when motion is switched
export function setMoving(next) {
  on = next;
  try { localStorage.setItem("motion", on ? "on" : "off"); } catch { /* private window: lasts until the page closes */ }
  document.documentElement.classList.toggle("still", !on); ticks++; tell();
}
if (typeof document !== "undefined") document.documentElement.classList.toggle("still", !on);

// ---------- things that move ----------
// Pieces marked data-in rise out of a blur, one after another, when a page opens.
export function useEntrance(key) {
  const ref = useRef(null);
  useEffect(() => {
    const all = ref.current?.querySelectorAll("[data-in]");
    if (!on || !all?.length) return;
    const run = animate(all, { opacity: [0, 1], ...touch ? { y: [24, 0], duration: 600 } : { y: [46, 0], scale: [.96, 1], filter: ["blur(14px)", "blur(0px)"], duration: 1000 }, delay: stagger(75), ease: "outExpo", onComplete: () => all.forEach(e => { e.style.filter = e.style.transform = e.style.opacity = ""; }) });
    return () => { run.cancel(); all.forEach(e => { e.style.filter = e.style.transform = e.style.opacity = ""; }); };
  }, [key]);
  return ref;
}
// The same, for pieces further down, when they scroll into view.
export function useReveal(ref, key) {
  useEffect(() => {
    const all = [...ref.current?.querySelectorAll("[data-show]") || []];
    if (!on || !all.length) return;
    all.forEach(e => { e.style.opacity = 0; });
    const eye = new IntersectionObserver(seen => {
      const fresh = seen.filter(s => s.isIntersecting).map(s => s.target);
      if (!fresh.length) return;
      fresh.forEach(e => eye.unobserve(e));
      animate(fresh, { opacity: [0, 1], ...touch ? { y: [22, 0], duration: 500 } : { y: [60, 0], rotateX: [-24, 0], filter: ["blur(10px)", "blur(0px)"], duration: 1000 }, delay: stagger(65), ease: "outExpo", onComplete: () => fresh.forEach(e => { e.style.filter = e.style.transform = ""; }) });
    }, { rootMargin: "0px 0px -8% 0px" });
    all.forEach(e => eye.observe(e));
    return () => { eye.disconnect(); all.forEach(e => { e.style.opacity = ""; }); };
  }, [key]);
}

// "2 ms to spare" to "Over by 6 ms": the number rolls, and always ends on the exact text.
export function Roll({ text, className, tag: Tag = "p" }) {
  const ref = useRef(null), was = useRef(null);
  useEffect(() => {
    const el = ref.current, old = was.current, find = /\d[\d,]*(?:\.\d+)?/, a = old && find.exec(old), b = find.exec(text);
    was.current = text;
    const n = m => +m[0].replaceAll(",", "");
    if (!on || !b || (old && (!a || n(a) === n(b)))) { el.textContent = text; return; }
    const places = (b[0].split(".")[1] || "").length, o = { v: a ? n(a) : 0 };
    const run = animate(o, { v: n(b), duration: old ? 460 : 1500, ease: "outExpo", onUpdate: () => { el.textContent = text.replace(find, places ? o.v.toFixed(places) : Math.round(o.v).toLocaleString("en")); }, onComplete: () => { el.textContent = text; } });
    return () => { run.cancel(); el.textContent = text; };
  }, [text]);
  return <Tag ref={ref} className={className} />;
}

// A budget breaks: pieces fly, the page jolts, the dots and the background feel it.
export function shatter(bar) {
  const past = bar?.querySelector(".past");
  if (!on || !past) return;
  const box = past.getBoundingClientRect(), cx = box.left, cy = box.top + box.height / 2, dpr = Math.min(devicePixelRatio, 2);
  shock(cx, cy);
  animate(bar.closest(".jolt") || bar, { x: [0, -16, 13, -9, 6, -3, 0], rotate: [0, -.5, .4, -.25, 0], duration: 620, ease: "outQuad" });
  const ring = Object.assign(document.createElement("div"), { className: "ring" });
  Object.assign(ring.style, { left: cx + "px", top: cy + "px" }); document.body.append(ring);
  animate(ring, { scale: [0, 26], opacity: [.9, 0], duration: 1100, ease: "outExpo", onComplete: () => ring.remove() });
  const canvas = Object.assign(document.createElement("canvas"), { className: "shards", width: innerWidth * dpr, height: innerHeight * dpr }), g = canvas.getContext("2d");
  document.body.append(canvas);
  const bits = Array.from({ length: touch ? 60 : 120 }, () => { const s = 4 + Math.random() * 18, a = Math.random() * 6.28, v = 3 + Math.random() * 15; return { x: cx + Math.random() * Math.max(14, box.width), y: box.top + Math.random() * box.height, s, vx: Math.cos(a) * v, vy: Math.sin(a) * v - 5, a, va: (Math.random() - .5) * .4, p: [0, 1, 2].map(i => [Math.cos(i * 2.1 + a) * s * (.5 + Math.random() * .5), Math.sin(i * 2.1 + a) * s * (.5 + Math.random() * .5)]), c: ["#FFFFFF", "#E5702D", "#F39A5E", "#7C9BCB"][Math.floor(Math.random() * 4)] }; });
  const began = performance.now(); let last = began;
  const draw = now => {
    const t = (now - began) / 1700, k = Math.min(2.5, (now - last) / 16.7); last = now;
    if (t >= 1) return canvas.remove();
    g.setTransform(dpr, 0, 0, dpr, 0, 0); g.clearRect(0, 0, innerWidth, innerHeight); g.globalAlpha = Math.min(1, 2 * (1 - t));
    for (const b of bits) { b.vx *= .985; b.vy += .38 * k; b.x += b.vx * k; b.y += b.vy * k; b.a += b.va * k; g.save(); g.translate(b.x, b.y); g.rotate(b.a); g.fillStyle = b.c; g.beginPath(); b.p.forEach(([x, y], i) => i ? g.lineTo(x, y) : g.moveTo(x, y)); g.closePath(); g.fill(); g.restore(); }
    requestAnimationFrame(draw);
  };
  requestAnimationFrame(draw);
}
