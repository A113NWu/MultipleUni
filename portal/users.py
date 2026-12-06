# -*- coding: utf-8 -*-
"""用户账号：注册、查询、个人资料、头像（纯标准库）。"""

import json
import os
import re
import secrets
import threading
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
USERS_PATH = os.path.join(DATA, "users.json")
AVATAR_DIR = os.path.join(DATA, "avatars")

_lock = threading.Lock()
EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")
PHONE_RE = re.compile(r"^\+?\d{6,20}$")

# 爱发电赞助权益
QUOTA_DEFAULT = 1024 ** 3          # 1 GB
QUOTA_SPONSOR = 2 * 1024 ** 3      # 2 GB
SPONSOR_TITLES = {5: "咖啡赞助者", 10: "星夜赞助者"}
_usage_cache = {}


def valid_email(v):
    return bool(v and EMAIL_RE.match(v))


def valid_phone(v):
    return bool(v and PHONE_RE.match(v))


def _default():
    return {"next_id": 1, "users": []}


def _load():
    os.makedirs(DATA, exist_ok=True)
    if not os.path.exists(USERS_PATH):
        return _default()
    try:
        with open(USERS_PATH, "r", encoding="utf-8") as f:
            d = json.load(f)
    except Exception:
        return _default()
    d.setdefault("users", [])
    d.setdefault("next_id", 1)
    return d


def _save(d):
    os.makedirs(DATA, exist_ok=True)
    tmp = USERS_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=2)
    os.replace(tmp, USERS_PATH)


def ensure_admin(cfg):
    """保证存在 id=0 的管理员资料（密码仍保存在 portal.json）。"""
    with _lock:
        d = _load()
        adm = next((u for u in d["users"] if u.get("id") == 0), None)
        if not adm:
            adm = {
                "id": 0, "username": cfg.get("admin_user", "A113N"),
                "email": "", "phone": "", "pwhash": "", "signature": "",
                "avatar": "", "is_admin": True, "created": int(time.time()),
            }
            d["users"].append(adm)
            _save(d)
        elif adm.get("username") != cfg.get("admin_user"):
            adm["username"] = cfg.get("admin_user", "A113N")
            _save(d)
        return dict(adm)


def get(uid):
    with _lock:
        d = _load()
    for u in d["users"]:
        if u.get("id") == uid:
            return dict(u)
    return None


def all_users():
    with _lock:
        return [dict(u) for u in _load()["users"]]


def find(identifier):
    ident = (identifier or "").strip().lower()
    if not ident:
        return None
    with _lock:
        d = _load()
    for u in d["users"]:
        if ident in (
            str(u.get("username", "")).lower(),
            str(u.get("email", "")).lower(),
            str(u.get("phone", "")).lower(),
        ):
            return dict(u)
    return None


def exists(username="", email="", phone=""):
    with _lock:
        d = _load()
    for u in d["users"]:
        if username and str(u.get("username", "")).lower() == username.lower():
            return "账号"
        if email and str(u.get("email", "")).lower() == email.lower():
            return "邮箱"
        if phone and str(u.get("phone", "")) == phone:
            return "手机号"
    return ""


def create(username, email, phone, pwhash):
    with _lock:
        d = _load()
        uid = int(d.get("next_id", 1))
        d["next_id"] = uid + 1
        rec = {
            "id": uid, "username": username.strip(), "email": (email or "").strip().lower(),
            "phone": (phone or "").strip(), "pwhash": pwhash, "signature": "",
            "avatar": "", "is_admin": False, "created": int(time.time()),
        }
        d["users"].append(rec)
        _save(d)
        return dict(rec)


def delete(uid):
    if not uid:
        return False
    with _lock:
        d = _load()
        before = len(d["users"])
        d["users"] = [u for u in d["users"] if u.get("id") != uid]
        if len(d["users"]) != before:
            _save(d)
            return True
    return False


def update(uid, **fields):
    with _lock:
        d = _load()
        for u in d["users"]:
            if u.get("id") == uid:
                for k in ("username", "signature", "email", "phone", "avatar"):
                    if k in fields and fields[k] is not None:
                        u[k] = fields[k]
                _save(d)
                return dict(u)
    return None


def save_avatar(uid, raw, filename):
    os.makedirs(AVATAR_DIR, exist_ok=True)
    ext = os.path.splitext(filename or "")[1].lower()
    if ext not in (".png", ".jpg", ".jpeg", ".gif", ".webp"):
        ext = ".png"
    name = f"u{uid}_{secrets.token_hex(6)}{ext}"
    with open(os.path.join(AVATAR_DIR, name), "wb") as f:
        f.write(raw)
    update(uid, avatar=name)
    return name


def avatar_path(name):
    if not name or "/" in name or "\\" in name or name.startswith("."):
        return None
    p = os.path.join(AVATAR_DIR, name)
    return p if os.path.isfile(p) else None


