# -*- coding: utf-8 -*-
"""节能：闲置时挂起重型服务，侦测到请求时自动唤醒。"""

import os
import subprocess
import threading
import time
import urllib.request
from datetime import datetime

SLEEP_AFTER = int(os.environ.get("IDLE_SUSPEND_SECONDS", "300"))
HEAVY_SERVICES = ["homeserver-humanaize", "homeserver-llama"]
# 週六、週日、週一保持 Humanaize2 與閒置思考運行，不參與節能掛起。
KEEP_ALIVE_WEEKDAYS = (5, 6, 0)
LLAMA_HEALTH = "http://127.0.0.1:9931/health"
HUMANAIZE_HEALTH = "http://127.0.0.1:8082/"
# Humanaize 首選 8082，若被佔用會自動順延到 8083+；QQ 等程序可能搶走 8082，
# 所以用 <title>Humanaize 標記探測真實端口，而不是寫死 8082。
HZ_MARKER = b"<title>Humanaize"
HZ_PORT_RANGE = range(8082, 8094)
_hz_port = {"v": None, "t": 0.0}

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


def keep_alive_today(now=None):
    """週六/週日/週一返回 True：這兩天一夜保持運行，讓閒置思考不中斷。"""
    return (now or datetime.now()).weekday() in KEEP_ALIVE_WEEKDAYS


def status():
    with _lock:
        idle = int(time.time() - _last)
    return {
        "suspended": _suspended,
        "busy": _busy,
        "idle_seconds": idle,
        "suspend_after": SLEEP_AFTER,
        "keep_alive": keep_alive_today(),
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
        for _ in range(30):
            if humanaize_url(timeout=1):
                break
            time.sleep(1)
        _note = "运行中"
    finally:
        with _lock:
            _suspended = False
            _busy = False


def humanaize_url(timeout=1.5):
    """返回 Humanaize Web UI 的真實 URL；找不到返回 None。"""
    now = time.time()
    if _hz_port["v"] and now - _hz_port["t"] < 20:
        return f"http://127.0.0.1:{_hz_port['v']}"
    for port in HZ_PORT_RANGE:
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=timeout) as r:
                if HZ_MARKER in r.read(4096):
                    _hz_port.update(v=port, t=now)
                    return f"http://127.0.0.1:{port}"
        except Exception:
            continue
    return None


def ensure_ready(timeout=240):
    """需要 Humanaize/llama 的请求调用；若正在挂起，阻塞等待唤醒完成。"""
    touch()
    deadline = time.time() + timeout
    while time.time() < deadline:
        with _lock:
            if not _suspended and not _busy:
                return True
        time.sleep(0.5)
    return False


def _watch():
    global _suspended, _note
    while True:
        time.sleep(20)
        if keep_alive_today():
            # 週末與週一不掛起；若午夜前已掛起，這裡自動喚醒並保持閒置思考。
            with _lock:
                need = _suspended and not _busy
            if need:
                _resume()
            continue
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
