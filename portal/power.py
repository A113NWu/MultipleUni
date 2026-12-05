# -*- coding: utf-8 -*-
"""节能：闲置时挂起重型服务，侦测到请求时自动唤醒。"""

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
_note = "运行中"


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
    """每个请求呼叫；若已挂起则非阻塞唤醒。"""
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
        _note = "唤醒中"
    try:
        _sc("start", "homeserver-llama")
        for _ in range(90):
            try:
                urllib.request.urlopen(LLAMA_HEALTH, timeout=2).read()
                break
            except Exception:
                time.sleep(2)
        _sc("start", "homeserver-humanaize")
        _note = "运行中"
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
                _note = "挂起中"
            _sc("stop", "homeserver-humanaize")
            _sc("stop", "homeserver-llama")


def start():
    threading.Thread(target=_watch, daemon=True).start()
