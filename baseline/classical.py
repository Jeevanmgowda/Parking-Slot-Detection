"""Classical (non-AI) baselines. Two per-slot scores, each a fraction in [0, 1] of the slot polygon:

* ``edge``: grayscale, blur, CLAHE, then Canny. An empty slot is flat asphalt with few edges, and a
  parked car adds many. This is the score evaluation uses by default.
* ``adaptive``: grayscale, GaussianBlur(3x3, 1), adaptiveThreshold(GAUSSIAN_C, BINARY_INV, 25, 16),
  medianBlur(5), then dilate(3x3). This is the pixel-count method popularised by the
  TheODDYSEY/Parking-OpenCv tutorial (MIT). That tutorial counts raw pixels in a fixed 107x48 box
  (free if < 900). Here the count is divided by the polygon area, so the same threshold
  (900 / (107*48) ~= 0.175) works for any slot size.

These exist ONLY to show YOLO does better. Refit thresholds with fit_threshold() on labelled frames.
"""
import cv2
import numpy as np

DEFAULT_THRESHOLD = 0.08            # edge-pixel fraction
ADAPTIVE_THRESHOLD = 900 / (107 * 48)  # ~0.175, white-pixel fraction after adaptive threshold
METHODS = ("edge", "adaptive")
DEFAULT_THRESHOLDS = {"edge": DEFAULT_THRESHOLD, "adaptive": ADAPTIVE_THRESHOLD}


def preprocess(frame):
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    gray = cv2.GaussianBlur(gray, (5, 5), 0)
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    return clahe.apply(gray)


def edge_mask(frame, canny=(50, 150)):
    return cv2.Canny(preprocess(frame), *canny)


def adaptive_mask(frame, block_size=25, c=16, median=5, dilate_iter=1):
    """Binary mask where dark local structure (cars, their shadows and edges) is white."""
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    blur = cv2.GaussianBlur(gray, (3, 3), 1)
    thr = cv2.adaptiveThreshold(blur, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY_INV,
                                block_size, c)
    thr = cv2.medianBlur(thr, median)
    return cv2.dilate(thr, np.ones((3, 3), np.uint8), iterations=dilate_iter)


def _masked_fraction(binary, slots):
    h, w = binary.shape[:2]
    out = {}
    for s in slots:
        mask = np.zeros((h, w), np.uint8)
        cv2.fillPoly(mask, [np.array(s["polygon"], np.int32)], 255)
        area = cv2.countNonZero(mask)
        out[s["id"]] = (cv2.countNonZero(cv2.bitwise_and(binary, binary, mask=mask)) / area) if area else 0.0
    return out


def slot_edge_density(frame, slots, canny=(50, 150)):
    """Return {slot_id: edge density in [0,1]}."""
    return _masked_fraction(edge_mask(frame, canny), slots)


def slot_adaptive_density(frame, slots):
    """Return {slot_id: white-pixel fraction in [0,1]} after the adaptive-threshold pipeline."""
    return _masked_fraction(adaptive_mask(frame), slots)


def slot_scores(frame, slots, method="edge"):
    if method == "edge":
        return slot_edge_density(frame, slots)
    if method == "adaptive":
        return slot_adaptive_density(frame, slots)
    raise ValueError(f"unknown classical method {method!r}; choose from {METHODS}")


def classify_frame(frame, slots, threshold=None, method="edge"):
    """Return {slot_id: 'free'|'occupied'}."""
    t = DEFAULT_THRESHOLDS[method] if threshold is None else threshold
    return {sid: ("occupied" if d >= t else "free") for sid, d in slot_scores(frame, slots, method).items()}


def raw_states(frame, slots, threshold=None, method="edge"):
    """Same contract as detector.occupancy.raw_states: {id: ('free'|'occupied', confidence)}.

    Confidence grows with the distance from the threshold (0.5 at the threshold, 1.0 far away).
    """
    t = DEFAULT_THRESHOLDS[method] if threshold is None else threshold
    out = {}
    for sid, d in slot_scores(frame, slots, method).items():
        margin = (d - t) / t if d >= t else (t - d) / t
        out[sid] = ("occupied" if d >= t else "free", 0.5 + 0.5 * min(1.0, margin))
    return out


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
