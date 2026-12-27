"""A computed stick figure doing squats, used by the demo client, load test and tests.

It is geometry, not a recording of a person, so it proves the plumbing and the maths,
not how well the models recognise real people.
"""

import math

WIDTH, HEIGHT = 640, 480
SHIN = THIGH = 100  # pixels
TORSO = 120


def squat_points(depth: float) -> dict[int, tuple[float, float]]:
    """Pixel positions for depth 0 (standing) to 1 (deep squat, knee about 80 degrees)."""
    lean = math.radians(50 * depth)  # thighs and shins rotate, torso leans forward
    thigh_angle = math.radians(65 * depth)
    shin_angle = math.radians(35 * depth)
    points = {}
    for side, x0 in ((0, 290), (1, 350)):  # left, right
        ankle = (x0, 440)
        knee = (ankle[0] + SHIN * math.sin(shin_angle), ankle[1] - SHIN * math.cos(shin_angle))
        hip = (knee[0] - THIGH * math.sin(thigh_angle), knee[1] - THIGH * math.cos(thigh_angle))
        shoulder = (hip[0] + TORSO * math.sin(lean), hip[1] - TORSO * math.cos(lean))
        elbow = (shoulder[0] + 10, shoulder[1] + 60)
        wrist = (elbow[0] + 10, elbow[1] + 55)
        # MediaPipe indices of the left side; the right side is one higher.
        left = {11: shoulder, 13: elbow, 15: wrist, 23: hip, 25: knee, 27: ankle}
        points |= {index + side: point for index, point in left.items()}
    return points


def squat_frame(index: int, timestamp_ms: int, depth: float, visibility: float = 0.99) -> dict:
    """One frame as the frontend would send it."""
    points = squat_points(depth)
    head = (320 + 60 * depth, points[11][1] - 40)
    landmarks = []
    for i in range(33):
        x, y = points.get(i, head)
        landmarks.append({"x": x / WIDTH, "y": y / HEIGHT, "z": 0.0, "visibility": visibility})
    return {
        "frame_index": index,
        "timestamp_ms": timestamp_ms,
        "frame_width": WIDTH,
        "frame_height": HEIGHT,
        "landmarks": landmarks,
    }
