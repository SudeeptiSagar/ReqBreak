"use client";
import { useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { useStore, go, byRoom } from "../lib/store";
import { count, KINDS } from "../lib/ui";
import { arrange, setRows, look, seedAt, COLORS, ORDER } from "../lib/field";
import { setMood, useEntrance, useReveal, Roll, moving, touch } from "../lib/motion";
import ScrollVelocity from "../reactbits/ScrollVelocity";
import { Headline, Thread } from "./Bits";
import { Mini } from "./Tube";
import { Tip } from "./Layers";

const RANK = ["bad", "flag", "new", "ok"];
export default function Overview() {
  const { snap } = useStore(), { project: p, result: r, rows } = snap, page = useEntrance("overview"), groupsAt = useRef(null), tightAt = useRef(null), wordsAt = useRef(null);
  useReveal(page, "overview");
  const real = r.budgets.filter(b => b.status === "ok" || b.status === "break"), broken = real.filter(b => b.status === "break");
  const open = r.budgets.filter(b => b.status === "incomplete").length, unclear = rows.filter(x => x.flags.length).length, review = p.items.filter(i => i.status === "suggested").length, required = rows.filter(x => x.statement).length;
  const title = broken.length ? `${broken.length} of ${count(real.length, "budget")} ${broken.length === 1 ? "breaks" : "break"}` : real.length ? (real.length === 1 ? "The budget holds" : real.length === 2 ? "Both budgets hold" : `All ${real.length} budgets hold`) : `${count(rows.length, "requirement")} read`;
  const nameOf = id => p.budgets.find(b => b.id === id)?.name, worst = broken.length ? byRoom(broken)[0] : null, tight = byRoom(real).slice(0, 6);
  const facts = [[rows.length, "requirement", "requirements", "requirements"], [review, "value to review", "values to review", "requirements?show=review"], [unclear, "with unclear wording", "with unclear wording", "requirements?show=unclear"], [r.conflicts.length, "possible conflict", "possible conflicts", "requirements?show=conflict"], [open, "budget to confirm", "budgets to confirm", "budgets"], [(p.links || []).filter(x => x.status === "suggested").length, "link to check", "links to check", "map/links"], [r.ideas.length, "suggested budget", "suggested budgets", "budgets"]].filter(f => f[0] > 0);

  // ---------- where the dots go ----------
  const groups = useMemo(() => { const m = new Map(); rows.forEach((row, i) => { const g = m.get(row.groupName) || []; g.push([row, i]); m.set(row.groupName, g); }); return [...m].map(([name, all]) => ({ name, all: all.sort((a, b) => RANK.indexOf(look(a[0])) - RANK.indexOf(look(b[0]))) })); }, [rows]);
  const piles = useMemo(() => Object.entries(KINDS).map(([kind, name]) => ({ kind, name, all: rows.flatMap((row, i) => row.flags.some(f => f.kind === kind) ? [i] : []) })).filter(x => x.all.length), [rows]);
  const spare = piles.reduce((n, x) => n + x.all.length, 0);
  const [size, setSize] = useState({ g: null, p: null }), scene = useRef(""), lay = useRef(size); lay.current = size;
  useLayoutEffect(() => {
    const work = () => {
      const w = groupsAt.current.clientWidth, cols = Math.min(groups.length, Math.max(2, Math.min(5, Math.floor(w / 215)))), cw = w / cols, ch = Math.min(cw, 262) + 40, R = Math.min(cw * .43, (ch - 90) / 2), even = Math.min(14, R / Math.sqrt(Math.max(...groups.map(g => g.all.length)))), dots = [], names = [], hits = [];
      groups.forEach((g, i) => {
        const last = Math.floor(i / cols) === Math.floor((groups.length - 1) / cols), off = last ? (cols * Math.ceil(groups.length / cols) - groups.length) / 2 : 0, x = (i % cols + .5 + off) * cw, top = Math.floor(i / cols) * ch, y = top + (ch - 66) / 2, gap = g.all.length < 60 ? Math.max(even, 5) : even;
        names.push({ left: x - cw / 2 + 6, width: cw - 12, top: top + ch - 68 });
        g.all.forEach(([row, at], n) => { const [dx, dy] = seedAt(n, gap); dots[at] = [x + dx, y + dy, Math.max(.8, gap * .36), row.broken || row.flags.length || row.review || row.clash.length ? 1 : .8]; hits.push([x + dx, y + dy, row]); });
      });
      const pw = wordsAt.current?.clientWidth || 0, pile = [], used = new Set(); let next = rows.length, tall = 0;
      if (piles.length) { const colw = pw / piles.length, most = Math.max(...piles.map(x => x.all.length)), step = Math.min(22, colw * .84 / 6, Math.max(2.4, Math.sqrt(colw * .62 * 300 / most))), across = Math.max(1, Math.floor(colw * (colw < 130 ? .84 : .62) / step + .01));
        tall = Math.ceil(most / across) * step; piles.forEach((x, i) => x.all.forEach((at, n) => { const id = used.has(at) ? next++ : at; used.add(at); pile[id] = [(i + .5) * colw + (n % across - (Math.min(across, x.all.length) - 1) / 2) * step, tall - step / 2 - Math.floor(n / across) * step, step * .36, 1]; })); }
      setSize({ g: { height: Math.ceil(groups.length / cols) * ch, dots, names, hits }, p: { dots: pile, tall } }); scene.current = "";
    };
    work(); const eye = new ResizeObserver(work); eye.observe(groupsAt.current); return () => eye.disconnect();
  }, [groups, piles]);

  useEffect(() => { setRows(rows, spare); }, [rows]);
  useEffect(() => {
    if (!size.g) return;
    const top = el => el.getBoundingClientRect();
    const see = () => {
      const line = innerHeight * .62, under = ref => ref.current && top(ref.current).top < line;
      const next = piles.length && under(wordsAt) ? "piles" : under(tightAt) ? "tight" : under(groupsAt) ? "groups" : "top";
      if (next === scene.current) return;
      scene.current = next;
      const placed = (ref, dots) => { if (touch) return arrange("sea", { alpha: .25 }); const b = top(ref.current); arrange("placed", { x: b.left, y: b.top + scrollY, dots }); };
      if (next === "groups") { setMood("deep"); placed(groupsAt, lay.current.g.dots); }
      else if (next === "piles") { setMood("deep"); placed(wordsAt, lay.current.p.dots); }
      else if (next === "tight") { setMood("warm"); arrange("sea", { alpha: .55 }); }
      else { setMood(broken.length ? "hero" : "start"); arrange("planet"); }
    };
    see(); addEventListener("scroll", see, { passive: true }); return () => removeEventListener("scroll", see);
  }, [size, piles.length, broken.length]);

  // ---------- pointing at dots ----------
  const [hover, setHover] = useState(null);
  const nearest = (e, far) => { const b = groupsAt.current.getBoundingClientRect(), x = e.clientX - b.left, y = e.clientY - b.top; let best = null; for (const h of size.g.hits) { const m = Math.hypot(h[0] - x, h[1] - y); if (m < far) { far = m; best = h; } } return best; };
  const point = e => { if (e.pointerType === "touch") return; const best = nearest(e, 14); setHover(best && { row: best[2], x: best[0], y: best[1], at: { x: e.clientX, y: e.clientY } }); };
  const words = useMemo(() => { const w = {}; for (const row of rows) for (const f of row.flags) if (f.kind === "vague") { const k = f.words.toLowerCase(); w[k] = (w[k] || 0) + 1; } return Object.entries(w).sort((a, b) => b[1] - a[1]).slice(0, 8); }, [rows]);
  const clear = required ? Math.floor(100 * (required - unclear) / required) : 100;

  return <div className="page flow" ref={page}><Thread page={page} />
    <section className="hero headline">
      <Headline text={title} className={broken.length ? "red" : ""} />
      <p className="lead" data-in>{worst ? <><a className="link" href={"#/budgets/" + worst.id}>{nameOf(worst.id)}</a> is {worst.message}{broken.length > 1 ? `, and ${count(broken.length - 1, "other")} ${broken.length === 2 ? "is" : "are"} broken too.` : ". Everything else is within its limit."}</> : real.length ? "Nothing is over its limit. Change a number under Budgets to see what would break." : review ? "Next, accept the values that were read correctly. Then add up the ones that share a limit." : "Add a budget to see which parts share a limit."}</p>
      <div className="facts">{facts.map(([n, one, many, to]) => <button key={many} className="fact" data-in onClick={() => go(to)}><Roll tag="b" text={n.toLocaleString("en")} /><span>{n === 1 ? one : many}</span></button>)}</div>
    </section>

    <section className="chapter">
      <h2 className="huge-text" data-show>Every requirement</h2>
      <p className="lead" data-show>Each dot is one requirement. Trouble gathers in the middle of its group. {touch ? "Tap a dot to open it." : "Point at a dot to read it, or click to open it."}</p>
      <div className="key" data-show>{[["ok", "Clear"], ["new", "To review"], ["flag", "Unclear wording"], ["bad", "In a broken budget or conflict"]].map(([c, t]) => <span key={c}><i className={c} />{t}</span>)}</div>
      <div className="clusters" ref={groupsAt} style={{ height: size.g?.height, cursor: hover ? "pointer" : "" }} onPointerMove={e => size.g && point(e)} onPointerLeave={() => setHover(null)} onClick={e => { const hit = !e.target.closest("button") && size.g && nearest(e, touch ? 24 : 14); if (hit) go("requirements/" + hit[2].id); }}>
        {touch && size.g && <Dots dots={size.g.dots} rows={rows} height={size.g.height} />}
        {hover && <i className="halo" style={{ left: hover.x, top: hover.y }} />}
        {size.g && groups.map((g, i) => { const bad = g.all.filter(a => look(a[0]) === "bad").length, n = g.all.filter(a => a[0].flags.length).length; return <button key={g.name} title={g.name} style={size.g.names[i]} onClick={() => go("requirements?group=" + encodeURIComponent(g.name))}><b>{g.name}</b><span>{g.all.length.toLocaleString("en")}{n > 0 && <i className="amber">, {n} unclear</i>}{bad > 0 && <i className="red">, {bad} at risk</i>}</span></button>; })}
      </div>
    </section>

    <section className="chapter" ref={tightAt}>
      <h2 className="huge-text" data-show>Closest to the limit</h2>
      {tight.length ? <><div className="margins">{tight.map(b => <a key={b.id} className={"margin-row" + (b.status === "break" ? " bad" : "")} href={"#/budgets/" + b.id} data-show><span className="name">{nameOf(b.id)}</span><Mini view={b} /><span className="say">{b.message}</span></a>)}</div>{real.length > 6 && <a className="btn big" href="#/budgets" data-show>See all {real.length}</a>}</>
        : rows.some(r => r.statement) && !snap.result.adds_up ? <div data-show><p className="lead">No values in this document clearly share one limit, so there is nothing to add up. You can still see which requirements depend on each other.</p><button className="btn big" style={{ marginTop: 26 }} onClick={() => go("map/links")}>Find links</button></div>
        : <div data-show><p className="lead">{review ? "No budgets yet. Accept some values first, then add up the ones that share a limit." : "No budgets yet. A budget adds up values that share one limit."}</p><button className="btn big" style={{ marginTop: 26 }} onClick={() => go(review ? "requirements?show=review" : "budgets")}>{review ? "Review values" : "Make a budget"}</button></div>}
    </section>

    {required > 0 && <section className="chapter wordy">
      {words.length > 0 && <div className="marquee" aria-hidden="true">{moving() && !touch ? <ScrollVelocity texts={[words.map(w => w[0]).join("   ") + "   "]} velocity={46} numCopies={8} className="vague" /> : <div className="vague still-row">{words.map(w => w[0]).join("   ")}</div>}</div>}
      <h2 className="huge-text" data-show>Wording nobody can test</h2>
      <p className="lead" data-show>{unclear ? `${clear}% of requirements are clear. The rest say something that cannot be measured or checked.` : "No unclear wording found."}</p>
      {unclear > 0 && <><div className="piles" ref={wordsAt} style={{ gridTemplateColumns: `repeat(${piles.length}, 1fr)`, paddingTop: size.p?.tall }}>{touch && size.p && <Dots dots={size.p.dots} height={size.p.tall} />}{piles.map(x => <button key={x.kind} onClick={() => go("requirements?show=unclear&kind=" + x.kind)}><b>{x.all.length.toLocaleString("en")}</b><span>{x.name}</span></button>)}</div>
        {words.length > 0 && <div className="words" data-show><h3>Most used vague words</h3><p>{words.map(([w, n]) => <button key={w} className="chip-btn" title={`Used ${n} times`} onClick={() => go("requirements?show=unclear&q=" + encodeURIComponent(w))}>{w} <small>{n}</small></button>)}</p></div>}</>}
    </section>}
    <Tip at={hover?.at}>{hover && <><b>{hover.row.ref}</b>{hover.row.text.length > 180 ? hover.row.text.slice(0, 180) + "\u2026" : hover.row.text}</>}</Tip>
  </div>;
}

// On phones the dots are part of the page, so they scroll with it exactly.
function Dots({ dots, rows, height }) {
  const ref = useRef(null);
  useEffect(() => {
    const el = ref.current, w = el.clientWidth, dpr = Math.min(devicePixelRatio || 1, 2, Math.sqrt(1.2e7 / (w * height))), g = el.getContext("2d");
    el.width = w * dpr; el.height = height * dpr; g.scale(dpr, dpr);
    dots.forEach((d, i) => {
      if (!d) return;
      const kind = rows ? look(rows[i]) : "flag", color = COLORS[ORDER[kind]], r = d[2] * .96;
      g.fillStyle = g.strokeStyle = color; g.globalAlpha = kind === "bad" ? .28 : .14; g.beginPath(); g.arc(d[0], d[1], r * (kind === "bad" ? 2.1 : 1.6), 0, 7); g.fill();
      g.globalAlpha = 1; g.beginPath();
      if (kind === "new") { g.lineWidth = r * .45; g.arc(d[0], d[1], r * .78, 0, 7); g.stroke(); } else { g.arc(d[0], d[1], r, 0, 7); g.fill(); }
    });
  }, [dots, rows, height]);
  return <canvas ref={ref} className="dot-sheet" aria-hidden="true" style={{ height }} />;
}
