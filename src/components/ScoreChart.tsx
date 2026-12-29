type Point = { label: string; score: number };

const W = 1000;
const H = 230;
const PAD = { l: 36, r: 16, t: 24, b: 28 };
const Y_MIN = 60;
const Y_MAX = 100;

function smoothPath(pts: [number, number][]) {
  if (pts.length < 2) return "";
  let d = `M ${pts[0][0]} ${pts[0][1]}`;
  for (let i = 0; i < pts.length - 1; i++) {
    const p0 = pts[i - 1] ?? pts[i];
    const p1 = pts[i];
    const p2 = pts[i + 1];
    const p3 = pts[i + 2] ?? p2;
    const c1x = p1[0] + (p2[0] - p0[0]) / 6;
    const c1y = p1[1] + (p2[1] - p0[1]) / 6;
    const c2x = p2[0] - (p3[0] - p1[0]) / 6;
    const c2y = p2[1] - (p3[1] - p1[1]) / 6;
    d += ` C ${c1x.toFixed(1)} ${c1y.toFixed(1)}, ${c2x.toFixed(1)} ${c2y.toFixed(1)}, ${p2[0].toFixed(1)} ${p2[1].toFixed(1)}`;
  }
  return d;
}

export default function ScoreChart({ data }: { data: Point[] }) {
  const innerW = W - PAD.l - PAD.r;
  const innerH = H - PAD.t - PAD.b;
  const x = (i: number) => PAD.l + (i / (data.length - 1)) * innerW;
  const y = (v: number) => PAD.t + (1 - (v - Y_MIN) / (Y_MAX - Y_MIN)) * innerH;

  const pts = data.map((d, i) => [x(i), y(d.score)] as [number, number]);
  const line = smoothPath(pts);
  const area = `${line} L ${pts[pts.length - 1][0]} ${PAD.t + innerH} L ${pts[0][0]} ${PAD.t + innerH} Z`;
  const last = pts[pts.length - 1];
  const lastScore = data[data.length - 1].score;

  return (
    <svg
      viewBox={`0 0 ${W} ${H}`}
      className="h-auto w-full"
      role="img"
      aria-label={`Form score trend over the last ${data.length} sessions, ending at ${lastScore}`}
    >
      <defs>
        <linearGradient id="area" x1="0" x2="0" y1="0" y2="1">
          <stop offset="0%" stopColor="var(--brand)" stopOpacity="0.28" />
          <stop offset="100%" stopColor="var(--brand)" stopOpacity="0" />
        </linearGradient>
      </defs>

      {[60, 70, 80, 90, 100].map((v) => (
        <g key={v}>
          <line
            x1={PAD.l}
            x2={W - PAD.r}
            y1={y(v)}
            y2={y(v)}
            stroke="var(--line)"
            strokeDasharray="3 4"
          />
          <text x={PAD.l - 8} y={y(v) + 3} textAnchor="end" fontSize="11" fill="var(--muted)">
            {v}
          </text>
        </g>
      ))}

      <path d={area} fill="url(#area)" />
      <path d={line} fill="none" stroke="var(--brand)" strokeWidth="3" strokeLinecap="round" />

      {data.map((d, i) =>
        d.label ? (
          <text key={i} x={x(i)} y={H - 8} textAnchor={i === data.length - 1 ? "end" : i === 0 ? "start" : "middle"} fontSize="11" fill="var(--muted)">
            {d.label}
          </text>
        ) : null,
      )}

      {/* latest point */}
      <line x1={last[0]} x2={last[0]} y1={last[1]} y2={PAD.t + innerH} stroke="var(--accent)" strokeDasharray="3 3" />
      <circle cx={last[0]} cy={last[1]} r="5" fill="var(--accent)" stroke="var(--card)" strokeWidth="2" />
      <g transform={`translate(${last[0] - 18} ${last[1] - 32})`}>
        <rect width="36" height="22" rx="11" fill="var(--dark)" />
        <text x="18" y="15" textAnchor="middle" fontSize="12" fontWeight="600" fill="#fff">
          {lastScore}
        </text>
      </g>
    </svg>
  );
}
