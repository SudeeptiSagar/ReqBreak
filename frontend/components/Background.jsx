"use client";
import { useEffect, useRef, useState } from "react";
import Grainient from "../reactbits/Grainient";
import { mount } from "../lib/field";
import { useMood, moving, touch } from "../lib/motion";

export default function Background() {
  const mood = useMood(), dots = useRef(null), [lite, setLite] = useState(false), live = moving();
  useEffect(() => mount(dots.current), []);
  // A slow computer gets a lighter picture instead of a slow page.
  useEffect(() => {
    if (!live) return;
    let n = 0, start = 0, raf;
    const tick = now => { if (document.hidden) { n = 0; start = now; } if (!start) start = now; if (++n < 70) { raf = requestAnimationFrame(tick); return; } if ((now - start) / n > 27) { setLite(true); document.documentElement.classList.add("lite"); } };
    const wait = setTimeout(() => { raf = requestAnimationFrame(tick); }, 2500);
    return () => { clearTimeout(wait); cancelAnimationFrame(raf); };
  }, [live]);
  return <div className="back" aria-hidden="true">
    <Grainient colors={mood.colors} angle={mood.angle} speed={live ? mood.speed : 0} flow={mood.flow} scale={mood.scale} silk={.5} softness={1} grainAmount={lite || touch ? 0 : .07} grainAnimated={live && !lite && !touch} interactive={live && !touch} clickSwirl={live && !touch} stir={1.5} intro={live} dpr={lite || touch ? .4 : 1} />
    <div className="veil" style={{ opacity: mood.veil }} />
    <canvas ref={dots} className="dots" />
  </div>;
}
