"""Click tool to draw slot polygons once per camera view and save slots.json.

    python -m detector.slot_tool --image data/frame.jpg --out data/slots.json --prefix A

Mouse: left-click = add corner (4 per slot, auto-closes)   right-click inside a slot = delete it
Keys:  u = undo   s = save   q = quit
"""
import argparse

import cv2

from detector.common import load_slots, next_slot_id, save_slots, slot_at

import numpy as np


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--image", required=True, help="a frame (or video; first frame is used)")
    ap.add_argument("--out", default="data/slots.json")
    ap.add_argument("--camera", default="lot_A")
    ap.add_argument("--prefix", default="A")
    ap.add_argument("--corners", type=int, default=4)
    ap.add_argument("--append", action="store_true", help="keep slots already in --out")
    a = ap.parse_args()

    img = cv2.imread(a.image)
    if img is None:
        cap = cv2.VideoCapture(a.image)
        ok, img = cap.read()
        if not ok:
            raise SystemExit("Cannot read image/video")
    h, w = img.shape[:2]
    slots, cur = [], []
    if a.append:
        try:
            slots = load_slots(a.out)["slots"]
        except FileNotFoundError:
            pass

    def redraw():
        vis = img.copy()
        for s in slots:
            pts = np.array(s["polygon"], np.int32)
            cv2.polylines(vis, [pts], True, (0, 200, 0), 2)
            c = pts.mean(axis=0).astype(int)
            cv2.putText(vis, s["id"], (int(c[0]) - 10, int(c[1])), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
        for p in cur:
            cv2.circle(vis, p, 4, (0, 0, 255), -1)
        if len(cur) > 1:
            cv2.polylines(vis, [np.array(cur, np.int32)], False, (0, 0, 255), 1)
        cv2.imshow("slot tool  (click corners | right-click delete | u undo | s save | q quit)", vis)

    def on_mouse(ev, x, y, *_):
        if ev == cv2.EVENT_LBUTTONDOWN:
            cur.append((x, y))
            if len(cur) == a.corners:
                slots.append({"id": next_slot_id(slots, a.prefix), "polygon": list(cur)})
                cur.clear()
            redraw()
        elif ev == cv2.EVENT_RBUTTONDOWN:
            i = slot_at(slots, x, y)
            if i is not None:
                print(f"deleted {slots.pop(i)['id']}")
                redraw()

    cv2.namedWindow("slot tool  (click corners | right-click delete | u undo | s save | q quit)")
    cv2.setMouseCallback("slot tool  (click corners | right-click delete | u undo | s save | q quit)", on_mouse)
    redraw()
    while True:
        k = cv2.waitKey(50) & 0xFF
        if k == ord("u"):
            if cur:
                cur.pop()
            elif slots:
                slots.pop()
            redraw()
        elif k == ord("s"):
            save_slots(a.out, a.camera, (w, h), slots)
            print(f"saved {len(slots)} slots -> {a.out}")
        elif k == ord("q"):
            break
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
