"""Run a video file through MediaPipe and the real analyzer.

    pip install -e ".[ml,video]"
    python -m scripts.replay_video workout.mp4 squat

The pose model is downloaded once to MODELS_DIR. Frames are read, turned into landmarks and
dropped: nothing is written to disk.
"""

import argparse
import urllib.request
from pathlib import Path

from app.analyzers.real import create_real_analyzer
from app.analyzers.schemas import FrameIn
from app.core.config import get_settings
from scripts.replay_landmarks import config_for

MODEL_URL = (
    "https://storage.googleapis.com/mediapipe-models/pose_landmarker/"
    "pose_landmarker_lite/float16/latest/pose_landmarker_lite.task"
)


def pose_model() -> Path:
    path = Path(get_settings().MODELS_DIR) / "pose_landmarker_lite.task"
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        partial = path.with_suffix(".part")
        urllib.request.urlretrieve(MODEL_URL, partial)
        partial.rename(path)
    return path


def mediapipe_detector():
    """A function (rgb picture, timestamp) -> 33 landmarks or None."""
    import mediapipe as mp
    from mediapipe.tasks.python import BaseOptions, vision

    landmarker = vision.PoseLandmarker.create_from_options(
        vision.PoseLandmarkerOptions(
            base_options=BaseOptions(model_asset_path=str(pose_model())),
            running_mode=vision.RunningMode.VIDEO,
        )
    )

    def detect(rgb, timestamp_ms: int):
        image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
        found = landmarker.detect_for_video(image, timestamp_ms).pose_landmarks
        return found[0] if found else None

    return detect


def frames(video: Path, detect):
    """One FrameIn for every picture in which a person was found."""
    import cv2

    capture = cv2.VideoCapture(str(video))
    if not capture.isOpened():
        raise SystemExit(f"Cannot open {video}")
    fps = capture.get(cv2.CAP_PROP_FPS) or 25
    index = 0
    while True:
        ok, picture = capture.read()
        if not ok:
            break
        timestamp_ms = round(index * 1000 / fps)
        landmarks = detect(cv2.cvtColor(picture, cv2.COLOR_BGR2RGB), timestamp_ms)
        if landmarks:
            height, width = picture.shape[:2]
            yield FrameIn(
                frame_index=index,
                timestamp_ms=timestamp_ms,
                frame_width=width,
                frame_height=height,
                landmarks=[
                    {"x": p.x, "y": p.y, "z": p.z, "visibility": p.visibility} for p in landmarks
                ],
            )
        index += 1
    capture.release()


def replay(video: Path, slug: str, detect) -> list:
    analyzer = create_real_analyzer()
    analyzer.start(config_for(slug))
    reps = []
    for frame in frames(video, detect):
        if rep := analyzer.process_frame(frame).rep_event:
            reps.append(rep)
            cues = "; ".join(c.message for c in rep.cues) or "no cue"
            print(f"rep {rep.rep_number}: score {rep.quality_score}  {cues}")
    print(f"{len(reps)} repetitions")
    return reps


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("video", type=Path)
    parser.add_argument("exercise")
    args = parser.parse_args()
    replay(args.video, args.exercise, mediapipe_detector())


if __name__ == "__main__":
    main()
