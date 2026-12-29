"use client";

import { useEffect, useRef, useState } from "react";
import PoseFigure from "@/components/PoseFigure";
import { lerpPose, posePair } from "@/lib/poses";

// the stickman follows the whole page, with a new spot and exercise in each section
// [section, x (vw), y (vh), height (vh), exercise]
const STOPS = [
  ["top", 46, 70, 50, "squat"],
  ["#demo", 94, 55, 42, "lunge"],
  ["#about", 77, 52, 80, "squat"],
  ["#how", 96, 50, 40, "pullup"],
  ["#exercises", 82, 25, 48, "lunge"],
  ["#faq", 96, 55, 40, "squat"],
] as const;

const NAMES = { squat: "Squat", lunge: "Lunge", pullup: "Pull-Up" };

export default function ScrollMan() {
  const ref = useRef<HTMLDivElement>(null);
  const [exercise, setExercise] = useState<keyof typeof NAMES>("squat");
  const [t, setT] = useState(0);

  useEffect(() => {
    const el = ref.current;
    const main = el?.closest("main");
    if (!el || !main) return;
    const still = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    let frame = 0;
    let [x, y, h] = [46, 70, 50];

    const tick = (now: number) => {
      // the scroll position where each section reaches the middle of the screen
      const stops = STOPS.map((s) => {
        const sec = s[0] === "top" ? null : main.querySelector(s[0]);
        const r = sec?.getBoundingClientRect();
        return { s, at: r ? main.scrollTop + r.top + Math.min(r.height, innerHeight) / 2 - innerHeight / 2 : 0 };
      });
      const top = main.scrollTop;
      let i = 0;
      while (i < stops.length - 2 && top > stops[i + 1].at) i++;
      const [a, b] = [stops[i], stops[i + 1]];
      const k = Math.min(1, Math.max(0, (top - a.at) / (b.at - a.at || 1)));
      const e = k * k * (3 - 2 * k);
      const phone = innerWidth < 768;
      const to = phone ? [85, 82, 26] : [1, 2, 3].map((n) => (a.s[n] as number) + ((b.s[n] as number) - (a.s[n] as number)) * e);
      // eases towards the target so the movement feels smooth
      x += (to[0] - x) * 0.09;
      y += (to[1] - y) * 0.09;
      h += (to[2] - h) * 0.09;
      el.style.transform = `translate(calc(${x}vw - 50%), calc(${y}vh - 50%))`;
      el.style.height = `${h}vh`;
      setExercise((k < 0.5 ? a : b).s[4]);
      if (!still) {
        setT((1 - Math.cos((now / 2600) * 2 * Math.PI)) / 2);
        frame = requestAnimationFrame(tick);
      }
    };
    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
  }, []);

  const [from, to] = posePair(exercise);

  return (
    <div ref={ref} aria-hidden className="pointer-events-none fixed left-0 top-0 z-20 flex aspect-[1/2] flex-col items-center opacity-70 md:opacity-100" style={{ height: "50vh", transform: "translate(calc(46vw - 50%), calc(70vh - 50%))" }}>
      <div className="relative min-h-0 w-full flex-1">
        {/* back light, so it stands out from the background */}
        <span className="absolute inset-[8%] rounded-full bg-brand/30 blur-2xl" />
        {/* bar for the pull-up */}
        {exercise === "pullup" && <span className="absolute left-[10%] right-[10%] top-[5%] h-1 rounded-full bg-brand" />}
        <PoseFigure pose={lerpPose(from, to, t)} line="var(--brand)" joint="var(--accent)" jointStroke="var(--card)" torsoFill="color-mix(in srgb, var(--brand) 25%, transparent)" className="relative h-full w-full drop-shadow-lg [&_circle:first-of-type]:[stroke-width:8] [&_line]:[stroke-width:8]" />
      </div>
      <span className="hidden rounded-full border border-line bg-card px-3 py-1 text-[11px] font-semibold md:block">{NAMES[exercise]}</span>
    </div>
  );
}
