"""The frame queue never holds more than two frames, so delay cannot pile up."""

import asyncio

from app.ws.connection import Connection
from tests.helpers import frame


def test_oldest_frame_is_dropped_and_busy_warning_is_throttled(monkeypatch):
    async def scenario():
        connection = Connection(socket=None, session_id=1)
        sent = []

        async def send(message):
            sent.append(message)

        monkeypatch.setattr(connection, "send", send)
        for index in range(8):
            await connection._accept_frame(frame(index))
        queued = [item.frame_index for kind, item in connection.inbox if kind == "frame"]
        return queued, sent

    queued, sent = asyncio.run(scenario())
    assert queued == [6, 7]
    assert [m.code for m in sent] == ["server_busy"]
