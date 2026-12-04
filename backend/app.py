"""Flask API. Reads what the detector writes to data/ and serves it to the React dashboard.

    GET /api/status     status.json + age_s + stale (older than STALE_AFTER_S => dashboard shows NO DATA)
    GET /api/slots      slots.json
    GET /api/emissions  simulation summary
    GET /video          MJPEG stream of the annotated frames
    GET /frame.jpg      single latest frame (fallback if MJPEG misbehaves: refresh every 1 s)
    GET /api/health
Detector and backend are decoupled through files, so killing the detector = NO DATA on the board.
"""
import json
import os
import time
from datetime import datetime

from flask import Flask, Response, jsonify, send_from_directory
from flask_cors import CORS

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.environ.get("PARKING_DATA_DIR", os.path.join(REPO_ROOT, "data"))
SIM_PATH = os.environ.get("PARKING_SIM_JSON", os.path.join(REPO_ROOT, "simulation", "results", "summary.json"))
DIST_DIR = os.path.join(REPO_ROOT, "frontend", "dist")
STALE_AFTER_S = float(os.environ.get("STALE_AFTER_S", 5))
STREAM_FPS = 10

app = Flask(__name__)
CORS(app)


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
    except (FileNotFoundError, json.JSONDecodeError, KeyError, ValueError):
        return jsonify(stale=True, age_s=None, total=0, free=0, slots=[], fps=0, timestamp=None)
    data["age_s"] = round(age, 1)
    data["stale"] = age > STALE_AFTER_S
    return jsonify(data)


@app.get("/api/slots")
def slots():
    try:
        return jsonify(_read_json(os.path.join(DATA_DIR, "slots.json")))
    except FileNotFoundError:
        return jsonify(camera=None, slots=[]), 404


@app.get("/api/emissions")
def emissions():
    try:
        return jsonify(_read_json(SIM_PATH))
    except FileNotFoundError:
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
        return Response(status=404)
    return Response(jpg, mimetype="image/jpeg", headers={"Cache-Control": "no-store"})


def _mjpeg():
    last = None
    while True:
        jpg = _latest_frame()
        if jpg is not None and jpg != last:
            last = jpg
            yield b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + jpg + b"\r\n"
        time.sleep(1.0 / STREAM_FPS)


@app.get("/video")
def video():
    return Response(_mjpeg(), mimetype="multipart/x-mixed-replace; boundary=frame",
                    headers={"Cache-Control": "no-store"})


# Optional: serve the built React app so one process hosts everything (used by Docker).
@app.get("/", defaults={"path": ""})
@app.get("/<path:path>")
def spa(path):
    if os.path.isdir(DIST_DIR):
        full = os.path.join(DIST_DIR, path)
        if path and os.path.isfile(full):
            return send_from_directory(DIST_DIR, path)
        return send_from_directory(DIST_DIR, "index.html")
    return jsonify(msg="Backend running. Start the frontend with `npm run dev` in frontend/ "
                       "or build it (`npm run build`) to serve it from here.")


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), threaded=True)
