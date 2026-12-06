# -*- coding: utf-8 -*-
"""活动：多活动管理（铁路摄影大赛等），支持主页入口与起止时间。"""

import json
import os
import re
import threading
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
STORE = os.path.join(DATA, "activities.json")

KINDS = {"photo": "摄影比赛", "article": "图文活动"}
_lock = threading.Lock()


def _default():
    return {"next_id": 2, "items": [{
        "id": 1, "slug": "railway-photo", "kind": "photo",
        "title": "铁路摄影大赛",
        "subtitle": "上传你拍下的铁路瞬间，让大家投票。截止前票数最高者获胜。",
        "desc": "", "rules": "",
        "start": "", "deadline": "", "ended": False,
        "enabled": True, "show_home": True, "created": int(time.time()),
    }]}


def _load():
    os.makedirs(DATA, exist_ok=True)
    if not os.path.exists(STORE):
        d = _default()
        _save(d)
        return d
    try:
        with open(STORE, "r", encoding="utf-8") as f:
            d = json.load(f)
    except Exception:
        return _default()
    d.setdefault("items", [])
    d.setdefault("next_id", 1)
    return d


def _save(d):
    os.makedirs(DATA, exist_ok=True)
    tmp = STORE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=2)
    os.replace(tmp, STORE)


def _slug(text, fallback="activity"):
    s = re.sub(r"[^a-z0-9\-]+", "-", str(text or "").lower()).strip("-")
    return s[:40] or fallback


def all_items():
    with _lock:
        d = _load()
    return [dict(x) for x in d["items"]]


def enabled_items():
    return [x for x in all_items() if x.get("enabled", True)]


def home_items():
    return [x for x in enabled_items() if x.get("show_home")]


def get(aid):
    try:
        aid = int(aid)
    except (TypeError, ValueError):
        return None
    with _lock:
        d = _load()
    for x in d["items"]:
        if x.get("id") == aid:
            return dict(x)
    return None


def default_photo():
    items = [x for x in all_items() if x.get("kind") == "photo"]
    return items[0] if items else None


def save_item(fields, aid=None):
    """新建或更新活动；返回活动记录。"""
    title = str(fields.get("title") or "").strip()[:40]
    if not title:
        raise ValueError("活动名称不能为空")
    kind = fields.get("kind") if fields.get("kind") in KINDS else "photo"
    with _lock:
        d = _load()
        target = None
        if aid:
            target = next((x for x in d["items"] if x.get("id") == int(aid)), None)
        if target is None:
            target = {
                "id": int(d.get("next_id", 1)),
                "slug": _slug(title, f"activity-{d.get('next_id', 1)}"),
                "created": int(time.time()),
            }
            d["next_id"] = target["id"] + 1
            d["items"].append(target)
        target.update({
            "title": title, "kind": kind,
            "subtitle": str(fields.get("subtitle") or "")[:200],
            "desc": str(fields.get("desc") or ""),
            "rules": str(fields.get("rules") or ""),
            "start": str(fields.get("start") or "").strip(),
            "deadline": str(fields.get("deadline") or "").strip(),
            "ended": bool(fields.get("ended")),
            "enabled": bool(fields.get("enabled", True)),
            "show_home": bool(fields.get("show_home", True)),
        })
        _save(d)
        return dict(target)


def delete(aid):
    try:
        aid = int(aid)
    except (TypeError, ValueError):
        return False
    with _lock:
        d = _load()
        before = len(d["items"])
        d["items"] = [x for x in d["items"] if x.get("id") != aid]
        if len(d["items"]) == before:
            return False
        _save(d)
        return True


def _parse(v):
    try:
        return time.mktime(time.strptime(str(v), "%Y-%m-%dT%H:%M"))
    except Exception:
        return None


def state(item):
    """返回 (是否开始, 是否结束)。"""
    now = time.time()
    start = _parse((item or {}).get("start", ""))
    deadline = _parse((item or {}).get("deadline", ""))
    started = start is None or now >= start
    ended = bool((item or {}).get("ended")) or (deadline is not None and now >= deadline)
    return started, ended
