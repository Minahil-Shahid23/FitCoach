"use client";

import Logo from "@/components/Logo";
import { useState } from "react";
import Link from "next/link";
import ThemeToggle from "@/components/ThemeToggle";
import LeafTitle from "@/components/LeafTitle";
import Info from "@/components/Info";
import Film from "@/components/Film";
import ScrollMan from "@/components/ScrollMan";
import PageLeaves from "@/components/PageLeaves";

// isometric helpers: (x, y) floor par, z upar
const P = (x: number, y: number, z = 0) => `${300 + (x - y) * 0.87},${190 + (x + y) * 0.5 - z}`;

function Box({ x, y, z = 0, w, d, h, color }: { x: number; y: number; z?: number; w: number; d: number; h: number; color: string }) {
  const face = (pts: string[], shade: number) => (
    <polygon points={pts.join(" ")} style={{ fill: color, filter: `brightness(${shade})` }} />
  );
  return (
    <g>
      {face([P(x, y + d, z), P(x + w, y + d, z), P(x + w, y + d, z + h), P(x, y + d, z + h)], 0.75)}
      {face([P(x + w, y, z), P(x + w, y + d, z), P(x + w, y + d, z + h), P(x + w, y, z + h)], 0.55)}
      {face([P(x, y, z + h), P(x + w, y, z + h), P(x + w, y + d, z + h), P(x, y + d, z + h)], 1.05)}
    </g>
  );
}

// two poses per exercise: start and end
const MOVES = {
  Squat: { up: "M300,165 L300,225 L288,262 L292,300 M300,225 L316,262 L314,300 M300,180 L332,190 L362,186", down: "M292,205 L282,258 L320,262 L292,300 M282,258 L342,266 L314,300 M289,220 L322,230 L356,224", head: [[300, 145], [289, 185]], score: 92, tip: "Keep knees out. Great depth!" },
  Lunge: { up: "M300,165 L300,225 L288,262 L292,300 M300,225 L316,262 L314,300 M300,180 L312,210 L308,234", down: "M300,192 L300,250 L256,262 L260,300 M300,250 L334,292 L372,298 M300,207 L312,235 L308,258", head: [[300, 145], [300, 172]], score: 88, tip: "Front knee over the ankle." },
  "Pull-Up": { up: "M300,165 L300,225 L292,262 L296,292 M300,225 L312,262 L310,292 M300,180 L338,152 L336,105", down: "M300,200 L300,258 L294,292 L298,318 M300,258 L310,292 L308,318 M300,212 L322,158 L336,105", head: [[300, 145], [300, 178]], score: 85, tip: "Pull your elbows down." },
};
type Move = keyof typeof MOVES;

function Island({ move }: { move: Move }) {
  const { up: UP, down: DOWN, head } = MOVES[move];
  const anim = { dur: "3s", repeatCount: "indefinite", keyTimes: "0;0.5;1", calcMode: "spline", keySplines: ".4 0 .6 1;.4 0 .6 1" };
  return (
    <svg viewBox="40 60 520 400" className="w-full drop-shadow-2xl" role="img" aria-label="Gym floor with a figure doing squats">
      <Box x={0} y={0} z={-40} w={230} d={230} h={40} color="#14503a" />
      <Box x={25} y={25} w={180} d={180} h={5} color="#1f7a57" />
      {/* dumbbell rack */}
      <Box x={15} y={20} w={25} d={110} h={35} color="#4a5a52" />
      {[30, 65, 100].map((y) => (
        <g key={y}>
          <Box x={17} y={y} z={35} w={20} d={7} h={16} color="#57c79a" />
          <Box x={24} y={y + 7} z={40} w={6} d={10} h={6} color="#cfd8d3" />
          <Box x={17} y={y + 17} z={35} w={20} d={7} h={16} color="#57c79a" />
        </g>
      ))}
      {/* plants */}
      {[[212, 14], [14, 205]].map(([x, y]) => (
        <g key={x}>
          <Box x={x - 9} y={y - 9} w={18} d={18} h={18} color="#2f6b55" />
          {[-60, -30, 0, 30, 60].map((r) => (
            <ellipse key={r} cx="0" cy="-22" rx="8" ry="24" fill={r % 60 ? "#35a679" : "#57c79a"}
              transform={`translate(${P(x, y, 18)}) rotate(${r})`} />
          ))}
        </g>
      ))}
      {/* mirror, bench, plates */}
      <Box x={60} y={8} w={140} d={6} h={95} color="#9fd8c4" />
      <Box x={160} y={50} w={35} d={80} h={22} color="#22302a" />
      <Box x={40} y={180} w={35} d={35} h={12} color="#57c79a" />
      <Box x={47} y={187} z={12} w={21} d={21} h={10} color="#cfd8d3" />
      <g key={move} fill="none" stroke="#f4faf7" strokeWidth="9" strokeLinecap="round" strokeLinejoin="round">
        <path d={UP}>
          <animate attributeName="d" values={`${UP};${DOWN};${UP}`} {...anim} />
        </path>
        <circle cx={head[0][0]} cy={head[0][1]} r="14">
          <animate attributeName="cx" values={`${head[0][0]};${head[1][0]};${head[0][0]}`} {...anim} />
          <animate attributeName="cy" values={`${head[0][1]};${head[1][1]};${head[0][1]}`} {...anim} />
        </circle>
      </g>
    </svg>
  );
}

