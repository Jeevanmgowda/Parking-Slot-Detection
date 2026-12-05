"""Generate a synthetic top-view parking video + slots.json so the full pipeline runs with NO real footage.
Cars are plain rectangles, so pretrained YOLO will NOT detect them: this clip is only for testing the
slot tool, baseline and UI plumbing. The real demo needs real footage (PKLot / CNRPark-EXT / top-view clip).

    python scripts/make_sample_video.py
"""
import os
import random
import sys

import cv2
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from detector.common import DATA_DIR, save_slots  # noqa: E402

W, H, COLS, ROWS = 1280, 720, 8, 2
slots = []
for r in range(ROWS):
    for c in range(COLS):
        x, y = 80 + c * 140, 120 + r * 300
        slots.append({"id": f"A{r * COLS + c + 1}", "polygon": [(x, y), (x + 120, y), (x + 120, y + 200), (x, y + 200)]})
save_slots(os.path.join(DATA_DIR, "slots_sample.json"), "lot_sample", (W, H), slots)

occ = {s["id"]: random.random() < 0.6 for s in slots}
out = cv2.VideoWriter(os.path.join(DATA_DIR, "sample_lot.mp4"), cv2.VideoWriter_fourcc(*"mp4v"), 10, (W, H))
for f in range(150):
    if f % 20 == 0:
        k = random.choice(list(occ)); occ[k] = not occ[k]
    img = np.full((H, W, 3), (90, 90, 90), np.uint8)
    for s in slots:
        pts = np.array(s["polygon"], np.int32)
        cv2.polylines(img, [pts], True, (255, 255, 255), 2)
        if occ[s["id"]]:
            x1, y1 = pts.min(axis=0) + 12; x2, y2 = pts.max(axis=0) - 12
            # dark body + light windscreen/rear window/roof bars: plain red was the same grey level as
            # the asphalt, so the classical (grayscale) baselines could not see it at all
            cv2.rectangle(img, (int(x1), int(y1)), (int(x2), int(y2)), (30, 30, 150), -1)
            h = int(y2 - y1)
            for wy0, wy1 in ((0.15, 0.30), (0.70, 0.82)):
                cv2.rectangle(img, (int(x1) + 8, int(y1 + wy0 * h)), (int(x2) - 8, int(y1 + wy1 * h)), (210, 200, 190), -1)
            for wy in (0.40, 0.50, 0.60):
                cv2.line(img, (int(x1) + 6, int(y1 + wy * h)), (int(x2) - 6, int(y1 + wy * h)), (180, 180, 180), 2)
    out.write(img)
out.release()
print("wrote data/sample_lot.mp4 and data/slots_sample.json (synthetic; for plumbing tests only)")
