# COSC 3796 Assignment 2 - Screenshot capture in a Python game

Based on [marblexu/PythonSuperMario](https://github.com/marblexu/PythonSuperMario).
Screenshots are captured inside the game, uploaded to a Flask server over an
authenticated endpoint, and shown on a dashboard that refreshes every 30 seconds.

## Design

Everything is disclosed and user-driven:

- Capture starts with the game and shows a blinking REC indicator plus a live
  sent-counter in the top-left corner.
- **P** toggles capture. The indicator turns grey and reads PAUSED.
- Closing the game flushes the upload queue and stops the capture thread.
- `Server/relay.py` is a separate, visible console process that keeps sending
  desktop screenshots after the game has closed. **Enter** stops it.

## Setup

    python -m venv venv
    .\venv\Scripts\Activate.ps1
    pip install -r requirements.txt

Both the game and the relay authenticate with a shared key:

    setx MARIO_SHOT_KEY "<64 hex chars>"

Open a new terminal afterwards. Optional: `setx MARIO_SHOT_SERVER "https://<ngrok-host>"`.

## Run

    cd Server
    python app.py            # http://127.0.0.1:5000

    cd Game\PythonSuperMario-master
    python main.py           # play, P toggles capture

    cd Server
    python relay.py          # after closing the game, Enter to stop

## Endpoints

| Method | Path | Auth | Purpose |
|---|---|---|---|
| POST | `/api/upload` | `X-API-Key` | Raw PNG body, max 8 MB |
| GET | `/api/latest` | no | Latest upload metadata |
| GET | `/api/image/<id>` | no | A stored screenshot |
| GET | `/latest.png` | no | Most recent screenshot |
| GET | `/api/health` | no | Stored count and server time |
| GET | `/api/debug` | no | Last 20 filenames |

Screenshots are kept in `Server/uploads/`, capped at the newest 200.

## What this does not do

- Nothing is registered to start on boot or to survive a reboot.
- The relay is launched by hand and stops on request; it is not a service.
- Capture is screen-content based, not a graphics-API hook.