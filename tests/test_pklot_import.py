import csv
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import cv2
import numpy as np
import pytest

pytest.importorskip("defusedxml")
from scripts import pklot_import as pk  # noqa: E402

XML = """<?xml version="1.0"?>
<parking id="ufpr05">
  <space id="1" occupied="1">
    <rotatedRect><center x="50" y="40"/><size w="20" h="40"/><angle d="0"/></rotatedRect>
    <contour><point x="40" y="20"/><point x="60" y="20"/><point x="60" y="60"/><point x="40" y="60"/></contour>
  </space>
  <space id="2" occupied="0">
    <rotatedRect><center x="100" y="40"/><size w="20" h="40"/><angle d="0"/></rotatedRect>
  </space>
  <space id="3">
    <rotatedRect><center x="150" y="40"/><size w="20" h="40"/><angle d="0"/></rotatedRect>
    <contour><point x="140" y="20"/><point x="160" y="20"/><point x="160" y="60"/></contour>
  </space>
</parking>
"""


def make_lot(root):
    for weather, day in (("Sunny", "2013-01-01"), ("Cloudy", "2013-01-02"), ("Rainy", "2013-01-03")):
        d = root / weather / day
        d.mkdir(parents=True)
        for t in ("10_00_00", "10_05_00"):
            cv2.imwrite(str(d / f"{day}_{t}.jpg"), np.zeros((120, 200, 3), np.uint8))
            (d / f"{day}_{t}.xml").write_text(XML, encoding="utf-8")


def test_parse_contour_and_rotated_rect_fallback(tmp_path):
    p = tmp_path / "a.xml"
    p.write_text(XML, encoding="utf-8")
    sp = pk.parse_xml(str(p))
    assert sp["1"] == {"polygon": [(40, 20), (60, 20), (60, 60), (40, 60)], "occupied": True}
    assert sp["2"]["occupied"] is False and sorted(sp["2"]["polygon"]) == [(90, 20), (90, 60), (110, 20), (110, 60)]
    assert sp["3"]["occupied"] is None  # unlabelled space kept for geometry, skipped for labels


def test_rejects_entity_expansion(tmp_path):
    bomb = tmp_path / "bomb.xml"
    bomb.write_text('<?xml version="1.0"?><!DOCTYPE p [<!ENTITY a "aaaa"><!ENTITY b "&a;&a;&a;">]>'
                    '<parking><space id="&b;"/></parking>', encoding="utf-8")
    with pytest.raises(Exception):
        pk.parse_xml(str(bomb))


def test_main_writes_slots_labels_frames(tmp_path):
    make_lot(tmp_path / "UFPR05")
    out = tmp_path / "out"
    pk.main(["--root", str(tmp_path / "UFPR05"), "--frames-dir", str(out / "frames"), "--per-weather", "1",
             "--slots-out", str(out / "slots.json"), "--labels-out", str(out / "labels.csv")])
    cfg = json.loads((out / "slots.json").read_text())
    assert cfg["camera"] == "ufpr05" and cfg["frame_size"] == [200, 120]
    assert [s["id"] for s in cfg["slots"]] == ["P01", "P02", "P03"]
    frames = sorted(os.listdir(out / "frames"))
    assert len(frames) == 3 and {f.split("_")[0] for f in frames} == {"sunny", "cloudy", "rainy"}
    rows = list(csv.DictReader(open(out / "labels.csv", encoding="utf-8")))
    assert len(rows) == 6  # 3 frames x 2 labelled spaces (space 3 has no label)
    assert {r["slot_id"]: r["state"] for r in rows} == {"P01": "occupied", "P02": "free"}


def test_spread_sample_is_even_and_deterministic():
    assert pk.spread_sample(list(range(10)), 5) == [0, 2, 4, 6, 8]
    assert pk.spread_sample([1, 2], 5) == [1, 2]


def test_frames_to_video_roundtrip(tmp_path):
    from scripts.frames_to_video import build

    for i in range(4):
        cv2.imwrite(str(tmp_path / f"f{i}.jpg"), np.full((60, 80, 3), i * 40, np.uint8))
    n, size = build(str(tmp_path), str(tmp_path / "v.mp4"), fps=2)
    assert n == 4 and size == (80, 60)
    cap = cv2.VideoCapture(str(tmp_path / "v.mp4"))
    assert int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) == 4


def test_unsafe_space_ids_are_dropped(tmp_path):
    """Security regression: dataset XML ids become slot ids, labels and file names."""
    p = tmp_path / "evil.xml"
    p.write_text('<?xml version="1.0"?><parking>'
                 '<space id="../../escape" occupied="1"><contour><point x="1" y="1"/><point x="9" y="1"/>'
                 '<point x="9" y="9"/></contour></space>'
                 '<space id="7" occupied="0"><contour><point x="1" y="1"/><point x="9" y="1"/>'
                 '<point x="9" y="9"/></contour></space></parking>', encoding="utf-8")
    assert list(pk.parse_xml(str(p))) == ["7"]
    with pytest.raises(ValueError):
        pk.slot_id("a/b", 2)
    assert pk.slot_id("7", 2) == "P07" and pk.slot_id("A-1", 2) == "PA-1"


def test_error_crop_cannot_leave_outdir(tmp_path):
    from evaluation.metrics import save_error_crop

    img = np.zeros((50, 50, 3), np.uint8)
    slot = {"polygon": [[5, 5], [20, 5], [20, 20], [5, 20]]}
    outdir = tmp_path / "out" / "errors" / "yolo"
    err = {"frame": "../../sunny_a.jpg", "slot_id": "P/../../../../escape", "true": "occupied",
           "pred": "free", "lighting": "sunny"}
    written = save_error_crop(img, slot, err, str(outdir))
    assert os.path.dirname(written) == os.path.realpath(outdir)
    assert not (tmp_path / "escape.jpg").exists() and not (tmp_path / "out" / "escape.jpg").exists()
    assert len(os.listdir(outdir)) == 1
