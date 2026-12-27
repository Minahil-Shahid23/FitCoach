"""Model input windows: angles and their frame-to-frame change, exactly as in training."""

import numpy as np

WINDOW = 30


def with_velocity(angles: np.ndarray, previous: np.ndarray | None = None) -> np.ndarray:
    """(n, 6) angles to (n, 12) features.

    The first velocity row is 0 unless the frame before the window is given.
    """
    before = angles[0:1] if previous is None else previous.reshape(1, -1)
    return np.concatenate([angles, np.diff(angles, axis=0, prepend=before)], axis=1)


def classifier_window(angles: np.ndarray, previous: np.ndarray | None = None) -> np.ndarray:
    """The last 30 frames.

    The notebook computes velocity over the whole video before cutting windows, so a window in
    the middle of a stream takes its first change from the frame before it.
    """
    return with_velocity(angles[-WINDOW:], previous)


def window_start(length: int, decisive: int) -> int:
    """First frame of the 30 around the decisive one, kept inside the recording."""
    return max(0, min(decisive - WINDOW // 2, length - WINDOW))


def form_window(angles: np.ndarray, decisive: int, extra: float | None = None) -> np.ndarray:
    """(30, 12), or (30, 13) when the decisive value is appended as a constant channel."""
    start = window_start(len(angles), decisive)
    part = angles[start : start + WINDOW]
    if len(part) < WINDOW:  # very short recording: hold the last pose
        part = np.pad(part, ((0, WINDOW - len(part)), (0, 0)), mode="edge")
    window = with_velocity(part)
    if extra is not None:
        window = np.concatenate([window, np.full((WINDOW, 1), extra)], axis=1)
    return window
