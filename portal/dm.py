# -*- coding: utf-8 -*-
"""私信：一对一消息，支持未读数与轮询。"""

import json
import os
import threading
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data", "dm")
STORE = os.path.join(DATA, "messages.json")
_lock = threading.Lock()
MAX_LEN = 2000


def _load():
    os.makedirs(DATA, exist_ok=True)
    if not os.path.exists(STORE):
        return {"next_id": 1, "messages": []}
    try:
        with open(STORE, "r", encoding="utf-8") as f:
            d = json.load(f)
    except Exception:
        return {"next_id": 1, "messages": []}
    d.setdefault("messages", [])
    d.setdefault("next_id", 1)
    return d


def _save(d):
    os.makedirs(DATA, exist_ok=True)
    tmp = STORE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=2)
    os.replace(tmp, STORE)


def _pair(a, b):
    try:
        a, b = int(a), int(b)
    except (TypeError, ValueError):
        return None
    return (a, b) if a <= b else (b, a)


def send(from_uid, to_uid, text):
    text = str(text or "").strip()[:MAX_LEN]
    if not text:
        raise ValueError("私信内容不能为空")
    if from_uid is None or to_uid is None or int(from_uid) == int(to_uid):
        raise ValueError("收信人无效")
    with _lock:
        d = _load()
        mid = int(d.get("next_id", 1))
        d["next_id"] = mid + 1
        rec = {"id": mid, "from": int(from_uid), "to": int(to_uid),
               "text": text, "created": int(time.time()), "read": False}
        d["messages"].append(rec)
        _save(d)
        return dict(rec)


def conversation(a, b, limit=200, after=0):
    pair = _pair(a, b)
    if not pair:
        return []
    with _lock:
        d = _load()
    out = [dict(m) for m in d["messages"]
           if _pair(m.get("from"), m.get("to")) == pair
           and int(m.get("id") or 0) > int(after or 0)]
    out.sort(key=lambda m: int(m.get("id") or 0))
    return out[-limit:]


def mark_read(uid, peer):
    pair = _pair(uid, peer)
    if not pair:
        return 0
    with _lock:
        d = _load()
        changed = 0
        for m in d["messages"]:
            if m.get("to") == int(uid) and _pair(m.get("from"), m.get("to")) == pair \
                    and not m.get("read"):
                m["read"] = True
                changed += 1
        if changed:
            _save(d)
    return changed


def unread(uid):
    if uid is None:
        return 0
    with _lock:
        d = _load()
    return sum(1 for m in d["messages"]
               if m.get("to") == int(uid) and not m.get("read"))


def unread_from(uid, peer):
    pair = _pair(uid, peer)
    if not pair:
        return 0
    with _lock:
        d = _load()
    return sum(1 for m in d["messages"]
               if m.get("to") == int(uid) and _pair(m.get("from"), m.get("to")) == pair
               and not m.get("read"))


def threads(uid):
    """按最近消息排序的会话列表。"""
    if uid is None:
        return []
    uid = int(uid)
    with _lock:
        d = _load()
    seen = {}
    for m in d["messages"]:
        if m.get("from") == uid:
            peer = m.get("to")
        elif m.get("to") == uid:
            peer = m.get("from")
        else:
            continue
        slot = seen.setdefault(peer, {"peer": peer, "last_text": "", "last_time": 0,
                                      "unread": 0, "last_from": None})
        mid = int(m.get("id") or 0)
        if "last_id" not in slot or mid >= int(slot["last_id"]):
            slot["last_text"] = str(m.get("text") or "")[:80]
            slot["last_time"] = int(m.get("created") or 0)
            slot["last_from"] = m.get("from")
            slot["last_id"] = mid
        if m.get("to") == uid and not m.get("read"):
            slot["unread"] += 1
    out = list(seen.values())
    for item in out:
        item.pop("last_id", None)
    out.sort(key=lambda x: -int(x.get("last_time") or 0))
    return out


def delete_by_user(uid):
    with _lock:
        d = _load()
        d["messages"] = [m for m in d["messages"]
                         if m.get("from") != uid and m.get("to") != uid]
        _save(d)
