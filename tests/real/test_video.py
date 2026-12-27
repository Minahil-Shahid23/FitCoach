"""replay_video with a stand-in for MediaPipe: the pose model cannot be assumed to be present."""

from types import SimpleNamespace

import pytest

from app.analyzers.real import model_store
from scripts.replay_video import replay
from tests.real.motion import squat_frames

cv2 = pytest.importorskip("cv2", reason="needs pip install .[video]")


def test_video_frames_reach_the_analyzer(tmp_path, monkeypatch):
    import numpy as np

    monkeypatch.setattr(model_store, "_store", model_store.ModelStore())
    poses = list(squat_frames(2, fps=25))
    path = tmp_path / "blank.avi"
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"MJPG"), 25, (640, 480))
    for _ in poses:
        writer.write(np.zeros((480, 640, 3), dtype=np.uint8))
    writer.release()

    def detect(rgb, timestamp_ms):
        pose = poses[round(timestamp_ms / 40)]
        return [SimpleNamespace(**p.model_dump()) for p in pose.landmarks]

    assert len(replay(path, "squat", detect)) == 2
    assert list(tmp_path.iterdir()) == [path]
