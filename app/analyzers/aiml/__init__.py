"""Adapter for the team's AI/ML module in the aiml/ folder.

Nothing heavy is imported here, so that the dummy works without the [ml] packages installed.
"""

import sys
from pathlib import Path

_engine = None


class _Compiled:
    """A form model behind tf.function: the same answers, several times faster than eager calls."""

    def __init__(self, model) -> None:
        import tensorflow as tf

        self.input_shape = model.input_shape
        signature = [tf.TensorSpec((1, *model.input_shape[1:]), tf.float32)]
        self._call = tf.function(lambda x: model(x, training=False), input_signature=signature)

    def __call__(self, x, training=False):
        return self._call(x)


def load_engine(directory: str):
    """Load the module's form models once and warm them up. Called at start-up."""
    global _engine
    import numpy as np

    path = str(Path(directory).resolve())
    if path not in sys.path:
        sys.path.append(path)  # the module's files import each other by plain name
    from analyze import FORM_CFG, Analyzer

    engine = Analyzer(path)
    missing = set(FORM_CFG) - set(engine.models)
    if missing:
        raise RuntimeError(f"Form models missing in {path}/trained_models: {sorted(missing)}")
    for name, model in engine.models.items():
        fast = _Compiled(model)
        fast(np.zeros((1, *fast.input_shape[1:]), "float32"))  # first call is the slow one
        engine.models[name] = fast
    _engine = engine
    return engine


def create_aiml_analyzer():
    """A new per-connection analyzer sharing the models loaded at start-up."""
    from app.analyzers.aiml.analyzer import AimlAnalyzer

    if _engine is None:
        raise RuntimeError("load_engine() must run before the aiml analyzer is used")
    return AimlAnalyzer(_engine)
