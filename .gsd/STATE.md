---
updated: 2026-12-05T00:00:00
---

# Project State

## Current Position
**Milestone:** v1.0 demo
**Phase:** 1 - Foundation
**Status:** executing
**Plan:** 1.3 (team env setup)

## Last Action
Plans 1.1 and 1.2 were done on branch `claude/ipolens-plugins-skills-setup-2b3ecd` and **not committed yet** (the user asked for changes only):
the agent toolkit was copied from IPOLENS; the classical `adaptive` method (from the Parking-OpenCv reference) and `--method` for the detector were added;
right-click delete and unique ids were added to the slot tool; the metrics now compare 3 methods; the synthetic sample cars got texture.

## Next Steps
1. Review and commit the branch, then push and check that CI is green (Plan 1.4)
2. Each member: README setup + `pytest -q` (Plan 1.3)
3. Mock pipeline screenshot (Plan 1.5), then start Phases 2–5 in parallel

## Active Decisions
| Decision | Choice | Made | Affects |
|----------|--------|------|---------|
| IPC between modules | JSON files + HTTP only | scaffold | all |
| Classical baselines | edge + adaptive, area-normalised | 2026-12-05 | 3, 6 |
| Skills layout | canonical `.agents/skills`, pointers in `.claude/skills` | 2026-12-05 | tooling |

## Blockers
None.

## Concerns
- The Dockerfile is untested (it says so itself).
- Classical default thresholds are set for real footage. Always refit them on labelled frames (the metrics script does this).
- `data/slots.json` in git is a 2-slot example. Replace it with the real lot's slots in Phase 2.

## Session Context
Test env: `.venv` (gitignored) with the CI dependency set (no ultralytics). `.venv\Scripts\python -m pytest -q` gives 17 passed.
