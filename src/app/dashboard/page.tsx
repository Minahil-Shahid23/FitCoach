import Link from "next/link";
import {
  Activity,
  Dumbbell,
  Flame,
  Footprints,
  Layers,
  PersonStanding,
  Target,
  TriangleAlert,
} from "@/components/icons";
import ScoreChart from "@/components/ScoreChart";
import {
  COMMON_MISTAKE,
  EXERCISES,
  SCORE_TREND,
  SESSIONS,
  STATS,
  USER,
} from "@/lib/data";

const ICONS = { squat: PersonStanding, lunge: Footprints, pullup: Dumbbell } as const;

export default function DashboardPage() {
  return (
    <main className="w-full px-5 py-6 lg:px-10">
      {/* greeting */}
      <div className="flex items-center justify-between gap-4">
        <div className="flex items-center gap-4">
          <span className="grid h-12 w-12 place-items-center rounded-2xl bg-brand text-lg font-semibold text-white">
            {USER.name[0]}
          </span>
          <div>
            <h1 className="text-2xl font-semibold">Hey, {USER.name}</h1>
            <p className="text-xs text-muted">Your form is getting better. Keep it going.</p>
          </div>
        </div>
        <p className="flex shrink-0 items-center gap-2 rounded-full bg-card px-4 py-2 text-xs font-medium shadow-sm">
          <Flame size={14} className="text-accent" /> {USER.streak}-day streak
        </p>
      </div>

      {/* stats */}
      <div className="mt-5 grid gap-4 sm:grid-cols-3">
        <StatCard icon={<Layers size={15} />} tint="bg-mint text-mint-ink" label="Sessions" value={STATS.sessions} />
        <StatCard icon={<Target size={15} />} tint="bg-mint text-mint-ink" label="Avg score" value={STATS.avgScore} />
        <StatCard icon={<Activity size={15} />} tint="bg-mint text-mint-ink" label="Total reps" value={STATS.totalReps} />
      </div>

      {/* chart + mistake */}
      <div className="mt-4 grid gap-4 lg:grid-cols-[minmax(0,2.3fr)_minmax(0,1fr)]">
        <section className="soft-shadow rounded-2xl bg-card p-5">
          <div className="mb-2 flex items-center justify-between">
            <h2 className="text-sm font-semibold">Form score trend</h2>
            <span className="rounded-full bg-mint px-3 py-1 text-[10px] font-medium text-mint-ink">
              Last 10 sessions
            </span>
          </div>
          <ScoreChart data={SCORE_TREND} />
        </section>

        <section className="soft-shadow flex flex-col rounded-2xl bg-peach p-6 text-[#7a3a0e] dark:text-[#f6c59b]">
          <p className="inline-flex w-fit items-center gap-1.5 rounded-full bg-white/60 px-3 py-1 text-[10px] font-medium">
            <TriangleAlert size={11} /> Common mistake
          </p>
          <h2 className="mt-6 text-2xl font-semibold leading-tight">{COMMON_MISTAKE.title}</h2>
          <p className="mt-3 text-sm leading-relaxed">
            {COMMON_MISTAKE.count} occurrences, mostly in squats. {COMMON_MISTAKE.tip}
          </p>
        </section>
      </div>

      {/* history */}
      <section className="soft-shadow mt-4 rounded-2xl bg-card p-5">
        <div className="flex items-center justify-between">
          <h2 className="text-sm font-semibold">Session history</h2>
          <Link href="/summary" className="text-xs font-medium text-brand">Latest summary →</Link>
        </div>
        <ul className="mt-3 grid gap-3 md:grid-cols-2 xl:grid-cols-4">
          {SESSIONS.map((s, i) => {
            const ex = EXERCISES.find((e) => e.id === s.exercise)!;
            const Icon = ICONS[s.exercise];
            return (
              <li key={i}>
                <Link
                  href="/summary"
                  className="flex items-center gap-3 rounded-xl bg-inset px-4 py-3 transition hover:ring-2 hover:ring-brand/30"
                >
                  <span className={`grid h-9 w-9 place-items-center rounded-full ${ex.tint}`}>
                    <Icon size={16} />
                  </span>
                  <div className="flex-1">
                    <p className="text-sm font-semibold">{ex.name}</p>
                    <p className="text-[11px] text-muted">{s.date}</p>
                  </div>
                  <div className="text-right">
                    <p className="text-base font-semibold">{s.score}</p>
                    <p className="text-[11px] text-muted">{s.reps} reps</p>
                  </div>
                </Link>
              </li>
            );
          })}
        </ul>
      </section>
    </main>
  );
}

function StatCard({
  icon,
  tint,
  label,
  value,
}: {
  icon: React.ReactNode;
  tint: string;
  label: string;
  value: number;
}) {
  return (
    <div className="soft-shadow rounded-2xl bg-card px-5 py-4">
      <p className="flex items-center gap-2 text-xs text-muted">
        <span className={`grid h-7 w-7 place-items-center rounded-lg ${tint}`}>{icon}</span>
        {label}
      </p>
      <p className="mt-1 text-3xl font-semibold">{value}</p>
    </div>
  );
}
