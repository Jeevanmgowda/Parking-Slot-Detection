"""Flask API. Reads what the detector writes to data/ and serves it to the React dashboard.

    GET /api/status     status.json + age_s + stale (older than STALE_AFTER_S => dashboard shows NO DATA)
    GET /api/slots      slots.json
    GET /api/emissions  simulation summary
    GET /video          MJPEG stream of the annotated frames (at most MAX_STREAMS at once)
    GET /frame.jpg      single latest frame (fallback if MJPEG misbehaves: refresh every 1 s)
    GET /api/health
Detector and backend are decoupled through files, so killing the detector = NO DATA on the board.

Security defaults (override with env vars):
    HOST=127.0.0.1                 bind address for `python backend/app.py` (Docker sets 0.0.0.0)
    PARKING_CORS_ORIGINS=          comma-separated origins allowed cross-origin; empty = same-origin only
                                   (the Vite dev proxy and the built SPA are both same-origin)
    MAX_STREAMS=4                  concurrent /video streams; extra clients get 503
Every response carries CSP / nosniff / frame-deny headers. Read-only API: only GET/HEAD/OPTIONS.
"""
import json
import os
import threading
import time
from datetime import datetime

from flask import Flask, Response, jsonify, send_from_directory
from werkzeug.exceptions import NotFound

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.environ.get("PARKING_DATA_DIR", os.path.join(REPO_ROOT, "data"))
SIM_PATH = os.environ.get("PARKING_SIM_JSON", os.path.join(REPO_ROOT, "simulation", "results", "summary.json"))
DIST_DIR = os.path.join(REPO_ROOT, "frontend", "dist")
STALE_AFTER_S = float(os.environ.get("STALE_AFTER_S", 5))
STREAM_FPS = 10
MAX_STREAMS = int(os.environ.get("MAX_STREAMS", 4))
# Host-header allowlist (blocks DNS rebinding from a web page against a loopback-bound API).
# Comma-separated; "*" disables the check (Docker behind a known hostname should list it instead).
_TRUSTED = os.environ.get("PARKING_TRUSTED_HOSTS", "localhost,127.0.0.1,::1,[::1]")
TRUSTED_HOSTS = None if _TRUSTED.strip() == "*" else [h.strip() for h in _TRUSTED.split(",") if h.strip()]
KEEPALIVE_S = 2.0  # re-send the frame at least this often so dead clients are noticed and release their slot
CORS_ORIGINS = [o.strip() for o in os.environ.get("PARKING_CORS_ORIGINS", "").split(",") if o.strip()]

SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
    # Recharts sets inline style attributes, hence 'unsafe-inline' for styles only (never scripts).
    "Content-Security-Policy": ("default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; "
                                "object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'"),
}

app = Flask(__name__)
app.config["JSON_SORT_KEYS"] = False
app.config["TRUSTED_HOSTS"] = TRUSTED_HOSTS
if CORS_ORIGINS:
    from flask_cors import CORS

    CORS(app, origins=CORS_ORIGINS, methods=["GET"])

_streams = threading.BoundedSemaphore(MAX_STREAMS)


@app.after_request
def _security_headers(resp):
    for k, v in SECURITY_HEADERS.items():
        resp.headers.setdefault(k, v)
    return resp


@app.errorhandler(404)
def _not_found(_e):
    return jsonify(error="not found"), 404


@app.errorhandler(405)
def _not_allowed(_e):
    return jsonify(error="method not allowed"), 405


@app.errorhandler(500)
def _server_error(_e):
    return jsonify(error="internal error"), 500  # never leak a traceback


def _read_json(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


@app.get("/api/health")
def health():
    return jsonify(ok=True)


@app.get("/api/status")
def status():
    path = os.path.join(DATA_DIR, "status.json")
    try:
        data = _read_json(path)
        ts = datetime.fromisoformat(data["timestamp"])
        age = (datetime.now() - ts).total_seconds()
    except (FileNotFoundError, json.JSONDecodeError, KeyError, ValueError, TypeError):
        return jsonify(stale=True, age_s=None, total=0, free=0, slots=[], fps=0, timestamp=None)
    data["age_s"] = round(age, 1)
    data["stale"] = age > STALE_AFTER_S or age < -STALE_AFTER_S  # clock skew counts as stale too
    return jsonify(data)


@app.get("/api/slots")
def slots():
    try:
        return jsonify(_read_json(os.path.join(DATA_DIR, "slots.json")))
    except (FileNotFoundError, json.JSONDecodeError):
        return jsonify(camera=None, slots=[]), 404


@app.get("/api/emissions")
def emissions():
    try:
        return jsonify(_read_json(SIM_PATH))
    except (FileNotFoundError, json.JSONDecodeError):
        return jsonify(error="Run `python -m simulation.simulate` first"), 404


def _latest_frame():
    try:
        with open(os.path.join(DATA_DIR, "latest.jpg"), "rb") as f:
            return f.read()
    except FileNotFoundError:
        return None


@app.get("/frame.jpg")
def frame():
    jpg = _latest_frame()
    if jpg is None:
        return jsonify(error="no frame yet"), 404
    return Response(jpg, mimetype="image/jpeg", headers={"Cache-Control": "no-store"})


def _mjpeg():
    """Yield frames forever; the stream slot is released when the client goes away (generator closed)."""
    try:
        last, sent_at = None, 0.0
        while True:
            jpg = _latest_frame()
            now = time.monotonic()
            # a write is the only way to notice a vanished client, so write even when the detector is frozen
            if jpg is not None and (jpg != last or now - sent_at >= KEEPALIVE_S):
                last, sent_at = jpg, now
                yield b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + jpg + b"\r\n"
            time.sleep(1.0 / STREAM_FPS)
    finally:
        _streams.release()


@app.get("/video")
def video():
    if _latest_frame() is None:  # don't hold a stream slot open for a detector that isn't running
        return jsonify(error="no frame yet"), 404
    if not _streams.acquire(blocking=False):
        return jsonify(error="too many video streams; use /frame.jpg"), 503
    return Response(_mjpeg(), mimetype="multipart/x-mixed-replace; boundary=frame",
                    headers={"Cache-Control": "no-store"})


# Optional: serve the built React app so one process hosts everything (used by Docker).
# send_from_directory uses werkzeug.safe_join, so "../" paths cannot escape DIST_DIR.
@app.get("/", defaults={"path": ""})
@app.get("/<path:path>")
def spa(path):
    if path.startswith("api/"):
        return jsonify(error="not found"), 404
    if os.path.isdir(DIST_DIR):
        if path:
            try:
                return send_from_directory(DIST_DIR, path)
            except NotFound:  # missing file or unsafe path -> fall back to the SPA shell
                pass
        return send_from_directory(DIST_DIR, "index.html")
    return jsonify(msg="Backend running. Start the frontend with `npm run dev` in frontend/ "
                       "or build it (`npm run build`) to serve it from here.")


if __name__ == "__main__":
    # never debug=True: the Werkzeug debugger allows remote code execution
    app.run(host=os.environ.get("HOST", "127.0.0.1"), port=int(os.environ.get("PORT", 5000)), threaded=True)
