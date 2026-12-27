"""Stream synthetic squats from several clients at once and measure the round trip.

    python -m scripts.load_test --url http://localhost:8000 --clients 10 --seconds 60

Run it on the server machine: it creates its own accounts directly in the database (the register
and login rate limits would otherwise stop it), so it needs the same DATABASE_URL and JWT_SECRET.
"""

import argparse
import asyncio
import json
import math
import os
import platform
import time
from pathlib import Path
from statistics import quantiles

import websockets

from app.core.config import get_settings
from app.core.security import create_access_token, hash_password
from app.db.models.identity import User, UserProfile
from app.db.session import dispose_engine, session_factory
from app.repositories import users as users_repo
from app.services import sessions
from scripts.synthetic import squat_frame


async def prepare(number: int) -> tuple[int, str]:
    """Make sure load user `number` exists and has a fresh session. Returns session id, token."""
    email = f"load{number}@fitcoach.test"
    async with session_factory() as db:
        user = await users_repo.get_by_email(db, email)
        if user is None:
            user = User(
                email=email,
                name=f"Load {number}",
                password_hash=hash_password(os.urandom(16).hex()),
                profile=UserProfile(),
            )
            db.add(user)
            await db.commit()
        for old in await sessions.repo.open_sessions(db, user.id):
            await sessions.finalize(db, old.id)
        session, _ = await sessions.start_session(db, user, "squat", 100)
        return session.id, create_access_token(user.id, user.role)


async def client(url: str, session_id: int, token: str, seconds: float, fps: float) -> dict:
    """One simulated phone camera."""
    sent_at: dict[int, float] = {}
    round_trips: list[float] = []
    reps, errors = 0, []
    async with websockets.connect(f"{url}/ws/workout?session_id={session_id}") as ws:
        await ws.send(json.dumps({"type": "auth", "token": token}))

        async def send() -> None:
            start = time.perf_counter()
            for index in range(int(seconds * fps)):
                await asyncio.sleep(max(0.0, start + index / fps - time.perf_counter()))
                depth = (1 - math.cos(2 * math.pi * index / fps / 3.0)) / 2
                frame = squat_frame(index, round(index * 1000 / fps), depth)
                sent_at[index] = time.perf_counter()
                await ws.send(json.dumps({"type": "frame", "data": frame}))
            await asyncio.sleep(1)  # let the last answers arrive
            await ws.send(json.dumps({"type": "stop"}))

        sender = asyncio.create_task(send())
        async for raw in ws:
            message = json.loads(raw)
            if message["type"] == "result":
                index = message["data"]["frame_index"]
                round_trips.append((time.perf_counter() - sent_at[index]) * 1000)
                reps = message["data"]["rep_count"]
            elif message["type"] == "error":
                errors.append(message["code"])
            elif message["type"] == "state" and message["status"] == "completed":
                break
        await sender
    return {"sent": len(sent_at), "round_trips": round_trips, "reps": reps, "errors": errors}


def report(results: list[dict], args: argparse.Namespace) -> str:
    trips = [t for r in results for t in r["round_trips"]]
    sent = sum(r["sent"] for r in results)
    errors = [e for r in results for e in r["errors"]]
    cuts = quantiles(trips, n=100)
    return "\n".join(
        [
            "# Load test",
            "",
            f"Analyzer: `{get_settings().ANALYZER}`. {args.clients} clients, {args.fps:g} frames",
            f"per second each, {args.seconds:g} seconds, synthetic squat landmarks.",
            f"Machine: {os.cpu_count()} CPU cores ({platform.machine()}); the load generator ran",
            "on the same machine as the server and PostgreSQL.",
            "",
            "| Measure | Value |",
            "|---|---|",
            f"| Frames sent | {sent} |",
            f"| Frames answered | {len(trips)} ({len(trips) / sent:.1%}) |",
            f"| Round trip p50 | {cuts[49]:.1f} ms |",
            f"| Round trip p95 | {cuts[94]:.1f} ms |",
            f"| Round trip max | {max(trips):.1f} ms |",
            f"| Reps counted per client | {[r['reps'] for r in results]} |",
            f"| Errors | {len(errors)} |",
            "",
        ]
    )


async def run(args: argparse.Namespace) -> str:
    prepared = [await prepare(n) for n in range(args.clients)]
    await dispose_engine()
    ws_url = args.url.replace("http", "ws", 1)
    results = await asyncio.gather(
        *(client(ws_url, sid, token, args.seconds, args.fps) for sid, token in prepared)
    )
    return report(results, args)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--url", default="http://localhost:8000")
    parser.add_argument("--clients", type=int, default=10)
    parser.add_argument("--seconds", type=float, default=60)
    parser.add_argument("--fps", type=float, default=15)
    parser.add_argument("--out", default="docs/LOAD_TEST.md")
    if get_settings().ENV == "prod":
        raise SystemExit("Do not load-test production with this script.")
    args = parser.parse_args()
    text = asyncio.run(run(args))
    Path(args.out).write_text(text)
    print(text)


if __name__ == "__main__":
    main()
