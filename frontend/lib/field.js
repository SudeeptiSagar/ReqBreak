// Every requirement is one glowing dot. The same dots live behind every page and travel from one
// arrangement to the next: a planet, groups, a sea, piles. Positions move on the graphics card,
// so 10,000 dots stay smooth.
import { moving, touch } from "./motion";

const VERT = `#version 300 es
precision highp float;
in vec3 aFrom; in vec3 aTo; in vec2 aFromLook; in vec2 aToLook; in vec2 aKind;
uniform vec2 uSize; uniform float uT, uTime, uScroll, uSpin, uDrift, uDpr, uRepel; uniform vec2 uCenter, uPointer; uniform vec3 uBlast;
out float vAlpha; flat out int vKind; out float vPulse;
void main() {
  float seed = aKind.y, k = clamp(uT * 1.45 - seed * .45, 0., 1.); k = 1. - pow(1. - k, 3.5);
  vec2 d = aTo.xy - uCenter; float a = uTime * uSpin, z = 0.;
  vec2 to = aTo.xy; float grow = 1.;
  if (uSpin != 0.) { float x = d.x * cos(a) + aTo.z * sin(a); z = aTo.z * cos(a) - d.x * sin(a); float p = 1100. / (1100. - z); to = uCenter + vec2(x, d.y) * p; grow = p * p; }
  to.y -= uScroll;
  to += vec2(sin(uTime * .7 + seed * 61.), cos(uTime * .6 + seed * 47.)) * uDrift;
  vec2 way = to - aFrom.xy, p = mix(aFrom.xy, to, k);
  p += vec2(-way.y, way.x) * sin(k * 3.1416) * (seed - .35) * .55;
  if (uBlast.z >= 0.) { vec2 b = p - uBlast.xy; float r = length(b) + .001; p += b / r * exp(-pow((r - uBlast.z * 1500.) / 150., 2.)) * 170. * exp(-uBlast.z * 1.5); }
  vec2 q = p - uPointer; float r = length(q) + .001; p += q / r * uRepel * 46. * exp(-r * r / 9000.);
  vec2 look = mix(aFromLook, aToLook, k);
  vKind = int(aKind.x); vPulse = vKind == 3 ? .5 + .5 * sin(uTime * 3.4 + seed * 6.) : 0.;
  vAlpha = look.y * (uSpin != 0. ? mix(1., clamp(.55 + z / 520., .16, 1.), k) : 1.);
  gl_Position = vec4(p.x / uSize.x * 2. - 1., 1. - p.y / uSize.y * 2., 0., 1.);
  gl_PointSize = look.x * mix(1., grow, k) * uDpr * 3.4 * (1. + vPulse * .5);
}`;
const FRAG = `#version 300 es
precision highp float;
in float vAlpha; flat in int vKind; in float vPulse; uniform vec3 uColor[8]; out vec4 o;
void main() {
  float r = length(gl_PointCoord - .5) * 2.; if (r > 1. || vAlpha < .004) discard;
  float soft = fwidth(r) * 1.2, core = 1. - smoothstep(.56 - soft, .56 + soft, r), halo = pow(1. - r, 2.2) * .5;
  if (vKind == 1) core = smoothstep(.3 - soft, .3 + soft, r) * core;          // still to review: an open ring
  if (vKind == 3) halo = pow(1. - r, 1.3) * (.6 + vPulse * .5);               // broken: white hot
  float a = clamp(core + halo, 0., 1.) * vAlpha;
  o = vec4(uColor[vKind] * a, a * .82);
}`;
export const COLORS = ["#7C9BCB", "#EAF0FA", "#E5702D", "#FFFFFF", "#E5702D", "#F39A5E", "#7C9BCB", "#EAF0FA"];
const rgb = h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16) / 255);
export const ORDER = { ok: 0, new: 1, flag: 2, bad: 3 };
export const look = r => r.broken || r.clash.length ? "bad" : r.flags.length ? "flag" : r.review ? "new" : "ok";
const rand = i => { const s = Math.sin(i * 127.1 + 311.7) * 43758.5453; return s - Math.floor(s); };
// Sunflower order: dot n of a group, so any number of dots fills a neat circle.
export const seedAt = (n, gap) => { const r = gap * Math.sqrt(n + .5), a = n * 2.39996; return [r * Math.cos(a), r * Math.sin(a)]; };

