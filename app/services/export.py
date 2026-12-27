"""CSV download of the user's reps (spec 8.4)."""

import csv
import io

from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories import analytics
from app.services import dashboard

COLUMNS = [
    "session_id", "session_started_at", "exercise", "set_number", "rep_number", "quality_score",
    "is_correct", "duration_ms", "eccentric_ms", "concentric_ms", "range_of_motion_deg",
    "left_right_asymmetry_deg", "feedback",
]  # fmt: skip


def safe(value: object) -> object:
    """Stop a spreadsheet from running a text cell as a formula."""
    if isinstance(value, str) and value.startswith(("=", "+", "-", "@")):
        return f"'{value}"
    return value


async def reps_csv(db: AsyncSession, scope: dashboard.Scope) -> str:
    start, end = scope.window()
    args = (db, scope.user_id, start, end, scope.exercise_slug)
    messages: dict[int, list[str]] = {}
    for event in await analytics.feedback(*args):
        messages.setdefault(event.rep_id, []).append(event.message)

    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(COLUMNS)
    for r in await analytics.reps(*args):
        row = [
            r.session_id, r.started_at.astimezone(scope.tz).isoformat(), r.exercise,
            r.set_number, r.rep_number, r.quality_score, r.is_correct, r.duration_ms,
            r.eccentric_ms, r.concentric_ms, r.range_of_motion_deg, r.left_right_asymmetry_deg,
            "; ".join(messages.get(r.rep_id, [])),
        ]  # fmt: skip
        writer.writerow([safe(value) for value in row])
    return buffer.getvalue()
