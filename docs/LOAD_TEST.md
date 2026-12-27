# Load test

Target (spec): 10 sessions at 15 FPS with analyzer plus overhead under 100 ms on a 4 vCPU machine.
Measured on **2** cores with the load generator on the same machine. Reproduce with
`python -m scripts.load_test` against a running server.

## Dummy analyzer (phase 9)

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

## Real analyzer, stand-in weights (phase 11)

Analyzer: `real`. 10 clients, 15 frames
per second each, 60 seconds, synthetic squat landmarks.
Machine: 2 CPU cores (x86_64); the load generator ran
on the same machine as the server and PostgreSQL.

| Measure | Value |
|---|---|
| Frames sent | 9000 |
| Frames answered | 8986 (99.8%) |
| Round trip p50 | 13.3 ms |
| Round trip p95 | 59.1 ms |
| Round trip max | 363.3 ms |
| Reps counted per client | [20, 20, 20, 20, 20, 20, 20, 20, 20, 20] |
| Errors | 0 |

The real-analyzer run used random-weight stand-in models (the trained ones were not supplied).
It measures speed only. Before inference was compiled with `tf.function`, the same test answered
only 788 of 9000 frames (8.8 %) with a p95 of 2008 ms.
