# Blockers

## 1. Trained models, label logs and samples were not supplied

Only the two notebooks were provided. Also searched: the linked computer (not connected) and Google Drive (no matching files).

- missing `models_store/classifier/fitcoach_cnn_lstm_attention_model.h5`
- missing `models_store/form/BodyWeightSquats_form_model.h5`
- missing `models_store/form/JumpingJack_form_model.h5`
- missing `models_store/form/Lunges_form_model.h5`
- missing `models_store/form/PushUps_form_model.h5`
- missing `models_store/form/BenchPress_form_model.h5`
- missing `models_store/form/PullUps_form_model.h5`
- missing `models_store/form/WallPushups_form_model.h5`
- missing `models_store/form/HandstandPushups_form_model.h5`
- missing `models_store/form/JumpRope_form_model.h5`
- missing `models_store/form/CleanAndJerk_form_model.h5`
- missing `ml_assets/classification_logs/BodyWeightSquats_classification_log.csv`
- missing `ml_assets/classification_logs/JumpingJack_classification_log.csv`
- missing `ml_assets/classification_logs/Lunges_classification_log.csv`
- missing `ml_assets/classification_logs/PushUps_classification_log.csv`
- missing `ml_assets/classification_logs/BenchPress_classification_log.csv`
- missing `ml_assets/classification_logs/PullUps_classification_log.csv`
- missing `ml_assets/classification_logs/WallPushups_classification_log.csv`
- missing `ml_assets/classification_logs/HandstandPushups_classification_log.csv`
- missing `ml_assets/classification_logs/JumpRope_classification_log.csv`
- missing `ml_assets/classification_logs/CleanAndJerk_classification_log.csv`
- missing `ml_assets/samples/landmarks/*.csv` and `ml_assets/samples/angles/*.csv`

**Effect:** the dummy analyzer and the whole backend are unaffected. With `ANALYZER=real` the app runs, but cannot recognise exercises or judge form until the files are added, and tests that need real files are skipped (not passed).

**Options:** (1) copy the files from the Colab/Drive folder `FYP_GRP3_FitCoach` into the paths above, then run `python -m scripts.derive_reference_angles`, `python -m scripts.seed_exercises` and `pytest -m ml`; (2) retrain with the notebooks. Option 1 is the intended one.

## 2. Things that could not be run where this was built

- **Docker image:** pulling base images was refused by the network proxy. Only `docker compose config` was checked; `docker compose up` has never run.
- **CI:** the GitHub Actions workflow has never run (nothing was pushed).
- **MediaPipe pose model:** download refused (HTTP 403), so `scripts/replay_video.py` was tested only with a stand-in detector.
- **HTTP chat provider:** never called against a real service; the mock provider is what is tested.
