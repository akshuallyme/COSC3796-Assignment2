"""Disclosed screenshot capture + upload for the COSC 3796 demonstration.

The frame loop calls frame() once per tick. That draws the on-screen REC
indicator, and every INTERVAL_MS it also writes a local PNG and hands the
bytes to a worker thread which POSTs them to the server.

P toggles capture. Closing the window flushes the queue and stops the thread.
"""

import os
import queue
import secrets
import sys
import time
from pathlib import Path

import pygame as pg
import requests

INTERVAL_MS = 10000

if getattr(sys, "frozen", False):
    APP_DIR = Path(sys.executable).resolve().parent
else:
    APP_DIR = Path(__file__).resolve().parent.parent
SHOT_DIR = APP_DIR / "shots"

SERVER_URL = os.environ.get("MARIO_SHOT_SERVER", "http://127.0.0.1:5000").rstrip("/")
API_KEY = os.environ.get("MARIO_SHOT_KEY", "").strip()


class ScreenshotAgent:
    def __init__(self, interval_ms=INTERVAL_MS):
        self.interval_ms = interval_ms
        self.enabled = True
        self.count = 0
        self.sent = 0
        self.last = "idle"
        self.next_due = 0
        self.session = "game-" + secrets.token_hex(3)
        self.queue = queue.Queue(maxsize=5)
        self._font_cache = None
        SHOT_DIR.mkdir(exist_ok=True)

        if not API_KEY:
            print("[shot] WARNING: MARIO_SHOT_KEY not set, uploads will fail", flush=True)
        print("[shot] session {} -> {}".format(self.session, SERVER_URL), flush=True)
        print("[shot] shots dir {}".format(SHOT_DIR), flush=True)

        self.worker = None
        if API_KEY:
            import threading
            self.worker = threading.Thread(target=self._upload_loop, daemon=True)
            self.worker.start()

    # ---------- public ----------

    def toggle(self):
        self.enabled = not self.enabled
        print("[shot] capture " + ("ON" if self.enabled else "OFF"), flush=True)
        if self.enabled:
            self.next_due = 0

    def frame(self, screen, now_ms):
        self._draw_hud(screen, now_ms)
        if not self.enabled or now_ms < self.next_due:
            return
        self.next_due = now_ms + self.interval_ms
        self._capture(screen)

    def shutdown(self):
        if self.worker:
            self.queue.put(None)
            self.worker.join(timeout=6)
        print(
            "[shot] stopped: {} captured, {} uploaded".format(self.count, self.sent),
            flush=True,
        )

    # ---------- internals ----------

    def _capture(self, screen):
        self.count += 1
        name = SHOT_DIR / "shot_{:04d}_{}.png".format(self.count, int(time.time()))
        try:
            pg.image.save(screen, str(name))
            blob = name.read_bytes()
        except (pg.error, OSError) as exc:
            print("[shot] capture failed: {}".format(exc), flush=True)
            return

        if self.queue.full():
            try:
                self.queue.get_nowait()
                self.queue.task_done()
            except queue.Empty:
                pass
        self.queue.put(blob)
        print("[shot] queued {}".format(name.name), flush=True)

    def _upload_loop(self):
        while True:
            blob = self.queue.get()
            if blob is None:
                self.queue.task_done()
                return
            try:
                response = requests.post(
                    SERVER_URL + "/api/upload",
                    data=blob,
                    headers={
                        "X-API-Key": API_KEY,
                        "X-Session-Id": self.session,
                        "Content-Type": "image/png",
                    },
                    timeout=8,
                )
                if response.status_code == 201:
                    self.sent += 1
                    self.last = "ok {}".