export default function LandingPage() {
  const [facts, setFacts] = useState(false);
  const [move, setMove] = useState<Move>("Squat");
  const [tilt, setTilt] = useState({ x: 0, y: 0 });

  return (
    <main
      className="fixed inset-0 z-40 overflow-y-auto overflow-x-clip scroll-smooth bg-[linear-gradient(160deg,var(--bg-from),var(--bg-to))] text-ink"
      onPointerMove={(e) => setTilt({ x: e.clientX / window.innerWidth - 0.5, y: e.clientY / window.innerHeight - 0.5 })}
    >
      <div className="relative mx-auto flex min-h-full max-w-6xl flex-col px-6 py-6">
        <header className="flex items-center justify-between">
          <Logo />
          <nav aria-label="Sections" className="ml-auto mr-6 hidden gap-6 text-sm text-muted md:flex">
            {[["About", "#about"], ["How it works", "#how"], ["Exercises", "#exercises"], ["FAQ", "#faq"]].map(([t, h]) => (
              <a key={h} href={h} className="hover:text-ink">{t}</a>
            ))}
          </nav>
          <ThemeToggle />
        </header>

        <div className="grid flex-1 items-center gap-8 py-8 md:grid-cols-2">
          <section className="fade-up">
            <p className="text-xs font-semibold uppercase tracking-[0.2em] text-brand">— Your AI movement coach</p>
            <LeafTitle />
            <p className="mt-5 max-w-md text-muted">
              Train in front of your webcam. Get feedback on every joint, every rep, and ask your coach how to fix it.
            </p>
            <Link href="/login" className="mr-3 mt-8 inline-block rounded-xl bg-brand px-7 py-3 text-sm font-semibold text-white transition hover:scale-105">
              Start Training
            </Link>
            <a href="#demo" className="inline-block rounded-xl border border-line px-6 py-3 text-sm font-semibold hover:bg-card">
              Watch the demo
            </a>
            <div className="mt-8 flex gap-8">
              {[["4", "simple steps"], ["Live", "form feedback"], ["24/7", "coach chat"]].map(([a, b]) => (
                <p key={b} className="text-xs text-muted">
                  <span className="font-display block text-2xl font-semibold text-ink">{a}</span>
                  {b}
                </p>
              ))}
            </div>
          </section>

          <div className="relative [perspective:900px]">
            <div aria-hidden className="pointer-events-none absolute inset-6 rounded-full bg-brand/35 blur-3xl" />
            <div
              className="relative transition-transform duration-200 ease-out motion-reduce:!transform-none"
              style={{ transform: `rotateY(${tilt.x * 22}deg) rotateX(${tilt.y * -16}deg)` }}
            >
              <Island move={move} />
              <div className="hidden sm:block absolute left-0 top-1/4 rounded-2xl border border-line bg-card px-4 py-3 text-xs shadow-xl transition hover:scale-110 hover:border-brand">
                Form score <b className="font-display ml-3 text-2xl">{MOVES[move].score}</b>
                <span className="mt-1 block h-1.5 w-28 rounded-full bg-brand" />
              </div>
              <div className="hidden sm:block absolute bottom-6 left-6 rounded-2xl border border-line bg-card px-4 py-3 text-xs shadow-xl transition hover:scale-110 hover:border-brand">
                Reps today <b className="ml-2 text-base">8/10</b>
              </div>
              <div className="hidden sm:block absolute bottom-10 right-0 rounded-2xl border border-line bg-card px-4 py-3 text-xs font-semibold shadow-xl transition hover:scale-110 hover:border-brand">
                ✓ {MOVES[move].tip}
              </div>
            </div>
            <div className="relative z-10 flex justify-center gap-2">
              {(Object.keys(MOVES) as Move[]).map((m) => (
                <button key={m} type="button" aria-pressed={m === move} onClick={() => setMove(m)}
                  className={`rounded-xl border px-4 py-2 text-xs font-semibold transition hover:scale-105 ${m === move ? "border-brand bg-brand text-white" : "border-line bg-card"}`}>
                  {m}
                </button>
              ))}
            </div>
            <button type="button" aria-expanded={facts} onClick={() => setFacts(!facts)} className="absolute right-0 top-0 rounded-full border border-line bg-card px-4 py-2 text-xs font-semibold">
              {facts ? "Close" : "Facts"}
            </button>
            {facts && (
              <p className="fade-up absolute right-0 top-12 max-w-64 rounded-2xl border border-line bg-card p-4 text-sm">
                In a squat, keep your knees tracking over your toes. Knees caving inward is called knee valgus.
              </p>
            )}
          </div>
        </div>
      </div>
      <ScrollMan />
      <PageLeaves />
      <Film />
      <Info />
    </main>
  );
}
