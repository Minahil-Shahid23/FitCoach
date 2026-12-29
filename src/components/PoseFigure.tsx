import { BONES, JointName, Pose, STANDING } from "@/lib/poses";

type Props = {
  pose?: Pose;
  /** colour of the bones */
  line?: string;
  /** joint fill / outline */
  joint?: string;
  jointStroke?: string;
  /** joint to draw in the warning colour (error localisation) */
  highlight?: JointName | null;
  className?: string;
  /** fill the torso with a faint tint */
  torsoFill?: string;
};

export default function PoseFigure({
  pose = STANDING,
  line = "#f6efe0",
  joint = "#43c28f",
  jointStroke = "#0f3b2b",
  highlight = null,
  className,
  torsoFill,
}: Props) {
  const p = pose;
  const joints = Object.keys(p) as JointName[];
  const headY = p.neck[1] - 38;

  return (
    <svg
      viewBox="0 0 200 400"
      className={className}
      role="img"
      aria-label="Body pose skeleton"
    >
      {torsoFill && (
        <polygon
          points={[p.shoulderL, p.shoulderR, p.hipR, p.hipL]
            .map((q) => q.join(","))
            .join(" ")}
          fill={torsoFill}
        />
      )}

      <circle
        cx={p.neck[0]}
        cy={headY}
        r={22}
        fill="none"
        stroke={line}
        strokeWidth={4}
      />
      <line
        x1={p.neck[0]}
        y1={headY + 22}
        x2={p.neck[0]}
        y2={p.neck[1]}
        stroke={line}
        strokeWidth={4}
        strokeLinecap="round"
      />

      {BONES.map(([a, b]) => (
        <line
          key={`${a}-${b}`}
          x1={p[a][0]}
          y1={p[a][1]}
          x2={p[b][0]}
          y2={p[b][1]}
          stroke={line}
          strokeWidth={4}
          strokeLinecap="round"
        />
      ))}

      {joints.map((j) => {
        const flagged = highlight === j;
        return (
          <circle
            key={j}
            cx={p[j][0]}
            cy={p[j][1]}
            r={flagged ? 9 : 6}
            fill={flagged ? "#f08a3c" : joint}
            stroke={flagged ? "#fff3e6" : jointStroke}
            strokeWidth={2.5}
          />
        );
      })}
    </svg>
  );
}
