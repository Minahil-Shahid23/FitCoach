# Final report

All phases (0 to 11) are built and committed. **The trained models were not supplied**, so the real
analyzer has only run with random-weight stand-ins. Nothing here measures how accurately it judges
real exercise.

## Act on these first

1. **Revoke the Kaggle API token.** `model_training.ipynb` had one in plain text in its first cell.
   The copy in this repository is redacted, but the original file and anywhere it was shared
   still hold it: Kaggle, Settings, API, expire the token.
2. **Add the models, label logs and samples** (see Blockers below), then follow
   `docs/ML_INTEGRATION.md`.
3. **Run `docker compose up --build` and push to GitHub** to check Docker and CI. Neither has run.

## What exists

- REST API under `/api/v1`: accounts, exercise catalog, workout sessions, dashboard, goals,
  achievements, notifications, chat, ratings, plans, export, admin. Live workout over
  `/ws/workout`. `/health`, `/ready`, `/version`, `/docs`.
- Two analyzers behind one interface: `dummy` (default, invents its results) and `real`.
- PostgreSQL schema with Alembic migrations, scheduled jobs, demo data, load test, benchmark,
  replay scripts, Postman collection, Dockerfile, compose file, CI workflow.

## Run it

Follow `README.md`. Short version with Docker:

```bash
docker compose up --build
docker compose exec api python -m scripts.seed_demo
```

## Demo command

With the server running (and the exercises seeded):

```bash
python -m scripts.demo_client --url http://localhost:8000 --reps 10
```

Demo logins after `seed_demo` (development only, password `Demo-Passw0rd!`):
`admin@fitcoach.test`, `ayesha@fitcoach.test`, and four more. Their history is invented.

## Tests

PostgreSQL with an empty database `fitcoach_test` (or set `TEST_DATABASE_URL`).

```bash
pip install -e ".[dev]"          # add ,ml and ,video for the real analyzer tests
ruff check . && ruff format --check .
pytest
coverage run -m pytest && coverage report
```

Last run here: **181 passed, 1 skipped** (the sample-file parity test: no samples). Coverage 97 %
overall, 98 % for `services/` and `analyzers/`, with all extras installed. Without `[ml]` the real
analyzer tests are not run (checked in a clean environment at phase 10).

## Measured speed (2 CPU cores, not the spec's 4)

| Test | p95 |
|---|---|
| Round trip, 10 sessions, dummy | 8.6 ms |
| Round trip, 10 sessions, real with stand-in weights | 59 ms (8986 of 9000 frames answered) |
| `process_frame` alone, real with stand-in weights | 2.5 ms |

## Known limits

- Only 4 exercises have a recognizer, and only the squat rep rule is calibrated.
- The notebooks report the squat form model at about 52 % accuracy, which is chance level.
  Full table and the other model limits: `docs/ML_INTEGRATION.md`.
- Without the label logs there are no reference thresholds, so no rule score and no range cues.
- Run one server process: live connections, rate limits and the scheduler live in memory.
- Retraining is only recorded as a queued job; nothing trains in the backend.
- `seed_exercises` runs automatically only in development; run it once in production.

## Where to look for your viva

- Layers: `app/api` and `app/ws` check input, `app/services` hold the rules,
  `app/repositories` hold queries.
- Analyzer pipeline, in order: `geometry.py`, `resampler.py`, `recognizer.py`, `rep_counter.py`,
  `features.py`, `scorer.py`, all driven by `analyzer.py`.
- Choices the spec did not cover, or where the notebooks overruled it: `docs/DECISIONS.md`.

## Blockers (from docs/BLOCKERS.md)

### 1. Trained models, label logs and samples were not supplied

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

### 2. Things that could not be run where this was built

- **Docker image:** pulling base images was refused by the network proxy. Only `docker compose config` was checked; `docker compose up` has never run.
- **CI:** the GitHub Actions workflow has never run (nothing was pushed).
- **MediaPipe pose model:** download refused (HTTP 403), so `scripts/replay_video.py` was tested only with a stand-in detector.
- **HTTP chat provider:** never called against a real service; the mock provider is what is tested.
