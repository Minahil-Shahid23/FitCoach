"use client";

import { useRef } from "react";

// each letter lifts, rotates and grows as the cursor gets close
function letters(text: string) {
  return text.split(" ").map((word, w) => (
    <span key={w}>
      <span className="inline-block whitespace-nowrap">
        {[...word].map((c, i) => (
          <span key={i} data-l className="letter inline-block" style={{ animationDelay: `${w * 0.15 + i * 0.05}s` }}>
            {c}
          </span>
        ))}
      </span>{" "}
    </span>
  ));
}

export default function LeafTitle() {
  const ref = useRef<HTMLHeadingElement>(null);

  function move(x: number, y: number) {
    ref.current?.querySelectorAll<HTMLElement>("[data-l]").forEach((el) => {
      const r = el.getBoundingClientRect();
      const dx = r.x + r.width / 2 - x;
      const k = Math.max(0, 1 - Math.hypot(dx, r.y + r.height / 2 - y) / 130);
      el.style.translate = `0 ${-22 * k}px`;
      el.style.rotate = `${(dx / 130) * 25 * k}deg`;
      el.style.scale = `${1 + 0.25 * k}`;
    });
  }

  return (
    <div className="relative mt-4" onPointerMove={(e) => move(e.clientX, e.clientY)} onPointerLeave={() => move(-999, -999)}>
      <h1 ref={ref} aria-label="Train smarter with FitCoach." className="font-display relative text-5xl lg:text-6xl">
        <span aria-hidden>
          {letters("Train smarter with")}
          <em className="block font-semibold text-brand">{letters("FitCoach.")}</em>
        </span>
      </h1>
    </div>
  );
}
