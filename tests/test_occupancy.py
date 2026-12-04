import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from detector.occupancy import Debouncer, raw_states, slot_overlaps

SLOTS = [{"id": "A1", "polygon": [(0, 0), (100, 0), (100, 200), (0, 200)]},
         {"id": "A2", "polygon": [(110, 0), (210, 0), (210, 200), (110, 200)]}]


def test_overlap_fraction():
    ov = slot_overlaps(SLOTS, [(0, 0, 100, 100, 0.9)])  # covers half of A1
    assert abs(ov["A1"][0] - 0.5) < 1e-6 and ov["A2"][0] == 0


def test_raw_states_threshold():
    st = raw_states(SLOTS, [(0, 0, 100, 100, 0.9)], threshold=0.3)
    assert st["A1"][0] == "occupied" and st["A2"][0] == "free"
    st = raw_states(SLOTS, [(0, 0, 100, 40, 0.9)], threshold=0.3)  # 20% -> free
    assert st["A1"][0] == "free"


def test_debounce_needs_5_frames():
    d = Debouncer(["A1"], n=5)
    free = {"A1": ("free", 1.0)}; occ = {"A1": ("occupied", 0.9)}
    assert d.update(free)[0]["state"] == "free"
    for _ in range(4):
        assert d.update(occ)[0]["state"] == "free"   # not yet
    assert d.update(occ)[0]["state"] == "occupied"   # 5th matching frame flips


def test_debounce_resets_on_flicker():
    d = Debouncer(["A1"], n=5)
    free = {"A1": ("free", 1.0)}; occ = {"A1": ("occupied", 0.9)}
    d.update(free)
    for _ in range(4):
        d.update(occ)
    d.update(free)                                   # flicker back
    for _ in range(4):
        assert d.update(occ)[0]["state"] == "free"
    assert d.update(occ)[0]["state"] == "occupied"
