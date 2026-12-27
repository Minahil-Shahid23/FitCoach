"""Load every model once. Shared by all connections and never changed afterwards."""

import hashlib
import logging
import time
from pathlib import Path

import numpy as np

from app.core.config import get_settings

logger = logging.getLogger(__name__)

CLASSIFIER = "classifier"
CLASSIFIER_PATH = Path("classifier") / "fitcoach_cnn_lstm_attention_model.h5"
CLASSES = 4
# Form model name -> number of features per frame.
FORM_MODELS = {
    "BodyWeightSquats": 12,
    "JumpingJack": 13,
    "Lunges": 12,
    "PushUps": 12,
    "BenchPress": 13,
    "PullUps": 13,
    "WallPushups": 12,
    "HandstandPushups": 12,
    "JumpRope": 12,
    "CleanAndJerk": 12,
}


def form_key(name: str) -> str:
    return f"{name}_form_model.h5"


def build_model(n_features: int, classes: int):
    """The architecture of both notebooks."""
    from tensorflow.keras import Model, layers

    from app.analyzers.real.attention_layer import AttentionLayer

    inputs = layers.Input(shape=(30, n_features))
    x = layers.Conv1D(64, 3, activation="relu", padding="same")(inputs)
    x = layers.MaxPooling1D(2)(x)
    x = layers.Conv1D(128, 3, activation="relu", padding="same")(x)
    x = layers.MaxPooling1D(2)(x)
    x = layers.LSTM(64, return_sequences=True)(x)
    context, _ = AttentionLayer()(x)
    x = layers.Dropout(0.3)(context)
    x = layers.Dense(32, activation="relu")(x)
    x = layers.Dropout(0.2)(x)
    outputs = layers.Dense(classes, activation="softmax")(x)
    return Model(inputs, outputs)


class LoadedModel:
    """One model that returns class probabilities and attention weights together."""

    def __init__(self, path: Path, n_features: int, classes: int) -> None:
        from tensorflow.keras import Model

        from app.analyzers.real.attention_layer import AttentionLayer

        self.path = path
        try:
            model = build_model(n_features, classes)
            model.load_weights(path)
            self.loaded_with = "load_weights"
        except Exception:
            from tensorflow.keras.models import load_model

            model = load_model(
                path, custom_objects={"AttentionLayer": AttentionLayer}, compile=False
            )
            self.loaded_with = "load_model"
        if model.input_shape[1:] != (30, n_features) or model.output_shape[-1] != classes:
            raise ValueError(f"unexpected model shape {model.input_shape} -> {model.output_shape}")
        attention = next(x for x in model.layers if isinstance(x, AttentionLayer))
        import tensorflow as tf

        both = Model(model.inputs, [model.outputs[0], attention.output[1]])
        # Compiled once into a graph: several times faster than calling the model eagerly, and
        # it does not hold Python's interpreter lock while ten connections are predicting.
        self._run = tf.function(
            lambda x: both(x, training=False),
            input_signature=[tf.TensorSpec((1, 30, n_features), tf.float32)],
        )
        self.predict(np.zeros((30, n_features)))  # warm-up

    def predict(self, window: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        probabilities, alpha = self._run(window[None].astype("float32"))
        return probabilities.numpy()[0], alpha.numpy()[0]


class ModelStore:
    """Models by key: "classifier" or a form model file name. A missing one is simply absent."""

    def __init__(self, models: dict | None = None) -> None:
        self.models = models or {}

    def get(self, key: str):
        return self.models.get(key)

    @classmethod
    def load(cls, models_dir: str, overrides: dict[str, str] | None = None) -> "ModelStore":
        """overrides maps a key to the file of the version an admin activated."""
        started = time.perf_counter()
        root = Path(models_dir)
        wanted = {CLASSIFIER: (root / CLASSIFIER_PATH, 12, CLASSES)}
        for name, features in FORM_MODELS.items():
            wanted[form_key(name)] = (root / "form" / form_key(name), features, 2)
        models = {}
        for key, (default, features, classes) in wanted.items():
            chosen = (overrides or {}).get(key)
            for path in [Path(chosen)] if chosen else []:
                if path != default and path.is_file():
                    cls._try(models, key, path, features, classes)
            if key not in models and default.is_file():
                cls._try(models, key, default, features, classes)
            if key not in models:
                logger.warning("Model %s is not available", key)
        logger.info(
            "Loaded %d of %d models in %.1f s",
            len(models),
            len(wanted),
            time.perf_counter() - started,
        )
        return cls(models)

    @staticmethod
    def _try(models: dict, key: str, path: Path, features: int, classes: int) -> None:
        try:
            models[key] = LoadedModel(path, features, classes)
            logger.info("Model %s loaded with %s", key, models[key].loaded_with)
        except Exception:  # a broken file must not stop the server
            logger.exception("Could not load model %s from %s", key, path)

    def files(self) -> dict[str, tuple[Path, str]]:
        """key -> (path, sha256) of every loaded file, for the registry."""
        return {
            key: (model.path, hashlib.sha256(model.path.read_bytes()).hexdigest())
            for key, model in self.models.items()
        }


_store: ModelStore | None = None


def set_store(store: ModelStore | None) -> None:
    global _store
    _store = store


def get_store() -> ModelStore:
    """The start-up store. Scripts that have no start-up load it on first use."""
    global _store
    if _store is None:
        _store = ModelStore.load(get_settings().MODELS_DIR)
    return _store
