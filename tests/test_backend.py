import importlib
import json
import os
import sys
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest


def load_app(monkeypatch, tmp_path, **env):
    monkeypatch.setenv("PARKING_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("PARKING_SIM_JSON", str(tmp_path / "summary.json"))
    for k in ("PARKING_CORS_ORIGINS", "MAX_STREAMS", "PARKING_TRUSTED_HOSTS"):
        monkeypatch.delenv(k, raising=False)
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    import backend.app as mod

    mod = importlib.reload(mod)
    return mod, mod.app.test_client()


def write_status(path, age_s=0.0):
    ts = (datetime.now() - timedelta(seconds=age_s)).isoformat(timespec="seconds")
    path.write_text(json.dumps({"timestamp": ts, "camera": "t", "total": 2, "free": 1,
                                "slots": [{"id": "A1", "state": "free", "confidence": 0.9},
                                          {"id": "A2", "state": "occupied", "confidence": 0.8}],
                                "fps": 7.0}), encoding="utf-8")


def test_status_missing_is_stale(monkeypatch, tmp_path):
    _, c = load_app(monkeypatch, tmp_path)
    j = c.get("/api/status").get_json()
    assert j["stale"] is True and j["slots"] == []


def test_status_fresh_and_stale(monkeypatch, tmp_path):
    _, c = load_app(monkeypatch, tmp_path)
    write_status(tmp_path / "status.json", age_s=0)
    j = c.get("/api/status").get_json()
    assert j["stale"] is False and j["free"] == 1
    write_status(tmp_path / "status.json", age_s=30)
    assert c.get("/api/status").get_json()["stale"] is True


def test_status_corrupt_json_is_stale(monkeypatch, tmp_path):
    _, c = load_app(monkeypatch, tmp_path)
    (tmp_path / "status.json").write_text("{not json", encoding="utf-8")
    assert c.get("/api/status").get_json()["stale"] is True


def test_security_headers_on_every_response(monkeypatch, tmp_path):
    _, c = load_app(monkeypatch, tmp_path)
    for url in ("/api/health", "/api/status", "/api/slots", "/frame.jpg", "/nope"):
        h = c.get(url).headers
        assert h["X-Content-Type-Options"] == "nosniff"
        assert h["X-Frame-Options"] == "DENY"
        assert "default-src 'self'" in h["Content-Security-Policy"]
        assert "frame-ancestors 'none'" in h["Content-Security-Policy"]


def test_no_cors_by_default(monkeypatch, tmp_path):
    _, c = load_app(monkeypatch, tmp_path)
    r = c.get("/api/status", headers={"Origin": "http://evil.test"})
    assert "Access-Control-Allow-Origin" not in r.headers


def test_cors_only_for_configured_origin(monkeypatch, tmp_path):
    _, c = load_app(monkeypatch, tmp_path, PARKING_CORS_ORIGINS="http://localhost:5173")
    ok = c.get("/api/status", headers={"Origin": "http://localhost:5173"})
    assert ok.headers.get("Access-Control-Allow-Origin") == "http://localhost:5173"
    bad = c.get("/api/status", headers={"Origin": "http://evil.test"})
    assert "Access-Control-Allow-Origin" not in bad.headers


def test_read_only_api(monkeypatch, tmp_path):
    _, c = load_app(monkeypatch, tmp_path)
    for m in ("post", "put", "delete"):
        r = getattr(c, m)("/api/status")
        assert r.status_code == 405 and r.get_json() == {"error": "method not allowed"}


def test_unknown_api_path_is_json_404(monkeypatch, tmp_path):
    _, c = load_app(monkeypatch, tmp_path)
    r = c.get("/api/does-not-exist")
    assert r.status_code == 404 and r.get_json()["error"] == "not found"


def test_spa_cannot_escape_dist(monkeypatch, tmp_path):
    mod, c = load_app(monkeypatch, tmp_path)
    dist = tmp_path / "dist"
    dist.mkdir()
    (dist / "index.html").write_text("<html>shell</html>", encoding="utf-8")
    (tmp_path / "secret.txt").write_text("TOP-SECRET", encoding="utf-8")
    monkeypatch.setattr(mod, "DIST_DIR", str(dist))
    for p in ("/../secret.txt", "/..%2fsecret.txt", "/%2e%2e/secret.txt", "/a/../../secret.txt"):
        r = c.get(p)
        assert b"TOP-SECRET" not in r.data, p
    assert c.get("/some/client/route").data == b"<html>shell</html>"


def test_video_stream_cap(monkeypatch, tmp_path):
    mod, c = load_app(monkeypatch, tmp_path, MAX_STREAMS="2")
    assert c.get("/video").status_code == 404          # no frame yet -> no stream slot taken
    (tmp_path / "latest.jpg").write_bytes(b"\xff\xd8fakejpeg\xff\xd9")
    held =[mod._streams.acquire(blocking=False) for _ in range(2)]
    assert all(held)
    r = c.get("/video")
    assert r.status_code == 503
    mod._streams.release()
    r = c.get("/video")
    assert r.status_code == 200
    r.close()  # closing the response closes the generator -> slot released
    assert mod._streams.acquire(blocking=False)


def test_emissions_missing_is_404(monkeypatch, tmp_path):
    _, c = load_app(monkeypatch, tmp_path)
    assert c.get("/api/emissions").status_code == 404


def test_host_allowlist_blocks_dns_rebinding(monkeypatch, tmp_path):
    _, c = load_app(monkeypatch, tmp_path)
    assert c.get("/api/health").status_code == 200                                  # Host: localhost
    assert c.get("/api/health", headers={"Host": "127.0.0.1:5000"}).status_code == 200
    assert c.get("/api/health", headers={"Host": "attacker.example"}).status_code == 400
    _, c = load_app(monkeypatch, tmp_path, PARKING_TRUSTED_HOSTS="parking.lan")
    assert c.get("/api/health", headers={"Host": "parking.lan:8000"}).status_code == 200
    assert c.get("/api/health", headers={"Host": "localhost"}).status_code == 400
    _, c = load_app(monkeypatch, tmp_path, PARKING_TRUSTED_HOSTS="*")
    assert c.get("/api/health", headers={"Host": "anything.example"}).status_code == 200


def test_stream_resends_unchanged_frame_as_keepalive(monkeypatch, tmp_path):
    mod, _ = load_app(monkeypatch, tmp_path)
    (tmp_path / "latest.jpg").write_bytes(b"jpg-same")
    monkeypatch.setattr(mod, "KEEPALIVE_S", 0.0)
    assert mod._streams.acquire(blocking=False)
    g = mod._mjpeg()
    assert b"same" in next(g) and b"same" in next(g)  # frozen detector still produces writes
    g.close()                                          # -> finally releases the slot
    held = [mod._streams.acquire(blocking=False) for _ in range(mod.MAX_STREAMS)]
    assert all(held)
