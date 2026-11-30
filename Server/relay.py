"""Continues sending screenshots after the game has closed.

Run it in its own visible console:   python relay.py
Every 10 seconds it grabs the desktop and POSTs it to the server with a
"relay-" session id, so the dashboard can show that the game is no longer
the source. Press Enter to stop. It also stops itself after --seconds.
"""

import argparse
import os
import secrets
import sys
import threading
import time
from datetime import datetime
from pathlib import Path

import mss
import mss.tools
import requests

SERVER_URL = os.environ.get("MARIO_SHOT_SERVER", "http://127.0.0.1:5000").rstrip("/")
API_KEY = os.environ.get("MARIO_SHOT_KEY", "").strip()
OUT_DIR = Path(__file__).resolve().parent / "relay_shots"


def watch_enter(stop):
    sys.stdin.readline()
    stop.set()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--interval", type=float, default=10.0)
    parser.add_argument("--seconds", type=float, default=300.0)
    parser.add_argument("--monitor", type=int, default=1)
    args = parser.parse_args()

    if not API_KEY:
        sys.exit("MARIO_SHOT_KEY not set in this shell.")

    OUT_DIR.mkdir(exist_ok=True)
    session = "relay-" + secrets.token_hex(3)
    stop = threading.Event()
    threading.Thread(target=watch_enter, args=(stop,), daemon=True).start()

    print("[relay] session {} -> {}".format(session, SERVER_URL), flush=True)
    print(
        "[relay] every {}s, auto-stop after {}s, press Enter to stop now".format(
            args.interval, args.seconds
        ),
        flush=True,
    )

    started = time.monotonic()
    sent = 0
    failed = 0
    shot_no = 0
    next_due = started

    with mss.mss() as sct:
        while not stop.is_set():
            now = time.monotonic()
            elapsed = now - started
            if elapsed >= args.seconds:
                print("\n[relay] time limit reached", flush=True)
                break

            if now >= next_due:
                next_due = now + args.interval
                shot_no += 1
                stamp = datetime.now().strftime("%H%M%S")
                name = OUT_DIR / "relay_{:04d}_{}.png".format(shot_no, stamp)
                try:
                    raw = sct.grab(sct.monitors[args.monitor])
                    blob = mss.tools.to_png(raw.rgb, raw.size)
                    name.write_bytes(blob)
                    response = requests.post(
                        SERVER_URL + "/api/upload",
                        data=blob,
                        headers={
                            "X-API-Key": API_KEY,
                            "X-Session-Id": session,
                            "Content-Type": "image/png",
                            "ngrok-skip-browser-warning": "true",
                        },
                        timeout=8,
                    )
                    if response.status_code == 201:
                        sent += 1
                        print(
                            "\n[relay] sent {} ({:.0f} KB) total {}".format(
                                name.name, len(blob) / 1024, sent
                            ),
                            flush=True,
                        )
                    else:
                        failed += 1
                        print(
                            "\n[relay] rejected {} total {} failed".format(
                                response.status_code, failed
                            ),
                            flush=True,
                        )
                except (requests.RequestException, OSError, mss.exception.ScreenShotError) as exc:
                    failed += 1
                    print(
                        "\n[relay] error {} total {} failed".format(
                            exc.__class__.__name__, failed
                        ),
                        flush=True,
                    )

            left = max(args.seconds - elapsed, 0)
            sys.stdout.write(
                "\r[relay] up {:>4.0f}s  next {:>4.1f}s  left {:>4.0f}s  sent {}".format(
                    elapsed, max(next_due - now, 0), left, sent
                )
            )
            sys.stdout.flush()
            time.sleep(0.2)

    print(
        "\n[relay] stopped: {} sent, {} failed, {}s".format(
            sent, failed, round(time.monotonic() - started)
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
