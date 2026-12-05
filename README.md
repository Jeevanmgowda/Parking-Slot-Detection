# Parking AI – YOLO free-slot detection + entry board + CO₂ simulator

Software-only demo (no Raspberry Pi / ESP32). YOLOv8 detects cars in a parking video, slots are marked
free/occupied, a Flask API serves the status, a React dashboard shows the annotated feed + virtual entry
board, and a simulator estimates the idling CO₂ saved by guidance.

```
parking-ai/
  detector/     Hunain    YOLO, slot tool, occupancy + debounce  -> data/status.json, data/latest.jpg
  baseline/     Nagaraj   classical thresholding (grayscale, blur, CLAHE, edge density)
  backend/      Jeevan    Flask API + MJPEG stream
  frontend/     Jeevan    React (Vite) dashboard + entry board
  simulation/   Maithriya emissions simulator, charts
  evaluation/   Nagaraj   labelling tool, metrics script, results
  data/                   videos, frames, slots.json (large files on Drive, not Git)
  scripts/                mock status, frame extraction, synthetic sample video
  tests/                  pytest (occupancy/debounce, simulation maths)
```

Modules talk only through files/JSON: the detector writes `data/status.json` + `data/latest.jpg`;
the backend only reads them. Kill the detector and the dashboard shows **NO DATA** after 5 s.

## Setup
```bash
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cd frontend && npm install && cd ..
pytest -q                                              # should pass
```

## Friday checkpoint – dashboard with mock data (no YOLO needed)
```bash
python scripts/mock_status.py          # terminal 1: fake detector
python backend/app.py                  # terminal 2: Flask on :5000
cd frontend && npm run dev             # terminal 3: http://localhost:5173
```

## Real pipeline
```bash
# 1. get a frame and draw slot polygons (4 clicks per slot; u undo, s save, q quit)
python scripts/extract_frames.py data/lot.mp4 data/frames --every 30 --max 100
python -m detector.slot_tool --image data/frames/frame_0000.jpg --out data/slots.json   # right-click a slot to delete it

# 2. run YOLO on the video -> status.json + annotated frames
python -m detector.run_detector --source data/lot.mp4 --slots data/slots.json --realtime
#    slow laptop?  add:  --imgsz 640 --stride 2
#    PKLot fine-tuned weights?  --weights runs/detect/train/weights/best.pt --all-classes
#    no torch / GPU?  --method adaptive  (or edge) runs a classical baseline instead of YOLO;
#                     add --show --debug to watch the binary mask it counts, --threshold to tune

# 3. simulation (writes simulation/results/*.csv|png|json; served at /api/emissions)
python -m simulation.simulate --arrivals-per-day 500

# 4. backend + dashboard (same as above)
python backend/app.py
cd frontend && npm run dev
```
`--source` also accepts a folder of images (PKLot sequence fallback) or a camera index.
Keep the frame size the same when drawing slots and running the detector (slots.json stores `frame_size`).

## Evaluation (YOLO vs two classical baselines)
```bash
python -m evaluation.label_tool --frames data/frames --slots data/slots.json --lighting sunny
python -m evaluation.metrics --frames data/frames --slots data/slots.json --weights yolov8n.pt
```
Label ~100 frames across sunny / shadow / overcast (re-run the label tool per clip with `--lighting`).
Label tool prefills guesses from the baseline: **check every slot by eye**. Report the printed conditions with the numbers.

