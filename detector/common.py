"""Shared helpers: slots.json loading, atomic status.json / frame writing, drawing."""
import json
import os
import tempfile
from datetime import datetime

import cv2
import numpy as np

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(REPO_ROOT, "data")
FREE_COLOR = (0, 200, 0)      # BGR green
OCCUPIED_COLOR = (0, 0, 230)  # BGR red


def load_slots(path):
    with open(path, "r", encoding="utf-8") as f:
        cfg = json.load(f)
    for s in cfg["slots"]:
        s["polygon"] = [tuple(p) for p in s["polygon"]]
    return cfg


def save_slots(path, camera, frame_size, slots):
    cfg = {
        "camera": camera,
        "frame_size": list(frame_size),
        "slots": [{"id": s["id"], "polygon": [list(map(int, p)) for p in s["polygon"]]} for s in slots],
    }
    with open(path, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2)


def slot_at(slots, x, y):
    """Index of the slot whose polygon contains (x, y) (edges count), or None. Last-drawn wins."""
    for i in range(len(slots) - 1, -1, -1):
        poly = np.array(slots[i]["polygon"], np.int32)
        if cv2.pointPolygonTest(poly, (float(x), float(y)), False) >= 0:
            return i
    return None


def next_slot_id(slots, prefix):
    """prefix + (highest existing number for that prefix + 1), so ids stay unique after deletes."""
    nums = [int(s["id"][len(prefix):]) for s in slots
            if s["id"].startswith(prefix) and s["id"][len(prefix):].isdigit()]
    return f"{prefix}{max(nums, default=0) + 1}"


def atomic_write_bytes(path, data: bytes):
    """Write then rename so readers never see a half-written file."""
    d = os.path.dirname(os.path.abspath(path))
    os.makedirs(d, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=d, suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
        os.replace(tmp, path)
    except Exception:
        if os.path.exists(tmp):
            os.remove(tmp)
        raise


def write_status(path, slot_states, fps, camera="lot_A"):
    """slot_states: list of dicts {id, state, confidence}. Matches the status.json contract."""
    total = len(slot_states)
    free = sum(1 for s in slot_states if s["state"] == "free")
    payload = {
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "camera": camera,
        "total": total,
        "free": free,
        "slots": [
            {"id": s["id"], "state": s["state"], "confidence": round(float(s["confidence"]), 3)}
            for s in slot_states
        ],
        "fps": round(float(fps), 1),
    }
    atomic_write_bytes(path, json.dumps(payload).encode("utf-8"))
    return payload


def write_frame(path, frame, quality=80):
    ok, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, quality])
    if ok:
        atomic_write_bytes(path, buf.tobytes())


def draw_overlay(frame, slots, slot_states, car_boxes=None, fps=None):
    """Draw slot polygons (green free / red occupied), car boxes and a free counter."""
    out = frame.copy()
    states = {s["id"]: s["state"] for s in slot_states}
    overlay = out.copy()
    for s in slots:
        pts = np.array(s["polygon"], np.int32)
        color = FREE_COLOR if states.get(s["id"]) == "free" else OCCUPIED_COLOR
        cv2.fillPoly(overlay, [pts], color)
    out = cv2.addWeighted(overlay, 0.35, out, 0.65, 0)
    for s in slots:
        pts = np.array(s["polygon"], np.int32)
        color = FREE_COLOR if states.get(s["id"]) == "free" else OCCUPIED_COLOR
        cv2.polylines(out, [pts], True, color, 2)
        cx, cy = pts.mean(axis=0).astype(int)
        cv2.putText(out, s["id"], (int(cx) - 12, int(cy)), cv2.FONT_HERSHEY_SIMPLEX, 0.5,
                    (255, 255, 255), 1, cv2.LINE_AA)
    for (x1, y1, x2, y2, conf) in (car_boxes or []):
        cv2.rectangle(out, (int(x1), int(y1)), (int(x2), int(y2)), (255, 160, 0), 1)
    free = sum(1 for v in states.values() if v == "free")
    label = f"FREE {free}/{len(slots)}" + (f"   {fps:.1f} FPS" if fps else "")
    cv2.rectangle(out, (0, 0), (260, 30), (0, 0, 0), -1)
    cv2.putText(out, label, (8, 21), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2, cv2.LINE_AA)
    return out
