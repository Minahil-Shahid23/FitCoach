"use client";

import { useEffect, useRef } from "react";
import Link from "next/link";
import Story from "@/components/Story";
import FxTitle from "@/components/FxTitle";

const card = "reveal rounded-2xl border border-line bg-card p-6";

const EXERCISES = [
  ["Squat", "Knees track over your toes, chest stays up and you reach a comfortable depth."],
  ["Lunge", "Front knee stays over the ankle and your upper body stays upright."],
  ["Pull-Up", "Start from a full hang, pull your elbows down and lower with control."],
];

const FAQ = [
  ["What do I need?", "A computer or phone with a camera, a browser and enough space to show your whole body."],
  ["Which exercises are supported?", "Squat, Lunge and Pull-Up."],
  ["Is my video uploaded?", "Video stays on your device and is never uploaded."],
  ["Is this medical advice?", "No. FitCoach is a training aid. Stop if you feel pain and speak to a professional."],
];

export default function Info() {
  const root = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const seen = new IntersectionObserver(
      (es) => es.forEach((e) => e.isIntersecting && e.target.classList.add("shown")),
      { threshold: 0.15 },
    );
    root.current?.querySelectorAll(".reveal").forEach((n) => seen.observe(n));
    return () => seen.disconnect();
  }, []);

  const section = "mx-auto max-w-6xl scroll-mt-20 px-6 py-20";

  return (
    <div ref={root}>
      <section id="about" className={section}>
        <FxTitle kicker="About">A form coach that works with your webcam.</FxTitle>
        <p className="reveal max-w-3xl text-muted">
          Training alone makes it hard to know if you are moving correctly. FitCoach is an AI-based fitness trainer that
          watches your movement, gives feedback on your form and helps you understand how to improve.
        </p>
      </section>

      <Story />

      <section id="exercises" className={section}>
        <FxTitle kicker="Exercises">What good form looks like.</FxTitle>
        <div className="grid gap-4 md:grid-cols-3">
          {EXERCISES.map(([t, d]) => (
            <article key={t} className={`${card} !bg-brand text-white`}>
              <h3 className="font-display text-3xl font-semibold">{t}</h3>
              <p className="mt-3 text-sm">{d}</p>
            </article>
          ))}
        </div>
      </section>

      <section id="faq" className={section}>
        <FxTitle kicker="Privacy and FAQ">Questions, answered.</FxTitle>
        <div className="space-y-3">
          {FAQ.map(([q, a]) => (
            <details key={q} className={card}>
              <summary className="cursor-pointer font-semibold">{q}</summary>
              <p className="mt-3 text-sm text-muted">{a}</p>
            </details>
          ))}
        </div>
      </section>

      <footer className="border-t border-line">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-6 px-6 py-10 text-sm">
          <div>
            <p className="font-semibold">FitCoach</p>
            <p className="mt-1 text-xs text-muted">AI-Based Real-Time Fitness Trainer. A final year project.</p>
          </div>
          <nav aria-label="Footer" className="flex flex-wrap gap-5 text-muted">
            {["about", "how", "exercises", "faq"].map((id) => (
              <a key={id} href={`#${id}`} className="capitalize hover:text-ink">{id === "how" ? "How it works" : id}</a>
            ))}
          </nav>
          <Link href="/login" className="rounded-xl bg-brand px-6 py-3 font-semibold text-white">Start Training</Link>
        </div>
      </footer>
    </div>
  );
}
