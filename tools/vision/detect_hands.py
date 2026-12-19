#!/usr/bin/env python3
"""Find the hands of the presenter and their strong gestures. Runs locally; prints JSON.

A gesture is a fast hand movement: when it peaks, where it starts and ends, and which way it goes. Positions are
fractions of the frame (0-1), y down. Directions are as seen on screen.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
import types

import cv2

try:
    import matplotlib  # noqa: F401
except ImportError:  # MediaPipe only wants it to draw; a stand-in saves 100 MB
    for name in ("matplotlib", "matplotlib.pyplot"):
        sys.modules[name] = types.ModuleType(name)
    sys.modules["matplotlib"].pyplot = sys.modules["matplotlib.pyplot"]

import mediapipe as mp  # noqa: E402

TIPS, KNUCKLES = (8, 12, 16, 20), (6, 10, 14, 18)
PALM = (0, 5, 9, 13, 17)
FAST, SLOW = 0.9, 0.35  # frame widths per second: where a gesture starts to count, and where it ends
NAMES = ("right", "down-right", "down", "down-left", "left", "up-left", "up", "up-right")


def read(video: str, a: float, b: float, fps: float) -> tuple[list[dict], float]:
    cap = cv2.VideoCapture(video)
    native = cap.get(cv2.CAP_PROP_FPS) or 30
    total = cap.get(cv2.CAP_PROP_FRAME_COUNT) / native
    b = min(b, total) if b else total
    step = max(1, round(native / fps))
    cap.set(cv2.CAP_PROP_POS_FRAMES, round(a * native))
    out, i, ratio = [], round(a * native), 16 / 9
    with mp.solutions.hands.Hands(static_image_mode=False, max_num_hands=2, model_complexity=1, min_detection_confidence=0.5, min_tracking_confidence=0.4) as model:
        while i / native < b:
            if not cap.grab():
                break
            if i % step == 0:
                ok, frame = cap.retrieve()
                if not ok:
                    break
                h, w = frame.shape[:2]
                ratio = h / w
                found = model.process(cv2.cvtColor(cv2.resize(frame, (480, round(480 * ratio))), cv2.COLOR_BGR2RGB))
                hands = []
                for lm in found.multi_hand_landmarks or []:
                    p = lm.landmark
                    wrist = p[0]
                    reach = [math.hypot(p[t].x - wrist.x, (p[t].y - wrist.y) * ratio) > 1.1 * math.hypot(p[k].x - wrist.x, (p[k].y - wrist.y) * ratio) for t, k in zip(TIPS, KNUCKLES)]
                    hands.append({"x": sum(p[j].x for j in PALM) / 5, "y": sum(p[j].y for j in PALM) / 5, "fingers": sum(reach)})
                out.append({"t": i / native, "hands": hands})
            i += 1
    cap.release()
    return out, ratio


def tracks(frames: list[dict], reach: float = 0.28) -> list[list[dict]]:
    """Join the detections of each hand through time by closeness."""
    live: list[list[dict]] = []
    done: list[list[dict]] = []
    for f in frames:
        free = [dict(h, t=f["t"]) for h in f["hands"]]
        for tr in list(live):
            if f["t"] - tr[-1]["t"] > 0.25:
                live.remove(tr)
                done.append(tr)
                continue
            if free:
                best = min(free, key=lambda h: math.hypot(h["x"] - tr[-1]["x"], h["y"] - tr[-1]["y"]))
                if math.hypot(best["x"] - tr[-1]["x"], best["y"] - tr[-1]["y"]) < reach:
                    free.remove(best)
                    tr.append(best)
        live += [[h] for h in free]
    return [t for t in done + live if len(t) >= 4]


def gestures(track: list[dict], ratio: float) -> list[dict]:
    speed = [0.0]
    for p, q in zip(track, track[1:]):
        speed.append(math.hypot(q["x"] - p["x"], (q["y"] - p["y"]) * ratio) / max(1e-3, q["t"] - p["t"]))
    out, i = [], 1
    while i < len(track):
        if speed[i] < FAST:
            i += 1
            continue
        a = b = i
        # One gesture keeps its direction; a hand that comes back starts another one.
        def way(j: int) -> float:
            return math.atan2((track[j]["y"] - track[j - 1]["y"]) * ratio, track[j]["x"] - track[j - 1]["x"])
        def same(j: int) -> bool:
            return abs(math.remainder(way(j) - way(i), math.tau)) < 1.2
        while a > 1 and speed[a - 1] > SLOW and same(a - 1):
            a -= 1
        while b + 1 < len(track) and speed[b + 1] > SLOW and same(b + 1):
            b += 1
        p, q = track[a - 1], track[b]
        dx, dy = q["x"] - p["x"], (q["y"] - p["y"]) * ratio
        size = math.hypot(dx, dy)
        if size >= 0.12:
            peak = max(range(a, b + 1), key=lambda j: speed[j])
            out.append({"start": round(p["t"], 3), "peak": round(track[peak]["t"], 3), "end": round(q["t"], 3), "direction": NAMES[round(math.atan2(dy, dx) / (math.pi / 4)) % 8],
                        "size": round(size, 3), "speed": round(speed[peak], 2), "from": [round(p["x"], 3), round(p["y"], 3)], "to": [round(q["x"], 3), round(q["y"], 3)], "fingers": track[peak]["fingers"],
                        "path": [[round(h["t"], 3), round(h["x"], 3), round(h["y"], 3)] for h in track[a - 1:b + 1]]})
        i = b + 1
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--video", required=True)
    ap.add_argument("--in", dest="a", type=float, default=0)
    ap.add_argument("--out", dest="b", type=float, default=0)
    ap.add_argument("--fps", type=float, default=15)
    args = ap.parse_args()
    frames, ratio = read(args.video, args.a, args.b, args.fps)
    found = sorted((g for t in tracks(frames) for g in gestures(t, ratio)), key=lambda g: g["peak"])
    seen = sum(bool(f["hands"]) for f in frames)
    json.dump({"frames": len(frames), "withHands": round(seen / max(1, len(frames)), 3), "gestures": found}, sys.stdout)


if __name__ == "__main__":
    main()
