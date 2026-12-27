"""Create or update the exercises, their cues and the achievements (spec section 15).

Safe to run any number of times: rows are matched by slug and cue key, then updated.
Run with:  python -m scripts.seed_exercises
"""

import asyncio
import json
from pathlib import Path

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.db.models.engagement import Achievement
from app.db.models.exercise import CueDef, ExerciseType
from app.db.session import dispose_engine, session_factory
from app.repositories import engagement as engagement_repo
from app.repositories import exercises as repo
from app.services.achievements import DEFINITIONS as ACHIEVEMENTS

REFERENCE_FILE = Path(__file__).parent.parent / "app/analyzers/real/reference_angles.json"
ALL_JOINTS = ["right_knee", "left_knee", "right_hip", "left_hip", "right_elbow", "left_elbow"]
KNEE_HIP = ALL_JOINTS[:4]
ELBOW_HIP = ["right_elbow", "left_elbow", "right_hip", "left_hip"]


def _angle_config(joint: str, bottom: float, top: float, calibrated: bool = False) -> dict:
    return {
        "signal": "angle",
        "primary_joint": joint,
        "bottom_below": bottom,
        "top_above": top,
        "smoothing_window": 5,
        "min_rep_ms": 800,
        "calibrated": calibrated,
    }


def _generic_config() -> dict:
    return {
        "signal": "generic",
        "primary_joint": None,
        "bottom_below": None,
        "top_above": None,
        "smoothing_window": 5,
        "min_rep_ms": 800,
        "calibrated": False,
    }


JACK_CONFIG = {
    "signal": "wrist_above_shoulder",
    "primary_joint": None,
    "bottom_below": -0.35,
    "top_above": 0.15,
    "smoothing_window": 5,
    "min_rep_ms": 500,
    "calibrated": False,
}


def _exercise(
    slug, name, notebook_name, classifier_index, features, joint, mode, met, accuracy, weight,
    difficulty, muscles, description, joints, rep_config, short, excess, extra, uses_3d=False,
):  # fmt: skip
    return {
        "slug": slug,
        "name": name,
        "description": description,
        "target_muscles": muscles,
        "difficulty": difficulty,
        "met_value": met,
        "joints": joints,
        "rep_config": rep_config,
        "ml_config": {
            "classifier_index": classifier_index,
            "form_model_file": f"{notebook_name}_form_model.h5",
            "n_features": features,
            "decisive_joint": joint,
            "decisive_mode": mode,
            "uses_3d": uses_3d,
            "model_test_accuracy": accuracy,
            "model_weight": weight,
        },
        "notebook_name": notebook_name,
        "range_short": short,
        "range_excess": excess,
        # (code, joint, phase, message): problems the current features cannot detect.
        "extra_cues": extra,
    }


