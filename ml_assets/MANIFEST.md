# ML assets manifest

Checked against spec section 17.1 at the start of the build.

## Present
- `ml_assets/notebooks/model_training.ipynb`
- `ml_assets/notebooks/Individualmodeltraining.ipynb`

## Missing
- `models_store/classifier/fitcoach_cnn_lstm_attention_model.h5`
- `models_store/form/BodyWeightSquats_form_model.h5`
- `models_store/form/JumpingJack_form_model.h5`
- `models_store/form/Lunges_form_model.h5`
- `models_store/form/PushUps_form_model.h5`
- `models_store/form/BenchPress_form_model.h5`
- `models_store/form/PullUps_form_model.h5`
- `models_store/form/WallPushups_form_model.h5`
- `models_store/form/HandstandPushups_form_model.h5`
- `models_store/form/JumpRope_form_model.h5`
- `models_store/form/CleanAndJerk_form_model.h5`
- `ml_assets/classification_logs/BodyWeightSquats_classification_log.csv`
- `ml_assets/classification_logs/JumpingJack_classification_log.csv`
- `ml_assets/classification_logs/Lunges_classification_log.csv`
- `ml_assets/classification_logs/PushUps_classification_log.csv`
- `ml_assets/classification_logs/BenchPress_classification_log.csv`
- `ml_assets/classification_logs/PullUps_classification_log.csv`
- `ml_assets/classification_logs/WallPushups_classification_log.csv`
- `ml_assets/classification_logs/HandstandPushups_classification_log.csv`
- `ml_assets/classification_logs/JumpRope_classification_log.csv`
- `ml_assets/classification_logs/CleanAndJerk_classification_log.csv`

- Sample files: landmarks 0 (need 3 to 5), angles 0 (need matching), videos 0 (optional)

## Unusual
- `model_training.ipynb` contained a Kaggle API token in its first cell. The committed copy has it replaced by `KGAT_REDACTED`. The token should be revoked on Kaggle.
- TensorFlow and Keras versions used in Colab were not supplied and are not printed in the notebooks. The notebooks mention Keras 3 style saving to legacy `.h5`.
- The classifier in `model_training.ipynb` is defined as `build_cnn_lstm_attention_model` (the spec calls it `build_model`, which is the name in the form notebook).
