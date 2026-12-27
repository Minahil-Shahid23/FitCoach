# FitCoach Backend: agent instructions

Read `FITCOACH_BACKEND_SPEC.md` completely before writing any code. It is the single source of truth.

Essentials:
- Build ALL phases in order, autonomously, without stopping or asking questions (spec section 0, rule 1). After each phase: ruff + pytest green, git commit `phase N: title`, entry in `docs/PROGRESS.md`, then go straight to the next phase. Stop only for a real blocker; write it in `docs/BLOCKERS.md`, skip it, keep going. On a new session read `docs/PROGRESS.md` and git log and resume. Finish with `docs/FINAL_REPORT.md`.
- Python 3.11, FastAPI, async SQLAlchemy 2.0 + asyncpg + Alembic, PostgreSQL 16, Pydantic v2.
- Phases 0 to 9: no TensorFlow/Keras/MediaPipe/OpenCV; use `DummyAnalyzer` (spec 6.1). Phase 10: build `RealAnalyzer` exactly as in spec section 17, using the files in `models_store/` and `ml_assets/`. TensorFlow lives only in the optional dependency group `[ml]`.
- Notebooks in `ml_assets/notebooks/` are read-only references; if they contradict spec Appendix A, the notebook wins; log it in `docs/DECISIONS.md`.
- Never receive, store or log raw video frames. Landmarks and derived numbers only.
- Never claim in cues or docs more than the angles can show (spec 17.5, 17.10). Report weak test results honestly, never weaken tests to pass.
- P0 = must build, P1 = after P0, P2 = do not build.
- Layering: api/ws -> services -> repositories -> db. No business logic in routers.
- Ambiguity: pick the simplest option consistent with the spec and add one line to `docs/DECISIONS.md`. Do not ask about minor details.
- Secrets only via environment variables; keep `.env.example` updated; never commit `.env`.
- Every endpoint: schemas, auth dependency, OpenAPI summary, success and failure tests.
- Code must be readable by students: small functions, docstrings explaining why.
