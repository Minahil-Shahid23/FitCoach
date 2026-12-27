"""Find, for each exercise, the angle that best separates correct from incorrect reps.

    python -m scripts.derive_reference_angles

Reads ml_assets/classification_logs/<Exercise>_classification_log.csv and writes
app/analyzers/real/reference_angles.json. An exercise without a log gets null.
Run seed_exercises afterwards so the database picks up the values.
"""

import argparse
import csv
import json
from pathlib import Path
from statistics import median, pstdev

from app.analyzers.real.model_store import FORM_MODELS

LOGS = Path("ml_assets/classification_logs")
OUTPUT = Path("app/analyzers/real/reference_angles.json")
RELIABLE = 0.65


def derive(correct: list[float], incorrect: list[float]) -> dict:
    """The cut with the highest balanced accuracy. The first one wins a tie."""
    lower = median(correct) < median(incorrect)
    values = sorted(set(correct + incorrect))
    cuts = [(a + b) / 2 for a, b in zip(values, values[1:], strict=False)] or values

    def balanced(cut: float) -> float:
        right = sum((v < cut) == lower for v in correct) / len(correct)
        wrong = sum((v < cut) != lower for v in incorrect) / len(incorrect)
        return (right + wrong) / 2

    threshold = max(cuts, key=balanced)
    accuracy = balanced(threshold)
    return {
        "threshold": round(threshold, 2),
        "direction": "correct_lower" if lower else "correct_higher",
        "scale": round(pstdev(correct + incorrect) or 1.0, 2),
        "balanced_accuracy": round(accuracy, 4),
        "n_correct": len(correct),
        "n_incorrect": len(incorrect),
        "rule_reliable": accuracy >= RELIABLE,
    }


def read_log(path: Path) -> dict | None:
    """None if the log lacks one of the two classes."""
    groups: dict[str, list[float]] = {"correct": [], "incorrect": []}
    with path.open(newline="") as file:
        rows = csv.DictReader(file)
        column = next(name for name in rows.fieldnames or [] if "angle" in name.lower())
        for row in rows:
            label = (row.get("label") or "").strip().lower()
            if label in groups and row[column]:
                groups[label].append(float(row[column]))
    return derive(**groups) if all(groups.values()) else None


def main(logs: Path = LOGS, output: Path = OUTPUT) -> dict:
    references = {}
    print(f"{'exercise':<20}{'threshold':>10}{'direction':>16}{'bal.acc':>9}  reliable")
    for name in FORM_MODELS:
        path = logs / f"{name}_classification_log.csv"
        found = read_log(path) if path.is_file() else None
        references[name] = found
        if found:
            print(
                f"{name:<20}{found['threshold']:>10}{found['direction']:>16}"
                f"{found['balanced_accuracy']:>9}  {found['rule_reliable']}"
            )
        else:
            print(f"{name:<20}{'no usable log':>35}")
    output.write_text(json.dumps(references, indent=2) + "\n")
    return references


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--logs", type=Path, default=LOGS)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()
    main(args.logs, args.output)
