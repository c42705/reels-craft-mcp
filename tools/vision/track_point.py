"""Follow a point of a video with optical flow. Runs in tools/vision/.venv; nothing leaves the computer.

    python track_point.py --video v.mp4 --x 0.5 --y 0.8 --at 1.2   ->  [[second, x, y], ...] in pixels
"""

import argparse
import json
import sys

import cv2
import numpy as np

SIZE = 480


def walk(frames: list, start: int, point: np.ndarray, step: int) -> dict:
    """Median motion of the corners around the point; keeps the last position when they are lost."""
    out, at, i = {}, point.copy(), start
    h, w = frames[0].shape
    while 0 <= i + step < len(frames):
        mask = np.zeros((h, w), np.uint8)
        cv2.circle(mask, (int(at[0]), int(at[1])), 34, 255, -1)
        seeds = cv2.goodFeaturesToTrack(frames[i], 40, 0.01, 3, mask=mask)
        if seeds is not None:
            moved, ok, _ = cv2.calcOpticalFlowPyrLK(frames[i], frames[i + step], seeds, None, winSize=(21, 21), maxLevel=3)
            good = ok.ravel() == 1
            if good.sum() >= 3:
                at = at + np.median((moved - seeds)[good].reshape(-1, 2), axis=0)
        i += step
        out[i] = at.copy()
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--video", required=True)
    for name in ("--x", "--y", "--at"):
        ap.add_argument(name, type=float, required=True)
    args = ap.parse_args()
    cap = cv2.VideoCapture(args.video)
    fps, frames, scale = cap.get(cv2.CAP_PROP_FPS) or 30, [], 1.0
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        scale = frame.shape[1] / SIZE
        frames.append(cv2.cvtColor(cv2.resize(frame, (SIZE, round(frame.shape[0] / scale))), cv2.COLOR_BGR2GRAY))
    if not frames:
        raise SystemExit("video vacio")
    start = min(len(frames) - 1, round(args.at * fps))
    h, w = frames[0].shape
    point = np.array([args.x * w, args.y * h])
    path = {start: point, **walk(frames, start, point, 1), **walk(frames, start, point, -1)}
    keys = [i for i in sorted(path) if i % 3 == 0 or i == start]
    json.dump([[round(i / fps, 3), round(float(path[i][0]) * scale, 1), round(float(path[i][1]) * scale, 1)] for i in keys], sys.stdout)


if __name__ == "__main__":
    main()
