"""The exercise chatbot: sanitize, add a few numbers, ask the provider, store both messages."""

import logging
import re
from collections import Counter

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ApiError
from app.db.models.engagement import ChatMessage
from app.db.models.identity import User
from app.db.models.workout import WorkoutSession
from app.integrations.llm import ProviderError, get_chat_provider
from app.repositories import sessions as session_repo
from app.services import sessions as session_service

logger = logging.getLogger(__name__)

HISTORY_LENGTH = 6
EMAIL = re.compile(r"[\w.+-]+@[\w-]+(\.[\w-]+)*")
URL = re.compile(r"(https?://|www\.)\S+", re.IGNORECASE)
# Seven or more digits, allowing spaces, dots, dashes and brackets in between.
PHONE = re.compile(r"\+?\(?\d(?:[\s().-]{0,2}\d){6,}")


def sanitize(text: str, name: str) -> str:
    """Remove emails, links, phone numbers and the user's own name before text leaves us."""
    for pattern, label in ((EMAIL, "[email]"), (URL, "[link]"), (PHONE, "[number]")):
        text = pattern.sub(label, text)
    for part in name.split():
        if len(part) > 1:
            text = re.sub(rf"(?<!\w){re.escape(part)}(?!\w)", "[name]", text, flags=re.IGNORECASE)
    return text


async def _context(db: AsyncSession, user_id: int, session_id: int | None) -> str:
    """A few numbers about one session (the given one, else the latest). Nothing personal."""
    if session_id is None:
        session_id = await db.scalar(
            select(WorkoutSession.id)
            .where(WorkoutSession.user_id == user_id, WorkoutSession.status == "completed")
            .order_by(WorkoutSession.started_at.desc())
            .limit(1)
        )
    if session_id is None:
        return ""
    sets = await session_repo.sets_with_reps(db, session_id)
    reps = [r for s in sets for r in s.reps]
    scores = [r.quality_score for r in reps if r.quality_score is not None]
    errors = Counter(f.message for r in reps for f in r.feedback if f.severity != "info")
    exercises = ", ".join(dict.fromkeys(s.exercise.slug for s in sets))
    average = round(sum(scores) / len(scores)) if scores else "unknown"
    top = errors.most_common(1)[0][0] if errors else "none"
    return (
        f"Latest session: exercise {exercises}; reps {len(reps)}; "
        f"average score {average}; most common issue: {top}."
    )


async def ask(db: AsyncSession, user: User, message: str, session_id: int | None) -> dict:
    """Nothing is stored unless the provider answers."""
    if session_id is not None:
        await session_service.owned(db, session_id, user.id)
    query = (
        select(ChatMessage)
        .where(ChatMessage.user_id == user.id)
        .order_by(ChatMessage.id.desc())
        .limit(HISTORY_LENGTH)
    )
    history = list(await db.scalars(query))[::-1]
    messages = [{"role": m.role, "content": sanitize(m.content, user.name)} for m in history]
    messages.append({"role": "user", "content": sanitize(message, user.name)})
    context = await _context(db, user.id, session_id)
    user_id = user.id
    await db.commit()  # do not hold a database connection while waiting for the provider
    try:
        reply = await get_chat_provider().reply(messages, context)
    except ProviderError as error:
        logger.warning("Chat provider failed: %s", error)
        raise ApiError(
            503, "assistant_unavailable", "The assistant is busy right now. Try again shortly."
        ) from error
    question = ChatMessage(user_id=user_id, session_id=session_id, role="user", content=message)
    answer = ChatMessage(user_id=user_id, session_id=session_id, role="assistant", content=reply)
    db.add(question)
    await db.flush()
    db.add(answer)
    await db.commit()
    return {"reply": reply, "message_id": answer.id}


async def history(db: AsyncSession, user_id: int, offset: int, limit: int) -> tuple[list, int]:
    """Newest first."""
    where = ChatMessage.user_id == user_id
    total = await db.scalar(select(func.count(ChatMessage.id)).where(where))
    query = select(ChatMessage).where(where).order_by(ChatMessage.id.desc())
    return list(await db.scalars(query.offset(offset).limit(limit))), total or 0


async def clear(db: AsyncSession, user_id: int) -> None:
    await db.execute(delete(ChatMessage).where(ChatMessage.user_id == user_id))
    await db.commit()
