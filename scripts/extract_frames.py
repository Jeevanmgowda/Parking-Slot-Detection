"""Extract every Nth frame of a video (for slot drawing, labelling and evaluation).

    python scripts/extract_frames.py data/lot.mp4 data/frames --every 30 --max 100
"""
import argparse
import os

import cv2

ap = argparse.ArgumentParser()
ap.add_argument("video"); ap.add_argument("outdir")
ap.add_argument("--every", type=int, default=30); ap.add_argument("--max", type=int, default=100)
a = ap.parse_args()
os.makedirs(a.outdir, exist_ok=True)
cap, i, saved = cv2.VideoCapture(a.video), 0, 0
while saved < a.max:
    ok, f = cap.read()
    if not ok:
        break
    if i % a.every == 0:
        cv2.imwrite(os.path.join(a.outdir, f"frame_{saved:04d}.jpg"), f)
        saved += 1
    i += 1
print(f"saved {saved} frames to {a.outdir}")
