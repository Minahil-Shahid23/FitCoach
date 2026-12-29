"use client";

import { useState } from "react";

const PETALS = ["#f4b8c4", "#fff1d6", "#a8e6c8", "#cdb8f4"];

export function Flower({ size, color, delay = 0 }: { size: number; color: string; delay?: number }) {
  return (
    <svg width={size} height={size * 1.9} viewBox="0 0 100 190" aria-hidden className="sway overflow-visible" style={{ animationDelay: `${delay}s` }}>
      <path className="grow" pathLength={1} d="M50 190C42 150 60 110 50 55" fill="none" stroke="#2f8a62" strokeWidth="4" strokeLinecap="round" style={{ animationDelay: `${delay}s` }} />
      <g className="bloom" style={{ animationDelay: `${delay + 0.6}s`, transformOrigin: "50px 130px" }}>
        <path d="M50 135C20 135 8 115 6 100 34 98 50 112 50 135Z" fill="#35a679" />
        <path d="M51 120C74 122 90 104 94 88 68 86 52 98 51 120Z" fill="#1f7a57" />
      </g>
      <g className="bloom" style={{ animationDelay: `${delay + 1.1}s`, transformOrigin: "50px 50px" }}>
        {[0, 60, 120, 180, 240, 300].map((r) => (
          <path key={r} d="M50 50C28 36 30 4 50 2 70 4 72 36 50 50Z" fill={color} opacity="0.92" transform={`rotate(${r} 50 50)`} />
        ))}
        <circle cx="50" cy="50" r="11" fill="#f2c14e" />
      </g>
    </svg>
  );
}

/** Flower bed at the bottom of the screen, falling leaves, and new flowers on click. */
export default function Garden() {
  const [planted, setPlanted] = useState<{ x: number; id: number }[]>([]);
  const bed = [[1, 80, 0], [7, 52, 0.5], [13, 38, 0.9], [83, 44, 0.7], [89, 62, 0.3], [95, 86, 0.1]];

  return (
    <>
      <div aria-hidden className="pointer-events-none fixed inset-0 z-0 overflow-hidden">
        {Array.from({ length: 14 }, (_, i) => (
          <span key={i} className="fall absolute -top-6 h-4 w-3 rounded-[100%_0]"
            style={{ left: `${(i * 37) % 100}%`, background: i % 3 ? "#35a679" : PETALS[i % 4], animationDelay: `${-i * 1.7}s`, animationDuration: `${11 + (i % 5) * 2}s` }} />
        ))}
      </div>
      <div aria-hidden className="pointer-events-none fixed inset-x-0 bottom-0 z-10 h-0">
        {bed.map(([x, size, delay], i) => (
          <span key={x} className="absolute bottom-[-12px] -translate-x-1/2" style={{ left: `${x + 2}%` }}>
            <Flower size={size} color={PETALS[i % 4]} delay={delay} />
          </span>
        ))}
        {planted.map((f, i) => (
          <span key={f.id} className="absolute bottom-[-12px] -translate-x-1/2" style={{ left: f.x }}>
            <Flower size={46 + (f.id % 30)} color={PETALS[i % 4]} />
          </span>
        ))}
      </div>
      <button type="button" onClick={() => setPlanted((p) => [...p.slice(-11), { x: 60 + Math.random() * (window.innerWidth - 120), id: Date.now() }])}
        className="fixed bottom-4 right-4 z-20 rounded-full border border-line bg-card px-4 py-2 text-xs font-semibold shadow-lg transition hover:scale-105">
        🌸 Plant a rep
      </button>
    </>
  );
}
