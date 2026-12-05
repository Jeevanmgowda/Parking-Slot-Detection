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

## API
| Endpoint | Returns |
|---|---|
| `GET /api/status` | status.json + `age_s`, `stale` (>5 s old → dashboard shows NO DATA) |
| `GET /api/slots` | slots.json |
| `GET /api/emissions` | simulation summary (low/high range) |
| `GET /video` | MJPEG annotated stream (`/frame.jpg` = single-frame fallback) |

## Deploy
Everything is designed to run on one laptop offline (that is the Tuesday demo plan).
For a hosted demo: `docker build -t parking-ai . && docker run -p 8000:8000 parking-ai`
(needs `data/demo.mp4` + `data/slots.json`; free tiers rarely have a GPU, so use `--imgsz 640 --stride 2`).

## Simulation assumptions (say these out loud in the viva)
- Unguided driver scans slots in aisle order at 2–4 s/slot and overlooks a free slot with probability 0.2; guided driver drives straight to the nearest free slot at 1 s/slot; a FULL board means the car never enters.
- At 100% occupancy the unguided car does 2 laps before giving up, so that point is much larger than the rest. Treat it as the "full lot" case, not the typical one.
- CO₂ = time saved (h) × idle rate (0.2–0.5 gal/h) × 3.785 L/gal × 2.31 kg/L. Idle-based, so a conservative lower bound.
- These are model outputs under stated assumptions, not measurements.
