"""Fast labelling of ~100 frames. Slots are pre-filled by the classical baseline (or --prefill yolo)
to save time; YOU must verify every slot. Click inside a slot to toggle free/occupied.

    python -m evaluation.label_tool --frames data/frames --slots data/slots.json --lighting sunny

Keys: n/SPACE = save + next frame   b = back   q = save + quit
Output: evaluation/labels.csv   (frame, slot_id, state, lighting). Re-running skips labelled frames.
"""
import argparse
import csv
import glob
import os

import cv2
import numpy as np

from baseline.classical import classify_frame
from detector.common import draw_overlay, load_slots

LABELS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "labels.csv")


def load_labels():
    done = {}
    if os.path.exists(LABELS):
        with open(LABELS, newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                done.setdefault(r["frame"], {})[r["slot_id"]] = (r["state"], r["lighting"])
    return done


def save_labels(done):
    with open(LABELS, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["frame", "slot_id", "state", "lighting"])
        for fr, d in sorted(done.items()):
            for sid, (st, li) in d.items():
                w.writerow([fr, sid, st, li])


def point_in_poly(pt, poly):
    return cv2.pointPolygonTest(np.array(poly, np.int32), pt, False) >= 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--frames", required=True)
    ap.add_argument("--slots", default="data/slots.json")
    ap.add_argument("--lighting", default="sunny", help="sunny | shadow | overcast (tag for the robustness table)")
    ap.add_argument("--prefill", choices=["baseline", "none"], default="baseline")
    a = ap.parse_args()

    slots = load_slots(a.slots)["slots"]
    files = sorted(sum([glob.glob(os.path.join(a.frames, e)) for e in ("*.jpg", "*.png")], []))
    done = load_labels()
    todo = [f for f in files if os.path.basename(f) not in done]
    print(f"{len(todo)} frames to label ({len(done)} already done)")
    i = 0
    win = "label: click slot to toggle | n next | b back | q quit"
    cv2.namedWindow(win)
    while 0 <= i < len(todo):
        img = cv2.imread(todo[i])
        name = os.path.basename(todo[i])
        state = {s["id"]: "free" for s in slots}
        if a.prefill == "baseline":
            state = classify_frame(img, slots)
        if name in done:
            state = {sid: v[0] for sid, v in done[name].items()}

        def on_mouse(ev, x, y, *_):
            if ev == cv2.EVENT_LBUTTONDOWN:
                for s in slots:
                    if point_in_poly((x, y), s["polygon"]):
                        state[s["id"]] = "free" if state[s["id"]] == "occupied" else "occupied"

        cv2.setMouseCallback(win, on_mouse)
        while True:
            vis = draw_overlay(img, slots, [{"id": k, "state": v} for k, v in state.items()])
            cv2.putText(vis, f"{name}  [{i + 1}/{len(todo)}]", (8, vis.shape[0] - 10),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
            cv2.imshow(win, vis)
            k = cv2.waitKey(30) & 0xFF
            if k in (ord("n"), 32):
                done[name] = {sid: (st, a.lighting) for sid, st in state.items()}
                i += 1
                break
            if k == ord("b"):
                i = max(0, i - 1)
                break
            if k == ord("q"):
                done[name] = {sid: (st, a.lighting) for sid, st in state.items()}
                save_labels(done)
                cv2.destroyAllWindows()
                return
    save_labels(done)
    cv2.destroyAllWindows()
    print(f"saved {len(done)} labelled frames -> {LABELS}")


if __name__ == "__main__":
    main()
