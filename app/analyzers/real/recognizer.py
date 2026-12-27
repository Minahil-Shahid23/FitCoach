"""Which exercise does this look like? Only a consistency check on the user's choice."""

from collections import Counter, deque

import numpy as np

from app.analyzers.real import features

SLUGS = ["squat", "jumping_jack", "lunge", "pushup"]  # classifier output order
EVERY = 10  # grid frames between predictions
MIN_CONFIDENCE = 0.6


class Recognizer:
    def __init__(self, model, selected_index: int | None) -> None:
        self.model = model
        self.selected = selected_index
        self._angles: deque = deque(maxlen=features.WINDOW + 1)
        self._votes: deque = deque(maxlen=3)
        self._since = 0

    def push(self, angles: np.ndarray) -> None:
        self._angles.append(angles)
        self._since += 1

    def result(self) -> tuple[str | None, float | None, bool | None]:
        """(exercise, confidence, matches the selection), predicting when one is due."""
        if self.model and self._since >= EVERY and len(self._angles) >= features.WINDOW:
            self._since = 0
            history = np.array(self._angles)
            previous = history[0] if len(history) > features.WINDOW else None
            probabilities, _ = self.model.predict(features.classifier_window(history, previous))
            self._votes.append(probabilities)
        if not self._votes:
            return None, None, None
        winners = [int(np.argmax(p)) for p in self._votes]
        winner = Counter(winners).most_common(1)[0][0]
        confidence = float(np.mean([p[winner] for p in self._votes]))
        matches = None
        if self.selected is not None and confidence >= MIN_CONFIDENCE:
            matches = winner == self.selected
        return SLUGS[winner], round(min(confidence, 1.0), 3), matches
