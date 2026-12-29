import Link from "next/link";
import { MessageCircle, Plus } from "@/components/icons";
import { SESSION_SUMMARY as S } from "@/lib/data";

const avg = Math.round(S.scores.reduce((a, b) => a + b, 0) / S.scores.length);
const PLOT = 190; // px height that represents a score of 100

function barColor(score: number) {
  if (score >= 85) return "bg-[#1d6e4f]";
  if (score >= 75) return "bg-[#5f9f85]";
  return "bg-[#a9c9b9]";
}

function rating(score: number) {
  if (score >= 90) return "Excellent";
  if (score >= 85) return "Good";
  if (score >= 65) return "Fair";
  return "Needs work";
}

export default function SummaryPage() {
  const repsWithCorrections = new Set(S.corrections.map((c) => c.rep)).size;

  return (
    <main className="w-full px-5 py-6 lg:px-10">
      {/* title row */}
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-3xl font-semibold">Session Summary</h1>
          <p className="mt-1 flex items-center gap-3 text-xs text-muted">
            {S.exercise} · {S.reps} repetitions
            <span className="inline-flex items-center gap-1.5 rounded-full bg-mint px-3 py-1 text-[10px] font-medium text-mint-ink">
              <span className="h-1.5 w-1.5 rounded-full bg-brand" /> Session saved
            </span>
          </p>
        </div>
        <div className="flex items-center gap-3">
          <Link
            href="/chatbot"
            className="flex items-center gap-2 rounded-full border border-line bg-card px-5 py-2.5 text-xs font-medium hover:bg-inset"
          >
            <MessageCircle size={14} /> Ask Chatbot
          </Link>
          <Link
            href="/setup"
            className="flex items-center gap-2 rounded-full bg-brand px-5 py-2.5 text-xs font-medium text-white hover:opacity-90"
          >
            <Plus size={14} /> Start New Session
          </Link>
        </div>
      </div>

      <div className="mt-6 grid gap-5 lg:grid-cols-[minmax(0,1.9fr)_minmax(0,1fr)]">
        {/* left: totals + chart */}
        <section className="soft-shadow rounded-2xl bg-card p-6">
          <div className="grid gap-4 sm:grid-cols-3 sm:gap-0 sm:divide-x sm:divide-line">
            <Stat label="Exercise" value={S.exercise} />
            <Stat label="Repetitions" value={String(S.reps)} />
            <div className="sm:px-6">
              <p className="text-[10px] font-medium uppercase tracking-wider text-muted">Average score</p>
              <p className="mt-2 flex items-center gap-3 text-3xl font-semibold">
                {avg}
                <span className="text-sm font-normal text-muted">/ 100</span>
                <span className="rounded-full bg-peach px-2.5 py-0.5 text-[10px] font-medium text-[#9a4b14]">
                  {rating(avg)}
                </span>
              </p>
            </div>
          </div>

          <div className="mt-6 flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-sm font-semibold">Score per repetition</h2>
            <ul className="flex flex-wrap items-center gap-4 text-[10px] text-muted">
              <Legend swatch="bg-[#1d6e4f]" label="85+" />
              <Legend swatch="bg-[#5f9f85]" label="75–84" />
              <Legend swatch="bg-[#a9c9b9]" label="Below 75" />
              <Legend swatch="bg-ink h-1.5 w-1.5 rounded-full" label="Correction issued" />
            </ul>
          </div>

          {/* bar chart */}
          <div className="relative mt-4">
            <div className="relative flex items-end gap-3" style={{ height: PLOT + 28 }}>
              {/* target line */}
              <div
                className="pointer-events-none absolute inset-x-0 border-t border-dashed border-ink/30"
                style={{ bottom: (S.target / 100) * PLOT }}
              >
                <span className="absolute -top-5 right-0 text-[10px] text-muted">Target {S.target}</span>
              </div>
              {S.scores.map((score, i) => (
                <div key={i} className="flex flex-1 flex-col items-center justify-end">
                  <span className="mb-1 text-[11px] font-medium">{score}</span>
                  <div
                    className={`w-full max-w-16 rounded-t-lg ${barColor(score)}`}
                    style={{ height: (score / 100) * PLOT }}
                  />
                </div>
              ))}
            </div>
            <div className="mt-2 flex gap-3">
              {S.scores.map((_, i) => (
                <div key={i} className="flex flex-1 flex-col items-center gap-1 text-[11px] text-muted">
                  {i + 1}
                  <span className="flex h-2 gap-0.5">
                    {S.corrections
                      .filter((c) => c.rep === i + 1)
                      .map((_, k) => (
                        <span key={k} className="h-1.5 w-1.5 rounded-full bg-ink" />
                      ))}
                  </span>
                </div>
              ))}
            </div>
            <p className="mt-1 text-center text-[10px] text-muted">Repetition</p>
          </div>
        </section>

        {/* right: corrections */}
        <section className="soft-shadow flex flex-col rounded-2xl bg-card p-6">
          <div className="flex items-center justify-between">
            <h2 className="text-base font-semibold">Corrections issued</h2>
            <span className="text-[11px] text-muted">
              {S.corrections.length} across {repsWithCorrections} reps
            </span>
          </div>

          <ul className="mt-3 divide-y divide-line">
            {S.corrections.map((c, i) => (
              <li key={i} className="flex items-center gap-4 py-3">
                <span className="w-12 shrink-0 text-xs text-muted">Rep {c.rep}</span>
                <div className="flex-1">
                  <p className="text-sm font-semibold">{c.joint}</p>
                  <p className="text-xs text-muted">{c.cue}</p>
                </div>
                <span className="rounded-full bg-inset px-3 py-1 text-[10px] font-medium">{c.phase}</span>
              </li>
            ))}
          </ul>

          <div className="mt-auto rounded-2xl bg-mint p-4 text-mint-ink">
            <p className="text-[10px] font-semibold uppercase tracking-wider text-brand">Focus next session</p>
            <p className="mt-1.5 text-xs leading-relaxed">
              <span className="font-semibold">{S.focusTitle}</span> {S.focusText}
            </p>
          </div>
        </section>
      </div>
    </main>
  );
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div className="sm:px-6 sm:first:pl-0">
      <p className="text-[10px] font-medium uppercase tracking-wider text-muted">{label}</p>
      <p className="mt-2 text-3xl font-semibold leading-tight">{value}</p>
    </div>
  );
}

function Legend({ swatch, label }: { swatch: string; label: string }) {
  const sized = swatch.includes("h-1.5") ? swatch : `${swatch} h-2.5 w-2.5 rounded-sm`;
  return (
    <li className="flex items-center gap-1.5">
      <span className={`inline-block ${sized}`} />
      {label}
    </li>
  );
}
