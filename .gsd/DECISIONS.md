# DECISIONS.md — Architecture Decision Records

> **Purpose**: Log significant technical decisions and their rationale.

## Decisions

## [DECISION-001] Modules communicate only through files and JSON
**Date**: 2026-12-05 (recorded; in place since the scaffold)
**Status**: Accepted
### Context
Four people own four modules and must work in parallel. The detector is heavy (torch) and the UI is light.
### Decision
The detector writes `data/status.json` + `data/latest.jpg` atomically. The backend only reads them. The UI only calls the API.
### Rationale
Each module can be developed and tested alone (`mock_status.py` replaces the detector). A detector crash shows as NO DATA instead of a broken API.
### Consequences
About 5 s of staleness tolerance. A single-host demo (fine for scope).
### Alternatives Considered
Shared process or message queue: more coupling and more setup for no demo benefit.

## [DECISION-002] Two area-normalised classical baselines
**Date**: 2026-12-05
**Status**: Accepted
### Context
The evaluation must show YOLO beats non-AI methods. The Parking-OpenCv reference uses adaptive threshold + pixel count in fixed 107×48 boxes.
### Decision
Keep the edge-density baseline. Add the reference's adaptive-threshold pipeline (`blockSize 25, C 16`, median 5, dilate 3×3) as `adaptive`, scored as the white-pixel fraction of the slot polygon. The default 0.175 equals the reference's 900 / (107×48). Both thresholds are refitted on labelled frames.
### Rationale
A fairer, better-known baseline makes the YOLO result more convincing. Normalising makes it work for arbitrary polygons.
### Consequences
The metrics table now has 3 methods. The detector can run with no torch (`--method adaptive`), which is a demo fallback.
### Alternatives Considered
Copying the reference verbatim: fixed boxes, raw counts, and its bugs (only the last slot is drawn, wrong right-click hit test).

## [DECISION-003] Agent toolkit layout
**Date**: 2026-12-05
**Status**: Accepted
### Context
IPOLENS uses GSD + skills in `.agents/skills`. Claude Code loads skills only from `.claude/skills`.
### Decision
`.agents/skills` is canonical. `scripts/sync-claude.ps1` writes small pointer `SKILL.md` files to `.claude/skills` and copies workflows to `.claude/commands/gsd`.
### Rationale
No 13 MB duplicate of archify in git. The same skills work for Claude, Codex and Gemini.
### Consequences
Re-run the sync after any skill or workflow change.

---
*Last updated: 2026-12-05*
