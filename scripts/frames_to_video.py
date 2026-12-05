"""Stitch a time-ordered folder of stills (e.g. one PKLot day, one photo every 5 min) into a demo video.

    python scripts/frames_to_video.py --src .../UFPR05/Sunny/2013-03-13 --out data/demo.mp4 --fps 2

PKLot is a photo every ~5 minutes, not real video, so run the detector on it with `--debounce 1`
(debounce assumes consecutive video frames).
"""
import argparse
import glob
import os

import cv2


def build(src, out, fps=2.0, limit=0):
    files = sorted(glob.glob(os.path.join(src, "*.jpg")) + glob.glob(os.path.join(src, "*.png")))
    if limit:
        files = files[:limit]
    if not files:
        raise SystemExit(f"no images in {src}")
    first = cv2.imread(files[0])
    h, w = first.shape[:2]
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    vw = cv2.VideoWriter(out, cv2.VideoWriter_fourcc(*"mp4v"), fps, (w, h))
    n = 0
    for f in files:
        img = cv2.imread(f)
        if img is None:
            continue
        if img.shape[:2] != (h, w):
            img = cv2.resize(img, (w, h))
        vw.write(img)
        n += 1
    vw.release()
    return n, (w, h)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True)
    ap.add_argument("--out", default="data/demo.mp4")
    ap.add_argument("--fps", type=float, default=2.0)
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()
    n, (w, h) = build(a.src, a.out, a.fps, a.limit)
    print(f"wrote {n} frames ({w}x{h}) at {a.fps} fps -> {a.out}")


if __name__ == "__main__":
    main()
