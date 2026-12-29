"use client";

// DOM version of the "scramble" and "wipe" text effects
import { useEffect, useRef, useState } from "react";

const POOL = "ABCDEFGHIJKLMNOPQRSTUVWXYZ#%&*+=?";

export default function FxTitle({ kicker, children }: { kicker: string; children: string }) {
  const ref = useRef<HTMLDivElement>(null);
  const [shown, setShown] = useState(false);
  const [label, setLabel] = useState(kicker);

  // screen par aaye to chale, chala jaye to reset (dobara chalega)
  useEffect(() => {
    const io = new IntersectionObserver(([e]) => setShown(e.isIntersecting), { threshold: 0.4 });
    if (ref.current) io.observe(ref.current);
    return () => io.disconnect();
  }, []);

  // scramble: letters settle into place from left to right
  useEffect(() => {
    if (!shown || window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    let done = 0;
    const timer = setInterval(() => {
      done += 0.5;
      setLabel([...kicker].map((c, i) => (i < done || c === " " ? c : POOL[Math.floor(Math.random() * POOL.length)])).join(""));
      if (done >= kicker.length) clearInterval(timer);
    }, 50);
    return () => clearInterval(timer);
  }, [shown, kicker]);

  return (
    <div ref={ref} className="mb-10">
      <p aria-label={kicker} className="font-mono text-xs font-semibold uppercase tracking-[0.2em] text-brand">{label}</p>
      <h2 className={`wipe font-display mt-3 max-w-2xl pb-1 text-3xl font-semibold md:text-5xl ${shown ? "wipe-in" : ""}`}>{children}</h2>
    </div>
  );
}
