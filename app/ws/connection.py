"""One live workout connection.

Three tasks share the work:

* receiver  - reads the socket, answers pings, applies the frame-rate cap and back-pressure
* processor - takes frames and control messages in order and runs the analyzer in a thread
* writer    - saves finished reps in order, so the frame loop never waits for the database
"""

import asyncio
import json
import logging
import time
from collections import deque

import anyio
from fastapi import WebSocket, WebSocketDisconnect
from pydantic import BaseModel, ValidationError

from app.analyzers.factory import get_analyzer
from app.analyzers.schemas import FrameIn, FrameResult, RepEvent
from app.core.config import get_settings
from app.core.errors import ApiError
from app.db.session import session_factory
from app.schemas.session import SummaryOut
from app.services import live
from app.services import sessions as session_service
from app.ws import messages as m
from app.ws.manager import manager

logger = logging.getLogger("app.ws")

AUTH_TIMEOUT_S = 5
MAX_MESSAGE_BYTES = 16 * 1024
MAX_QUEUED_FRAMES = 2
MAX_INVALID_IN_A_ROW = 20
MISMATCH_FRAMES = 30
NO_PERSON_FRAMES = 15
WARNING_GAP_S = 5.0
HEARTBEAT_GAP_S = 5.0


def percentile(values: list[float], share: float) -> float:
    """Nearest-rank percentile."""
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, int(share * len(ordered)))]


