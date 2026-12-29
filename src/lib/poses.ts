// Simple front-view stick-figure poses used for the simulated camera preview.
// Coordinates are in a 200 x 400 viewBox.

export type JointName =
  | "neck"
  | "shoulderL"
  | "shoulderR"
  | "elbowL"
  | "elbowR"
  | "wristL"
  | "wristR"
  | "hipL"
  | "hipR"
  | "kneeL"
  | "kneeR"
  | "ankleL"
  | "ankleR";

export type Pose = Record<JointName, [number, number]>;

export const STANDING: Pose = {
  neck: [100, 76],
  shoulderL: [70, 90],
  shoulderR: [130, 90],
  elbowL: [56, 132],
  elbowR: [144, 132],
  wristL: [50, 174],
  wristR: [150, 174],
  hipL: [86, 175],
  hipR: [114, 175],
  kneeL: [84, 262],
  kneeR: [116, 262],
  ankleL: [82, 350],
  ankleR: [118, 350],
};

const SQUAT_BOTTOM: Pose = {
  neck: [100, 128],
  shoulderL: [70, 142],
  shoulderR: [130, 142],
  elbowL: [66, 168],
  elbowR: [134, 168],
  wristL: [84, 150],
  wristR: [116, 150],
  hipL: [84, 232],
  hipR: [116, 232],
  kneeL: [66, 282],
  kneeR: [134, 282],
  ankleL: [80, 350],
  ankleR: [120, 350],
};

const LUNGE_BOTTOM: Pose = {
  neck: [100, 120],
  shoulderL: [70, 134],
  shoulderR: [130, 134],
  elbowL: [58, 176],
  elbowR: [142, 176],
  wristL: [52, 216],
  wristR: [148, 216],
  hipL: [86, 222],
  hipR: [114, 222],
  kneeL: [74, 276],
  kneeR: [134, 296],
  ankleL: [74, 350],
  ankleR: [150, 350],
};

const HANG: Pose = {
  neck: [100, 96],
  shoulderL: [70, 110],
  shoulderR: [130, 110],
  elbowL: [64, 66],
  elbowR: [136, 66],
  wristL: [64, 22],
  wristR: [136, 22],
  hipL: [86, 195],
  hipR: [114, 195],
  kneeL: [86, 280],
  kneeR: [114, 280],
  ankleL: [86, 360],
  ankleR: [114, 360],
};

const PULLED: Pose = {
  neck: [100, 62],
  shoulderL: [70, 76],
  shoulderR: [130, 76],
  elbowL: [52, 66],
  elbowR: [148, 66],
  wristL: [64, 22],
  wristR: [136, 22],
  hipL: [86, 161],
  hipR: [114, 161],
  kneeL: [86, 246],
  kneeR: [114, 246],
  ankleL: [86, 326],
  ankleR: [114, 326],
};

export function posePair(exercise: string): [Pose, Pose] {
  if (exercise === "lunge") return [STANDING, LUNGE_BOTTOM];
  if (exercise === "pullup") return [HANG, PULLED];
  return [STANDING, SQUAT_BOTTOM];
}

export function lerpPose(a: Pose, b: Pose, t: number): Pose {
  const out = {} as Pose;
  (Object.keys(a) as JointName[]).forEach((k) => {
    out[k] = [a[k][0] + (b[k][0] - a[k][0]) * t, a[k][1] + (b[k][1] - a[k][1]) * t];
  });
  return out;
}

export const BONES: [JointName, JointName][] = [
  ["shoulderL", "shoulderR"],
  ["shoulderL", "elbowL"],
  ["elbowL", "wristL"],
  ["shoulderR", "elbowR"],
  ["elbowR", "wristR"],
  ["shoulderL", "hipL"],
  ["shoulderR", "hipR"],
  ["hipL", "hipR"],
  ["hipL", "kneeL"],
  ["kneeL", "ankleL"],
  ["hipR", "kneeR"],
  ["kneeR", "ankleR"],
];
