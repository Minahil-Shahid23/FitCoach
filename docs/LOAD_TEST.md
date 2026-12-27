# Load test

Analyzer: `dummy`. 10 clients, 15 frames
per second each, 60 seconds, synthetic squat landmarks.
Machine: 2 CPU cores (x86_64); the load generator ran
on the same machine as the server and PostgreSQL.

| Measure | Value |
|---|---|
| Frames sent | 9000 |
| Frames answered | 8995 (99.9%) |
| Round trip p50 | 3.3 ms |
| Round trip p95 | 8.6 ms |
| Round trip max | 427.7 ms |
| Reps counted per client | [20, 19, 20, 20, 20, 19, 19, 19, 19, 20] |
| Errors | 0 |
