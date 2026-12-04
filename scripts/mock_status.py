"""Friday checkpoint helper: fake detector output so the dashboard works before YOLO is ready.

    python scripts/mock_status.py            # writes data/status.json + data/latest.jpg every second
"""
import os
import random
import sys
import time

import cv2
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from detector.common import DATA_DIR, draw_overlay, write_frame, write_status  # noqa: E402

N = 24
slots = []
for i in range(N):
    col, row = i % 8, i // 8
    x, y = 60 + col * 140, 120 + row * 170
    slots.append({"id": f"A{i + 1}", "polygon": [(x, y), (x + 120, y), (x + 120, y + 150), (x, y + 150)]})
state = {s["id"]: random.choice(["free", "occupied", "occupied"]) for s in slots}

print("[mock] writing fake status every 1 s. Ctrl+C to stop.")
while True:
    for sid in random.sample(list(state), 2):  # flip a couple of slots
        state[sid] = "free" if state[sid] == "occupied" else "occupied"
    states = [{"id": k, "state": v, "confidence": random.uniform(0.8, 0.99)} for k, v in state.items()]
    frame = np.full((720, 1280, 3), 60, np.uint8)
    write_frame(os.path.join(DATA_DIR, "latest.jpg"), draw_overlay(frame, slots, states, fps=12.0))
    write_status(os.path.join(DATA_DIR, "status.json"), states, 12.0)
    time.sleep(1)
