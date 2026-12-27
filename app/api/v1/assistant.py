"""Chatbot and cue ratings."""

from fastapi import APIRouter, Request

from app.api.deps import ERROR_RESPONSES, CurrentUser, DbDep, PageDep
from app.core.ratelimit import limiter, user_or_ip
from app.schemas.chat import ChatIn, ChatMessageOut, ChatOut, RatingIn
from app.schemas.common import Message, Page
from app.services import chat, feedback

router = APIRouter(tags=["assistant"], responses=ERROR_RESPONSES)


@router.post("/chat", response_model=ChatOut)
@limiter.limit("20/hour", key_func=user_or_ip)
async def send_message(request: Request, body: ChatIn, user: CurrentUser, db: DbDep):
    """Ask about exercise technique. Not medical advice."""
    return await chat.ask(db, user, body.message, body.session_id)


@router.get("/chat/history", response_model=Page[ChatMessageOut])
async def history(user: CurrentUser, db: DbDep, page: PageDep):
    items, total = await chat.history(db, user.id, page.offset, page.page_size)
    return Page(items=items, page=page.page, page_size=page.page_size, total=total)


@router.delete("/chat/history", response_model=Message)
async def clear_history(user: CurrentUser, db: DbDep):
    await chat.clear(db, user.id)
    return Message(message="Chat history deleted")


@router.put("/feedback/{feedback_id}/rating", response_model=Message)
async def rate_feedback(feedback_id: int, body: RatingIn, user: CurrentUser, db: DbDep):
    await feedback.rate(db, user.id, feedback_id, body.helpful)
    return Message(message="Rating saved")
