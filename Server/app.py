"""
COSC 3796 Assignment 2 - screenshot receiver.

Disclosed demo design: the server never scans for clients, never starts them,
and never stores anything except PNGs posted to /api/upload with a valid key.

Run from the Server folder:  python app.py
"""

from __future__ import annotations

import hmac
import json
import os
import re
import secrets
import time
from datetime import datetime, timezone
from functools import wraps
from pathlib import Path

from flask import Flask, abort, jsonify, render_template, request, send_file

BASE_DIR = Path(__file__).resolve().parent
UPLOAD_DIR = BASE_DIR / "uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
LATEST_FILE = UPLOAD_DIR / "latest.json"

MAX_BYTES = 8 * 1024 * 1024
RETENTION = 200
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
ID_RE = re.compile(r"\d{8}T\d{6}Z-[0-9a-f]{8}")
SESSION_RE = re.compile(r"^[A-Za-z0-9_-]{1,32}$")

API_KEY = os.environ.get("MARIO_SHOT_KEY", "").strip()
if not API_KEY:
    raise SystemExit(
        'MARIO_SHOT_KEY is not set in this shell. Run:\n'
        '  setx MARIO_SHOT_KEY "<key>"\n'
        "then open a NEW PowerShell window."
    )

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = MAX_BYTES


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _read_latest():
    for _ in range(5):
        try:
            return json.loads(LATEST_FILE.read_text("utf-8"))
        except FileNotFoundError:
            return None
        except (OSError, ValueError):
            time.sleep(0.05)
    return None


def _write_latest(meta: dict) -> None:
    tmp = LATEST_FILE.with_name("latest-{}.tmp".format(secrets.token_hex(4)))
    tmp.write_text(json.dumps(meta), "utf-8")
    for _ in range(8):
        try:
            tmp.replace(LATEST_FILE)
            return
        except OSError:
            time.sleep(0.05)
    tmp.unlink(missing_ok=True)


def _prune() -> None:
    try:
        for old in sorted(UPLOAD_DIR.glob("*.png"))[:-RETENTION]:
            old.unlink(missing_ok=True)
    except OSError:
        pass


def _newest():
    files = sorted(UPLOAD_DIR.glob("*.png"), key=lambda p: p.stat().st_mtime)
    return files[-1] if files else None


def require_key(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        supplied = request.headers.get("X-API-Key", "")
        if not hmac.compare_digest(supplied, API_KEY):
            return jsonify(ok=False, error="missing or bad X-API-Key"), 401
        return view(*args, **kwargs)

    return wrapper


@app.post("/api/upload")
@require_key
def upload():
    session = request.headers.get("X-Session-Id", "default")
    if not SESSION_RE.match(session):
        return jsonify(ok=False, error="X-Session-Id must be 1-32 chars of A-Z a-z 0-9 _ -"), 400

    if request.files:
        blob = next(iter(request.files.values())).read()
    else:
        blob = request.get_data(cache=False)

    if not blob.startswith(PNG_MAGIC):
        return jsonify(ok=False, error="body must be raw PNG bytes"), 415

    shot_id = "{}-{}".format(datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"), secrets.token_hex(4))
    filename = "{}_{}.png".format(session, shot_id)
    (UPLOAD_DIR / filename).write_bytes(blob)

    meta = {
        "id": shot_id,
        "file": filename,
        "session": session,
        "bytes": len(blob),
        "received_at": _now(),
        "remote": request.remote_addr,
    }
    try:
        _write_latest(meta)
    except OSError as exc:
        print("[warn] latest.json: {}".format(exc), flush=True)
    _prune()

    print("[recv] {}  {} bytes  from {}".format(filename, len(blob), request.remote_addr), flush=True)
    return jsonify(ok=True, id=shot_id, received_at=meta["received_at"], bytes=len(blob)), 201


@app.get("/api/latest")
def latest():
    meta = _read_latest()
    if not meta:
        return jsonify(ok=True, latest=None)
    payload = dict(meta)
    payload["url"] = "/api/image/{}".format(meta["id"])
    payload["latest_png"] = "/latest.png"
    return jsonify(ok=True, latest=payload)


@app.get("/api/image/<shot_id>")
def image(shot_id: str):
    shot_id = shot_id.removesuffix(".png")
    if not ID_RE.fullmatch(shot_id):
        abort(404)
    matches = list(UPLOAD_DIR.glob("*_{}.png".format(shot_id)))
    if not matches:
        abort(404)
    return send_file(matches[0], mimetype="image/png", max_age=0)


@app.get("/latest.png")
def latest_png():
    newest = _newest()
    if newest is None:
        return ("No screenshot received yet.", 404, {"Content-Type": "text/plain; charset=utf-8"})
    return send_file(newest, mimetype="image/png", max_age=0)


@app.get("/api/health")
def health():
    return jsonify(ok=True, time=_now(), stored=len(list(UPLOAD_DIR.glob("*.png"))))


@app.get("/api/debug")
def debug():
    files = sorted(UPLOAD_DIR.glob("*.png"), key=lambda p: p.stat().st_mtime)[-20:]
    return jsonify(ok=True, stored=len(list(UPLOAD_DIR.glob("*.png"))), newest_20=[p.name for p in files])


@app.get("/")
def index():
    return render_template("index.html")


@app.errorhandler(413)
def too_large(_e):
    return jsonify(ok=False, error="payload over {} bytes".format(MAX_BYTES)), 413


@app.errorhandler(404)
def not_found(_e):
    if request.path.startswith("/api/"):
        return jsonify(ok=False, error="not found"), 404
    return "Not found", 404


if __name__ == "__main__":
    print("key loaded ({} chars)".format(len(API_KEY)))
    print("uploads -> {}".format(UPLOAD_DIR))
    print("retention {} files".format(RETENTION))
    print("latest image: http://127.0.0.1:5000/latest.png")
    app.run(host="127.0.0.1", port=5000, debug=False)
