"use client";
import { useEffect, useRef } from "react";
import { animate, svg, onScroll } from "animejs";
import MagnetBit from "../reactbits/Magnet";
import VariableProximity from "../reactbits/VariableProximity";
import { moving, touch } from "../lib/motion";

export const Magnet = ({ children }) => <MagnetBit padding={50} magnetStrength={4} disabled={touch || !moving()} wrapperClassName="magnet">{children}</MagnetBit>;

// A headline whose letters lean towards the pointer, and rise in one by one.
export function Headline({ text, className = "", tag: Tag = "h1" }) {
  const box = useRef(null);
  useEffect(() => {
    const words = box.current.querySelectorAll("[data-word]");
    if (!moving() || !words.length) return;
    const letters = [...words].flatMap(w => [...w.children]);
    const run = animate(letters, { opacity: [0, 1], y: ["1.1em", "0em"], rotate: [14, 0], duration: 1100, delay: (_, i) => i * 22, ease: "outElastic(1, .75)", onComplete: () => letters.forEach(l => { l.style.transform = l.style.opacity = ""; }) });
    return () => { run.cancel(); letters.forEach(l => { l.style.transform = l.style.opacity = ""; }); };
  }, [text]);
  return <Tag ref={box} className={"big " + className}>{moving() && !touch
    ? <VariableProximity label={text} containerRef={box} radius={210} falloff="gaussian" fromFontVariationSettings="'wght' 720, 'wdth' 112" toFontVariationSettings="'wght' 900, 'wdth' 125" /> : text}</Tag>;
}

// One ribbon of light that ties a long page together. It draws itself as you scroll.
export function Thread({ page }) {
  const line = useRef(null);
  useEffect(() => {
    if (!moving() || touch || !page.current) return; // redrawing a page-high line on every scroll is too much for a phone
    const run = animate(svg.createDrawable(line.current), { draw: ["0 .06", ".25 1"], ease: "linear", autoplay: onScroll({ target: page.current, enter: "top top", leave: "bottom bottom", sync: .35 }) });
    return () => run.revert();
  }, []);
  return <svg className="thread" viewBox="0 0 1000 3000" preserveAspectRatio="none" aria-hidden="true"><defs><linearGradient id="silk" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#E5702D" /><stop offset=".5" stopColor="#F39A5E" /><stop offset="1" stopColor="#7C9BCB" /></linearGradient></defs>
    <path ref={line} d="M1040,120C520,240 1100,640 820,860S-160,1080 60,1420S1120,1620 930,1980S-40,2180 90,2480S700,2860 1060,2960" /></svg>;
}