class Connection:
    def __init__(self, socket: WebSocket, session_id: int) -> None:
        self.socket = socket
        self.session_id = session_id
        self.user_id = 0
        self.paused = False
        self.inbox: deque[tuple[str, object]] = deque()
        self.wake = asyncio.Event()
        self.queued_frames = 0
        self.saves: asyncio.Queue[tuple[int, RepEvent, int]] = asyncio.Queue()
        self.send_lock = asyncio.Lock()
        self.ending: asyncio.Future[tuple[int, str, bool]] = (
            asyncio.get_running_loop().create_future()
        )
        self.finished = asyncio.Event()
        self.started = False
        self.latencies: list[float] = []
        self.invalid_in_a_row = 0
        self.accepted_at: deque[float] = deque()
        self.warned_at: dict[str, float] = {}
        self.beat_at = 0.0
        self.no_person = 0
        self.mismatches = 0
        self.mismatch_sent = False
        self.last_frame_index = 0

    # --- outside control ----------------------------------------------------

    def end(self, code: int, reason: str, interrupted: bool = False) -> None:
        """Ask the connection to close. The first request wins."""
        if not self.ending.done():
            self.ending.set_result((code, reason, interrupted))

    async def shutdown(self, code: int, reason: str) -> None:
        """Used by the manager: close and wait until every pending rep is saved."""
        self.end(code, reason)
        if self.started:
            await self.finished.wait()

    async def apply(self, change: str) -> None:
        """A change made through the REST API."""
        if change == "new_set":
            self._enqueue("reload", None)
        else:
            self.paused = change == "paused"
            await self.send(m.StateMsg(status=change))

    # --- sending ------------------------------------------------------------

    async def send(self, message: BaseModel) -> None:
        try:
            async with self.send_lock:
                await self.socket.send_text(message.model_dump_json())
        except (WebSocketDisconnect, RuntimeError):
            self.end(1000, "Client gone", interrupted=True)

    async def error(self, code: str, text: str) -> None:
        await self.send(m.ErrorMsg(code=code, message=text))

    async def warn(self, code: str, text: str) -> None:
        """At most one warning of each kind per 5 seconds."""
        now = time.monotonic()
        if now - self.warned_at.get(code, -WARNING_GAP_S) >= WARNING_GAP_S:
            self.warned_at[code] = now
            await self.send(m.WarningMsg(code=code, message=text))

    async def _refuse(self, code: int, reason: str) -> None:
        try:
            await self.socket.close(code, reason)
        except (WebSocketDisconnect, RuntimeError):
            pass

    # --- setup --------------------------------------------------------------

    async def _authenticate(self) -> bool:
        try:
            raw = await asyncio.wait_for(self.socket.receive_text(), AUTH_TIMEOUT_S)
        except TimeoutError:
            await self._refuse(4408, "Authentication timeout")
            return False
        except (WebSocketDisconnect, KeyError):
            return False
        try:
            token = m.AuthMsg.model_validate_json(raw).token
        except ValidationError:
            await self._refuse(4401, "The first message must be auth")
            return False
        user_id = await live.authenticate(token)
        if user_id is None:
            await self._refuse(4401, "Invalid token")
            return False
        self.user_id = user_id
        return True

    async def _load_set(self, resumed: bool | None = None) -> None:
        """Start a fresh analyzer for the current set and tell the client."""
        context = await live.activate(self.session_id)
        self.set_id = context.set_id
        self.cue_ids = context.cue_ids
        self.analyzer = get_analyzer(seed=self.session_id)
        self.analyzer.start(context.exercise, starting_rep_count=context.last_rep_number)
        self.paused = context.status == "paused"
        self.mismatches, self.mismatch_sent = 0, False
        await self.send(
            m.ReadyMsg(
                session_id=self.session_id,
                set_id=context.set_id,
                set_number=context.set_number,
                exercise=context.exercise.slug,
                resumed=context.last_rep_number > 0 if resumed is None else resumed,
                last_rep_number=context.last_rep_number,
            )
        )
        if self.paused:
            await self.send(m.StateMsg(status="paused"))

    async def run(self) -> None:
        await self.socket.accept()
        if not await self._authenticate():
            return
        state = await live.check_session(self.user_id, self.session_id)
        if state != "ok":
            code = 4404 if state == "missing" else 4409
            await self._refuse(code, "Session not found" if code == 4404 else "Session finished")
            return

        self.started = True
        tasks: list[asyncio.Task] = []
        try:
            await manager.register(self.session_id, self)  # waits for an older connection
            if await live.check_session(self.user_id, self.session_id) != "ok":
                self.end(4409, "Session finished")
            else:
                await self._load_set()
                tasks = [
                    asyncio.create_task(self._guard(job()))
                    for job in (self._receive, self._process, self._write)
                ]
            await asyncio.wait([self.ending])
        finally:
            # Shielded so that a server shutting down cannot lose reps still waiting to be saved.
            with anyio.CancelScope(shield=True):
                await self._close(tasks)

    async def _guard(self, job) -> None:
        """An unexpected error in any task closes the connection instead of hanging it."""
        try:
            await job
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Workout connection %s failed", self.session_id)
            self.end(1011, "Internal error", interrupted=True)

    async def _close(self, tasks: list[asyncio.Task]) -> None:
        code, reason, interrupted = (
            self.ending.result() if self.ending.done() else (1011, "Internal error", True)
        )
        try:
            if tasks:
                receiver, processor, writer = tasks
                receiver.cancel()
                self.wake.set()  # lets the processor see that we are ending
                await asyncio.gather(receiver, processor, return_exceptions=True)
                await self.saves.join()
                writer.cancel()
                await asyncio.gather(writer, return_exceptions=True)
            if interrupted:
                await live.mark_interrupted(self.session_id)
            if self.latencies:
                p50 = percentile(self.latencies, 0.50)
                p95 = percentile(self.latencies, 0.95)
                logger.info(
                    "session=%s frames=%d processing_ms p50=%.2f p95=%.2f",
                    self.session_id, len(self.latencies), p50, p95,
                )  # fmt: skip
                await live.save_latency(self.session_id, p50, p95)
            await self._refuse(code, reason)
        finally:
            manager.unregister(self.session_id, self)
            self.finished.set()

    # --- receiver -----------------------------------------------------------

    def _enqueue(self, kind: str, item: object) -> None:
        self.inbox.append((kind, item))
        self.wake.set()

    async def _receive(self) -> None:
        idle = get_settings().WS_IDLE_TIMEOUT_S
        while True:
            try:
                event = await asyncio.wait_for(self.socket.receive(), None if self.paused else idle)
            except TimeoutError:
                if self.paused:  # paused while we were waiting
                    continue
                self.end(1000, "Idle timeout", interrupted=True)
                return
            if event["type"] == "websocket.disconnect":
                self.end(1000, "Client disconnected", interrupted=True)
                return
            await self._on_message(event.get("text"))

    async def _on_message(self, text: str | None) -> None:
        now = time.monotonic()
        if now - self.beat_at >= HEARTBEAT_GAP_S:
            self.beat_at = now
            await live.heartbeat(self.session_id)

        message = self._parse(text)
        if message is None:
            self.invalid_in_a_row += 1
            await self.error("invalid_message", "Message could not be understood")
            if self.invalid_in_a_row >= MAX_INVALID_IN_A_ROW:
                self.end(1011, "Too many invalid messages", interrupted=True)
            return
        self.invalid_in_a_row = 0

        if isinstance(message, m.FrameMsg):
            await self._accept_frame(message.data)
        elif message.type == "ping":
            await self.send(m.PongMsg())
        else:
            self._enqueue("control", message)

    def _parse(self, text: str | None):
        if text is None or len(text.encode()) > MAX_MESSAGE_BYTES:
            return None
        try:
            return m.client_message.validate_python(json.loads(text))
        except (ValueError, ValidationError, RecursionError):
            return None

    async def _accept_frame(self, frame: FrameIn) -> None:
        now = time.monotonic()
        while self.accepted_at and now - self.accepted_at[0] >= 1.0:
            self.accepted_at.popleft()
        if len(self.accepted_at) >= get_settings().WS_MAX_FPS:
            return  # over the cap: dropped silently
        self.accepted_at.append(now)

        busy = self.queued_frames >= MAX_QUEUED_FRAMES
        if busy:  # drop the oldest waiting frame so latency cannot build up
            oldest = next(i for i, (kind, _) in enumerate(self.inbox) if kind == "frame")
            del self.inbox[oldest]
            self.queued_frames -= 1
        self.queued_frames += 1
        self._enqueue("frame", frame)
        if busy:
            await self.warn("server_busy", "Skipping frames to keep up")

    # --- processor ----------------------------------------------------------

    async def _process(self) -> None:
        while not self.ending.done():
            if not self.inbox:
                self.wake.clear()
                await self.wake.wait()
                continue
            kind, item = self.inbox.popleft()
            if kind == "frame":
                self.queued_frames -= 1
                if not self.paused:
                    await self._on_frame(item)
            elif kind == "reload":
                await self._finish_set()
                await self.saves.join()
                await self._load_set(resumed=False)
            else:
                await self._on_control(item)

    async def _finish_set(self) -> None:
        """Save repetitions an analyzer was still holding when the set ends."""
        finish = getattr(self.analyzer, "finish", None)
        if finish:
            for rep in await anyio.to_thread.run_sync(finish):
                self.saves.put_nowait((self.set_id, rep, self.last_frame_index))

    async def _on_frame(self, frame: FrameIn) -> None:
        self.last_frame_index = frame.frame_index
        result: FrameResult = await anyio.to_thread.run_sync(self.analyzer.process_frame, frame)
        self.latencies.append(result.processing_ms)
        if result.rep_event:
            self.saves.put_nowait((self.set_id, result.rep_event, frame.frame_index))
        await self.send(m.ResultMsg(data=result))

        self.no_person = 0 if result.person_detected else self.no_person + 1
        if self.no_person >= NO_PERSON_FRAMES:
            await self.warn("no_person", "Step back into the camera view")
        if result.exercise_matches_selection is False:
            self.mismatches += 1
            if self.mismatches >= MISMATCH_FRAMES and not self.mismatch_sent:
                self.mismatch_sent = True
                await self.send(
                    m.WarningMsg(
                        code="exercise_mismatch",
                        message="This looks like a different exercise from the one you picked",
                    )
                )
        elif result.exercise_matches_selection:
            self.mismatches = 0

    async def _on_control(self, message: m.ControlMsg) -> None:
        try:
            async with session_factory() as db:
                ids = (self.user_id, self.session_id)
                if message.type == "pause":
                    await session_service.pause(db, *ids)
                    self.paused = True
                    await self.send(m.StateMsg(status="paused"))
                elif message.type == "resume":
                    await session_service.resume(db, *ids)
                    self.paused = False
                    await self.send(m.StateMsg(status="active"))
                elif message.type == "next_set":
                    await self._finish_set()
                    await self.saves.join()
                    await session_service.add_set(
                        db, *ids, message.exercise_slug, message.target_reps
                    )
                    await self._load_set(resumed=False)
                elif message.type == "stop":
                    await self._finish_set()
                    await self.saves.join()
                    summary = await session_service.stop(db, *ids)
                    data = SummaryOut.model_validate(summary).model_dump(mode="json")
                    await self.send(m.SummaryMsg(data=data))
                    await self.send(m.StateMsg(status="completed"))
                    self.end(1000, "Session completed")
        except ApiError as error:
            await self.error(error.code, error.message)

    # --- writer -------------------------------------------------------------

    async def _write(self) -> None:
        while True:
            set_id, rep, frame_index = await self.saves.get()
            try:
                async with session_factory() as db:
                    await session_service.save_rep(
                        db, self.session_id, set_id, rep, self.cue_ids, frame_index
                    )
            except Exception:  # keep saving later reps even if one fails
                logger.exception("Could not save rep of session %s", self.session_id)
            finally:
                self.saves.task_done()