def ensure_ai_admin(username="Aize"):
    """确保 Aize 有一个管理员身份的资料（系统账号，不允许被删除）。"""
    with _lock:
        d = _load()
        rec = next((u for u in d["users"]
                    if str(u.get("username", "")).lower() == username.lower()), None)
        if rec is None:
            uid = int(d.get("next_id", 1))
            d["next_id"] = uid + 1
            rec = {
                "id": uid, "username": username, "email": "", "phone": "",
                "pwhash": "", "signature": "服务器的 AI 成员，也是管理员。",
                "avatar": "", "is_admin": True, "system": True,
                "created": int(time.time()),
            }
            d["users"].append(rec)
        else:
            rec["is_admin"] = True
            rec["system"] = True
        _save(d)
        return dict(rec)


def set_password(uid, pwhash):
    with _lock:
        d = _load()
        for u in d["users"]:
            if u.get("id") == uid:
                u["pwhash"] = pwhash
                _save(d)
                return True
    return False


def set_admin(uid, flag):
    if not uid:
        return False
    with _lock:
        d = _load()
        for u in d["users"]:
            if u.get("id") == uid:
                if u.get("system"):
                    return False
                u["is_admin"] = bool(flag)
                _save(d)
                return True
    return False


# ---------------- 赞助与云盘配额 ----------------

def sponsor_state(user):
    """返回用户当前有效的赞助状态（过期自动失效）。"""
    rec = user or {}
    try:
        tier = int(rec.get("sponsor_tier") or 0)
        until = int(rec.get("sponsor_until") or 0)
    except (TypeError, ValueError):
        tier, until = 0, 0
    if tier not in SPONSOR_TITLES:
        tier = 0
    if tier and until and until < time.time():
        tier = 0
    title = ""
    if tier:
        title = str(rec.get("sponsor_title") or SPONSOR_TITLES.get(tier, "")).strip()[:16]
        title = title or SPONSOR_TITLES.get(tier, "")
    return {
        "tier": tier,
        "title": title,
        "until": until,
        "active": bool(tier),
        "permanent": bool(tier and until == 0),
        "source": rec.get("sponsor_source") or "",
    }


def set_sponsor(uid, tier, days=30, title="", source="manual", extend=False):
    """设置/取消赞助。tier 取 0/5/10；days<=0 表示永久。"""
    try:
        uid = int(uid)
        tier = int(tier)
        days = int(days)
    except (TypeError, ValueError):
        return False
    if tier not in (0, 5, 10):
        return False
    if uid <= 0:
        return False
    with _lock:
        d = _load()
        for u in d["users"]:
            if u.get("id") != uid:
                continue
            if tier == 0:
                u.pop("sponsor_tier", None)
                u.pop("sponsor_title", None)
                u.pop("sponsor_until", None)
                u.pop("sponsor_source", None)
            else:
                now = int(time.time())
                if days <= 0:
                    until = 0
                else:
                    base = now
                    if extend:
                        try:
                            old = int(u.get("sponsor_until") or 0)
                        except (TypeError, ValueError):
                            old = 0
                        base = max(now, old)
                    until = base + days * 86400
                u["sponsor_tier"] = tier
                u["sponsor_title"] = (str(title or "").strip() or SPONSOR_TITLES[tier])[:16]
                u["sponsor_until"] = until
                u["sponsor_source"] = source or "manual"
            _save(d)
            _usage_cache.pop(uid, None)
            return dict(u)
    return False


def quota_for(user):
    """字节数上限；0 表示不限（管理员）。"""
    if not user:
        return 0
    if user.get("is_admin"):
        return 0
    return QUOTA_SPONSOR if sponsor_state(user)["tier"] >= 10 else QUOTA_DEFAULT


def usage_bytes(uid, ttl=30):
    """统计用户云盘目录用量，带短缓存避免每次请求都遍历。"""
    try:
        uid = int(uid)
    except (TypeError, ValueError):
        return 0
    now = time.time()
    hit = _usage_cache.get(uid)
    if hit and now - hit[0] < ttl:
        return hit[1]
    path = os.path.join(DATA, "files", "users", f"u{uid}")
    total = 0
    if os.path.isdir(path):
        for root, _dirs, files in os.walk(path):
            for name in files:
                try:
                    total += os.path.getsize(os.path.join(root, name))
                except OSError:
                    pass
    _usage_cache[uid] = (now, total)
    return total


def invalidate_usage(uid):
    try:
        _usage_cache.pop(int(uid), None)
    except (TypeError, ValueError):
        pass


def quota_allow(user, extra=0):
    """返回 (是否允许, 已用字节, 配额字节)。管理员不限。"""
    quota = quota_for(user)
    if not quota:
        return True, usage_bytes((user or {}).get("id") or 0), 0
    used = usage_bytes(user.get("id"))
    return used + max(0, int(extra or 0)) <= quota, used, quota
