# WalkingPad for macOS

A local dashboard for controlling a KingSmith treadmill over Bluetooth. This project builds on [huserben/walkingpad](https://github.com/huserben/walkingpad), uses [ph4-walkingpad](https://github.com/ph4r05/ph4-walkingpad), and retains the [original MIT license](LICENSE).

The window shows your speed, elapsed time, and step count. **Start** begins a session, **Stop** stops the treadmill, and the speed buttons adjust your pace in 0.5 km/h increments.

## Installation

On macOS, install Python 3.12 and the Xcode Command Line Tools. Then run these commands from the project root.

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
cp -n sample_config.yaml config.yaml
.venv/bin/python scan.py
```

Turn on the treadmill and give Terminal permission to use Bluetooth. Copy the device identifier reported by the scan into the `address` field in `config.yaml`. This file stays on your Mac and is ignored by Git. The PostgreSQL and Graphite settings are optional.

## Starting the server

```sh
.venv/bin/python restserver.py --host 127.0.0.1
```

The first run builds the app at `build/WalkingPad.app`. The server opens the dashboard automatically. If you close the window, you can still use the [local dashboard](http://127.0.0.1:5678/). To stop the server you started in Terminal, press Ctrl+C. If a session is active, click **Stop** first.

## Standalone macOS app

Double-click `dist/WalkingPad.app` to open it. The app bundles the server, Python, and its dependencies. Closing the window stops the service. If the app is controlling an active session, it tries to put the treadmill in standby before quitting.

The app reads `~/Library/Application Support/WalkingPad/config.yaml` and stores your session history in `sessions.sqlite3` in the same folder. Click **Historial de sesiones** (Session History) to see your total steps, time, distance, and session count for the last 7, 30, or 365 days, or for all time. The app updates each session with measurements from the treadmill as you walk.

To rebuild the app, run `.venv/bin/python package_macos.py` in an environment with relocatable CPython 3.12 and the project dependencies installed. Git ignores the generated app and your local data.
