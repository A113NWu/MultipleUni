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


def _notify_email(rec):
    """用户未安装/长期未使用客户端时，把这条通知通过邮件发给他。"""
    try:
        import users as U
        import mailer as M
        import config as C
        cfg = C.load_config()
        u = U.get(rec.get("uid")) or {}
        email = str(u.get("email") or "").strip()
        if not email or not M.configured(cfg):
            return
        if U.has_recent_client(u):
            return
        base = str((cfg.get("federation") or {}).get("public_url") or "").rstrip("/")
        link = str(rec.get("link") or "/")
        url = (base + link) if (base and link.startswith("/")) else link
        download = (base + "/download") if base else "/download"
        text = (
            f"{rec.get('text', '')}\n\n"
            f"查看详情：{url}\n\n"
            "——\n"
            "MultipleUni 已推出 Android 手机版与 Windows 电脑版程序，"
            f"可在下载中心下载安装：{download}\n"
            "安装并登录客户端后，站内互动将不再通过邮件提醒。\n"
        )
        M.send(cfg, email, "MultipleUni 新通知", text)
    except Exception:
        pass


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
        result = dict(rec)
    try:
        threading.Thread(target=_notify_email, args=(result,), daemon=True).start()
    except Exception:
        pass
    return result


BROADCAST_MARK = os.path.join(DATA, "broadcast.json")


def broadcast_once(key, kind, text, link=""):
    """向所有用户广播一次系统通知（按 key 去重）；返回新通知条数。"""
    if not key:
        return 0
    with _lock:
        os.makedirs(DATA, exist_ok=True)
        marks = {}
        if os.path.exists(BROADCAST_MARK):
            try:
                with open(BROADCAST_MARK, "r", encoding="utf-8") as f:
                    marks = json.load(f) or {}
            except Exception:
                marks = {}
        if marks.get(key):
            return 0
        marks[key] = int(time.time())
        tmp = BROADCAST_MARK + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(marks, f, ensure_ascii=False, indent=2)
        os.replace(tmp, BROADCAST_MARK)
    import users as U
    count = 0
    for u in U.all_users():
        if u.get("system"):
            continue
        if add(u.get("id"), kind, text, link):
            count += 1
    return count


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
