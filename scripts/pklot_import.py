"""Turn one PKLot camera (e.g. UFPR05) into this project's inputs: slots.json, labels.csv and a frame set.

PKLot (Almeida et al., 2015, CC BY 4.0) ships one XML per image:
    <parking id="ufpr05"><space id="1" occupied="1"><rotatedRect>...</rotatedRect><contour><point x= y=/>...</contour></space>...

    python scripts/pklot_import.py --root C:/Users/jeeva/datasets/pklot/PKLot/PKLot/UFPR05 \
        --frames-dir C:/Users/jeeva/datasets/pklot/frames --per-weather 50

Writes
    data/slots.json              contour polygons (rotatedRect corners if a space has no contour), ids P01..Pnn
    evaluation/labels.csv        frame, slot_id, state, lighting   (ground truth: no hand labelling needed)
    <frames-dir>/<weather>_<name>.jpg   a balanced, date-spread sample (default 50 per weather)
"""
import argparse
import csv
import math
import os
import re
import shutil
import sys
from collections import Counter

from defusedxml import ElementTree as ET  # dataset XML is parsed defensively (no entity expansion)

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from detector.common import DATA_DIR, REPO_ROOT, save_slots  # noqa: E402

WEATHERS = {"sunny": "sunny", "cloudy": "cloudy", "rainy": "rainy"}


def rect_corners(cx, cy, w, h, angle_deg):
    """Corners of an OpenCV-style rotated rectangle."""
    a = math.radians(angle_deg)
    ca, sa = math.cos(a), math.sin(a)
    pts = []
    for dx, dy in ((-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)):
        pts.append((round(cx + dx * ca - dy * sa), round(cy + dx * sa + dy * ca)))
    return pts


SAFE_ID = re.compile(r"[A-Za-z0-9_-]{1,32}")


def _id_key(s):
    return (0, int(s), "") if s.isascii() and s.isdigit() else (1, 0, s)


def parse_xml(path):
    """Return {space_id: {'polygon': [(x,y),...], 'occupied': bool|None}}."""
    root = ET.parse(path).getroot()
    out = {}
    for sp in root.iter("space"):
        sid = sp.get("id")
        if not isinstance(sid, str) or not SAFE_ID.fullmatch(sid):
            continue  # ids become slot ids, file names and dashboard text: keep them boring
        pts = [(int(p.get("x")), int(p.get("y"))) for p in sp.findall("./contour/point")]
        if len(pts) < 3:
            rr = sp.find("rotatedRect")
            if rr is None:
                continue
            c, s, a = rr.find("center"), rr.find("size"), rr.find("angle")
            pts = rect_corners(float(c.get("x")), float(c.get("y")), float(s.get("w")), float(s.get("h")),
                               float(a.get("d")))
        occ = sp.get("occupied")
        out[sid] = {"polygon": pts, "occupied": None if occ is None else occ == "1"}
    return out


def find_pairs(root):
    """All (weather, jpg, xml) under root/<Weather>/<date>/, sorted by time."""
    pairs = []
    for wdir in sorted(os.listdir(root)):
        weather = WEATHERS.get(wdir.lower())
        if not weather:
            continue
        for dirpath, _dirs, files in os.walk(os.path.join(root, wdir)):
            for f in files:
                if f.lower().endswith(".jpg"):
                    xml = os.path.join(dirpath, f[:-4] + ".xml")
                    if os.path.exists(xml):
                        pairs.append((weather, os.path.join(dirpath, f), xml))
    pairs.sort(key=lambda p: os.path.basename(p[1]))
    return pairs


def spread_sample(items, n):
    """n items evenly spread over the (time-sorted) list, deterministic."""
    if len(items) <= n:
        return list(items)
    step = len(items) / n
    return [items[int(i * step)] for i in range(n)]


def slot_id(space_id, width):
    space_id = str(space_id)
    if not SAFE_ID.fullmatch(space_id):
        raise ValueError(f"unsafe PKLot space id: {space_id!r}")
    return f"P{int(space_id):0{width}d}" if space_id.isascii() and space_id.isdigit() else f"P{space_id}"


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True, help="PKLot camera folder, e.g. .../PKLot/PKLot/UFPR05")
    ap.add_argument("--frames-dir", required=True, help="where to copy the sampled frames (keep outside git/OneDrive)")
    ap.add_argument("--per-weather", type=int, default=50)
    ap.add_argument("--slots-out", default=os.path.join(DATA_DIR, "slots.json"))
    ap.add_argument("--labels-out", default=os.path.join(REPO_ROOT, "evaluation", "labels.csv"))
    ap.add_argument("--camera", default=None)
    a = ap.parse_args(argv)

    pairs = find_pairs(a.root)
    if not pairs:
        raise SystemExit(f"no PKLot jpg+xml pairs under {a.root}")

    # slot geometry: the space set that appears most often (a few XMLs miss a space)
    parsed = {}
    sets = Counter()
    for _w, _jpg, xml in pairs[:: max(1, len(pairs) // 200)]:
        p = parse_xml(xml)
        parsed[xml] = p
        sets[tuple(sorted(p, key=_id_key))] += 1
    ids = list(sets.most_common(1)[0][0])
    ref_xml = next(x for x, p in parsed.items() if tuple(sorted(p, key=_id_key)) == tuple(ids))
    ref = parsed[ref_xml]
    width = max(2, len(str(max((int(i) for i in ids if i.isascii() and i.isdigit()), default=0))))
    slots = [{"id": slot_id(i, width), "polygon": ref[i]["polygon"]} for i in ids]

    import cv2  # only needed for the frame size

    img = cv2.imread(pairs[0][1])
    h, w = img.shape[:2]
    camera = a.camera or os.path.basename(os.path.normpath(a.root)).lower()
    os.makedirs(os.path.dirname(os.path.abspath(a.slots_out)), exist_ok=True)
    save_slots(a.slots_out, camera, (w, h), slots)

    # balanced sample per weather, spread over the whole capture period
    os.makedirs(a.frames_dir, exist_ok=True)
    rows, per = [], Counter()
    for weather in WEATHERS.values():
        chosen = spread_sample([p for p in pairs if p[0] == weather], a.per_weather)
        for _w, jpg, xml in chosen:
            name = f"{weather}_{os.path.basename(jpg)}"
            shutil.copyfile(jpg, os.path.join(a.frames_dir, name))
            spaces = parsed.get(xml) or parse_xml(xml)
            for sid in ids:
                occ = spaces.get(sid, {}).get("occupied")
                if occ is None:
                    continue  # unlabelled space in this frame
                rows.append({"frame": name, "slot_id": slot_id(sid, width),
                             "state": "occupied" if occ else "free", "lighting": weather})
            per[weather] += 1

    os.makedirs(os.path.dirname(os.path.abspath(a.labels_out)), exist_ok=True)
    with open(a.labels_out, "w", newline="", encoding="utf-8") as f:
        wr = csv.DictWriter(f, ["frame", "slot_id", "state", "lighting"])
        wr.writeheader()
        wr.writerows(rows)
    print(f"{len(slots)} slots ({w}x{h}) -> {a.slots_out}")
    print(f"{sum(per.values())} frames {dict(per)} -> {a.frames_dir}")
    print(f"{len(rows)} slot labels -> {a.labels_out}")
    return slots, rows


if __name__ == "__main__":
    main()
