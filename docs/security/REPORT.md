# Security report: parking-ai

This covers two parts:
- the automated scanners that run in CI on every push;
- one source-review audit run with the `security-audit` skill (`.agents/skills/security-audit`).

The run's working files (architecture.md, coverage-ledger.json, findings.json) stay outside the repo in `~/security-audit-skill/parking-ai/run-1/`. Their results are summarised here.

## 1. Audit run

| | |
|---|---|
| Profile | **quick**: one hunter wave and one final coverage critic. **This is a partial pass, not complete coverage.** |
| Source ref | `c0511eb` (clean tree) |
| Scope | `backend/`, `detector/`, `baseline/`, `evaluation/`, `simulation/`, `scripts/`, `frontend/src`, `frontend/index.html`, `vite.config.js`, `Dockerfile`, `.dockerignore`, `.github/workflows/ci.yml`, requirements files |
| Out of scope | Vendored agent tooling (`.agents`, `.agent`, `.claude`, `.gsd`, `.gemini`, `adapters`), docs, and the internals of upstream libraries (OpenCV, torch, ultralytics, Flask) |
| Budget | 14 agents. 10 used: 4 recon, 4 hunters, 1 critic, 1 verifier. |
| Execution | **Source only.** The Windows host has no OS-enforced sandbox (no network isolation, read-only mounts or quotas), so no agent ran target code. |
| Prior runs | None. This is the first run. |

### Posture
This is a small, read-only, anonymous API whose data is non-sensitive: parking occupancy and camera frames. The source already had these controls:
- loopback bind by default, and debug mode never on;
- a CSP and the other security headers;
- CORS only for origins on an allowlist;
- a cap on concurrent MJPEG streams;
- `safe_join` for static files;
- React rendering data as text only;
- a non-root container;
- a CI token with read-only permissions, actions pinned to commit SHAs, and no secrets.

The audit found **no confirmed vulnerabilities**. It found **one lead that needs validation**, which is fixed anyway (below). The hardening notes in §3 have been applied.

### Confirmed findings
None.

### NEEDS VALIDATION (no severity assigned; fixed in `d6d344f`)
| Title | Trace | Blocker | Local next step | Owner-observed check |
|---|---|---|---|---|
| A PKLot space id that is never sanitised becomes the slot id, which becomes part of the `--save-errors` crop path. This could write a `.jpg` outside `<out>/errors/<method>`. | `scripts/pklot_import.py:45` (`parse_xml`), then `:85` (`slot_id`), `:113`/`:136` (slots.json, labels.csv), then `evaluation/metrics.py:51`, `:126`, `:68`, ending at `:69` (`cv2.imwrite(os.path.join(outdir, name))`) | No sandbox to run it. Not observed: whether `cv2.imwrite` resolves `<outdir>/<stem>_Px/../..` lexically (Windows) or one component at a time (POSIX gives ENOENT). It also needs an operator to import an untrusted PKLot-format dataset and run metrics with `--save-errors ≥ 1`. | In a sandbox on a checkout of `c0511eb`, call `save_error_crop` with `slot_id='Px\\..\\..\\..\\escape'` and a scratch `outdir`, then check whether `escape.jpg` appears in a parent folder. | On your own laptop, in a throwaway temp folder, run that same step, then delete only the test file. Confirm that `d6d344f` rejects the same input. |

**What was fixed regardless** (`d6d344f`):
- `parse_xml` drops any space id that doesn't match `[A-Za-z0-9_-]{1,32}`, and `slot_id()` raises an error on such an id.
- `save_error_crop` takes the basename of the frame, replaces unsafe characters in the filename, and refuses to write unless the real path stays inside `outdir`.

Regression tests:
- `tests/test_pklot_import.py::test_unsafe_space_ids_are_dropped`
- `tests/test_pklot_import.py::test_error_crop_cannot_leave_outdir`

The same fix also removes a crash in the importer when digit and non-digit ids are mixed (`_id_key`).

### Coverage (from the ledger)
- **7 units:** 6 covered, 1 candidate (the lead above). 0 blocked, 0 deferred.
- **Units:**
  - API access control / CORS / Host
  - SPA static-file containment
  - `/video` and `/frame.jpg` availability
  - frontend rendering (injection)
  - dataset file inputs
  - CI workflow
  - container