let gl, canvas, uni = {}, buffers = {}, rows = [], N = 0, W = 0, H = 0, dpr = 1, raf = 0;
let from, to, fromLook, toLook, kind, began = 0, time = 0, last = 0, blast = null, pointer = [-999, -999], form = { name: "none" }, sig = "", wanted = null;

function sphere(i, n, R) { const y = 1 - 2 * (i + .5) / n, r = Math.sqrt(1 - y * y), a = i * 2.39996; return [Math.cos(a) * r * R, y * R, Math.sin(a) * r * R]; }
const FORMS = {
  // A planet of requirements with a belt of dust around it.
  planet(o) {
    const small = W < 900, R = small ? Math.min(W * .36, 190) : Math.min(W * .235, H * .35), cx = small ? W * .5 : W * .735, cy = small ? H * (rows.length ? .84 : .77) : H * .52, m = Math.min(rows.length, N), big = m ? Math.max(2.1, Math.min(8, R * 1.5 / Math.sqrt(m))) : 0;
    const shell = m >= 300 ? 0 : Math.floor((N - m) * .62), dim = small ? .5 : 1;
    return { spin: .22, center: [cx, cy], drift: 1.5, repel: 1, at: i => {
      if (i < m) return [...sphere(i, m, R), big, dim];
      const j = i - m;
      if (j < shell) return [...sphere(j, shell, m ? R * .9 : R), m ? 1.5 : 2.6, (m ? .35 : 1) * dim];
      const a = rand(i) * 6.2832, r = R * (1.28 + .62 * Math.pow(rand(i + 9), 1.4)), x = Math.cos(a) * r, z = Math.sin(a) * r;
      return [x, z * .3 + x * .16 + (rand(i + 5) - .5) * 9, z, 1 + rand(i + 2) * 1.5, (.35 + rand(i + 3) * .5) * dim];
    } };
  },
  // Two planets circling each other: the old version and the new one.
  twins() {
    const small = W < 900, R = Math.min(W * .13, H * .2, 170), cx = small ? W * .5 : W * .76, cy = small ? H * .8 : H * .46;
    return { spin: .3, center: [cx, cy], drift: 1, repel: 1, at: i => { const s = i % 2 ? 1 : -1, [x, y, z] = sphere(i >> 1, N >> 1, R * (s > 0 ? 1 : .8)); return [x + s * R * 1.25, y + s * R * .2, z, 2, small ? .3 : .85]; } };
  },
  // Dots at rest under a page that needs reading.
  sea(o) { return { drift: 11, repel: 1, at: i => { const d = rand(i) ** .8, x = rand(i + 7) * W * 1.1 - W * .05; return [x, H * (.74 + .3 * d) + Math.sin(x / 170 + d * 5) * 24 * (1.2 - d), 0, 1 + d * 2.6, (o.alpha ?? .5) * (.25 + d * .75)]; } }; },
  // Dots placed by the page itself, moving with it as it scrolls.
  placed(o) { return { drift: 0, lock: 1, repel: 0, at: i => { const d = o.dots[i]; return d ? [d[0] + o.x, d[1] + o.y, 0, d[2], d[3] ?? 1] : [rand(i) * W, o.y + rand(i + 4) * H, 0, 1, 0]; } }; },
};

