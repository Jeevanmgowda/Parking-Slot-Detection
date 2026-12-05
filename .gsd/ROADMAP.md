---
milestone: v1.0 demo
version: 0.1.0
updated: 2026-12-05T00:00:00
---

# Roadmap

> **Current Phase:** 1 - Foundation
> **Status:** executing

Each plan lists **Done when** (the empirical proof required by PROJECT_RULES.md) and the **Verify** command.
Phases 2–5 depend only on Phase 1 and can run in parallel (one owner each). Phase 6 needs 2–5. Phase 7 can start any time after Phase 1.

## Must-Haves (from SPEC)
- [ ] Live debounced occupancy → `status.json` (REQ-01..04)
- [ ] Flask API + dashboard + entry board with stale handling (REQ-05, 06)
- [ ] YOLO vs edge vs adaptive evaluation on ≥ 100 labelled frames (REQ-07, 08)
- [ ] Emissions simulation with stated assumptions (REQ-09)
- [ ] One-laptop offline demo

---

## Phases

### Phase 1: Foundation
**Status:** 🔄 In Progress
**Objective:** Everyone can install, test and run the mock pipeline. Agent toolkit in place.
**Requirements:** REQ-04, REQ-05, REQ-06 (mock data)
**Plans:**
- [x] Plan 1.1: Agent toolkit (GSD, archify, security-audit), AGENTS.md, launch.json (*Done when:* `scripts/validate-all.ps1` passes)
- [x] Plan 1.2: Classical `adaptive` baseline + `--method` no-torch detector + slot right-click delete (*Done when:* `pytest -q` 17 passed; synthetic clip gives 8/16 free with adaptive)
- [ ] Plan 1.3: Every member sets up the env per README (*Done when:* each member posts `pytest -q` output)
- [ ] Plan 1.4: CI green on the branch (*Verify:* GitHub Actions `ci` both jobs pass)
- [ ] Plan 1.5: Mock pipeline check (*Done when:* dashboard screenshot with live data, then NO DATA ≤ 5 s after stopping `mock_status.py`)

---

### Phase 2: Detection on real footage (owner: Hunain)
**Status:** ⬜ Not Started
**Objective:** A reliable occupancy feed from the real lot clip.
**Depends on:** Phase 1
**Requirements:** REQ-01, REQ-02, REQ-03, REQ-11
**Plans:**
- [ ] Plan 2.1: Pick the demo clip (own top-view clip, or PKLot/CNRPark-EXT) and put it on Drive. Extract frames (`scripts/extract_frames.py`)
- [ ] Plan 2.2: Draw `data/slots.json` with the slot tool at the detector's frame size (*Verify:* the overlay in `latest.jpg` lines up with the painted bays)
- [ ] Plan 2.3: Tune `--overlap`, `--debounce`, `--imgsz`, `--stride` for ≥ 5 FPS on the demo laptop (*Done when:* the FPS in `status.json` is ≥ 5 and 10 random frames match a visual check)
- [ ] Plan 2.4 (optional): Fine-tune on PKLot and compare with `yolov8n.pt` (`--all-classes`)

---

### Phase 3: Baselines and evaluation (owner: Nagaraj)
**Status:** ⬜ Not Started
**Objective:** Defensible numbers that show YOLO > classical.
**Depends on:** Phase 1 (frames from Plan 2.1)
**Requirements:** REQ-07, REQ-08
**Plans:**
- [ ] Plan 3.1: Label ≥ 100 frames across sunny, shadow and overcast (`evaluation.label_tool --lighting ...`), checking every slot by eye
- [ ] Plan 3.2: Run `python -m evaluation.metrics --frames data/frames --slots data/slots.json` (*Done when:* `evaluation/results/results.md` has 3 methods, a per-lighting table and confusion matrices)
- [ ] Plan 3.3: Error analysis: 5 failure examples per method, especially shadows for the adaptive method

---

### Phase 4: Backend and dashboard (owner: Jeevan)
**Status:** ⬜ Not Started
**Objective:** A polished live UI on real detector output.
**Depends on:** Phase 1
**Requirements:** REQ-05, REQ-06
**Plans:**
- [ ] Plan 4.1: Verify every endpoint (*Verify:* `curl localhost:5000/api/status`, `/api/slots`, `/api/emissions`, `/frame.jpg`)
- [ ] Plan 4.2: Entry board readability (large FREE count, FULL state, direction hint per row), stale banner
- [ ] Plan 4.3: Emissions panel bound to `/api/emissions` low/high range (*Done when:* screenshot)
- [ ] Plan 4.4: Production build served by Flask (`npm --prefix frontend run build`, then open `:5000`)

---

### Phase 5: Emissions simulation (owner: Maithriya)
**Status:** ⬜ Not Started
**Objective:** A CO₂-saved estimate with honest assumptions.
**Depends on:** Phase 1
**Requirements:** REQ-09
**Plans:**
- [ ] Plan 5.1: Run `python -m simulation.simulate --arrivals-per-day 500` with the real slot count. Check `summary.json` and the charts
- [ ] Plan 5.2: Sensitivity: `--p-miss` 0.1/0.2/0.3, and arrivals 250/500/1000, in one table
- [ ] Plan 5.3: Assumptions slide (from README), with the 100%-occupancy point flagged as the "full lot" case

---

### Phase 6: Integration and demo
**Status:** ⬜ Not Started
**Objective:** A one-laptop offline demo that cannot fail on stage.
**Depends on:** Phases 2, 3, 4, 5
**Plans:**
- [ ] Plan 6.1: End-to-end rehearsal: detector, API and dashboard from the README commands on the demo laptop (*Done when:* a recorded run)
- [ ] Plan 6.2: Fallbacks: `--method adaptive` if torch breaks, `mock_status.py` if the video breaks, and pre-recorded screen capture
- [ ] Plan 6.3: Security pass with the `security-audit` skill on `backend/` (path handling in `spa()`, CORS, `/frame.jpg`). Fix any findings
- [ ] Plan 6.4 (optional): `docker build` + `docker run -p 8000:8000` smoke test

---

### Phase 7: Documentation and visuals
**Status:** ⬜ Not Started
**Objective:** Report and viva material.
**Depends on:** Phase 1
**Plans:**
- [ ] Plan 7.1: Archify architecture diagram + detector→API→UI data-flow diagram (in `.archify/`, exported PNG/SVG to the report)
- [ ] Plan 7.2: README results section (evaluation table, simulation chart, screenshots)
- [ ] Plan 7.3: Viva notes: thresholds, debounce, why YOLO beats classical, simulation assumptions

---

## Progress Summary
| Phase | Status | Plans | Complete |
|-------|--------|-------|----------|
| 1 | 🔄 | 2/5 | — |
| 2 | ⬜ | 0/4 | — |
| 3 | ⬜ | 0/3 | — |
| 4 | ⬜ | 0/4 | — |
| 5 | ⬜ | 0/3 | — |
| 6 | ⬜ | 0/4 | — |
| 7 | ⬜ | 0/3 | — |

## Timeline
| Phase | Started | Completed | Duration |
|-------|---------|-----------|----------|
| 1 | 2026-12-05 | — | — |
| 2–7 | — | — | — |
