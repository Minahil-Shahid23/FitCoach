"""Our geometry and features against the functions copied from the training notebook."""

from pathlib import Path

import numpy as np
import pytest

from app.analyzers.real import features, geometry

pd = pytest.importorskip("pandas")
reference = pytest.importorskip("tests.reference_impl")

SAMPLES = Path("ml_assets/samples")
NO_SAMPLES = "no sample files were supplied in ml_assets/samples (see docs/BLOCKERS.md)"


def random_rows(count: int, seed: int = 7) -> np.ndarray:
    rng = np.random.default_rng(seed)
    points = rng.random((count, 33, 4))
    points[:, :, 3] = 1.0
    return points


def as_row(points: np.ndarray) -> dict:
    return {
        f"landmark_{i}_{axis}": points[i, n]
        for i in range(33)
        for n, axis in enumerate(("x", "y", "z", "visibility"))
    }


def notebook_angles(row) -> list[float]:
    angles = reference.get_angles_from_row(row)
    return [angles[name] for name in reference.ANGLE_COLUMNS]


def test_angle_order_matches_the_notebook():
    assert [f"{name}_angle" for name in geometry.ANGLE_NAMES] == reference.ANGLE_COLUMNS


def test_angles_match_the_notebook():
    for points in random_rows(200):
        ours = geometry.angles_2d(points, geometry.TRAIN_W, geometry.TRAIN_H)
        assert np.allclose(ours, notebook_angles(as_row(points)), atol=0.01)


def test_classifier_windows_match_the_notebook(tmp_path):
    angles = np.random.default_rng(3).uniform(20, 180, (95, 6))
    path = tmp_path / "angles.csv"
    pd.DataFrame(angles, columns=reference.ANGLE_COLUMNS).to_csv(path, index=False)
    loaded = pd.read_csv(path)[reference.ANGLE_COLUMNS].values
    expected = reference.create_sequences_from_csv(path)
    assert len(expected) == 3
    for number, window in enumerate(expected):
        start = number * 30
        previous = loaded[start - 1] if start else None
        ours = features.classifier_window(loaded[: start + 30], previous)
        assert np.allclose(ours, window)


def test_form_window_is_centred_and_clamped():
    angles = np.arange(100 * 6, dtype=float).reshape(100, 6)
    assert features.form_window(angles, 50)[0, 0] == angles[35, 0]
    assert features.form_window(angles, 2)[0, 0] == angles[0, 0]
    assert features.form_window(angles, 99)[0, 0] == angles[70, 0]
    window = features.form_window(angles, 50, extra=42.0)
    assert window.shape == (30, 13) and (window[:, 12] == 42).all()
    assert (window[0, 6:12] == 0).all()
    assert features.form_window(angles[:10], 5).shape == (30, 12)


def sample_pairs():
    for landmarks in sorted((SAMPLES / "landmarks").glob("*.csv")):
        for angles in (SAMPLES / "angles").glob(f"{landmarks.stem.split('_landmarks')[0]}*.csv"):
            yield landmarks, angles


@pytest.mark.skipif(not list(sample_pairs()), reason=NO_SAMPLES)
def test_sample_files_match():
    for landmark_file, angle_file in sample_pairs():
        expected = pd.read_csv(angle_file)[reference.ANGLE_COLUMNS].values
        ours = []
        for _, row in pd.read_csv(landmark_file).iterrows():
            points = np.array(
                [
                    [row[f"landmark_{i}_{a}"] for a in ("x", "y", "z", "visibility")]
                    for i in range(33)
                ]
            )
            ours.append(geometry.angles_2d(points, geometry.TRAIN_W, geometry.TRAIN_H))
        assert np.allclose(ours, expected, atol=0.01)


def test_aspect_ratio_and_visibility():
    points = random_rows(1)[0]
    wide = points.copy()
    wide[:, 0] /= 2  # the same picture described relative to a twice as wide frame
    assert np.allclose(geometry.angles_2d(wide, 640, 240), geometry.angles_2d(points, 320, 240))
    points[[12, 14, 16], 3] = 0.1  # right arm hidden
    visible = geometry.visible_joints(points)
    assert geometry.usable(visible, ["right_elbow", "left_elbow"])
    assert not geometry.usable(np.zeros(6, dtype=bool), ["right_knee"])
    assert np.isnan(geometry.angles_3d(points, "elbow")[0])
    assert np.isnan(geometry.wrist_height(np.zeros((33, 4)), 320, 240))
