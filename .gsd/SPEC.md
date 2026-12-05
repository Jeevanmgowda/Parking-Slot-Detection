# SPEC.md — Project Specification

> **Status**: `FINALIZED`
>
> Finalized 2026-12-05 from the existing scaffold (commit `e6d63e8`) and the README. Change it only through `/gsd:discuss-phase`.

## Vision
parking-ai shows, with software only, that a camera plus AI can guide drivers straight to a free parking slot. Guidance
cuts the time spent circling, and so the idling CO₂. YOLOv8 finds cars in a fixed-camera video. Each slot polygon is marked
free or occupied, a dashboard and a virtual entry board show the result live, and a simulator estimates the emissions saved.
An evaluation shows YOLO beats classical (non-AI) image thresholding.

## Goals
1. **Live occupancy**: per-slot free/occupied state from video, debounced, written to `data/status.json` with an annotated frame.
2. **Usable display**: a React dashboard with the annotated stream, slot grid, entry board (FREE n / FULL) and an emissions panel, served by Flask.
3. **Evidence YOLO is better**: about 100 labelled frames across sunny, shadow and overcast. Accuracy, precision, recall, F1 and FPS for YOLO vs two classical baselines.
4. **Impact estimate**: the CO₂ saved per day by guidance across occupancy levels, with stated assumptions.
5. **Demo-ready**: runs offline on one laptop end to end, plus an optional single Docker image.

## Non-Goals (Out of Scope)
- Hardware (Raspberry Pi, ESP32, physical LED boards, barrier gates)
- Multi-camera stitching, licence-plate recognition, payments, reservations, user accounts
- Training a model from scratch (fine-tuning on PKLot is optional)
- Claims of measured emissions (simulation outputs only)

## Constraints
- Must run on a student laptop CPU. Use `--imgsz 640 --stride 2` when slow, and `--method adaptive` when torch is unavailable.
- Large media lives on Google Drive, not git.
- Modules communicate only through JSON files and HTTP (see AGENTS.md).
- CI (GitHub Actions) installs no torch. Tests must not import ultralytics at module import time.

## Success Criteria
- [ ] `python -m pytest -q` passes locally and in CI, and the frontend builds in CI
- [ ] Mock pipeline: the dashboard updates live from `scripts/mock_status.py` and shows NO DATA within ~5 s of stopping it
- [ ] Real clip: the detector runs at ≥ 5 FPS on the demo laptop, and the entry board count matches a visual check on 10 random frames
- [ ] `evaluation/results/results.md` exists from ≥ 100 labelled frames covering ≥ 3 lighting conditions, with YOLO F1 > both classical baselines
- [ ] `simulation/results/summary.json` + charts are generated, and the assumptions are listed on the slide
- [ ] The full demo (detector + API + dashboard) starts from the README commands on a clean machine in < 15 min

## User Stories
### As a driver at the entrance
- I want to see how many slots are free, and where
- So that I drive straight to one instead of circling

### As a lot operator
- I want a live dashboard with stale-data warnings
- So that I can trust what the board shows

### As a project examiner
- I want measured accuracy vs a non-AI baseline and clearly stated simulation assumptions
- So that I can judge the claims

## Technical Requirements
| Requirement | Priority | Notes |
|-------------|----------|-------|
| REQ-01 Slot polygons per camera view (`slots.json` + `frame_size`) | Must-have | `detector/slot_tool.py`; right-click deletes |
| REQ-02 YOLO vehicle detection + overlap ≥ 0.30 → occupied | Must-have | `detector/occupancy.py` |
| REQ-03 5-frame debounce | Must-have | `Debouncer` |
| REQ-04 Atomic `status.json` + `latest.jpg` | Must-have | `detector/common.py` |
| REQ-05 Flask API + MJPEG + stale flag | Must-have | `backend/app.py` |
| REQ-06 Dashboard + entry board + emissions panel | Must-have | `frontend/src` |
| REQ-07 Classical baselines (edge, adaptive) | Must-have | `baseline/classical.py`; also a no-torch detector mode |
| REQ-08 Label tool + metrics | Must-have | `evaluation/` |
| REQ-09 Emissions simulator | Must-have | `simulation/simulate.py` |
| REQ-10 Docker single-container deploy | Nice-to-have | `Dockerfile` (untested) |
| REQ-11 PKLot fine-tuned weights | Nice-to-have | `--all-classes` |

---
*Last updated: 2026-12-05*
