"""Write models with the right shape and RANDOM weights, for trying the real analyzer.

    python -m scripts.make_standin_models /tmp/standin_models

Their scores are meaningless. Never put them where the trained models belong.
"""

import sys
from pathlib import Path

from app.analyzers.real.model_store import (
    CLASSES,
    CLASSIFIER_PATH,
    FORM_MODELS,
    build_model,
    form_key,
)


def main(root: Path) -> None:
    if (root / CLASSIFIER_PATH).exists():
        raise SystemExit(f"{root} already has a classifier; refusing to overwrite anything there.")
    (root / CLASSIFIER_PATH).parent.mkdir(parents=True, exist_ok=True)
    (root / "form").mkdir(exist_ok=True)
    build_model(12, CLASSES).save(root / CLASSIFIER_PATH)
    for name, features in FORM_MODELS.items():
        build_model(features, 2).save(root / "form" / form_key(name))
    print(f"Wrote {len(FORM_MODELS) + 1} stand-in models to {root}")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
