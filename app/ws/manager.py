"""Which WebSocket connection is live for which session. In memory, for one server process."""

from typing import Protocol


class LiveConnection(Protocol):
    async def shutdown(self, code: int, reason: str) -> None:
        """Finish pending saves and close."""

    async def apply(self, change: str) -> None:
        """React to a REST change: 'paused', 'active' or 'new_set'."""


class ConnectionManager:
    def __init__(self) -> None:
        self._live: dict[int, LiveConnection] = {}

    async def register(self, session_id: int, connection: LiveConnection) -> None:
        """Only one connection per session: the older one is closed first."""
        old = self._live.get(session_id)
        self._live[session_id] = connection
        if old is not None:
            await old.shutdown(4409, "Replaced by a new connection")

    def unregister(self, session_id: int, connection: LiveConnection) -> None:
        if self._live.get(session_id) is connection:
            del self._live[session_id]

    async def close(self, session_id: int, reason: str) -> None:
        connection = self._live.pop(session_id, None)
        if connection is not None:
            await connection.shutdown(4409, reason)

    async def notify(self, session_id: int, change: str) -> None:
        connection = self._live.get(session_id)
        if connection is not None:
            await connection.apply(change)

    @property
    def count(self) -> int:
        return len(self._live)


manager = ConnectionManager()
