# FitCoach: AI/ML Module

FitCoach is a real-time AI fitness coach (Final Year Project). This branch holds the module that analyzes exercise form from MediaPipe body pose landmarks.

## What it does

- Scores exercise form with TensorFlow/Keras models for 10 exercises
- Compares joint angles with reference ranges to give corrective feedback
- Counts reps for squats, push-ups, wall push-ups, pull-ups and jumping jacks
- Analyzes a live stream frame by frame
- Keeps tracking the same person when several poses are detected

## Form model test accuracy

| Exercise | Accuracy |
|---|---|
| Push-ups | 95% |
| Wall push-ups | 92% |
| Handstand push-ups | 85% |
| Pull-ups | 80% |
| Lunges | 77% |
| Jump rope | 72% |
| Bench press | 62% |
| Clean and jerk | 59% |
| Jumping jack | 56% |
| Bodyweight squats | 52% |

Models below 70% are treated as less reliable.

## Project structure

```
aiml/
  analyze.py          form analysis and feedback
  live_analyzer.py    frame-by-frame live analysis
  rep_counter.py      joint angles and rep counting
  person_isolator.py  picks one person across frames
  form_rules.json     reference joint-angle ranges
  trained_models/     saved models and scalers
```

## Usage

Requires Python, NumPy, SciPy and TensorFlow. Run from inside the `aiml` folder.

```python
from analyze import Analyzer
from live_analyzer import LiveAnalyzer

live = LiveAnalyzer(Analyzer("."), "PushUps")
result = live.push(landmarks)  # one frame, shape (33, 4): x, y, z, visibility
print(result["reps"], result["new_reps"])
```

## Other branches

- `backend`: FastAPI, WebSocket and PostgreSQL
- `frontend`: Next.js and TypeScript
