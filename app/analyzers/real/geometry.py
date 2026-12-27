"""Landmarks to numbers, computed the same way as in the training notebooks."""

import numpy as np

from app.analyzers.schemas import FrameIn

# Size of the UCF101 clips the models were trained on. Live frames are rescaled to it, so that
# angles are distorted by the aspect ratio in the same way as in training.
TRAIN_W = 320
TRAIN_H = 240
VISIBLE_2D = 0.5
VISIBLE_3D = 0.6

SIDES = ("right", "left")
KINDS = ("knee", "hip", "elbow")
# Fixed feature order: right_knee, left_knee, right_hip, left_hip, right_elbow, left_elbow.
ANGLE_NAMES = [f"{side}_{kind}" for kind in KINDS for side in SIDES]

_LEFT = {"shoulder": 11, "elbow": 13, "wrist": 15, "hip": 23, "knee": 25, "ankle": 27}
_PARTS = {
    "knee": ("hip", "knee", "ankle"),
    "hip": ("shoulder", "hip", "knee"),
    "elbow": ("shoulder", "elbow", "wrist"),
}


def landmark_index(side: str, part: str) -> int:
    """MediaPipe index. The right side is one more than the left."""
    return _LEFT[part] + (side == "right")


TRIPLETS = [
    tuple(landmark_index(side, part) for part in _PARTS[kind]) for kind in KINDS for side in SIDES
]


def to_array(frame: FrameIn) -> np.ndarray:
    """(33, 4) array of x, y, z, visibility exactly as the client sent them."""
    return np.array([(p.x, p.y, p.z, p.visibility) for p in frame.landmarks], dtype=float)


def calculate_angle(a, b, c) -> float:
    """Angle at b in degrees. Same formula as the notebook, for 2D or 3D points."""
    ba, bc = np.asarray(a) - np.asarray(b), np.asarray(c) - np.asarray(b)
    cosine = np.dot(ba, bc) / (np.linalg.norm(ba) * np.linalg.norm(bc) + 1e-8)
    return float(np.degrees(np.arccos(np.clip(cosine, -1.0, 1.0))))


def pixels(points: np.ndarray, width: int, height: int) -> np.ndarray:
    """2D positions as they would be in a training-sized frame."""
    return points[:, :2] * (width / TRAIN_W, height / TRAIN_H)


def angles_2d(points: np.ndarray, width: int, height: int) -> np.ndarray:
    """The six angles in ANGLE_NAMES order."""
    xy = pixels(points, width, height)
    return np.array([calculate_angle(xy[a], xy[b], xy[c]) for a, b, c in TRIPLETS])


def visible_joints(points: np.ndarray) -> np.ndarray:
    """For each of the six angles: are all three of its landmarks visible?"""
    return np.array([(points[list(t), 3] >= VISIBLE_2D).all() for t in TRIPLETS])


def usable(visible: np.ndarray, joints: list[str]) -> bool:
    """For every joint kind of the exercise at least one side must be visible.

    Requiring both sides would reject a side view, which is the natural way to film a squat.
    """
    needed = {name.split("_")[-1] for name in joints} & set(KINDS)
    return all(visible[2 * KINDS.index(kind) : 2 * KINDS.index(kind) + 2].any() for kind in needed)


def angles_3d(points: np.ndarray, kind: str) -> np.ndarray:
    """Right and left angle from raw x, y, z. NaN for a side that is not clearly visible."""
    result = []
    for side in SIDES:
        indexes = [landmark_index(side, part) for part in _PARTS[kind]]
        if (points[indexes, 3] >= VISIBLE_3D).all():
            result.append(calculate_angle(*points[indexes, :3]))
        else:
            result.append(np.nan)
    return np.array(result)


def wrist_height(points: np.ndarray, width: int, height: int) -> float:
    """How far the hands are above the shoulders, in torso lengths. NaN if not visible."""
    xy = pixels(points, width, height)
    values = []
    for side in SIDES:
        shoulder, wrist, hip = (landmark_index(side, p) for p in ("shoulder", "wrist", "hip"))
        if (points[[shoulder, wrist, hip], 3] >= VISIBLE_2D).all():
            torso = np.linalg.norm(xy[shoulder] - xy[hip])
            if torso > 0:
                values.append((xy[shoulder][1] - xy[wrist][1]) / torso)
    return float(np.mean(values)) if values else np.nan
