"""Reference-angle derivation and landmark replay."""

import csv
import json

import pytest

from app.analyzers.real import model_store
from scripts import derive_reference_angles as derive_script
from scripts.replay_landmarks import config_for, replay
from tests.real.motion import squat_frames


def test_derive_from_a_small_log(tmp_path):
    logs = tmp_path / "logs"
    logs.mkdir()
    rows = [("a", "correct", v) for v in (80, 85, 90)]
    rows += [("b", "incorrect", v) for v in (120, 130, 140)]
    with (logs / "Lunges_classification_log.csv").open("w", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["file", "label", "min_knee_angle"])
        writer.writerows(rows)
    out = tmp_path / "reference.json"
    found = derive_script.main(logs, out)["Lunges"]
    assert found["direction"] == "correct_lower" and found["threshold"] == 105
    assert found["balanced_accuracy"] == 1 and found["rule_reliable"]
    assert json.loads(out.read_text())["PushUps"] is None
    assert derive_script.main(logs, out)["Lunges"] == found  # deterministic


def test_derive_needs_both_classes(tmp_path):
    path = tmp_path / "log.csv"
    path.write_text("file,label,angle\na,correct,90\n")
    assert derive_script.read_log(path) is None
    assert derive_script.derive([150, 160], [90, 100])["direction"] == "correct_higher"


def test_replay_a_landmark_csv(tmp_path, monkeypatch):
    monkeypatch.setattr(model_store, "_store", model_store.ModelStore())
    path = tmp_path / "squat_landmarks.csv"
    axes = ("x", "y", "z", "visibility")
    with path.open("w", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["frame"] + [f"landmark_{i}_{a}" for i in range(33) for a in axes])
        for frame in squat_frames(3, fps=25):
            writer.writerow(
                [frame.frame_index] + [getattr(p, a) for p in frame.landmarks for a in axes]
            )
    assert len(replay(path, "squat")) == 3
    with pytest.raises(SystemExit):
        config_for("yoga")