The metrics script scores three methods on the same frames: **classical (edge)** (CLAHE + Canny edge density),
**classical (adaptive)** (adaptive threshold, median blur, dilate, then the white-pixel fraction of the slot; the method
from the [Parking-OpenCv](https://github.com/TheODDYSEY/Parking-OpenCv) tutorial, normalised by polygon area so it works for
any slot shape) and **YOLO**. Each classical threshold is fitted on every 3rd labelled frame.

## Results (PKLot UFPR05, 40 slots)

![Live dashboard](docs/img/dashboard-live.jpg)

150 labelled frames (50 sunny / 50 cloudy / 50 rainy), ground truth from the PKLot XML. Each classical threshold is fitted on 50 of the frames. All three methods are scored on the other 100 frames (3,986 slot-frames). Full numbers: [evaluation/results/results.md](evaluation/results/results.md).

| Method | Accuracy | Precision | Recall | F1 | FPS (RTX 3050) |
|---|---|---|---|---|---|
| classical (edge) | 75.5% | 77.1% | 85.8% | 81.2% | 27.8 |
| classical (adaptive) | 81.9% | 88.1% | 81.9% | 84.8% | 30.2 |
| **YOLOv8s, imgsz 1280** | **98.4%** | **99.8%** | **97.6%** | **98.7%** | 23.1 |

Accuracy by weather (edge / adaptive / YOLO):
- sunny: 70.9 / 83.2 / 98.0%
- cloudy: 76.7 / 82.2 / 98.3%
- rainy: 79.1 / 80.4 / 98.9%

YOLO's 64 errors are almost all misses (59 FN, 5 FP). They are dark cars in shade, cars partly hidden by trees, and small cars in the far row. Crops of these are in `evaluation/results/errors/`.

CO₂ (40 slots, 80% occupancy, 500 arrivals/day): **1.6–11.2 kg/day**. This is a model output, not a measurement. Sensitivity to the miss probability and to arrivals: [simulation/results/sensitivity.md](simulation/results/sensitivity.md).

Diagrams: [architecture](docs/diagrams/architecture.svg), [data flow](docs/diagrams/dataflow.svg).

## Demo with PKLot (what we run on the day)
```bash
# one-off: UFPR05 from PKLot (CC BY 4.0, see data/README.md), extracted outside OneDrive
python scripts/pklot_import.py --root <datasets>/PKLot/PKLot/UFPR05 --frames-dir <datasets>/pklot/frames --per-weather 50
python scripts/frames_to_video.py --src <datasets>/PKLot/PKLot/UFPR05/Sunny/2013-02-23 --out data/demo.mp4 --fps 2

npm --prefix frontend run build          # Flask serves the built dashboard on :5000
python backend/app.py                    # http://localhost:5000
python -m detector.run_detector --source data/demo.mp4 --weights yolov8s.pt --imgsz 1280 --debounce 1 --realtime
```
PKLot is one photo every ~5 min, so use `--debounce 1`. The debouncer assumes consecutive video frames.

**Fallbacks, in order:**
1. **No GPU / torch broken:** `--method adaptive --threshold 0.129`. This is the threshold fitted on PKLot. It needs no torch.
2. **Detector won't start at all:** `python scripts/mock_status.py`. It writes fake data so the dashboard still works.
3. **Detector crashes mid-demo:** the dashboard shows **NO DATA · Detector stopped** within 5 s (screenshot: `docs/img/dashboard-nodata.jpg`). Restart the detector and it goes live again.

## Security
All routes are read-only GETs. The API binds to `127.0.0.1` by default and sends CSP / nosniff / frame-deny headers. CORS is off unless `PARKING_CORS_ORIGINS` is set. `PARKING_TRUSTED_HOSTS` is a Host-header allowlist that blocks DNS rebinding; its default is `localhost,127.0.0.1,::1`. Add your hostname or IP when serving on a LAN or from Docker. `/video` allows at most `MAX_STREAMS` (4) streams. CI runs pip-audit, bandit, detect-secrets and npm audit, and builds the Docker image as a non-root user. Audit report and accepted exceptions: [docs/security/REPORT.md](docs/security/REPORT.md).

## API
| Endpoint | Returns |
|---|---|
| `GET /api/status` | status.json + `age_s`, `stale` (>5 s old → dashboard shows NO DATA) |
| `GET /api/slots` | slots.json |
| `GET /api/emissions` | simulation summary (low/high range) |
| `GET /video` | MJPEG annotated stream, max `MAX_STREAMS` at once (`/frame.jpg` = single-frame fallback) |
| `GET /api/health` | `{"ok": true}` (Docker healthcheck) |

## Deploy
Everything is designed to run on one laptop offline (that is the Tuesday demo plan).
For a hosted demo: `docker build -t parking-ai . && docker run -p 8000:8000 -e PARKING_TRUSTED_HOSTS=localhost,<your-host> parking-ai`
(needs `data/demo.mp4` + `data/slots.json`; free tiers rarely have a GPU, so use `--imgsz 640 --stride 2`).

## Simulation assumptions (say these out loud in the viva)
- Unguided driver scans slots in aisle order at 2–4 s/slot and overlooks a free slot with probability 0.2; guided driver drives straight to the nearest free slot at 1 s/slot; a FULL board means the car never enters.
- At 100% occupancy the unguided car does 2 laps before giving up, so that point is much larger than the rest. Treat it as the "full lot" case, not the typical one.
- CO₂ = time saved (h) × idle rate (0.2–0.5 gal/h) × 3.785 L/gal × 2.31 kg/L. Idle-based, so a conservative lower bound.
- These are model outputs under stated assumptions, not measurements.
