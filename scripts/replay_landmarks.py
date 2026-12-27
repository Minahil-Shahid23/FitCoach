"""Run a landmark CSV through the real analyzer, without a browser or a camera.

python -m scripts.replay_landmarks path/to/landmarks.csv squat
"""

import argparse
import csv
from pathlib import Path

from app.analyzers.base import ExerciseConfig
from app.analyzers.real import create_real_analyzer
from app.analyzers.real.resampler import STEP_MS
from app.analyzers.schemas import Cue, FrameIn
from app.core.config import get_settings
from scripts.seed_exercises import EXERCISES, build_ml_config, cue_rows, load_references


def frames(path: Path):
    """Notebook format: one row per frame, columns landmark_<i>_x|y|z|visibility."""
    with path.open(newline="") as file:
        for index, row in enumerate(csv.DictReader(file)):
            landmarks = [
                {
                    key: float(row[f"landmark_{i}_{key}"] or 0)
                    for key in ("x", "y", "z", "visibility")
                }
                for i in range(33)
            ]
            yield FrameIn(
                frame_index=index,
                timestamp_ms=index * STEP_MS,
                frame_width=320,
                frame_height=240,
                landmarks=landmarks,
            )


def config_for(slug: str) -> ExerciseConfig:
    """The same config a live connection builds, taken from the catalog instead of the database."""
    spec = next((e for e in EXERCISES if e["slug"] == slug), None)
    if spec is None:
        raise SystemExit(
            f"Unknown exercise. Choose from: {', '.join(e['slug'] for e in EXERCISES)}"
        )
    ml = build_ml_config(spec, load_references(), get_settings().MODELS_DIR)
    cues, measurable = [], {}
    for row in cue_rows(spec):
        cue = Cue(**{k: row[k] for k in ("joint", "phase", "message", "severity")})
        cues.append(cue)
        if row["measurable"]:
            measurable[row["code"]] = cue.model_dump()
    return ExerciseConfig(
        slug=slug,
        name=spec["name"],
        joints=spec["joints"],
        reference_angles=ml["reference"] or {},
        rep_config=spec["rep_config"],
        ml_config=ml | {"measurable_cues": measurable},
        cues=cues,
    )


def replay(path: Path, slug: str) -> list:
    analyzer = create_real_analyzer()
    analyzer.start(config_for(slug))
    reps, phase, exercise = [], None, None
    for frame in frames(path):
        result = analyzer.process_frame(frame)
        if result.exercise != exercise:
            exercise = result.exercise
            print(f"frame {frame.frame_index}: looks like {exercise}")
        if result.phase != phase:
            phase = result.phase
            print(f"frame {frame.frame_index}: {phase}")
        if rep := result.rep_event:
            reps.append(rep)
            cues = "; ".join(c.message for c in rep.cues) or "no cue"
            print(f"rep {rep.rep_number}: score {rep.quality_score}  {cues}")
    print(f"{len(reps)} repetitions")
    return reps


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("csv", type=Path)
    parser.add_argument("exercise")
    args = parser.parse_args()
    replay(args.csv, args.exercise)


if __name__ == "__main__":
    main()
