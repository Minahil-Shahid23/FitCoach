// Mock data used by the prototype screens.
// In FYP-II these will come from the FastAPI backend (see src/lib/api.ts).

export type ExerciseId = "squat" | "lunge" | "pullup";

export const EXERCISES: {
  id: ExerciseId;
  name: string;
  tint: string; // tailwind background for the icon circle
  cue: string; // typical corrective message for the demo
}[] = [
  {
    id: "squat",
    name: "Squat",
    tint: "bg-mint text-mint-ink",
    cue: "Right knee caving inward. Push it out over your toes.",
  },
  {
    id: "lunge",
    name: "Lunge",
    tint: "bg-mint text-mint-ink",
    cue: "Front knee past your toes. Shift your weight back.",
  },
  {
    id: "pullup",
    name: "Pull-Up",
    tint: "bg-mint text-mint-ink",
    cue: "Shoulders shrugging up. Pull them down and back.",
  },
];

export function getExercise(id: string | null | undefined) {
  return EXERCISES.find((e) => e.id === id) ?? EXERCISES[0];
}

export const USER = { name: "Sara", email: "sara@example.com", streak: 11 };

export const STATS = { sessions: 24, avgScore: 81, totalReps: 960 };

export const SCORE_TREND = [
  { label: "Sep 3", score: 70 },
  { label: "", score: 72 },
  { label: "Sep 6", score: 75 },
  { label: "", score: 74 },
  { label: "Sep 11", score: 79 },
  { label: "", score: 82 },
  { label: "Sep 17", score: 81 },
  { label: "", score: 85 },
  { label: "Sep 23", score: 88 },
  { label: "Sep 27", score: 90 },
];

export const COMMON_MISTAKE = {
  title: "Knee caves inward",
  count: 12,
  tip: "Push your knees out over your toes on the way down.",
};

export const SESSIONS: {
  exercise: ExerciseId;
  date: string;
  score: number;
  reps: number;
}[] = [
  { exercise: "squat", date: "Sep 27", score: 86, reps: 10 },
  { exercise: "lunge", date: "Sep 26", score: 84, reps: 12 },
  { exercise: "pullup", date: "Sep 23", score: 79, reps: 8 },
  { exercise: "squat", date: "Sep 21", score: 77, reps: 10 },
];

export const LAST_SESSION = {
  exercise: "Squat",
  reps: 10,
  avgScore: 81,
  flaggedReps: "6 and 9",
  issue: "Right knee moved inward at the bottom of the squat.",
};

export const QUICK_PROMPTS = ["How to fix my form?", "Show my last session"];

/** Very small keyword-based mock of the chatbot. Replace with a real API later. */
export function mockCoachReply(question: string): string {
  const q = question.toLowerCase();
  if (q.includes("valgus") || q.includes("knee")) {
    return "Knee valgus is when your knee caves inward during a squat instead of tracking over your toes. It is often linked to weak glutes or tight ankles, and over time it can strain the knee joint.";
  }
  if (q.includes("fix") || q.includes("form") || q.includes("improve")) {
    return "Try this: 1) Place a light resistance band above your knees and push out against it. 2) Slow the way down to 3 seconds. 3) Keep your weight over the middle of your feet. Re-test and watch your form score.";
  }
  if (q.includes("session") || q.includes("last")) {
    return `Your last session was ${LAST_SESSION.exercise}: ${LAST_SESSION.reps} reps, average form score ${LAST_SESSION.avgScore}. Reps ${LAST_SESSION.flaggedReps} were flagged: ${LAST_SESSION.issue}`;
  }
  if (q.includes("rep") || q.includes("count")) {
    return "Reps are counted automatically from the up and down phases of your joint angles, so you never need to log them manually.";
  }
  return "I can explain the feedback from your session, suggest fixes for your form, or summarise your last workout. Try asking about knee valgus or how to fix your form.";
}

/** Mock result shown on the Session Summary screen (SCR-06). */
export const SESSION_SUMMARY = {
  exercise: "Bodyweight Squat",
  reps: 10,
  target: 85,
  scores: [92, 88, 85, 90, 78, 82, 74, 80, 70, 76],
  corrections: [
    { rep: 5, joint: "Left knee", cue: "Push knee outward", phase: "Descent" },
    { rep: 7, joint: "Lower back", cue: "Keep spine neutral", phase: "Bottom" },
    { rep: 7, joint: "Right hip", cue: "Lower hips further", phase: "Descent" },
    { rep: 9, joint: "Left knee", cue: "Avoid inward collapse", phase: "Ascent" },
    { rep: 10, joint: "Torso", cue: "Keep chest upright", phase: "Ascent" },
  ],
  focusTitle: "Knee tracking.",
  focusText:
    "The left knee accounts for 2 of the 5 corrections, in both the descent and the ascent.",
};
