# AGENTS.md: parking-ai

Read by Claude Code (through `CLAUDE.md`), Codex, Gemini and Antigravity. Canonical GSD rules are in `PROJECT_RULES.md`.
Project state is in `.gsd/` (`SPEC.md`, `ROADMAP.md`, `STATE.md`). Read `STATE.md` first in every session.

[archify explainer: on-demand]

## What this is
A software-only parking demo with no Raspberry Pi or ESP32. YOLOv8 (or a classical baseline) marks each slot of a fixed-camera
video as free or occupied. A Flask API serves the status, a React dashboard shows the annotated feed and a virtual entry board,
and a simulator estimates the idling CO₂ that guidance saves. It runs offline on one laptop for the demo.

## Module ownership and contract
| Module | Owner | Writes / serves |
|---|---|---|
| `detector/` (YOLO, slot tool, occupancy + debounce) | Hunain | `data/status.json`, `data/latest.jpg` |
| `baseline/` (classical: `edge`, `adaptive`) | Nagaraj | used by the detector (`--method`), label tool and metrics |
| `evaluation/` (label tool, metrics) | Nagaraj | `evaluation/results/results.{json,md}` |
| `backend/app.py` (Flask + MJPEG) | Jeevan | `/api/status`, `/api/slots`, `/api/emissions`, `/video`, `/frame.jpg` |
| `frontend/` (React + Vite) | Jeevan | dashboard + entry board |
| `simulation/` | Maithriya | `simulation/results/*.csv,png,json` |

**Hard rule:** modules talk only through files and JSON. The backend never imports the detector. `status.json` is written
atomically (`detector/common.py::atomic_write_bytes`), and the backend marks it `stale` after `STALE_AFTER_S` (5 s).
The dashboard then shows NO DATA. Do not break the `status.json` shape (`timestamp, camera, total, free, slots[{id,state,confidence}], fps`).

## Commands (one per call; PowerShell has no `&&`)
| Task | Command |
|---|---|
| Tests (CI runs these) | `python -m pytest -q` |
| Frontend build (CI) | `npm --prefix frontend run build` |
| Fake detector | `python scripts/mock_status.py` |
| API on :5000 | `python backend/app.py` (preview: `parking-api` in `.claude/launch.json`) |
| Dashboard on :5173 | `npm --prefix frontend run dev` (preview: `parking-dashboard`) |
| YOLO detector | `python -m detector.run_detector --source data/lot.mp4 --realtime` |
| Classical detector (no torch) | `python -m detector.run_detector --source data/lot.mp4 --method adaptive --show --debug` |
| Synthetic clip (writes into `data/`) | `python scripts/make_sample_video.py` |

Local env: `python -m venv .venv`, then `.venv\Scripts\python -m pip install -r requirements.txt`. CI installs everything except `ultralytics`.
Tests must not need torch: import `ultralytics` lazily, as `detector/yolo_detector.py` does.

## Rules
- Large files never go in git: videos, frames, `*.pt`, `runs/`, `data/status.json`, `data/latest.jpg` (see `.gitignore`). They live on Google Drive.
- `data/slots.json` stores `frame_size`. The detector, slot tool and evaluation must all use the same frame size.
- Slot ids are stable keys (labels.csv, dashboard). Never renumber them. New ids come from `detector.common.next_slot_id`.
- Any new classical method goes in `baseline/classical.py` behind `slot_scores(frame, slots, method)` and returns fractions in [0, 1].
- Simulation numbers are model outputs under stated assumptions (README). Never present them as measurements.
- Proof before "done" (PROJECT_RULES.md): pytest output, a curl of the endpoint, or a dashboard screenshot.

## Agent toolkit
- GSD workflows: `.agent/workflows/` (Claude Code: `/gsd:<name>`, e.g. `/gsd:progress`, `/gsd:plan`, `/gsd:execute`, `/gsd:verify`).
- Skills: `.agents/skills/` (origins in `SKILLS.lock.md`). Claude Code reads pointer copies in `.claude/skills/`.
  After adding or updating a skill or workflow, run `powershell -File scripts/sync-claude.ps1`.
- `archify`: architecture and data-flow diagrams into `.archify/`. `security-audit`: run before the demo build (roadmap Phase 6).
- Plugins (account level, already enabled): `engineering` (code-review, debug, testing-strategy, deploy-checklist, …) and `frontend-design`.
