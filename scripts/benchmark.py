"""Time process_frame of the real analyzer on one connection.

MODELS_DIR=/path/to/models python -m scripts.benchmark
"""

from statistics import quantiles

from app.analyzers.real import create_real_analyzer
from app.analyzers.real.model_store import get_store
from scripts.replay_landmarks import config_for
from tests.real.motion import squat_frames


def main() -> None:
    analyzer = create_real_analyzer()
    analyzer.start(config_for("squat"))
    results = [analyzer.process_frame(frame) for frame in squat_frames(60)]
    all_times = [r.processing_ms for r in results]
    rep_times = [r.processing_ms for r in results if r.rep_event]
    cuts = quantiles(all_times, n=100)
    print(f"models loaded: {len(get_store().models)}")
    print(f"frames: {len(all_times)}, reps: {len(rep_times)}")
    print(f"p50 {cuts[49]:.1f} ms, p95 {cuts[94]:.1f} ms, p99 {cuts[98]:.1f} ms")
    print(f"slowest {max(all_times):.1f} ms; slowest frame that finished a rep "
          f"{max(rep_times, default=0):.1f} ms")  # fmt: skip


if __name__ == "__main__":
    main()
