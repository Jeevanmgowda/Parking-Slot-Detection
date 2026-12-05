"""Run YOLO (or a classical baseline) on a parking video / image folder and write
data/status.json + data/latest.jpg.

    python -m detector.run_detector --source data/lot.mp4 --slots data/slots.json
    python -m detector.run_detector --source data/frames/ --slots data/slots.json   # image sequence
    python -m detector.run_detector --source data/lot.mp4 --method adaptive --show --debug  # no torch needed
"""
import argparse
import glob
import os
import time

import cv2

from detector.common import DATA_DIR, draw_overlay, load_slots, write_frame, write_status
from detector.occupancy import DEFAULT_DEBOUNCE, DEFAULT_OVERLAP, Debouncer, raw_states


def frame_source(source, loop=True):
    """Yield (frame, source_fps). Works for a video file, webcam index or a folder of images."""
    if os.path.isdir(source):
        files = sorted(sum([glob.glob(os.path.join(source, e)) for e in ("*.jpg", "*.jpeg", "*.png")], []))
        if not files:
            raise SystemExit(f"No images found in {source}")
        while True:
            for f in files:
                yield cv2.imread(f), 5.0  # play image sequence at 5 fps
            if not loop:
                return
    cap = cv2.VideoCapture(int(source) if str(source).isdigit() else source)
    if not cap.isOpened():
        raise SystemExit(f"Cannot open source: {source}")
    fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
    while True:
        ok, frame = cap.read()
        if not ok:
            if loop:
                cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                continue
            return
        yield frame, fps


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", required=True, help="video file, camera index or image folder")
    ap.add_argument("--slots", default=os.path.join(DATA_DIR, "slots.json"))
    ap.add_argument("--method", choices=["yolo", "edge", "adaptive"], default="yolo",
                    help="yolo (default) or a classical baseline that needs no torch/GPU")
    ap.add_argument("--threshold", type=float, default=None,
                    help="classical methods: occupied if slot score >= this (default per method)")
    ap.add_argument("--weights", default="yolov8n.pt")
    ap.add_argument("--imgsz", type=int, default=960)
    ap.add_argument("--conf", type=float, default=0.25)
    ap.add_argument("--overlap", type=float, default=DEFAULT_OVERLAP, help="slot-area fraction covered by a car")
    ap.add_argument("--debounce", type=int, default=DEFAULT_DEBOUNCE)
    ap.add_argument("--stride", type=int, default=1, help="run YOLO on every Nth frame (2 = every 2nd)")
    ap.add_argument("--resize", type=int, default=0, help="resize frame width (keep slots.json in this size!)")
    ap.add_argument("--all-classes", action="store_true", help="keep every class (use for a PKLot fine-tuned model)")
    ap.add_argument("--out", default=DATA_DIR)
    ap.add_argument("--no-loop", action="store_true")
    ap.add_argument("--realtime", action="store_true", help="throttle to source fps (nicer demo)")
    ap.add_argument("--show", action="store_true", help="open an OpenCV preview window")
    ap.add_argument("--debug", action="store_true",
                    help="with --show and a classical method: also show the binary mask being counted")
    args = ap.parse_args()

    cfg = load_slots(args.slots)
    slots = cfg["slots"]
    det = None
    if args.method == "yolo":
        from detector.yolo_detector import VEHICLE_CLASSES, CarDetector

        det = CarDetector(args.weights, imgsz=args.imgsz, conf=args.conf,
                          classes=None if args.all_classes else VEHICLE_CLASSES)
    else:
        from baseline import classical
    deb = Debouncer([s["id"] for s in slots], n=args.debounce)
    status_path = os.path.join(args.out, "status.json")
    frame_path = os.path.join(args.out, "latest.jpg")

    boxes, fps_smooth, n = [], 0.0, 0
    what = f"weights={args.weights}" if det else f"classical={args.method}"
    print(f"[detector] {len(slots)} slots, {what}. Ctrl+C to stop.")
    raw = {}
    try:
        for frame, src_fps in frame_source(args.source, loop=not args.no_loop):
            t0 = time.time()
            if args.resize and frame.shape[1] != args.resize:
                h = int(frame.shape[0] * args.resize / frame.shape[1])
                frame = cv2.resize(frame, (args.resize, h))
            if n % max(1, args.stride) == 0:
                if det:
                    boxes = det.detect(frame)
                    raw = raw_states(slots, boxes, args.overlap)
                else:
                    raw = classical.raw_states(frame, slots, args.threshold, args.method)
            states = deb.update(raw)
            dt = max(time.time() - t0, 1e-6)
            fps_smooth = 1 / dt if fps_smooth == 0 else 0.9 * fps_smooth + 0.1 * (1 / dt)
            vis = draw_overlay(frame, slots, states, boxes, fps_smooth)
            write_frame(frame_path, vis)
            write_status(status_path, states, fps_smooth, cfg.get("camera", "lot_A"))
            if args.show:
                cv2.imshow("parking-ai", vis)
                if args.debug and not det:
                    mask = (classical.adaptive_mask(frame) if args.method == "adaptive"
                            else classical.edge_mask(frame))
                    cv2.imshow(f"parking-ai {args.method} mask", mask)
                if cv2.waitKey(1) & 0xFF == ord("q"):
                    break
            if args.realtime:
                time.sleep(max(0, 1 / src_fps - (time.time() - t0)))
            n += 1
    except KeyboardInterrupt:
        print("\n[detector] stopped")


if __name__ == "__main__":
    main()
