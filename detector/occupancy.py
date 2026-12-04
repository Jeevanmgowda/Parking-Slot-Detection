"""Occupancy logic: car box vs slot polygon overlap, plus debounce."""
from shapely.geometry import Polygon, box as shapely_box

DEFAULT_OVERLAP = 0.30  # fraction of the SLOT area covered by a car box
DEFAULT_DEBOUNCE = 5    # frames that must agree before a state flips


def slot_overlaps(slots, car_boxes):
    """Return {slot_id: (max_overlap_fraction, best_car_conf)}.

    car_boxes: iterable of (x1, y1, x2, y2, conf).
    overlap = area(car_box ∩ slot_polygon) / area(slot_polygon)
    """
    boxes = [(shapely_box(x1, y1, x2, y2), conf) for (x1, y1, x2, y2, conf) in car_boxes]
    result = {}
    for s in slots:
        poly = Polygon(s["polygon"])
        if not poly.is_valid:
            poly = poly.buffer(0)
        area = poly.area
        best, best_conf = 0.0, 0.0
        if area > 0:
            for b, conf in boxes:
                if not b.intersects(poly):
                    continue
                frac = b.intersection(poly).area / area
                if frac > best:
                    best, best_conf = frac, conf
        result[s["id"]] = (best, best_conf)
    return result


def raw_states(slots, car_boxes, threshold=DEFAULT_OVERLAP):
    """Instantaneous (un-debounced) state per slot: {id: ('free'|'occupied', confidence)}."""
    ov = slot_overlaps(slots, car_boxes)
    out = {}
    for sid, (frac, conf) in ov.items():
        if frac >= threshold:
            out[sid] = ("occupied", conf)
        else:
            # confidence that it is free: 1 - overlap (no car covers it)
            out[sid] = ("free", 1.0 - frac)
    return out


class Debouncer:
    """A slot's reported state changes only after `n` consecutive frames show the new state."""

    def __init__(self, slot_ids, n=DEFAULT_DEBOUNCE, initial="free"):
        self.n = n
        self.state = {sid: initial for sid in slot_ids}
        self.pending = {sid: (initial, 0) for sid in slot_ids}
        self.conf = {sid: 0.0 for sid in slot_ids}
        self.initialised = False

    def update(self, raw):
        """raw: {id: (state, conf)} -> list of {id, state, confidence} in stable order."""
        if not self.initialised:
            # first frame: accept immediately so the board is not wrong for 5 frames
            for sid, (st, conf) in raw.items():
                self.state[sid] = st
                self.pending[sid] = (st, 0)
                self.conf[sid] = conf
            self.initialised = True
        else:
            for sid, (st, conf) in raw.items():
                if st == self.state[sid]:
                    self.pending[sid] = (st, 0)
                    self.conf[sid] = conf
                else:
                    cand, count = self.pending[sid]
                    count = count + 1 if cand == st else 1
                    if count >= self.n:
                        self.state[sid] = st
                        self.pending[sid] = (st, 0)
                        self.conf[sid] = conf
                    else:
                        self.pending[sid] = (st, count)
        return [{"id": sid, "state": self.state[sid], "confidence": self.conf[sid]} for sid in self.state]
