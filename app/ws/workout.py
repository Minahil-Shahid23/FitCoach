"""The /ws/workout route."""

from fastapi import APIRouter, WebSocket

from app.ws.connection import Connection

router = APIRouter()


@router.websocket("/ws/workout")
async def workout(socket: WebSocket, session_id: int = 0) -> None:
    """Live analysis of one workout session. The token is sent in the first message, not the URL."""
    await Connection(socket, session_id).run()