- **Companion checklists used:**
  - web browser-session
  - client-side DOM
  - resource accumulation
  - supply-chain CI and dependencies
  - container and ingress
- **Excluded checklists:** AI/LLM, data-isolation, desktop/IPC, memory-safety, RPC. None of their boundaries exist in this project.
- **Final coverage critic:** no missing units and no reassignments (`stop: true`).

## 2. Hardening applied after the audit (`54a7d96`)
| Note from the hunters | Change |
|---|---|
| No Host allowlist, so a DNS-rebinding web page could read the loopback API | `PARKING_TRUSTED_HOSTS` sets Flask `TRUSTED_HOSTS`. The default is `localhost,127.0.0.1,::1`, and `*` turns it off. Any other Host header gets a 400. Test: `test_host_allowlist_blocks_dns_rebinding`. |
| While the detector is frozen, `/video` never writes, so a client that disconnects keeps holding its stream slot | The current frame is re-sent every `KEEPALIVE_S` = 2 s. Test: `test_stream_resends_unchanged_frame_as_keepalive`. |
| `safe_join` on Windows relies on a recent Werkzeug | `requirements.txt` now has `flask>=3.1` and `werkzeug>=3.1.4` |

**Deploying beyond localhost:** with Docker or LAN access, set `PARKING_TRUSTED_HOSTS` to the hostname(s) people will type, for example `PARKING_TRUSTED_HOSTS=parking.lan,192.168.1.20`.

### Hardening still open (low value for an offline demo)
- **Pin base images by digest.** Base images are pinned by tag, not by `@sha256`. Python dependencies use `>=` ranges with no hash lock. If this ever ships, generate a lock with `pip-compile --generate-hashes`.
- **Pin the YOLO weights.** In the container, the weights (`yolov8n.pt`, a pickle) are downloaded by ultralytics at runtime with no pinned checksum. Only load `.pt` files you trust. For a real deployment, bake the weights in and verify their SHA-256.
- **Cap per-client streams.** There is no per-client or lifetime limit on `/video`. One client can hold all `MAX_STREAMS` slots. The dashboard falls back to `/frame.jpg`, so other viewers still see frames. Put a buffering reverse proxy in front of gunicorn if the app is ever exposed.
- **`api/` prefix check.** It is case-sensitive, so a mixed-case path falls through to the SPA shell. No data is exposed this way.

## 3. Automated scanners (CI `security` job, and re-run locally on 2026-12-05)
| Tool | Result |
|---|---|
| `pip-audit` (full torch environment) | No known vulnerabilities. Two are ignored on purpose: **PYSEC-2026-3447** and **GHSA-xmj3-9gf7-h52w** in setuptools 81. torch 2.11 pins `setuptools<82`. Both are packaging and build-time issues that the app never reaches at runtime. Remove the ignores when torch allows setuptools ≥ 84.1. `torch` and `torchvision` (the `+cu128` builds) are not on PyPI, so pip-audit cannot audit them. |
| `pip-audit` (CI/test environment) | No known vulnerabilities |
| `bandit -ll` (medium and above) | 0 issues |
| `bandit` (all levels) | 5 × B311 (`random`) in `scripts/mock_status.py` and `scripts/make_sample_video.py`. These generate fake demo data, not anything security-related. Accepted. |
| `detect-secrets` (tracked files, excluding agent tooling and the lockfile) | 0 |
| `git log -p --all`, searched for key patterns (OpenRouter/OpenAI `sk-`, GitHub `ghp_`, AWS `AKIA`, private-key headers) | 0 matches |
| `npm audit --audit-level=high` | 0 vulnerabilities. Vite was upgraded 5 → 8.4.1 to fix GHSA-67mh-4wv8-2f99. |
| Docker | CI builds the image and checks that `User` is `app` and that the healthcheck points to `/api/health`. Docker isn't installed locally. |

## 4. Positive patterns worth keeping
- The modules talk only through files that are written atomically. The backend never imports the detector.
- Every API route is GET-only with a fixed path. No route takes a request-chosen file or URL.
- PKLot XML is parsed with `defusedxml`, and a test rejects entity expansion.
- In CI, pull-request code runs with `contents: read`, `persist-credentials: false` and no secrets.