EXERCISES = [
    _exercise(
        "squat", "Bodyweight Squat", "BodyWeightSquats", 0, 12, "knee", "min", 5.0, 0.5217, 0.2,
        "beginner", ["quadriceps", "glutes", "hamstrings"],
        "Stand with feet shoulder-width apart, sit back and down, then stand up.",
        KNEE_HIP, _angle_config("knee", 110, 160, calibrated=True),
        "Go deeper: bend your {side} knee more",
        "Ease up, you are going too low on the {side} side",
        [("knee_valgus", "right_knee", "descent", "Right knee is caving inward"),
         ("back_rounding", "back", "bottom", "Keep your chest up, back is rounding")],
    ),
    _exercise(
        "jumping_jack", "Jumping Jack", "JumpingJack", 1, 13, "elbow", "max", 8.0, 0.5556, 0.2,
        "beginner", ["shoulders", "calves", "cardio"],
        "Jump your feet apart while raising your arms overhead, then return.",
        ALL_JOINTS, JACK_CONFIG,
        "Reach higher: straighten your {side} arm more",
        "Ease up, your {side} arm is over-extending",
        [("feet_narrow", "feet", "top", "Jump your feet wider apart"),
         ("hard_landing", "knee", "descent", "Land softly with slightly bent knees")],
    ),
    _exercise(
        "lunge", "Lunge", "Lunges", 2, 12, "knee", "min", 4.0, 0.7692, 0.7,
        "beginner", ["quadriceps", "glutes"],
        "Step forward and lower until the front knee is bent, then push back.",
        KNEE_HIP, _angle_config("knee", 110, 160),
        "Lunge deeper: bend your {side} knee more",
        "Ease up, your {side} knee is bending too far",
        [("knee_past_toes", "knee", "bottom", "Front knee goes past your toes"),
         ("torso_lean", "back", "descent", "Keep your torso upright")],
    ),
    _exercise(
        "pushup", "Push-up", "PushUps", 3, 12, "elbow", "min", 3.8, 0.95, 0.7,
        "intermediate", ["chest", "triceps", "shoulders"],
        "From a plank, lower your chest towards the floor and press back up.",
        ELBOW_HIP, _angle_config("elbow", 100, 150),
        "Lower your chest more: bend your {side} elbow further",
        "Ease up, you are going too low on the {side} side",
        [("elbow_flare", "elbow", "descent", "Elbows are flaring out"),
         ("hip_sag", "hips", "bottom", "Hips are sagging, tighten your core")],
    ),
    _exercise(
        "bench_press", "Bench Press", "BenchPress", None, 13, "elbow", "min", 3.5, 0.6154, 0.5,
        "intermediate", ["chest", "triceps"],
        "Lying on a bench, lower the bar to your chest and press it up.",
        ELBOW_HIP, _angle_config("elbow", 90, 150),
        "Bring the bar lower: bend your {side} elbow more",
        "Stop a little higher, your {side} elbow is bending too far",
        [("elbow_flare", "elbow", "descent", "Elbows are flaring out"),
         ("back_arch", "back", "bottom", "Keep your back flat on the bench")],
        uses_3d=True,
    ),
    _exercise(
        "pull_up", "Pull-up", "PullUps", None, 13, "elbow", "min", 3.8, 0.80, 0.7,
        "advanced", ["back", "biceps"],
        "Hang from a bar and pull until your chin is over it.",
        ELBOW_HIP, _generic_config(),
        "Pull higher: bend your {side} elbow more",
        "Ease off the top, your {side} elbow is folding too far",
        [("swinging", "body", "transition", "Avoid swinging, keep your body still"),
         ("chin_low", "head", "top", "Bring your chin over the bar")],
        uses_3d=True,
    ),
    _exercise(
        "wall_pushup", "Wall Push-up", "WallPushups", None, 12, "elbow", "min", 2.8, 0.9231, 0.7,
        "beginner", ["chest", "triceps"],
        "Stand facing a wall, bend your arms to bring your chest to it and push away.",
        ELBOW_HIP, _angle_config("elbow", 100, 150),
        "Move closer to the wall: bend your {side} elbow more",
        "Ease up, your {side} elbow is bending too far",
        [("elbow_flare", "elbow", "descent", "Elbows are flaring out"),
         ("hip_bend", "hips", "bottom", "Keep your body in one straight line")],
    ),
    _exercise(
        "handstand_pushup", "Handstand Push-up", "HandstandPushups", None, 12, "elbow", "min",
        4.0, 0.8462, 0.7, "advanced", ["shoulders", "triceps"],
        "In a supported handstand, lower your head and press back up.",
        ELBOW_HIP, _angle_config("elbow", 90, 150),
        "Lower further: bend your {side} elbow more",
        "Stop a little higher, your {side} elbow is bending too far",
        [("elbow_flare", "elbow", "descent", "Elbows are flaring out"),
         ("back_arch", "back", "bottom", "Do not let your lower back arch")],
    ),
    _exercise(
        "jump_rope", "Jump Rope", "JumpRope", None, 12, "knee", "min", 11.0, 0.72, 0.5,
        "beginner", ["calves", "cardio"],
        "Turn the rope with your wrists and make small, light jumps.",
        ALL_JOINTS, _generic_config(),
        "Bend your {side} knee a little more on each jump",
        "Keep your jumps small, your {side} knee is bending too much",
        [("flat_landing", "ankle", "descent", "Land on the balls of your feet"),
         ("arms_wide", "elbow", "transition", "Keep your elbows close to your sides")],
    ),
    _exercise(
        "clean_and_jerk", "Clean and Jerk", "CleanAndJerk", None, 12, "elbow", "min", 6.0,
        0.5909, 0.2, "advanced", ["full body"],
        "Lift the bar to your shoulders, then drive it overhead.",
        ALL_JOINTS, _generic_config(),
        "Pull the bar in closer: bend your {side} elbow more",
        "Ease up, your {side} elbow is bending too far",
        [("bar_path", "back", "transition", "Keep the bar close to your body"),
         ("soft_lockout", "elbow", "top", "Lock your arms out overhead")],
    ),
]  # fmt: skip


