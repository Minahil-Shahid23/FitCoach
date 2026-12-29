"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { Footprints, Dumbbell, Minus, PersonStanding, Play, Plus } from "@/components/icons";
import PoseFigure from "@/components/PoseFigure";
import { EXERCISES, ExerciseId } from "@/lib/data";

const ICONS = {
  squat: PersonStanding,
  lunge: Footprints,
  pullup: Dumbbell,
} as const;

export default function SetupPage() {
  const router = useRouter();
  const [exercise, setExercise] = useState<ExerciseId>("squat");
  const [reps, setReps] = useState(10);

  function start() {
    router.push(`/workout?exercise=${exercise}&reps=${reps}`);
  }

  return (
    <main className="flex min-h-[calc(100vh-3.5rem)] w-full flex-col px-5 py-6 lg:px-10">
      <h1 className="text-3xl font-semibold">Set up your workout</h1>
      <p className="mt-1 text-sm text-muted">
        Choose an exercise, set your reps and step back so your whole body is in
        view.
      </p>

      <div className="mt-5 grid flex-1 gap-5 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.5fr)]">
        <div className="space-y-4">
          {/* exercise picker */}
          <section className="soft-shadow rounded-2xl bg-card p-5">
            <h2 className="mb-3 text-sm font-semibold">Select exercise</h2>
            <div
              role="radiogroup"
              aria-label="Exercise"
              className="grid grid-cols-3 gap-3"
            >
              {EXERCISES.map((ex) => {
                const Icon = ICONS[ex.id];
                const selected = ex.id === exercise;
                return (
                  <button
                    key={ex.id}
                    type="button"
                    role="radio"
                    aria-checked={selected}
                    onClick={() => setExercise(ex.id)}
                    className={`flex flex-col items-center gap-2 rounded-xl px-2 py-4 text-xs transition ${
                      selected
                        ? "bg-card ring-2 ring-brand"
                        : "bg-inset hover:bg-inset/70"
                    }`}
                  >
                    <span
                      className={`grid h-10 w-10 place-items-center rounded-full ${ex.tint}`}
                    >
                      <Icon size={18} />
                    </span>
                    <span className="font-medium">{ex.name}</span>
                  </button>
                );
              })}
            </div>
          </section>

          {/* rep target */}
          <section className="soft-shadow rounded-2xl bg-card p-5">
            <h2 className="mb-3 text-sm font-semibold">Rep target</h2>
            <div className="flex items-center justify-between rounded-xl bg-inset px-3 py-2">
              <button
                type="button"
                aria-label="Fewer reps"
                onClick={() => setReps((r) => Math.max(1, r - 1))}
                className="grid h-9 w-9 place-items-center rounded-full bg-card hover:bg-white/60"
              >
                <Minus size={16} />
              </button>
              <p className="text-2xl font-semibold">
                {reps} <span className="text-xs font-normal text-muted">reps</span>
              </p>
              <button
                type="button"
                aria-label="More reps"
                onClick={() => setReps((r) => Math.min(50, r + 1))}
                className="grid h-9 w-9 place-items-center rounded-full bg-card hover:bg-white/60"
              >
                <Plus size={16} />
              </button>
            </div>
          </section>

          <p className="flex items-center gap-2 rounded-xl bg-mint px-4 py-3 text-xs text-mint-ink">
            <span className="h-2 w-2 rounded-full bg-brand" />
            Step back until your whole body is in view.
          </p>

          <button
            type="button"
            onClick={start}
            className="flex w-full items-center justify-center gap-2 rounded-xl bg-brand py-3.5 text-sm font-medium text-white shadow-lg transition hover:bg-brand-deep"
          >
            <Play size={15} /> Start session
          </button>
        </div>

        {/* camera preview */}
        <section className="cam-surface soft-shadow relative min-h-[420px] overflow-hidden rounded-2xl lg:min-h-[calc(100vh-12rem)]">
          {(["left-4 top-4 border-l-2 border-t-2 rounded-tl-xl", "right-4 top-4 border-r-2 border-t-2 rounded-tr-xl", "bottom-4 left-4 border-b-2 border-l-2 rounded-bl-xl", "bottom-4 right-4 border-b-2 border-r-2 rounded-br-xl"] as const).map((c) => (
            <span
              key={c}
              className={`absolute h-8 w-8 border-white/80 ${c}`}
              aria-hidden
            />
          ))}

          <p className="absolute left-1/2 top-4 -translate-x-1/2 rounded-full bg-white/90 px-3 py-1 text-[11px] font-medium text-[#14231b]">
            Stand head-to-toe inside the outline
          </p>

          <div
            className="absolute inset-x-[22%] bottom-10 top-14 rounded-[50%] border-2 border-dashed border-white/45"
            aria-hidden
          />

          <PoseFigure
            className="absolute inset-x-0 bottom-9 top-14 mx-auto h-[calc(100%-5.5rem)]"
            line="#f4efe2"
            joint="#4fcf9b"
            jointStroke="#2b2b2b"
            torsoFill="rgba(255,255,255,0.08)"
          />

          <p className="absolute bottom-3 left-4 text-[10px] text-white/60">
            Simulated camera preview
          </p>
        </section>
      </div>
    </main>
  );
}
