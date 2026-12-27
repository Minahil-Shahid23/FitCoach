"""The analyzer that uses the trained models (spec section 17).

Nothing heavy is imported here, so that the dummy works without the [ml] packages installed.
"""


def create_real_analyzer():
    """A new per-connection analyzer sharing the models loaded at start-up."""
    from app.analyzers.real.analyzer import RealAnalyzer
    from app.analyzers.real.model_store import get_store

    return RealAnalyzer(get_store())
