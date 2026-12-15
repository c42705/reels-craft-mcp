#!/usr/bin/env python3
"""Sample frames from a video and detect faces using YuNet (OpenCV DNN).

Usage:
    tools/vision/.venv/bin/python tools/vision/detect_faces.py \
        --video RUTA --in SEG --out SEG --fps 1.0 --model RUTA

Output (stdout): JSON with frames, withFace, and samples array.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import cv2
import numpy as np


def main() -> None:
    parser = argparse.ArgumentParser(description="Detect faces in a video segment")
    parser.add_argument("--video", required=True, type=Path, help="Path to video file")
    parser.add_argument("--in", required=True, type=float, dest="in_sec", help="Start time in seconds")
    parser.add_argument("--out", required=True, type=float, dest="out_sec", help="End time in seconds")
    parser.add_argument("--fps", type=float, default=1.0, help="Sample rate (frames per second)")
    parser.add_argument("--model", required=True, type=Path, help="Path to YuNet ONNX model")
    args = parser.parse_args()

    video_path = Path(args.video)
    model_path = Path(args.model)
    if not video_path.is_file():
        print(json.dumps({"error": f"Video not found: {video_path}"}))
        sys.exit(1)
    if not model_path.is_file():
        print(json.dumps({"error": f"Model not found: {model_path}"}))
        sys.exit(1)

    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        print(json.dumps({"error": f"Cannot open video: {video_path}"}))
        sys.exit(1)

    fps = cap.get(cv2.CAP_PROP_FPS)
    if fps <= 0:
        fps = 30.0

    in_ms = args.in_sec * 1000.0
    out_ms = args.out_sec * 1000.0
    interval_ms = 1000.0 / max(0.1, args.fps)

    detector: cv2.FaceDetectorYN | None = None
    samples: list[dict] = []
    frames_total = 0
    frames_with_face = 0

    t_ms = in_ms
    while t_ms <= out_ms:
        cap.set(cv2.CAP_PROP_POS_MSEC, t_ms)
        ret, frame = cap.read()
        if not ret:
            t_ms += interval_ms
            continue

        frames_total += 1
        h, w = frame.shape[:2]

        # Resize to width 640 for speed
        scale = 640.0 / w
        new_w, new_h = 640, int(h * scale)
        small = cv2.resize(frame, (new_w, new_h))

        if detector is None:
            detector = cv2.FaceDetectorYN.create(
                str(model_path), "", (new_w, new_h),
                score_threshold=0.6, nms_threshold=0.3, top_k=5000,
            )
        else:
            detector.setInputSize((new_w, new_h))

        _, faces = detector.detect(small)

        face_data: dict = {"t": round(t_ms / 1000.0, 3), "face": False}
        if faces is not None and len(faces) > 0:
            # Pick the largest face (by area = w * h)
            best = max(faces, key=lambda f: f[2] * f[3])
            x, y, fw, fh, score = float(best[0]), float(best[1]), float(best[2]), float(best[3]), float(best[14]) if len(best) > 14 else float(best[4])
            face_data["face"] = True
            face_data["xRatio"] = round((x + fw / 2) / new_w, 4)
            face_data["yRatio"] = round((y + fh / 2) / new_h, 4)
            face_data["wRatio"] = round(fw / new_w, 4)
            face_data["score"] = round(score, 4)
            frames_with_face += 1
        else:
            face_data["xRatio"] = 0.5
            face_data["yRatio"] = 0.5
            face_data["wRatio"] = 0.0
            face_data["score"] = 0.0

        samples.append(face_data)
        t_ms += interval_ms

    cap.release()

    result = {
        "frames": frames_total,
        "withFace": frames_with_face,
        "samples": samples,
    }
    print(json.dumps(result))


if __name__ == "__main__":
    main()
