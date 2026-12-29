"use client";

import { useEffect, useRef, useState, type ReactNode } from "react";
import Pic from "@/components/Pic";
import { PersonStanding } from "@/components/icons";

// the whole walkthrough as one film. t = 100ms ticks within a scene. Sizes are in cqw (frame width)
const green = "#35a679";

const words = (a: string, b = "") => function Words(t: number) {
  return (
  <p className="flex gap-[.3em] text-[5cqw]">
    <span className="film-pop">{a}</span>
    {b && t > 4 && <span className="film-pop font-display italic text-brand">{b}</span>}
  </p>
  );
};
const spaced = (text: string) => function Spaced() {
  return <p className="film-track text-[4cqw] whitespace-nowrap">{text}</p>;
};

function Cursor({ x, y, down }: { x: number; y: number; down?: boolean }) {
  return (
    <svg viewBox="0 0 24 24" className="absolute w-[4cqw] transition-all duration-1000" style={{ left: `${x}%`, top: `${y}%`, scale: down ? "0.7" : "1" }}>
      <path d="M4 2l16 10-7 1.5L10 21z" fill="#fff" stroke="#000" />
    </svg>
  );
}

const Eye = () => (
  <svg viewBox="0 0 60 40" className="inline-block w-[1.5em]">
    <path d="M2 20Q30-10 58 20 30 50 2 20Z" fill="var(--mint)" />
    <circle cx="30" cy="20" r="11" fill={green} />
    <circle cx="30" cy="20" r="5" fill="#0b130f" />
  </svg>
);

const Brand = (t: number) => (
  <p className="film-pop flex items-center text-[7cqw] font-semibold">
    <span className="grid h-[1.3em] w-[1.3em] place-items-center rounded-[.3em] bg-[#35a679]">
      <PersonStanding className="h-[.8em] w-[.8em]" />
    </span>
    <span className="overflow-hidden whitespace-nowrap pl-[.25em] transition-all duration-700" style={{ maxWidth: t > 6 ? "8em" : 0, opacity: t > 6 ? 1 : 0 }}>FitCoach</span>
  </p>
);

// stop = [from tick, focus x%, focus y%, zoom, click?]. Screenshots are in public/film
type Stop = [number, number, number, number, boolean?];
const shot = (name: string, label: string, stops: Stop[]) => function Shot(t: number) {
  const [from, x, y, zoom, click] = [...stops].reverse().find((s) => t >= s[0])!;
  return (
    <div className="absolute inset-0">
      <div className="absolute inset-0 transition-all duration-1000" style={{ transformOrigin: `${x}% ${y}%`, scale: String(zoom) }}>
        <Pic name={name} className="h-full w-full" />
        {click && <Cursor x={x} y={y} down={t > from + 10 && t < from + 14} />}
      </div>
      <p className="absolute bottom-[2cqw] left-1/2 -translate-x-1/2 whitespace-nowrap rounded-full bg-black/80 text-white px-[2.5cqw] py-[1cqw] text-[2.2cqw]">{label}</p>
    </div>
  );
};

const SCENES: [number, (t: number) => ReactNode][] = [
  [28, (t) => (
    <p className="font-display flex items-center gap-[.3em] text-[5cqw]">
      {t > 2 && <span className="film-pop">Train with an</span>}<Eye />{t > 8 && <span className="film-pop">for form</span>}
    </p>
  )],
  [20, Brand],
  [14, words("Start by", "logging in")],
  [32, shot("login", "Log in to your account", [[0, 50, 50, 1], [8, 76, 60, 1.5, true]])],
  [14, words("Pick your", "move")],
  [44, shot("setup", "Choose an exercise and rep target", [[0, 50, 50, 1], [10, 22, 43, 1.6], [24, 21, 78, 1.6, true]])],
  [16, spaced("Live Feedback")],
  [30, shot("workout1", "Train while your reps are counted", [[0, 50, 50, 1], [12, 75, 20, 1.5]])],
  [40, shot("workout2", "See what to fix, as you move", [[0, 50, 45, 1], [10, 30, 74, 1.7]])],
  [14, words("Review every", "rep")],
  [56, shot("summary", "Your session summary", [[0, 50, 50, 1], [10, 30, 66, 1.6], [28, 80, 55, 1.6], [42, 79, 14, 1.4, true]])],
  [14, words("Ask your", "coach")],
  [44, shot("chat", "Ask why it happened", [[0, 50, 50, 1], [10, 32, 45, 1.6], [28, 11, 79, 1.5, true]])],
  [14, words("See your", "progress")],
  [48, shot("dashboard", "Track your scores over time", [[0, 50, 50, 1], [10, 34, 50, 1.6], [28, 82, 52, 1.6]])],
  [28, Brand],
];

export default function Film() {
  const ref = useRef<HTMLElement>(null);
  const [[scene, t], setClock] = useState([0, 0]);
  const [visible, setVisible] = useState(false);
  const [playing, setPlaying] = useState(true);

  useEffect(() => {
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) setPlaying(false);
    const io = new IntersectionObserver(([e]) => setVisible(e.isIntersecting), { threshold: 0.4 });
    if (ref.current) io.observe(ref.current);
    return () => io.disconnect();
  }, []);

  // preload the screenshots so the film does not stutter
  useEffect(() => {
    ["login", "setup", "workout1", "workout2", "summary", "chat", "dashboard"].forEach((n) => ["", "-light"].forEach((v) => (new Image().src = `/film/${n}${v}.jpg`)));
  }, []);

  useEffect(() => {
    if (!playing || !visible) return;
    const id = setInterval(() => setClock(([s, n]) => (n + 1 < SCENES[s][0] ? [s, n + 1] : [(s + 1) % SCENES.length, 0])), 100);
    return () => clearInterval(id);
  }, [playing, visible]);

  return (
    <section ref={ref} id="demo" aria-label="FitCoach walkthrough with sample data" className="mx-auto max-w-5xl scroll-mt-20 px-6 py-16">
      <button type="button" onClick={() => setPlaying((p) => !p)} aria-label={playing ? "Pause the film" : "Play the film"}
        className="relative block aspect-video w-full cursor-pointer overflow-hidden rounded-xl bg-card text-ink shadow-[0_20px_80px_rgba(53,166,121,0.35)] [container-type:inline-size]">
        <span key={scene} aria-hidden className="film-pop absolute inset-0 flex flex-col items-center justify-center gap-[2cqw]">
          {SCENES[scene][1](t)}
        </span>
        {!playing && <span aria-hidden className="absolute bottom-3 right-3 rounded-full bg-black/70 text-white px-4 py-2 text-xs">▶ Play</span>}
      </button>
    </section>
  );
}