export function setRows(next, spare = 0) {
  const n = touch ? Math.min(1500, Math.max(700, next.length)) : Math.max(1700, next.length + spare), key = next.map(r => look(r)[0]).join("");
  if (n === N && key === sig && gl) { rows = next; return; }
  sig = key; rows = next;
  if (gl) { allocate(n); if (wanted) arrange(...wanted); }
}
function allocate(n) {
  const old = from && bake();
  N = n; from = new Float32Array(n * 3); to = new Float32Array(n * 3); fromLook = new Float32Array(n * 2); toLook = new Float32Array(n * 2); kind = new Float32Array(n * 2);
  for (let i = 0; i < n; i++) {
    if (old && i * 3 < old.p.length) { from.set(old.p.subarray(i * 3, i * 3 + 3), i * 3); fromLook.set(old.l.subarray(i * 2, i * 2 + 2), i * 2); }
    else { from[i * 3] = rand(i) * W; from[i * 3 + 1] = rand(i + 3) * H; fromLook[i * 2] = 1; }
    kind[i * 2] = i < rows.length ? ORDER[look(rows[i])] : 4 + i % 4; kind[i * 2 + 1] = rand(i + 77);
  }
  send("aKind", kind);
}
const send = (name, data) => { gl.bindBuffer(gl.ARRAY_BUFFER, buffers[name]); gl.bufferData(gl.ARRAY_BUFFER, data, gl.DYNAMIC_DRAW); };

// Where every dot is right now, so a new trip can start from there.
function bake() {
  const t = Math.min(1, (performance.now() - began) / LONG), p = new Float32Array(from.length), l = new Float32Array(fromLook.length), [cx, cy] = form.center || [0, 0], a = time * (form.spin || 0), c = Math.cos(a), s = Math.sin(a), up = form.lock ? scrollY : 0;
  for (let i = 0; i < N; i++) {
    const seed = kind[i * 2 + 1], k = 1 - (1 - Math.max(0, Math.min(1, t * 1.45 - seed * .45))) ** 3.5;
    let x = to[i * 3], y = to[i * 3 + 1]; const z = to[i * 3 + 2];
    if (form.spin) { const dx = x - cx, q = 1100 / (1100 - (z * c - dx * s)); x = cx + (dx * c + z * s) * q; y = cy + (y - cy) * q; }
    y -= up; x += Math.sin(time * .7 + seed * 61) * (form.drift || 0); y += Math.cos(time * .6 + seed * 47) * (form.drift || 0);
    const fx = from[i * 3], fy = from[i * 3 + 1], wx = x - fx, wy = y - fy, turn = Math.sin(k * 3.1416) * (seed - .35) * .55;
    p[i * 3] = fx + wx * k - wy * turn; p[i * 3 + 1] = fy + wy * k + wx * turn;
    l[i * 2] = fromLook[i * 2] + (toLook[i * 2] - fromLook[i * 2]) * k; l[i * 2 + 1] = fromLook[i * 2 + 1] + (toLook[i * 2 + 1] - fromLook[i * 2 + 1]) * k;
  }
  return { p, l };
}
const LONG = 1900;
export function arrange(name, options = {}, now = false) {
  wanted = [name, options];
  if (!gl || !W) return;
  if (!N) allocate(touch ? 700 : Math.max(1700, rows.length));
  const here = bake(); from.set(here.p); fromLook.set(here.l);
  const next = FORMS[name](options);
  for (let i = 0; i < N; i++) { const [x, y, z, size, alpha] = next.at(i), c = next.center; to[i * 3] = c ? x + c[0] : x; to[i * 3 + 1] = c ? y + c[1] : y; to[i * 3 + 2] = z; toLook[i * 2] = size; toLook[i * 2 + 1] = alpha; }
  form = { name, ...next }; began = now || !moving() ? -1e9 : performance.now();
  for (const [n, d] of [["aFrom", from], ["aTo", to], ["aFromLook", fromLook], ["aToLook", toLook]]) send(n, d);
  wake();
}
// A shock wave through the dots, from a point on the screen.
export function shock(x, y) { if (moving()) { blast = [x, y, performance.now()]; wake(); } }

