
import os
import hmac
from pathlib import Path

from flask import Flask, render_template, request, jsonify, send_file
from PIL import Image, UnidentifiedImageError

BASE_DIR = Path(__file__).resolve().parent
UPLOAD_DIR = BASE_DIR / "uploads"
LATEST_IMAGE = UPLOAD_DIR / "latest.png"

UPLOAD_DIR.mkdir(exist_ok=True)

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024

UPLOAD_TOKEN = os.environ.get("DEMO_UPLOAD_TOKEN")

@app.route("/")
def dashboard():
    return render_template("index.html")


@app.route("/api/upload", methods=["POST"])
def upload_screenshot():
    supplied_token = request.headers.get("X-Demo-Token", "")

    if not UPLOAD_TOKEN or not hmac.compare_digest(
        supplied_token, UPLOAD_TOKEN
    ):
        return jsonify({"error": "Unauthorized"}), 401

    uploaded_file = request.files.get("screenshot")

    if not uploaded_file:
        return jsonify({"error": "No image supplied"}), 400

    try:
        image = Image.open(uploaded_file.stream)
        image.verify()

        uploaded_file.stream.seek(0)
        image = Image.open(uploaded_file.stream)

        if image.format not in ("PNG", "JPEG"):
            return jsonify({"error": "Only PNG and JPEG are accepted"}), 400

        image.convert("RGB").save(LATEST_IMAGE, format="PNG")

    except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
        return jsonify({"error": "Invalid image"}), 400

    return jsonify({
        "message": "Demonstration screenshot received",
        "filename": "latest.png"
    }), 200


@app.route("/api/latest")
def latest_screenshot():
    if not LATEST_IMAGE.exists():
        return jsonify({"error": "No screenshot received yet"}), 404

    return send_file(
        LATEST_IMAGE,
        mimetype="image/png",
        max_age=0
    )


@app.errorhandler(413)
def file_too_large(error):
    return jsonify({"error": "Image exceeds the 5 MB limit"}), 413


if __name__ == "__main__":
    if not UPLOAD_TOKEN:
        raise RuntimeError(
            "Set the DEMO_UPLOAD_TOKEN environment variable first."
        )

    print("Screenshot demonstration server starting...")
    print("Dashboard: http://127.0.0.1:5000")

    app.run(host="127.0.0.1", port=5000, debug=False)
