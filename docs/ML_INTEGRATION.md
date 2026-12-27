# The real analyzer: how it is connected and what it cannot do

Turn it on with `pip install -e ".[ml]"` and `ANALYZER=real`. Code: `app/analyzers/real/`.

**The trained models were not supplied.** Everything below about models was checked only with
stand-in files (the notebook architecture, random weights). No accuracy of any kind has been
measured by this backend.

## Adding the trained models

1. Copy the classifier to `models_store/classifier/` and the 10 form models to `models_store/form/`.
2. Copy the label logs to `ml_assets/classification_logs/` and samples to `ml_assets/samples/`.
3. `python -m scripts.derive_reference_angles`
4. `python -m scripts.seed_exercises`
5. `pytest -m ml`, then `python -m scripts.replay_landmarks <csv> squat`
6. Check the start-up log: each model should say which loader worked. Record it in DECISIONS.md.

## Known limits

- **Only 4 exercises have a recognizer** (squat, jumping jack, lunge, push-up). It is a
  consistency check on the user's choice, not a gatekeeper.
- **Only the squat repetition rule is calibrated.** The other thresholds are provisional.
- **Form-model test accuracy from the training notebooks** (test sets of about 20 to 26 samples):

  | Exercise | Accuracy |
  |---|---|
  | Push-up | 95.0 % |
  | Wall push-up | 92.3 % |
  | Handstand push-up | 84.6 % |
  | Pull-up | 80.0 % |
  | Lunge | 76.9 % |
  | Jump rope | 72.0 % |
  | Bench press | 61.5 % |
  | Clean and jerk | 59.1 % |
  | Jumping jack | 55.6 % |
  | **Squat** | **52.2 % (chance level)** |

- **The 13-feature models** (jumping jack, bench press, pull-up) receive the very number their
  labels were derived from, so their accuracy overstates what they learned about movement.
- **Localization** is which side (from the angles) and roughly when (attention over 7 time steps).
  Attention does not point at a joint.
- **Cues cover only range of motion and left/right symmetry.** Knee valgus, back rounding and
  similar are never claimed.
- **Without the label logs there is no rule score**, so squat scores would rest on a model at
  chance level (weighted 100 % when no rule exists, despite its small `model_weight`).
- **Training data are UCF101 clips.** Accuracy on a live webcam has not been measured. The 25
  frames per second and 320 by 240 size are assumptions about those clips.
- **Sample-based checks did not run** (angle parity on real files, recognition of the four
  exercises): no samples. Angle and window parity were checked against the notebook's own
  functions on random data.
- Model files uploaded by an administrator are loaded at the next start. Only upload files you
  trust: a model file is not plain data.
- `scripts/replay_video.py` was tested with a stand-in for MediaPipe. The pose model download was
  blocked where this was built, so it has not run with MediaPipe itself.

## What would improve each

More labelled clips; train/test split by person (not by clip); scores from a trainer instead of
labels derived from one angle; live webcam recordings for evaluation; calibrating the rep
thresholds per exercise on real users.

## Speed (CPU only, 2 cores, stand-in weights)

Weights do not change the amount of arithmetic, so timings should carry over to the trained models.

- `python -m scripts.benchmark`: p50 0.3 ms, p95 2.5 ms, slowest 4 ms per frame.
- Ten simultaneous sessions: see LOAD_TEST.md.

Calling the models eagerly was too slow for ten users (p95 36 ms per frame alone, and only 8.8 %
of frames answered under load), so inference is compiled with `tf.function`.
