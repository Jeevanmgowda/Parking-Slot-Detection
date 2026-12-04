"""Classical (non-AI) baseline: per-slot edge density after grayscale, blur and CLAHE.

An empty slot is flat asphalt (few edges); a parked car adds many edges. We threshold the
fraction of edge pixels inside the slot polygon. This exists ONLY to show YOLO does better.
"""
import cv2
import numpy as np

DEFAULT_THRESHOLD = 0.08  # edge-pixel fraction; refit with fit_threshold() on labelled frames


def preprocess(frame):
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    gray = cv2.GaussianBlur(gray, (5, 5), 0)
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    return clahe.apply(gray)


def slot_edge_density(frame, slots, canny=(50, 150)):
    """Return {slot_id: edge density in [0,1]}."""
    gray = preprocess(frame)
    edges = cv2.Canny(gray, *canny)
    h, w = gray.shape
    out = {}
    for s in slots:
        mask = np.zeros((h, w), np.uint8)
        cv2.fillPoly(mask, [np.array(s["polygon"], np.int32)], 255)
        area = cv2.countNonZero(mask)
        out[s["id"]] = (cv2.countNonZero(cv2.bitwise_and(edges, edges, mask=mask)) / area) if area else 0.0
    return out


def classify_frame(frame, slots, threshold=DEFAULT_THRESHOLD):
    """Return {slot_id: 'free'|'occupied'}."""
    dens = slot_edge_density(frame, slots)
    return {sid: ("occupied" if d >= threshold else "free") for sid, d in dens.items()}


def fit_threshold(densities, labels):
    """Pick the threshold that maximises accuracy on labelled data.

    densities: list of floats; labels: list of 'free'/'occupied' (same length).
    """
    d = np.asarray(densities, float)
    y = np.asarray([l == "occupied" for l in labels])
    best_t, best_acc = DEFAULT_THRESHOLD, -1.0
    for t in np.unique(d):
        acc = float(((d >= t) == y).mean())
        if acc > best_acc:
            best_t, best_acc = float(t), acc
    return best_t, best_acc
