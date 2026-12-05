import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import cv2
import numpy as np
import pytest

from baseline import classical
from detector.common import next_slot_id, slot_at

# Two 100x200 slots on a flat grey "asphalt" frame; a dark car with bright windows sits in A2.
SLOTS = [{"id": "A1", "polygon": [(20, 20), (120, 20), (120, 220), (20, 220)]},
         {"id": "A2", "polygon": [(140, 20), (240, 20), (240, 220), (140, 220)]}]


def lot_frame():
    img = np.full((240, 260, 3), 128, np.uint8)
    cv2.rectangle(img, (150, 40), (230, 200), (30, 30, 30), -1)      # car body
    for y in range(50, 190, 12):                                       # textured body: windows,
        for x in range(158, 222, 12):                                  # panels, trim
            cv2.rectangle(img, (x, y), (x + 6, y + 6), (220, 220, 220), -1)
    return img


@pytest.mark.parametrize("method", classical.METHODS)
def test_scores_are_fractions_and_car_scores_higher(method):
    sc = classical.slot_scores(lot_frame(), SLOTS, method)
    assert set(sc) == {"A1", "A2"}
    assert all(0.0 <= v <= 1.0 for v in sc.values())
    assert sc["A2"] > sc["A1"]


@pytest.mark.parametrize("method", classical.METHODS)
def test_default_threshold_classifies_synthetic_lot(method):
    assert classical.classify_frame(lot_frame(), SLOTS, method=method) == {"A1": "free", "A2": "occupied"}


def test_classical_raw_states_matches_detector_contract():
    raw = classical.raw_states(lot_frame(), SLOTS, method="adaptive")
    assert raw["A1"][0] == "free" and raw["A2"][0] == "occupied"
    assert all(0.5 <= conf <= 1.0 for _, conf in raw.values())


def test_adaptive_default_matches_reference_pixel_rule():
    # reference: free if countNonZero < 900 in a 107x48 crop
    assert classical.ADAPTIVE_THRESHOLD == pytest.approx(900 / (107 * 48))


def test_unknown_method_rejected():
    with pytest.raises(ValueError):
        classical.slot_scores(lot_frame(), SLOTS, "magic")


def test_slot_at_and_next_id():
    assert slot_at(SLOTS, 50, 50) == 0
    assert slot_at(SLOTS, 200, 100) == 1
    assert slot_at(SLOTS, 130, 100) is None              # in the gap between slots
    assert next_slot_id(SLOTS, "A") == "A3"
    assert next_slot_id(SLOTS[1:], "A") == "A3"          # A1 deleted: must not reuse A2
    assert next_slot_id([], "B") == "B1"
