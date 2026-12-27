"""Stream a synthetic workout to a running server and print what comes back.

The landmarks are computed, not filmed: a stick figure squatting. With ANALYZER=dummy the results
are invented by the dummy analyzer; with ANALYZER=real the figure is analysed like a person.

Run with:  python -m scripts.demo_client --url http://localhost:8000 --reps 10
"""

import argparse
import asyncio
import json
import math
import sys

import httpx
import websockets

from scripts.synthetic import squat_frame

EMAIL = "demo@fitcoach.test"
PASSWORD = "Demo-passw0rd"  # development only


def sign_in(api: httpx.Client) -> dict:
    """Register the demo user, or log in if it exists. Returns the auth header."""
    api.post("/auth/register", json={"name": "Demo User", "email": EMAIL, "password": PASSWORD})
    response = api.post("/auth/login", json={"email": EMAIL, "password": PASSWORD})
    response.raise_for_status()
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def start(api: httpx.Client, headers: dict, exercise: str, reps: int) -> dict:
    """Start a session, closing one left over from an earlier run."""
    body = {"exercise_slug": exercise, "target_reps": reps}
    response = api.post("/sessions/start", json=body, headers=headers)
    if response.status_code == 409:
        old = response.json()["error"]["details"]["session_id"]
        api.post(f"/sessions/{old}/stop", headers=headers)
        response = api.post("/sessions/start", json=body, headers=headers)
    response.raise_for_status()
    return response.json()


async def stream(ws_url: str, token: str, reps: int, fps: float) -> dict:
    """Send frames at the given rate until enough reps are counted, then stop."""
    period_s = 3.0  # one squat takes 3 seconds
    async with websockets.connect(ws_url) as ws:
        await ws.send(json.dumps({"type": "auth", "token": token}))
        done = asyncio.Event()
        summary: dict = {}

        async def send_frames() -> None:
            index = 0
            limit = int((reps + 3) * period_s * fps)  # never run for ever
            while not done.is_set() and index < limit:
                seconds = index / fps
                depth = (1 - math.cos(2 * math.pi * seconds / period_s)) / 2
                frame = squat_frame(index, round(seconds * 1000), depth)
                await ws.send(json.dumps({"type": "frame", "data": frame}))
                index += 1
                await asyncio.sleep(1 / fps)
            await ws.send(json.dumps({"type": "stop"}))

        sender = asyncio.create_task(send_frames())
        try:
            async for raw in ws:
                message = json.loads(raw)
                if message["type"] == "result":
                    rep = message["data"]["rep_event"]
                    if rep:
                        cues = ", ".join(c["message"] for c in rep["cues"]) or "good form"
                        print(f"rep {rep['rep_number']:>2}  score {rep['quality_score']}  {cues}")
                    if message["data"]["rep_count"] >= reps:
                        done.set()
                elif message["type"] == "summary":
                    summary = message["data"]
                elif message["type"] == "state" and message["status"] == "completed":
                    break
                elif message["type"] in ("error", "warning"):
                    print(f"{message['type']}: {message['message']}")
        finally:
            done.set()
            await sender
        return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--url", default="http://localhost:8000")
    parser.add_argument("--exercise", default="squat")
    parser.add_argument("--reps", type=int, default=10)
    parser.add_argument("--fps", type=float, default=15)
    args = parser.parse_args()
    try:
        with httpx.Client(base_url=f"{args.url}/api/v1", timeout=10) as api:
            headers = sign_in(api)
            started = start(api, headers, args.exercise, args.reps)
    except httpx.HTTPError as error:
        sys.exit(f"Could not talk to {args.url}: {error}")
    token = headers["Authorization"].removeprefix("Bearer ")
    summary = asyncio.run(stream(started["ws_url"], token, args.reps, args.fps))
    session = summary.get("session", {})
    print(
        f"\nSession {session.get('id')}: {session.get('total_reps')} reps, "
        f"average score {session.get('avg_quality_score')}, "
        f"about {summary.get('calories_est')} kcal (estimate)"
    )


if __name__ == "__main__":
    main()
