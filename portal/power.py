# -*- coding: utf-8 -*-
"""節能：閒置時掛起重型服務，偵測到請求時自動喚醒。"""

import os
import subprocess
import threading
import time
import urllib.request

SLEEP_AFTER = int(os.environ.get("IDLE_SUSPEND_SECONDS", "600"))
HEAVY_SERVICES = ["homeserver-humanaize", "homeserver-llama"]
LLAMA_HEALTH = "http://127.0.0.1:9931/health"

_lock = threading.Lock()
_last = time.time()
_suspended = False
_busy = False
_note = "運行中"


def _sc(*args):
    try:
        return subprocess.run(["systemctl", "--user", *args], capture_output=True,
                              text=True, timeout=60).returncode == 0
    except Exception:
        return False


def status():
    with _lock:
        idle = int(time.time() - _last)
    return {
        "suspended": _suspended,
        "busy": _busy,
        "idle_seconds": idle,
        "suspend_after": SLEEP_AFTER,
        "note": _note,
    }


def touch():
    """每個請求呼叫；若已掛起則非阻塞喚醒。"""
    global _last
    with _lock:
        _last = time.time()
        need = _suspended and not _busy
    if need:
        threading.Thread(target=_resume, daemon=True).start()


def _resume():
    global _suspended, _busy, _note
    with _lock:
        if _busy or not _suspended:
            return
        _busy = True
        _note = "喚醒中"
    try:
        _sc("start", "homeserver-llama")
        for _ in range(90):
            try:
                urllib.request.urlopen(LLAMA_HEALTH, timeout=2).read()
                break
            except Exception:
                time.sleep(2)
        _sc("start", "homeserver-humanaize")
        _note = "運行中"
    finally:
        with _lock:
            _suspended = False
            _busy = False


def _watch():
    global _suspended, _note
    while True:
        time.sleep(20)
        with _lock:
            idle = time.time() - _last
            should = (not _suspended) and (not _busy) and idle > SLEEP_AFTER
        if should:
            with _lock:
                _suspended = True
                _note = "掛起中"
            _sc("stop", "homeserver-humanaize")
            _sc("stop", "homeserver-llama")


def start():
    threading.Thread(target=_watch, daemon=True).start()
