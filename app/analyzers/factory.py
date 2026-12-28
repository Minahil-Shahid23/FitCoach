"""Choose the analyzer from the settings."""

from app.analyzers.aiml import create_aiml_analyzer
from app.analyzers.base import WorkoutAnalyzer
from app.analyzers.dummy import DummyAnalyzer
from app.analyzers.real import create_real_analyzer
from app.core.config import get_settings


def get_analyzer(seed: int = 0) -> WorkoutAnalyzer:
    """A new instance each time, because analyzers keep per-connection state.

    seed (the session id) only matters to the dummy.
    """
    settings = get_settings()
    if settings.ANALYZER == "real":
        return create_real_analyzer()
    if settings.ANALYZER == "aiml":
        return create_aiml_analyzer()
    return DummyAnalyzer(seed=seed, correct_threshold=settings.CORRECT_SCORE_THRESHOLD)
