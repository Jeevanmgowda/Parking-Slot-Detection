"""Compare YOLO vs two classical baselines (edge density, adaptive threshold) on the SAME labelled frames.

    python -m evaluation.metrics --frames data/frames --slots data/slots.json --weights yolov8n.pt

Protocol (state it on the slide): every 3rd labelled frame is used ONLY to fit each classical threshold;
all methods are scored on the remaining frames. Positive class = occupied.
Writes evaluation/results/results.json and results.md (paste the table into the slides).
"""
import argparse
import csv
import json
import os
import time
from collections import defaultdict

import cv2
import numpy as np

from baseline.classical import fit_threshold, slot_scores
from detector.common import load_slots
from detector.occupancy import DEFAULT_OVERLAP, raw_states

HERE = os.path.dirname(os.path.abspath(__file__))
CLASSICAL = {"classical": "edge", "adaptive": "adaptive"}  # result key -> baseline.classical method
ORDER = ("classical", "adaptive", "yolo")
LABEL = {"classical": "classical (edge)", "adaptive": "classical (adaptive)", "yolo": "yolo"}


def confusion(y_true, y_pred):
    tp = sum(1 for t, p in zip(y_true, y_pred) if t and p)
    tn = sum(1 for t, p in zip(y_true, y_pred) if not t and not p)
    fp = sum(1 for t, p in zip(y_true, y_pred) if not t and p)
    fn = sum(1 for t, p in zip(y_true, y_pred) if t and not p)
    return tp, tn, fp, fn


def scores(y_true, y_pred):
    tp, tn, fp, fn = confusion(y_true, y_pred)
    n = max(tp + tn + fp + fn, 1)
    prec = tp / (tp + fp) if tp + fp else 0.0
    rec = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
    return {"n": n, "accuracy": (tp + tn) / n, "precision": prec, "recall": rec, "f1": f1,
            "confusion": {"TP": tp, "TN": tn, "FP": fp, "FN": fn}}


def load_labels(path):
    labels, lighting = defaultdict(dict), {}
    with open(path, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            labels[r["frame"]][r["slot_id"]] = r["state"] == "occupied"
            lighting[r["frame"]] = r["lighting"]
    return labels, lighting


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--frames", required=True)
    ap.add_argument("--slots", default="data/slots.json")
    ap.add_argument("--labels", default=os.path.join(HERE, "labels.csv"))
    ap.add_argument("--weights", default="yolov8n.pt")
    ap.add_argument("--imgsz", type=int, default=960)
    ap.add_argument("--overlap", type=float, default=DEFAULT_OVERLAP)
    ap.add_argument("--all-classes", action="store_true")
    ap.add_argument("--out", default=os.path.join(HERE, "results"))
    a = ap.parse_args()

    from detector.yolo_detector import VEHICLE_CLASSES, CarDetector

    slots = load_slots(a.slots)["slots"]
    labels, lighting = load_labels(a.labels)
    frames = sorted(labels)
    fit_frames = [f for i, f in enumerate(frames) if i % 3 == 0]
    test_frames = [f for i, f in enumerate(frames) if i % 3 != 0]

    # 1) fit each classical threshold on fit_frames
    dens, labs = {k: [] for k in CLASSICAL}, []
    for fr in fit_frames:
        img = cv2.imread(os.path.join(a.frames, fr))
        d = {k: slot_scores(img, slots, m) for k, m in CLASSICAL.items()}
        for sid, occ in labels[fr].items():
            labs.append("occupied" if occ else "free")
            for k in CLASSICAL:
                dens[k].append(d[k][sid])
    fits = {k: fit_threshold(dens[k], labs) for k in CLASSICAL}  # key -> (threshold, fit accuracy)

    # 2) score both methods on test_frames
    det = CarDetector(a.weights, imgsz=a.imgsz, classes=None if a.all_classes else VEHICLE_CLASSES)
    res = {m: defaultdict(lambda: ([], [])) for m in ORDER}
    t = {m: 0.0 for m in ORDER}
    for fr in test_frames:
        img = cv2.imread(os.path.join(a.frames, fr))
        t0 = time.time(); boxes = det.detect(img); ys = raw_states(slots, boxes, a.overlap); t["yolo"] += time.time() - t0
        cd = {}
        for k, m in CLASSICAL.items():
            t0 = time.time(); cd[k] = slot_scores(img, slots, m); t[k] += time.time() - t0
        for sid, occ in labels[fr].items():
            for key in ("all", lighting[fr]):
                res["yolo"][key][0].append(occ); res["yolo"][key][1].append(ys[sid][0] == "occupied")
                for k in CLASSICAL:
                    res[k][key][0].append(occ); res[k][key][1].append(cd[k][sid] >= fits[k][0])

    out = {"conditions": {"labelled_frames": len(frames), "fit_frames": len(fit_frames),
                          "test_frames": len(test_frames), "weights": a.weights,
                          "classical_threshold": fits["classical"][0], "classical_fit_accuracy": fits["classical"][1],
                          "adaptive_threshold": fits["adaptive"][0], "adaptive_fit_accuracy": fits["adaptive"][1],
                          "overlap_threshold": a.overlap},
           "fps": {m: len(test_frames) / t[m] if t[m] else 0 for m in ORDER},
           "methods": {}}
    for m in res:
        out["methods"][m] = {k: scores(*v) for k, v in res[m].items()}
    os.makedirs(a.out, exist_ok=True)
    with open(os.path.join(a.out, "results.json"), "w") as f:
        json.dump(out, f, indent=2)

    lines = ["| Method | Accuracy | Precision | Recall | F1 | FPS |", "|---|---|---|---|---|---|"]
    for m in ORDER:
        s = out["methods"][m]["all"]
        lines.append(f"| {LABEL[m]} | {s['accuracy']:.1%} | {s['precision']:.1%} | {s['recall']:.1%} | {s['f1']:.1%} | {out['fps'][m]:.1f} |")
    lines += ["", "Accuracy by lighting:", "", "| Lighting | Classical (edge) | Classical (adaptive) | YOLO | Slots |",
              "|---|---|---|---|---|"]
    for k in sorted(set(res["yolo"]) - {"all"}):
        acc = " | ".join(f"{out['methods'][m][k]['accuracy']:.1%}" for m in ORDER)
        lines.append(f"| {k} | {acc} | {out['methods']['yolo'][k]['n']} |")
    for m in ORDER:
        c = out["methods"][m]["all"]["confusion"]
        lines += ["", f"Confusion matrix ({LABEL[m]}; rows=true, cols=pred):", "",
                  "| | pred free | pred occupied |", "|---|---|---|",
                  f"| true free | {c['TN']} | {c['FP']} |", f"| true occupied | {c['FN']} | {c['TP']} |"]
    lines += ["", f"Conditions: {len(frames)} labelled frames ({len(fit_frames)} used to fit the classical thresholds: "
                  f"edge {fits['classical'][0]:.3f}, adaptive {fits['adaptive'][0]:.3f}; {len(test_frames)} test frames), "
                  f"weights={a.weights}, CPU timing."]
    with open(os.path.join(a.out, "results.md"), "w") as f:
        f.write("\n".join(lines))
    print("\n".join(lines))


if __name__ == "__main__":
    main()
