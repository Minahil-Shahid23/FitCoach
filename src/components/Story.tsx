"use client";

import { useEffect, useRef, useState } from "react";
import Pic from "@/components/Pic";

const STEPS = [
  { title: "Set up", text: "Pick an exercise and a rep target.", img: "setup" },
  { title: "Train", text: "Move, and see what to fix on each rep.", img: "workout2" },
  { title: "Ask", text: "Ask your coach why it happened.", img: "chat" },
  { title: "Improve", text: "Follow your scores over time.", img: "dashboard" },
];

function Shot({ name, title, className }: { name: string; title: string; className: string }) {
  return <Pic name={name} alt={`FitCoach ${title} screen`} className={`soft-shadow aspect-video w-full rounded-xl border border-line ${className}`} />;
}

export default function Story() {
  const root = useRef<HTMLElement>(null);
  const [active, setActive] = useState(0);

  // the step in the middle of the screen is active
  useEffect(() => {
    const step = new IntersectionObserver(
      (es) => es.forEach((e) => e.isIntersecting && setActive(Number((e.target as HTMLElement).dataset.step))),
      { rootMargin: "-50% 0px -50% 0px" },
    );
    root.current?.querySelectorAll("[data-step]").forEach((n) => step.observe(n));
    return () => step.disconnect();
  }, []);

  return (
    <section ref={root} id="how" className="mx-auto max-w-6xl scroll-mt-20 px-6 py-20">
      <h2 className="font-display text-3xl font-semibold md:text-5xl">Four steps to a better rep.</h2>
      <div className="mt-6 grid gap-10 md:grid-cols-[1fr_2fr]">
        <ol>
          {STEPS.map((s, i) => (
            <li key={s.title} data-step={i} className={`flex flex-col justify-center py-6 transition-opacity md:min-h-[45vh] ${i === active ? "" : "md:opacity-40"}`}>
              <p className="font-display text-2xl text-brand">0{i + 1}</p>
              <h3 className="mt-1 text-2xl font-semibold">{s.title}</h3>
              <p className="mt-2 text-muted">{s.text}</p>
              <div className="mt-4 md:hidden"><Shot name={s.img} title={s.title} className="" /></div>
            </li>
          ))}
        </ol>
        {/* this screenshot stays in place and changes with the step */}
        <div className="sticky top-[24vh] hidden aspect-video self-start md:block">
          {STEPS.map((s, i) => (
            <div key={s.title} aria-hidden={i !== active} className="absolute inset-0 transition-all duration-500" style={{ opacity: i === active ? 1 : 0, scale: i === active ? "1" : "0.95" }}>
              <Shot name={s.img} title={s.title} className="" />
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}