export function wake() { if (!raf && gl) raf = requestAnimationFrame(draw); }
function draw(now) {
  raf = 0;
  if (touch && now - last < 24) return wake(); // about 30 pictures a second saves the battery
  if (!canvas.isConnected || document.hidden) return;
  const live = moving(); if (live) time += Math.min(.05, (now - last) / 1000); last = now;
  const age = blast ? (now - blast[2]) / 1000 : -1; if (age > 2.6) blast = null;
  gl.viewport(0, 0, canvas.width, canvas.height); gl.clear(gl.COLOR_BUFFER_BIT);
  gl.uniform2f(uni.uSize, W, H); gl.uniform1f(uni.uT, Math.min(1, (now - began) / LONG)); gl.uniform1f(uni.uTime, time); gl.uniform1f(uni.uScroll, form.lock ? scrollY : 0);
  gl.uniform1f(uni.uSpin, form.spin || 0); gl.uniform1f(uni.uDrift, form.drift || 0); gl.uniform1f(uni.uDpr, dpr); gl.uniform1f(uni.uRepel, live && !touch ? form.repel || 0 : 0);
  gl.uniform2f(uni.uCenter, ...(form.center || [0, 0])); gl.uniform2f(uni.uPointer, ...pointer); gl.uniform3f(uni.uBlast, blast?.[0] || 0, blast?.[1] || 0, blast ? age : -1);
  gl.drawArrays(gl.POINTS, 0, N);
  if (live) wake();
}

export function mount(el) {
  canvas = el; gl = el.getContext("webgl2", { alpha: true, premultipliedAlpha: true, antialias: false });
  if (!gl) return () => {};
  const program = gl.createProgram();
  for (const [type, code] of [[gl.VERTEX_SHADER, VERT], [gl.FRAGMENT_SHADER, FRAG]]) { const s = gl.createShader(type); gl.shaderSource(s, code); gl.compileShader(s); if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) console.error(gl.getShaderInfoLog(s)); gl.attachShader(program, s); }
  gl.linkProgram(program); gl.useProgram(program);
  for (const n of ["uSize", "uT", "uTime", "uScroll", "uSpin", "uDrift", "uDpr", "uRepel", "uCenter", "uPointer", "uBlast"]) uni[n] = gl.getUniformLocation(program, n);
  gl.uniform3fv(gl.getUniformLocation(program, "uColor"), COLORS.flatMap(rgb));
  for (const [n, size] of [["aFrom", 3], ["aTo", 3], ["aFromLook", 2], ["aToLook", 2], ["aKind", 2]]) { const at = gl.getAttribLocation(program, n); buffers[n] = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, buffers[n]); gl.enableVertexAttribArray(at); gl.vertexAttribPointer(at, size, gl.FLOAT, false, 0, 0); }
  gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA); gl.clearColor(0, 0, 0, 0);
  const size = () => {
    // A phone's address bar slides away while scrolling and changes the height. The canvas is already tall enough.
    if (touch && el.clientWidth === W) return;
    W = el.clientWidth; H = el.clientHeight; dpr = Math.min(devicePixelRatio || 1, touch ? 1.5 : 2); canvas.width = W * dpr; canvas.height = H * dpr; if (wanted) arrange(...wanted, form.name !== "none");
  };
  const point = e => { pointer = [e.clientX, e.clientY]; };
  size();
  addEventListener("resize", size); addEventListener("pointermove", point, { passive: true }); addEventListener("scroll", wake, { passive: true }); document.addEventListener("visibilitychange", wake);
  return () => { removeEventListener("resize", size); removeEventListener("pointermove", point); removeEventListener("scroll", wake); document.removeEventListener("visibilitychange", wake); cancelAnimationFrame(raf); raf = 0; gl = null; from = null; N = 0; };
}
