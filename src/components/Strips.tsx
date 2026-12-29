// two sliding strips moving in opposite directions. They pause on hover
const ROWS = [
  ["Squat", "Lunge", "Pull-Up", "Live form feedback", "Rep counting", "Coach chat"],
  ["Knees track over your toes", "Chest stays up", "Front knee over the ankle", "Start from a full hang", "Lower with control"],
];

export default function Strips() {
  return (
    <div className="space-y-3 overflow-hidden [mask-image:linear-gradient(90deg,transparent,#000_15%,#000_85%,transparent)] border-y border-line py-6">
      {ROWS.map((row, r) => (
        <div key={r} className="marquee flex w-max gap-10 hover:[animation-play-state:paused]" style={{ animationDirection: r ? "reverse" : "normal", animationDuration: r ? "34s" : "26s" }}>
          {[0, 1].map((k) => (
            <ul key={k} aria-hidden={k === 1} className="flex gap-10">
              {row.map((w) => (
                <li key={w} className={`whitespace-nowrap ${r ? "rounded-full border border-line bg-card px-5 py-2 text-sm" : "font-display text-4xl font-semibold text-brand/70 md:text-6xl"}`}>{w}</li>
              ))}
            </ul>
          ))}
        </div>
      ))}
    </div>
  );
}
