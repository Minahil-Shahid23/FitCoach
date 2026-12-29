"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";

const LEAF = "M50 2C90 30 88 74 50 98 12 74 10 30 50 2Z";
// [left %, top %, size, x-udaan, y-udaan, ghoomna, aage?]
const LEAVES = [[30, 30, 190, -420, -220, -120, 1], [56, 26, 150, 430, -260, 140, 0], [42, 52, 230, -480, 260, 90, 0], [58, 50, 200, 460, 240, -100, 1], [46, 20, 110, 60, -340, 200, 0], [40, 40, 130, -300, 60, 160, 1], [56, 40, 120, 320, 30, -180, 1], [50, 58, 150, 20, 330, 120, 0]];
const WORDS = ["Every joint.", "Every rep.", "Every time."];

export default function Scenes() {
  const root = useRef<HTMLDivElement>(null);
  const [ripples, setRipples] = useState<{ x: number; y: number; id: number }[]>([]);

  // each scene gets --p: from 0 (start) to 1 (end)
  useEffect(() => {
    const update = () =>
      root.current?.querySelectorAll<HTMLElement>("[data-scene]").forEach((s) => {
        const r = s.getBoundingClientRect();
        const p = -r.top / (r.height - window.innerHeight);
        s.style.setProperty("--p", String(Math.min(1, Math.max(0, p))));
      });
    update();
    document.addEventListener("scroll", update, true);
    window.addEventListener("resize", update);
    return () => {
      document.removeEventListener("scroll", update, true);
      window.removeEventListener("resize", update);
    };
  }, []);

  return (
    <div ref={root}>
      {/* 1: the leaves move apart and the words come forward */}
      <section data-scene className="relative h-[320vh]">
        <div className="sticky top-0 h-screen overflow-hidden">
          {LEAVES.map(([l, t, s, x, y, r, front], i) => (
            <svg key={i} aria-hidden viewBox="0 0 100 100" width={s} height={s} className={`absolute -translate-x-1/2 ${front ? "z-10" : "opacity-60"}`}
              style={{ left: `${l}%`, top: `${t}%`, transform: `translate(calc(var(--p, 0) * ${x * 1.3}px), calc(var(--p, 0) * ${y}px)) rotate(calc(${r / 4}deg + var(--p, 0) * ${r}deg))` }}>
              <path d={LEAF} fill={front ? "#35a679" : "#1f7a57"} />
              <path d="M50 12V96" stroke="#a8e6c8" strokeWidth="1.5" fill="none" />
            </svg>
          ))}
          <div className="absolute inset-0 grid place-items-center text-center">
            {WORDS.map((w, i) => (
              <p key={w} className="font-display col-start-1 row-start-1 text-6xl font-semibold md:text-9xl"
                style={{ opacity: `calc((0.5 - max(var(--p, 0) * 2 - ${i}, ${i} - var(--p, 0) * 2)) * 8)`, transform: `scale(calc(0.85 + var(--p, 0) * 0.25))` }}>
                {w}
              </p>
            ))}
          </div>
        </div>
      </section>

      {/* 2: talab, mouse click se lehrein */}
      <section className="grid min-h-screen place-items-center px-6">
        <div
          onPointerDown={(e) => {
            const r = e.currentTarget.getBoundingClientRect();
            setRipples((a) => [...a.slice(-5), { x: e.clientX - r.left, y: e.clientY - r.top, id: Date.now() }]);
          }}
          className="relative grid h-[70vh] w-full max-w-5xl cursor-pointer select-none place-items-center overflow-hidden rounded-2xl border border-line bg-[radial-gradient(ellipse_at_center,color-mix(in_srgb,var(--brand)_35%,transparent),transparent_75%)] text-center"
        >
          {ripples.map((r) => (
            <span key={r.id} aria-hidden className="ripple pointer-events-none absolute h-10 w-10 rounded-full border-2 border-brand" style={{ left: r.x - 20, top: r.y - 20 }} />
          ))}
          <div className="rounded-2xl border border-line bg-card px-8 py-6 shadow-2xl">
            <h2 className="font-display text-3xl font-semibold md:text-5xl">Small fixes ripple.</h2>
            <p className="mt-3 text-sm text-muted">Keep your knees over your toes. Tap the water.</p>
          </div>
        </div>
      </section>

      {/* 3: the last sheet rises from the bottom */}
      <section data-scene className="relative h-[200vh]">
        <div className="sticky top-0 grid h-screen place-items-center overflow-hidden px-6">
          <div className="w-full max-w-4xl rounded-2xl bg-brand px-8 py-20 text-center text-white"
            style={{ transform: `perspective(1200px) rotateX(calc((1 - var(--p, 0)) * 55deg)) scale(calc(0.7 + var(--p, 0) * 0.3))` }}>
            <h2 className="font-display text-4xl font-semibold md:text-6xl">Now it&rsquo;s your turn.</h2>
            <Link href="/login" className="mt-8 inline-block rounded-xl bg-white px-8 py-3 text-sm font-semibold text-[#14503a] transition hover:scale-105">
              Start Training
            </Link>
          </div>
        </div>
      </section>
    </div>
  );
}
