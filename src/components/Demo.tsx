"use client";

import { useEffect, useRef, useState } from "react";

// auto-playing product tour. Each tick = 100ms, each scene = 40 ticks
const LEN = 40;
const SCENES = ["Pick an exercise", "Do your reps", "See your score", "Ask the coach"];
const CURSOR = [[30, 68], [86, 86], [50, 82], [84, 80]]; // [left %, top %]
const QUESTION = "Why did my knee cave in?";
const ANSWER = "Push your knees out, in line with your toes, as you go down.";

export default function Demo() {
  const ref = useRef<HTMLDivElement>(null);
  const [tick, setTick] = useState(0);
  const [playing, setPlaying] = useState(true);
  const [visible, setVisible] = useState(false);
  const scene = Math.floor(tick / LEN);
  const t = tick % LEN;

  useEffect(() => {
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) setPlaying(false);
    const io = new IntersectionObserver(([e]) => setVisible(e.isIntersecting), { threshold: 0.3 });
    if (ref.current) io.observe(ref.current);
    return () => io.disconnect();
  }, []);

  useEffect(() => {
    if (!playing || !visible) return;
    const id = setInterval(() => setTick((n) => (n + 1) % (LEN * SCENES.length)), 100);
    return () => clearInterval(id);
  }, [playing, visible]);

  const reps = Math.min(10, Math.floor(t / 3));
  const box = "rounded-xl border px-5 py-4 font-semibold transition-all duration-300";

  return (
    <section ref={ref} id="demo" className="mx-auto max-w-5xl scroll-mt-20 px-6 py-20">
      <h2 className="font-display text-3xl font-semibold md:text-5xl">Watch a session.</h2>
      <p className="mt-2 text-sm text-muted">A demo with sample data.</p>

      <div className="soft-shadow relative mt-8 h-80 overflow-hidden rounded-2xl border border-line bg-card">
        {/* camera jaisa zoom */}
        <div key={scene} className="demo-zoom grid h-full place-content-center justify-items-center gap-4 px-6 text-center">
          {scene === 0 && (
            <div className="flex gap-3">
              {["Squat", "Lunge", "Pull-Up"].map((m, i) => (
                <span key={m} className={`${box} ${i === 0 && t > 18 ? "scale-110 border-brand bg-brand text-white" : "border-line"}`}>{m}</span>
              ))}
            </div>
          )}
          {scene === 1 && (
            <>
              <p className="font-display text-8xl font-semibold text-brand">{reps}/10</p>
              <div className="h-2 w-64 rounded-full bg-inset">
                <div className="h-2 rounded-full bg-brand transition-all" style={{ width: `${reps * 10}%` }} />
              </div>
              <p className="text-sm text-muted">{t > 15 ? "Keep your knees out" : "Good depth"}</p>
            </>
          )}
          {scene === 2 && (
            <>
              <p className="font-display text-8xl font-semibold text-brand">{Math.min(92, t * 4)}</p>
              <p className="text-sm text-muted">Form score</p>
            </>
          )}
          {scene === 3 && (
            <div className="flex w-72 flex-col gap-3 text-left text-sm sm:w-96">
              <p className="min-h-11 self-end rounded-xl bg-brand px-4 py-3 text-white">{QUESTION.slice(0, t * 2)}</p>
              <p className={`rounded-xl bg-inset px-4 py-3 transition-opacity ${t > 16 ? "opacity-100" : "opacity-0"}`}>
                {ANSWER.slice(0, Math.max(0, t - 16) * 3)}
              </p>
            </div>
          )}
        </div>
        <svg aria-hidden viewBox="0 0 24 24" width="28" height="28" className="absolute transition-all duration-1000"
          style={{ left: `${t > 10 ? CURSOR[scene][0] : 60}%`, top: `${t > 10 ? CURSOR[scene][1] : 90}%`, ...(scene === 0 && t > 10 ? { top: "55%" } : {}), scale: t > 18 && t < 22 ? "0.75" : "1" }}>
          <path d="M4 2l16 10-7 1.5L10 21z" fill="var(--ink)" stroke="var(--card)" strokeWidth="1.5" />
        </svg>
      </div>

      <div className="mt-4 flex flex-wrap items-start gap-3">
        <button type="button" onClick={() => setPlaying((p) => !p)} className="rounded-xl bg-brand px-4 py-2 text-xs font-semibold text-white">
          {playing ? "Pause" : "Play"}
        </button>
        {SCENES.map((s, i) => (
          <button key={s} type="button" aria-current={i === scene} onClick={() => setTick(i * LEN + (playing ? 0 : LEN - 1))} className="min-w-32 flex-1 text-left text-xs">
            <span className="block h-1 overflow-hidden rounded-full bg-inset">
              <span className="block h-1 bg-brand" style={{ width: i < scene ? "100%" : i === scene ? `${((t + 1) / LEN) * 100}%` : "0%" }} />
            </span>
            <span className={`mt-2 block ${i === scene ? "font-semibold" : "text-muted"}`}>{s}</span>
          </button>
        ))}
      </div>
    </section>
  );
}
