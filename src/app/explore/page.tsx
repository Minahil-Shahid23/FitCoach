"use client";

import PageLeaves from "@/components/PageLeaves";
import { useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { ChartLine, Flame, Home, MessageCircle, Target } from "@/components/icons";
import ThemeToggle from "@/components/ThemeToggle";


// To use your own photo, put it in public/cards/ and add image: "/cards/setup.jpg"
const CARDS: { href: string; title: string; line: string; Icon: typeof Home; image?: string }[] = [
  { href: "/setup", title: "Setup", line: "Pick your exercise and reps", Icon: Home },
  { href: "/workout", title: "Workout", line: "Train with live form feedback", Icon: Flame },
  { href: "/chatbot", title: "Coach", line: "Ask how to fix your form", Icon: MessageCircle },
  { href: "/dashboard", title: "Progress", line: "See your scores over time", Icon: ChartLine },
  { href: "/summary", title: "Summary", line: "Review your last session", Icon: Target },
];

// har page ki chhoti preview
const pill = "rounded-xl border border-line bg-inset px-3 py-2 text-xs";
const PREVIEWS: Record<string, React.ReactNode> = {
  "/setup": ["Squat", "Lunge", "Pull-Up"].map((e, i) => (
    <span key={e} className={`${pill} ${i === 0 ? "!border-brand font-semibold" : ""}`}>{e}</span>
  )),
  "/workout": (
    <span className="mx-auto grid h-28 w-28 place-items-center rounded-full bg-[conic-gradient(var(--brand)_80%,var(--line)_0)]">
      <span className="grid h-24 w-24 place-items-center rounded-full bg-card text-2xl font-bold">8/10</span>
    </span>
  ),
  "/chatbot": (
    <>
      <span className={`${pill} mr-6 text-left`}>Your knee bent inward.</span>
      <span className="ml-6 rounded-xl bg-brand px-3 py-2 text-right text-xs font-semibold text-white">How do I fix it?</span>
    </>
  ),
  "/dashboard": (
    <span className="flex h-28 items-end justify-center gap-2">
      {[40, 55, 50, 70, 80, 95].map((h, i) => (
        <span key={i} className="w-4 rounded-t bg-brand" style={{ height: `${h}%` }} />
      ))}
    </span>
  ),
  "/summary": (
    <>
      <span className="font-display text-5xl font-semibold">81</span>
      <span className="text-xs text-muted">average form score</span>
    </>
  ),
};

// the middle card tilts with the mouse and the light follows it
function tilt(e: React.PointerEvent<HTMLElement>, on: boolean) {
  const el = e.currentTarget, r = el.getBoundingClientRect();
  const x = (e.clientX - r.left) / r.width, y = (e.clientY - r.top) / r.height;
  el.style.setProperty("--rx", on ? `${(0.5 - y) * 14}deg` : "0deg");
  el.style.setProperty("--ry", on ? `${(x - 0.5) * 18}deg` : "0deg");
  el.style.setProperty("--mx", `${x * 100}%`);
  el.style.setProperty("--my", `${y * 100}%`);
}

export default function ExplorePage() {
  const router = useRouter();
  const [leaving, setLeaving] = useState(false);
  const [active, setActive] = useState(1);
  const startX = useRef(0);
  const n = CARDS.length;
  const move = (d: number) => setActive((a) => (a + d + n) % n);

  function open(i: number) {
    if (i !== active) return setActive(i);
    setLeaving(true);
    setTimeout(() => router.push(CARDS[i].href), 500);
  }

  const arrow =
    "absolute top-1/2 z-20 grid h-11 w-11 -translate-y-1/2 place-items-center rounded-full border border-line bg-card text-2xl text-ink hover:bg-inset";

  return (
    <main
      className="leaf-bg group/page fixed inset-0 z-40 overflow-hidden bg-[linear-gradient(160deg,var(--bg-from),var(--bg-to))] text-ink"
      onKeyDown={(e) => {
        if (e.key === "ArrowLeft") move(-1);
        if (e.key === "ArrowRight") move(1);
      }}
      onTouchStart={(e) => (startX.current = e.touches[0].clientX)}
      onTouchEnd={(e) => {
        const d = e.changedTouches[0].clientX - startX.current;
        if (Math.abs(d) > 50) move(d < 0 ? 1 : -1);
      }}
    >
      <PageLeaves />
      

      <ThemeToggle className="absolute right-5 top-5 z-20" />
      <h1 className="font-display absolute left-6 top-6 text-2xl font-semibold">Where to next?</h1>

      <div className="absolute inset-0 [perspective:1200px]">
        {CARDS.map((c, i) => {
          let o = (i - active + n) % n;
          if (o > n / 2) o -= n;
          const on = o === 0;
          return (
            <button
              key={c.href}
              type="button"
              onClick={() => open(i)}
              data-mid={on || undefined}
              onPointerMove={(e) => e.pointerType === "mouse" && tilt(e, on)}
              onPointerLeave={(e) => tilt(e, false)}
              aria-label={on ? `Open ${c.title}` : `Show ${c.title}`}
              className="group absolute left-1/2 top-1/2 flex h-[min(62vh,25rem)] w-[min(62vw,17rem)] flex-col justify-between overflow-hidden rounded-3xl border border-line p-5 text-center shadow-2xl transition-all duration-500 ease-out data-[mid]:border-brand data-[mid]:hover:scale-105 motion-reduce:transition-none"
              style={{
                background: c.image ? `url(${c.image}) center / cover` : "var(--card)",
                zIndex: 10 - Math.abs(o),
                opacity: leaving ? 0 : 1 - Math.abs(o) * 0.2,
                transform: `translate(-50%,-50%) translateX(${o * 88}%) rotateY(${o * -24}deg) rotateX(${on ? "var(--rx, 0deg)" : "0deg"}) rotateY(${on ? "var(--ry, 0deg)" : "0deg"}) scale(${leaving && on ? 1.35 : 1 - Math.abs(o) * 0.14})`,
              }}
            >
              {on && (
                <span aria-hidden className="pointer-events-none absolute inset-0 bg-[radial-gradient(circle_at_var(--mx,50%)_var(--my,0%),color-mix(in_srgb,var(--brand)_35%,transparent),transparent_60%)]" />
              )}
              <span className="relative flex items-center justify-center gap-2 text-brand">
                <c.Icon size={22} />
                <span className="font-display text-2xl font-semibold text-ink">{c.title}</span>
              </span>
              <span className="relative flex flex-col gap-2">{PREVIEWS[c.href]}</span>
              <span className="relative block min-h-20">
                <span className="block text-sm text-muted">{c.line}</span>
                {on && (
                  <span className="mt-3 inline-block rounded-full bg-brand px-5 py-2 text-xs font-semibold text-white transition group-hover:scale-110">
                    Open →
                  </span>
                )}
              </span>
            </button>
          );
        })}
      </div>

      <div className="absolute bottom-14 left-1/2 z-20 flex -translate-x-1/2 gap-2">
        {CARDS.map((c, i) => (
          <button key={c.href} type="button" aria-label={`Show ${c.title}`} onClick={() => setActive(i)}
            className={`h-2 rounded-full transition-all ${i === active ? "w-7 bg-brand" : "w-2 bg-muted/50"}`} />
        ))}
      </div>

      <button type="button" aria-label="Previous" onClick={() => move(-1)} className={`${arrow} left-4`}>‹</button>
      <button type="button" aria-label="Next" onClick={() => move(1)} className={`${arrow} right-4`}>›</button>
      <p className="absolute bottom-6 w-full text-center text-sm text-muted">Click a side card to bring it to the middle</p>
    </main>
  );
}
