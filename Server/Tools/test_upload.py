"""Post one real screenshot to the local server, to prove the contract works."""

import os
import sys

import mss
import mss.tools
import requests

KEY = os.environ.get("MARIO_SHOT_KEY", "").strip()
if not KEY:
    sys.exit("MARIO_SHOT_KEY not set in this shell.")

URL = "http://127.0.0.1:5000/api/upload"

with mss.mss() as sct:
    shot = sct.grab(sct.monitors[1])
    png = mss.tools.to_png(shot.rgb, shot.size)

response = requests.post(
    URL,
    data=png,
    headers={
        "X-API-Key": KEY,
        "X-Session-Id": "manual-test",
        "Content-Type": "image/png",
    },
    timeout=10,
)

print("HTTP", response.status_code)
print(response.text)