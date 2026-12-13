# -*- coding: utf-8 -*-
"""站内通知：点赞、评论、关注等，供网页与 App 收件箱使用。"""

import json
import os
import threading
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data", "notify")
STORE = os.path.join(DATA, "items.json")
_lock = threading.Lock()
KEEP_PER_USER = 200


def _load():
    os.makedirs(DATA, exist_ok=True)
    if not os.path.exists(STORE):
        return {"next_id": 1, "items": []}
    try:
        with open(STORE, "r", encoding="utf-8") as f:
            d = json.load(f)
    except Exception:
        return {"next_id": 1, "items": []}
    d.setdefault("items", [])
    d.setdefault("next_id", 1)
    return d


def _save(d):
    os.makedirs(DATA, exist_ok=True)
    tmp = STORE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=2)
    os.replace(tmp, STORE)


def add(uid, kind, text, link="", actor=""):
    """给 uid 增加一条通知；自己触发自己的操作会跳过。"""
    if uid is None:
        return None
    with _lock:
        d = _load()
        nid = int(d.get("next_id", 1))
        d["next_id"] = nid + 1
        rec = {"id": nid, "uid": uid, "kind": str(kind)[:20],
               "text": str(text)[:300], "link": str(link)[:200],
               "actor": str(actor)[:40], "created": int(time.time()), "read": False}
        d["items"].append(rec)
        mine = [x for x in d["items"] if x.get("uid") == uid]
        if len(mine) > KEEP_PER_USER:
            drop = {x["id"] for x in mine[:len(mine) - KEEP_PER_USER]}
            d["items"] = [x for x in d["items"] if x.get("id") not in drop]
        _save(d)
        return dict(rec)


def list_for(uid, limit=50):
    with _lock:
        d = _load()
    items = [dict(x) for x in d["items"] if x.get("uid") == uid]
    items.sort(key=lambda x: -int(x.get("id") or 0))
    return items[:limit]


def unread_count(uid):
    if uid is None:
        return 0
    with _lock:
        d = _load()
    return sum(1 for x in d["items"] if x.get("uid") == uid and not x.get("read"))


def mark_read(uid, nid=None):
    with _lock:
        d = _load()
        changed = False
        for x in d["items"]:
            if x.get("uid") != uid or x.get("read"):
                continue
            if nid is None or x.get("id") == int(nid):
                x["read"] = True
                changed = True
        if changed:
            _save(d)
    return True


def delete(uid, nid):
    with _lock:
        d = _load()
        before = len(d["items"])
        d["items"] = [x for x in d["items"]
                      if not (x.get("uid") == uid and x.get("id") == int(nid))]
        if len(d["items"]) != before:
            _save(d)
            return True
    return False


def delete_by_user(uid):
    with _lock:
        d = _load()
        d["items"] = [x for x in d["items"] if x.get("uid") != uid]
        _save(d)
