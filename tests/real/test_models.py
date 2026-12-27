"""Model loading with STAND-IN files: the notebook architecture with random weights.

The trained models were not supplied. These tests show that a file of that shape loads and
runs; they say nothing about accuracy.
"""

import numpy as np
import pytest
from sqlalchemy import func, select

from app.analyzers.real import model_store
from app.analyzers.real.model_store import CLASSIFIER, ModelStore, build_model, form_key
from app.core.config import get_settings
from app.db.models.workout import ModelVersion
from app.services import model_registry
from tests.conftest import run_db
from tests.real.motion import run, squat_analyzer, squat_frames

pytest.importorskip("tensorflow")

SQUAT = form_key("BodyWeightSquats")
JACK = form_key("JumpingJack")


@pytest.fixture(scope="module")
def models_dir(tmp_path_factory):
    root = tmp_path_factory.mktemp("stand_in_models")
    (root / "classifier").mkdir()
    (root / "form").mkdir()
    build_model(12, 4).save(root / model_store.CLASSIFIER_PATH)  # legacy .h5, like Colab
    build_model(12, 2).save(root / "form" / SQUAT)
    build_model(13, 2).save(root / "form" / JACK)
    (root / "form" / form_key("Lunges")).write_bytes(b"not a model")
    return root


@pytest.fixture(scope="module")
def store(models_dir):
    return ModelStore.load(str(models_dir))


def test_outputs(store):
    for key, features, classes in ((CLASSIFIER, 12, 4), (SQUAT, 12, 2), (JACK, 13, 2)):
        probabilities, alpha = store.get(key).predict(np.random.random((30, features)))
        assert probabilities.shape == (classes,) and probabilities.sum() == pytest.approx(1)
        assert alpha.shape == (7,) and alpha.sum() == pytest.approx(1)


def test_broken_and_missing_files_are_only_unavailable(store):
    assert store.get(form_key("Lunges")) is None
    assert store.get(form_key("PushUps")) is None
    assert set(store.models) == {CLASSIFIER, SQUAT, JACK}


def test_fallback_loader(models_dir, monkeypatch):
    def broken(*args):
        raise RuntimeError("architecture differs")

    monkeypatch.setattr(model_store, "build_model", broken)
    loaded = model_store.LoadedModel(models_dir / "form" / SQUAT, 12, 2)
    assert loaded.loaded_with == "load_model"
    with pytest.raises(ValueError):
        model_store.LoadedModel(models_dir / "form" / SQUAT, 13, 2)


def test_full_pipeline_and_latency(store):
    results, reps = run(squat_analyzer(store), squat_frames(6))
    assert len(reps) == 6 and all(0 <= r.quality_score <= 100 for r in reps)
    assert results[-1].exercise in {"squat", "jumping_jack", "lunge", "pushup"}
    times = sorted(r.processing_ms for r in results)
    p95 = times[int(len(times) * 0.95)]
    print(f"process_frame p50={times[len(times) // 2]:.1f} ms p95={p95:.1f} ms")
    assert p95 < 100


def test_registry_and_activated_override(client, catalog, store, models_dir, tmp_path):
    files = store.files()
    assert run_db(lambda db: model_registry.register(db, files)) == 3
    assert run_db(lambda db: model_registry.register(db, files)) == 0
    active = select(func.count()).where(ModelVersion.is_active)
    assert run_db(lambda db: db.scalar(active)) == 3
    paths = run_db(model_registry.active_paths)
    assert paths[SQUAT] == str(models_dir / "form" / SQUAT)
    upload = tmp_path / "v2.h5"
    build_model(12, 2).save(upload)
    loaded = ModelStore.load(str(models_dir), {SQUAT: str(upload)})
    assert loaded.get(SQUAT).path == upload
    broken = ModelStore.load(str(models_dir), {SQUAT: str(tmp_path / "gone.h5")})
    assert broken.get(SQUAT).path == models_dir / "form" / SQUAT


def test_server_start_up_with_real_analyzer(catalog, models_dir, monkeypatch):
    from fastapi.testclient import TestClient

    from app.main import create_app

    monkeypatch.setattr(get_settings(), "ANALYZER", "real")
    monkeypatch.setattr(get_settings(), "MODELS_DIR", str(models_dir))
    try:
        with TestClient(create_app()):
            assert set(model_store.get_store().models) == {CLASSIFIER, SQUAT, JACK}
    finally:
        model_store.set_store(None)
