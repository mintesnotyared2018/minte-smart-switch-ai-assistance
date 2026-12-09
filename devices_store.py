"""
Minte Cloud — device registry.

No database yet, so this reads/writes devices.json. Each entry maps a
Google "device id" (what shows up in the Google Home app) to your real
device_id + switch_channel.

Swap this module for a real DB later (Firestore/Postgres) without
touching smarthome.py — just keep the same function signatures.
"""
import json
import os
import threading
from typing import Optional

from config import DEVICES_FILE

_lock = threading.Lock()

# In-memory last-known ON/OFF state, keyed by Google device id.
# Populated optimistically when we send a command, and updated for real
# if/when the switch reports its state back over MQTT (see mqtt_client.py).
_state: dict[str, bool] = {}


def _load() -> dict:
    if not os.path.exists(DEVICES_FILE):
        return {"devices": []}
    with open(DEVICES_FILE, "r") as f:
        return json.load(f)


def _save(data: dict) -> None:
    with open(DEVICES_FILE, "w") as f:
        json.dump(data, f, indent=2)


def list_devices() -> list[dict]:
    with _lock:
        return _load()["devices"]


def get_device(google_device_id: str) -> Optional[dict]:
    for d in list_devices():
        if d["id"] == google_device_id:
            return d
    return None


def add_device(device: dict) -> None:
    with _lock:
        data = _load()
        data["devices"].append(device)
        _save(data)


def remove_device(google_device_id: str) -> None:
    with _lock:
        data = _load()
        data["devices"] = [d for d in data["devices"] if d["id"] != google_device_id]
        _save(data)


def get_state(google_device_id: str) -> bool:
    """Returns last-known ON/OFF. Defaults to False (off) if unknown."""
    return _state.get(google_device_id, False)


def set_state(google_device_id: str, on: bool) -> None:
    _state[google_device_id] = on
