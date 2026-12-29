"use client";

import { useRouter } from "next/navigation";
import { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Camera, CameraOff, Check, Pause, Play, Square, TriangleAlert } from "@/components/icons";
import PoseFigure from "@/components/PoseFigure";
import { getExercise } from "@/lib/data";
import { lerpPose, posePair } from "@/lib/poses";

const PERIOD_MS = 2600; // one demo rep
const TICK_MS = 40;

type Feedback = { rep: number; ok: boolean; text: string };

export default function WorkoutClient() {
  const router = useRouter();
  const params = useSearchParams();
  const exercise = getExercise(params.get("exercise"));
  const target = Math.min(50, Math.max(1, Number(params.get("reps")) || 10));

  const [elapsed, setElapsed] = useState(0);
  const [reps, setReps] = useState(0);
  const [scores, setScores] = useState<number[]>([]);
  const [feedback, setFeedback] = useState<Feedback>({
    rep: 0,
    ok: true,
    text: "Get ready, session starting…",
  });
  const [paused, setPaused] = useState(false);
  const [done, setDone] = useState(false);

  // optional webcam preview
  const videoRef = useRef<HTMLVideoElement>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const [camOn, setCamOn] = useState(false);
  const [camError, setCamError] = useState("");

  const lastCycle = useRef(0);

  const completeRep = useCallback(
    (n: number) => {
      // DEMO LOGIC: every 4th rep is "flagged". The trained CNN-LSTM + attention
      // model will replace this in FYP-II.
      const flagged = n % 4 === 3;
      const score = flagged ? 66 + ((n * 7) % 9) : 85 + ((n * 5) % 11);
      setScores((s) => [...s, score]);
      setReps(n);
      setFeedback(
        flagged
          ? { rep: n, ok: false, text: exercise.cue }
          : { rep: n, ok: true, text: "clean form" },
      );
      if (n >= target) setDone(true);
    },
    [exercise.cue, target],
  );

  // demo clock
  useEffect(() => {
    if (paused || done) return;
    const id = setInterval(() => {
      setElapsed((prev) => {
        const next = prev + TICK_MS;
        const cycle = Math.floor(next / PERIOD_MS);
        if (cycle > lastCycle.current) {
          lastCycle.current = cycle;
          completeRep(cycle);
        }
        return next;
      });
    }, TICK_MS);
    return () => clearInterval(id);
  }, [paused, done, completeRep]);

  // stop the camera when leaving the page
  useEffect(() => {
    return () => {
      streamRef.current?.getTracks().forEach((t) => t.stop());
    };
  }, []);

  async function toggleCamera() {
    if (camOn) {
      streamRef.current?.getTracks().forEach((t) => t.stop());
      streamRef.current = null;
      setCamOn(false);
      return;
    }
    setCamError("Waiting for camera permission…");
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { width: 1280, height: 720 },
        audio: false,
      });
      streamRef.current = stream;
      setCamOn(true);
      setCamError("");
      requestAnimationFrame(() => {
        if (videoRef.current) videoRef.current.srcObject = stream;
      });
    } catch (err) {
      const name = err instanceof DOMException ? err.name : "";
      setCamError(
        name === "NotAllowedError"
          ? "Camera permission denied. Allow it from the icon in the address bar, then try again."
          : name === "NotFoundError"
            ? "No camera found. Connect a webcam and try again."
            : "The camera could not start. Close other apps that use it and try again.",
      );
    }
  }

  function restart() {
    lastCycle.current = 0;
    setElapsed(0);
    setReps(0);
    setScores([]);
    setDone(false);
    setPaused(false);
    setFeedback({ rep: 0, ok: true, text: "Get ready, session starting…" });
  }

  const [from, to] = posePair(exercise.id);
  const t = (1 - Math.cos(((elapsed % PERIOD_MS) / PERIOD_MS) * 2 * Math.PI)) / 2;
  const pose = lerpPose(from, to, t);

  const currentFlagged = !feedback.ok && !done;
  const score = scores.length ? scores[scores.length - 1] : 0;
  const avg = scores.length
    ? Math.round(scores.reduce((a, b) => a + b, 0) / scores.length)
    : 0;
  const scoreColor =
    score >= 85 ? "bg-[#1f9d6b]" : score >= 70 ? "bg-[#ef8a3c]" : "bg-[#d9503a]";
  const progress = Math.min(1, reps / target);
  const C = 2 * Math.PI * 16;

  return (
    <main className="w-full px-5 py-5 lg:px-10">
      <div className="cam-surface soft-shadow relative h-[calc(100vh-14rem)] min-h-[380px] overflow-hidden rounded-2xl">
        {camOn && (
          <video
            ref={videoRef}
            autoPlay
            playsInline
            muted
            className="absolute inset-0 h-full w-full -scale-x-100 object-cover"
          />
        )}

        {!camOn && (
          <PoseFigure
            pose={pose}
            highlight={currentFlagged && t > 0.6 ? "kneeR" : null}
            className="absolute left-1/2 top-14 h-[calc(100%-8.5rem)] -translate-x-1/2"
            line="#f4efe2"
            joint="#4fcf9b"
            jointStroke="#1b2a22"
            torsoFill="rgba(255,255,255,0.07)"
          />
        )}

        {/* exercise */}
        <div className="absolute left-4 top-4 rounded-2xl bg-card/90 px-4 py-2.5 backdrop-blur">
          <p className="text-[10px] text-muted">Exercise</p>
          <p className="text-sm font-semibold">{exercise.name}</p>
        </div>

        {/* reps */}
        <div className="absolute right-4 top-4 flex items-center gap-3 rounded-2xl bg-card/90 px-4 py-2.5 backdrop-blur">
          <div>
            <p className="text-[10px] text-muted">Reps</p>
            <p className="text-sm font-semibold">
              {reps}
              <span className="text-xs font-normal text-muted">/{target}</span>
            </p>
          </div>
          <svg viewBox="0 0 40 40" className="h-9 w-9 -rotate-90" aria-hidden>
            <circle cx="20" cy="20" r="16" fill="none" stroke="currentColor" strokeOpacity="0.15" strokeWidth="5" />
            <circle
              cx="20"
              cy="20"
              r="16"
              fill="none"
              stroke="var(--brand)"
              strokeWidth="5"
              strokeLinecap="round"
              strokeDasharray={C}
              strokeDashoffset={C * (1 - progress)}
              style={{ transition: "stroke-dashoffset .4s" }}
            />
          </svg>
        </div>

        {/* form score */}
        <div className="absolute bottom-24 left-4 w-40 rounded-2xl bg-card/90 px-4 py-2.5 backdrop-blur sm:bottom-[5.5rem]">
          <div className="flex items-baseline justify-between">
            <p className="text-[10px] text-muted">Form score</p>
            <p className="text-sm font-semibold">{score || "–"}</p>
          </div>
          <div className="mt-2 h-1.5 overflow-hidden rounded-full bg-inset">
            <div
              className={`h-full rounded-full transition-all duration-500 ${scoreColor}`}
              style={{ width: `${score}%` }}
            />
          </div>
        </div>

        {/* camera toggle */}
        <button
          type="button"
          onClick={toggleCamera}
          className="absolute bottom-24 right-4 flex items-center gap-1.5 rounded-full bg-card/90 px-3 py-1.5 text-[11px] font-medium backdrop-blur hover:bg-card sm:bottom-[5.5rem]"
        >
          {camOn ? <CameraOff size={13} /> : <Camera size={13} />}
          {camOn ? "Hide webcam" : "Show webcam"}
        </button>

        {/* feedback bar */}
        <div
          role="status"
          aria-live="polite"
          className={`absolute inset-x-4 bottom-4 flex items-center gap-3 rounded-2xl px-4 py-3 text-sm font-medium text-white transition-colors ${
            feedback.ok ? "bg-[#0e8a5b]" : "bg-[#d9701f]"
          }`}
        >
          <span className="grid h-8 w-8 shrink-0 place-items-center rounded-full bg-white/20">
            {feedback.ok ? <Check size={16} /> : <TriangleAlert size={16} />}
          </span>
          <span>
            {feedback.rep > 0 ? `Rep ${feedback.rep} · ` : ""}
            {feedback.text}
          </span>
        </div>

        <p className="absolute left-1/2 top-4 hidden -translate-x-1/2 text-[10px] text-white/55 sm:block">
          Simulated session · model connects in FYP-II
        </p>

        {/* finished overlay */}
        {done && (
          <div className="absolute inset-0 grid place-items-center bg-black/55 p-4 backdrop-blur-sm">
            <div className="fade-up w-full max-w-xs rounded-2xl bg-card p-6 text-center">
              <p className="text-lg font-semibold">Session complete</p>
              <p className="mt-1 text-xs text-muted">
                {reps} reps · average form score {avg}
              </p>
              <div className="mt-5 flex gap-2">
                <button
                  type="button"
                  onClick={restart}
                  className="flex-1 rounded-xl bg-inset py-2.5 text-sm font-medium"
                >
                  Again
                </button>
                <Link
                  href="/summary"
                  className="flex-1 rounded-xl bg-brand py-2.5 text-sm font-medium text-white"
                >
                  View summary
                </Link>
              </div>
            </div>
          </div>
        )}
      </div>

      {camError && (
        <p role="alert" className="mt-2 text-xs text-[#c4521a]">
          {camError}
        </p>
      )}

      <div className="mt-4 grid grid-cols-[1fr_1.6fr] gap-3">
        <button
          type="button"
          onClick={() => setPaused((p) => !p)}
          aria-label={paused ? "Resume" : "Pause"}
          disabled={done}
          className="flex items-center justify-center gap-2 rounded-2xl bg-card py-3.5 text-sm font-medium shadow disabled:opacity-50"
        >
          {paused ? <Play size={16} /> : <Pause size={16} />}
          {paused ? "Resume" : "Pause"}
        </button>
        <button
          type="button"
          onClick={() => router.push("/summary")}
          aria-label="Stop session"
          className="flex items-center justify-center gap-2 rounded-2xl bg-brand py-3.5 text-sm font-medium text-white shadow"
        >
          <Square size={14} /> Stop
        </button>
      </div>
    </main>
  );
}
