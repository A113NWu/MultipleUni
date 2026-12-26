# -*- coding: utf-8 -*-
"""手机号验证：用户向服务器号码发送含验证码的短信，由转发接口收信。"""

import json
import os
import re
import secrets
import threading
import time

import users as U

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data", "sms")
STORE = os.path.join(DATA, "pending.json")
_lock = threading.Lock()

STATUS_PENDING = "pending"
STATUS_VERIFIED = "verified"
STATUS_REJECTED = "rejected"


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


def digits(value):
    return re.sub(r"\D", "", str(value or ""))


def _expired(rec, now=None):
    now = now or int(time.time())
    return int(rec.get("expires") or 0) <= now


def _mark_user(rec):
    uid = rec.get("uid")
    if uid is None or uid == "":
        return
    try:
        U.update(uid, phone=rec.get("phone", ""), phone_verified=True)
    except Exception:
        pass


def start(uid, phone, ttl=900):
    """发起一次手机号验证；返回记录（含验证码）。"""
    dg = digits(phone)
    if len(dg) < 6:
        raise ValueError("请输入正确的手机号")
    code = f"{secrets.randbelow(900000) + 100000}"
    now = int(time.time())
    with _lock:
        d = _load()
        # 同一手机号只保留最新一条未完成记录
        d["items"] = [x for x in d["items"]
                      if not (digits(x.get("phone")) == dg
                              and x.get("status") == STATUS_PENDING)]
        vid = int(d.get("next_id", 1))
        d["next_id"] = vid + 1
        rec = {"id": vid, "uid": uid, "phone": dg, "code": code,
               "status": STATUS_PENDING, "created": now,
               "expires": now + max(120, int(ttl or 900))}
        d["items"].append(rec)
        d["items"] = [x for x in d["items"]
                      if x.get("status") != STATUS_PENDING or not _expired(x, now)]
        _save(d)
    return dict(rec)


def get(vid):
    with _lock:
        d = _load()
    for rec in d["items"]:
        if rec.get("id") == int(vid):
            out = dict(rec)
            if out.get("status") == STATUS_PENDING and _expired(out):
                out["status"] = "expired"
            return out
    return None


def inbound(from_number, text):
    """处理一条收到的短信；命中返回记录，否则 None。"""
    dg = digits(from_number)
    body = str(text or "")
    now = int(time.time())
    with _lock:
        d = _load()
        target = None
        for rec in d["items"]:
            if rec.get("status") != STATUS_PENDING or _expired(rec, now):
                continue
            phone = digits(rec.get("phone"))
            if len(phone) >= 7 and len(dg) >= 7 and phone[-11:] != dg[-11:]:
                continue
            if rec.get("code") and rec["code"] in body:
                target = rec
                break
        if not target:
            _save(d)
            return None
        target["status"] = STATUS_VERIFIED
        target["verified_at"] = now
        _save(d)
    _mark_user(target)
    return dict(target)


def confirm(vid, admin_name="管理员"):
    """管理员手动确认已收到短信。"""
    with _lock:
        d = _load()
        for rec in d["items"]:
            if rec.get("id") == int(vid):
                if rec.get("status") == STATUS_VERIFIED:
                    return dict(rec)
                rec["status"] = STATUS_VERIFIED
                rec["verified_at"] = int(time.time())
                rec["confirmed_by"] = admin_name
                _save(d)
                _mark_user(rec)
                return dict(rec)
    return None


def reject(vid):
    with _lock:
        d = _load()
        for rec in d["items"]:
            if rec.get("id") == int(vid):
                rec["status"] = STATUS_REJECTED
                _save(d)
                return True
    return False


def verified_phone(phone, within=1800):
    """最近是否有一条该手机号的已验证记录（用于手机号注册）。"""
    dg = digits(phone)
    now = int(time.time())
    with _lock:
        d = _load()
    for rec in d["items"]:
        if rec.get("status") != STATUS_VERIFIED:
            continue
        if digits(rec.get("phone")) != dg:
            continue
        if now - int(rec.get("verified_at") or rec.get("created") or 0) <= within:
            return dict(rec)
    return None


def list_pending(limit=50):
    now = int(time.time())
    with _lock:
        d = _load()
    items = [dict(x) for x in d["items"]
             if x.get("status") == STATUS_PENDING and not _expired(x, now)]
    items.sort(key=lambda x: -int(x.get("created") or 0))
    return items[:limit]
