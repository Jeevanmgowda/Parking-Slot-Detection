# ARCHITECTURE.md

## Data flow
```
video / camera / image folder
        │
        ▼
detector/run_detector.py ── --method yolo ──► detector/yolo_detector.py (Ultralytics, vehicle classes 2,3,5,7)
        │                │                        └─► occupancy.raw_states: box ∩ slot polygon ≥ 0.30 of slot area
        │                └─ --method edge|adaptive ► baseline/classical.raw_states: slot score ≥ threshold
        ▼
occupancy.Debouncer (5 agreeing frames to flip)
        │
        ▼  atomic write (tmp + os.replace)
data/status.json  +  data/latest.jpg (draw_overlay: green free / red occupied, FREE n/N, FPS)
        │
        ▼  read-only
backend/app.py (Flask :5000)
   /api/status  (+age_s, stale > STALE_AFTER_S=5)   /api/slots   /api/emissions   /video (MJPEG)   /frame.jpg   SPA
        │
        ▼  polling (usePolling.js)
frontend (React + Vite :5173): VideoPanel · SlotGrid · EntryBoard · EmissionsPanel

simulation/simulate.py ──► simulation/results/{summary.json, *.csv, *.png} ──► /api/emissions
evaluation/label_tool.py ──► evaluation/labels.csv ──► evaluation/metrics.py ──► evaluation/results/results.{json,md}
```

## Stack
| Layer | Tech |
|---|---|
| Detection | Python 3.11, Ultralytics YOLOv8 (`yolov8n.pt`), OpenCV, Shapely |
| Classical baselines | OpenCV (CLAHE + Canny; adaptive threshold + median + dilate) |
| API | Flask 3, flask-cors, gunicorn (Docker) |
| UI | React 18, Vite 5, Recharts |
| Simulation | NumPy, pandas, matplotlib |
| Tests / CI | pytest; GitHub Actions (`python` job without torch, `frontend` build job) |
| Deploy | Single Docker image (Node build stage + Python runtime, CPU torch) — untested |

## Key files
`detector/common.py` (slots I/O, atomic writes, overlay, `slot_at`, `next_slot_id`) · `detector/occupancy.py` ·
`baseline/classical.py` · `backend/app.py` · `frontend/src/App.jsx` · `simulation/simulate.py` · `evaluation/metrics.py`