def cue_rows(spec: dict) -> list[dict]:
    """The four detectable cues plus the descriptive ones only the dummy uses."""
    joint = spec["ml_config"]["decisive_joint"]
    phase = "top" if spec["ml_config"]["decisive_mode"] == "max" else "bottom"
    detectable = [
        ("range_short", joint, phase, spec["range_short"], "warning"),
        ("range_excess", joint, phase, spec["range_excess"], "warning"),
        ("asymmetry", joint, phase, "Your {side} side is lagging, match both sides", "warning"),
        ("all_good", "none", "none", "Good form", "info"),
    ]
    keys = ("code", "joint", "phase", "message", "severity")
    rows = [dict(zip(keys, row, strict=True), measurable=True) for row in detectable]
    for code, extra_joint, extra_phase, message in spec["extra_cues"]:
        values = (code, extra_joint, extra_phase, message, "warning")
        rows.append(dict(zip(keys, values, strict=True), measurable=False))
    return rows


def load_references(path: Path = REFERENCE_FILE) -> dict:
    """Thresholds written by derive_reference_angles.py, keyed by notebook name."""
    return json.loads(path.read_text()) if path.exists() else {}


def build_ml_config(spec: dict, references: dict, models_dir: str) -> dict:
    """Add what depends on the files present: reference rule, experimental and ml_available."""
    ml = dict(spec["ml_config"])
    reference = references.get(spec["notebook_name"])
    reliable = bool(reference and reference.get("rule_reliable"))
    ml["reference"] = reference
    ml["experimental"] = ml["model_test_accuracy"] < 0.65 and not reliable
    ml["ml_available"] = (Path(models_dir) / "form" / ml["form_model_file"]).is_file()
    return ml


async def seed(db: AsyncSession, references: dict | None = None) -> None:
    """Upsert every exercise, cue and achievement."""
    references = load_references() if references is None else references
    for spec in EXERCISES:
        ml = build_ml_config(spec, references, get_settings().MODELS_DIR)
        rep = spec["rep_config"]
        values = {
            key: spec[key]
            for key in (
                "name",
                "description",
                "target_muscles",
                "difficulty",
                "met_value",
                "joints",
            )
        } | {
            "rep_config": rep,
            "ml_config": ml,
            "reference_angles": ml["reference"] or {},
            "phase_thresholds": {
                "bottom_below": rep["bottom_below"],
                "top_above": rep["top_above"],
            },
        }
        exercise = await repo.get_by_slug(db, spec["slug"])
        if exercise is None:
            exercise = ExerciseType(slug=spec["slug"], **values, cues=[])
            db.add(exercise)
        else:
            for key, value in values.items():
                setattr(exercise, key, value)
        existing = {(c.joint, c.phase, c.code): c for c in exercise.cues}
        for row in cue_rows(spec):
            cue = existing.get((row["joint"], row["phase"], row["code"]))
            if cue is None:
                exercise.cues.append(CueDef(**row))
            else:
                for key, value in row.items():
                    setattr(cue, key, value)
    known = {a.code: a for a in await engagement_repo.achievements(db)}
    for code, name, description, icon in ACHIEVEMENTS:
        item = known.get(code) or Achievement(code=code)
        item.name, item.description, item.icon = name, description, icon
        db.add(item)
    await db.commit()


async def main() -> None:
    """Entry point."""
    async with session_factory() as db:
        await seed(db)
    await dispose_engine()
    print(f"Seeded {len(EXERCISES)} exercises.")


if __name__ == "__main__":
    asyncio.run(main())
