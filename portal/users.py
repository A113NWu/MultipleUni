# -*- coding: utf-8 -*-
"""用户账号：注册、查询、个人资料、头像（纯标准库）。"""

import hashlib
import json
import os
import re
import secrets
import threading
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
USERS_PATH = os.path.join(DATA, "users.json")
PENDING_PATH = os.path.join(DATA, "pending_users.json")
EMAIL_BIND_PATH = os.path.join(DATA, "email_bind.json")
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
    ident_digits = re.sub(r"\D", "", ident)
    with _lock:
        d = _load()
    for u in d["users"]:
        if ident in (
            str(u.get("username", "")).lower(),
            str(u.get("email", "")).lower(),
        ):
            return dict(u)
        phone = str(u.get("phone", "")).lower()
        if phone and ident == phone:
            return dict(u)
        if ident_digits and phone:
            pdigits = re.sub(r"\D", "", phone)
            if pdigits and (pdigits == ident_digits or
                            (len(pdigits) >= 7 and len(ident_digits) >= 7
                             and pdigits[-11:] == ident_digits[-11:])):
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
            "phone": (phone or "").strip(), "pwhash": pwhash, "signature": "", "hobbies": "",
            "avatar": "", "is_admin": False, "created": int(time.time()),
            "phone_verified": False,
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
                for k in ("username", "signature", "email", "phone", "avatar", "hobbies",
                          "phone_verified", "email_verified", "location", "birthday",
                          "banner", "loading_fx"):
                    if k in fields and fields[k] is not None:
                        u[k] = fields[k]
                _save(d)
                return dict(u)
    return None


def loading_fx(uid):
    """用户是否开启切换标签页时的加载过渡动画（默认开启）。"""
    rec = get(uid) or {}
    return bool(rec.get("loading_fx", True))


def set_loading_fx(uid, enabled):
    return _mutate(uid, lambda u: u.__setitem__("loading_fx", bool(enabled)))


def _mutate(uid, fn):
    with _lock:
        d = _load()
        for u in d["users"]:
            if u.get("id") == uid:
                fn(u)
                _save(d)
                return dict(u)
    return None


# ---------------- 云盘内用户上传文件 ----------------

def _user_file_rel(uid, subdir, name):
    """用户上传文件在 data/files 下的相对路径（普通用户 users/u<id>/...，管理员直接在根下）。"""
    rec = get(uid)
    if rec and rec.get("is_admin"):
        return f"{subdir}/{name}"
    return f"users/u{int(uid)}/{subdir}/{name}"


def save_user_file(uid, subdir, raw, filename, kinds=("png", "jpg", "jpeg", "gif", "webp"), default_ext=".png"):
    import cloud as CL
    rec = get(uid) or ({"id": uid, "is_admin": uid == 0})
    ext = os.path.splitext(filename or "")[1].lower()
    if ext.lstrip(".") not in kinds:
        ext = default_ext
    name = f"u{uid}_{secrets.token_hex(6)}{ext}"
    CL.save_user_upload(rec, subdir, raw, name)
    return _user_file_rel(uid, subdir, name)


def resolve_user_file(rel):
    """解析 avatar/banner 相对路径（也兼容旧版文件名）。"""
    import cloud as CL
    raw = str(rel or "").replace("\\", "/").strip("/")
    if not raw or ".." in raw.split("/"):
        return None
    p = os.path.join(CL.FILES, raw)
    base = os.path.realpath(CL.FILES)
    rp = os.path.realpath(p)
    if rp.startswith(base + os.sep) and os.path.isfile(rp):
        return rp
    return None


def save_avatar(uid, raw, filename):
    name = save_user_file(uid, "avatar", raw, filename, kinds=("png", "jpg", "jpeg", "gif", "webp"))
    update(uid, avatar=name)
    return name


def avatar_path(name):
    if not name:
        return None
    name = str(name)
    if "/" in name:
        return resolve_user_file(name)
    if "\\" in name or name.startswith("."):
        return None
    p = os.path.join(AVATAR_DIR, name)
    return p if os.path.isfile(p) else None


def save_banner(uid, raw, filename):
    name = save_user_file(uid, "banner", raw, filename, kinds=("png", "jpg", "jpeg", "gif", "webp"))
    update(uid, banner=name)
    return name


def banner_path(name):
    if not name:
        return None
    return resolve_user_file(name)


# ---------------- 分组 / 屏蔽 / 可见范围 ----------------

def get_groups(uid):
    rec = get(uid) or {}
    groups = rec.get("groups")
    return dict(groups) if isinstance(groups, dict) else {}


def set_groups(uid, groups):
    clean = {}
    if isinstance(groups, dict):
        for name, members in groups.items():
            key = str(name or "").strip()[:40]
            if not key:
                continue
            ids = []
            for x in members or []:
                try:
                    v = int(x)
                except (TypeError, ValueError):
                    continue
                if v > 0 and v not in ids:
                    ids.append(v)
            clean[key] = ids[:500]
            if len(clean) >= 50:
                break
    return _mutate(uid, lambda u: u.__setitem__("groups", clean))


def _id_list(value):
    out = []
    for x in value or []:
        try:
            v = int(x)
        except (TypeError, ValueError):
            continue
        if v > 0 and v not in out:
            out.append(v)
    return out


def get_blocked(uid):
    rec = get(uid) or {}
    return _id_list(rec.get("blocked"))


def set_blocked(uid, ids):
    clean = _id_list(ids)
    return _mutate(uid, lambda u: u.__setitem__("blocked", clean))


def normalize_scope(raw):
    """规范可见范围：public 或 restricted（指定分组/用户）。"""
    if not isinstance(raw, dict):
        return {"mode": "public", "groups": [], "users": []}
    mode = str(raw.get("mode") or raw.get("type") or "").lower()
    restricted = mode in ("restricted", "groups", "users", "private", "limited", "scope")
    groups = []
    for g in raw.get("groups") or []:
        name = str(g or "").strip()[:40]
        if name and name not in groups:
            groups.append(name)
    users = _id_list(raw.get("users"))[:300]
    if not (groups or users):
        restricted = False
    return {"mode": "restricted" if restricted else "public",
            "groups": groups[:30], "users": users}


def _viewer_blocked_ids(viewer, author):
    blocked = set(_id_list((author or {}).get("blocked") or []))
    if viewer and viewer.get("id") is not None:
        blocked |= set(_id_list(viewer.get("blocked") or []))
    return blocked


def can_view_content(viewer, author_id, visibility=None, blocked=None, admin=False):
    """判断 viewer 是否能看到 author 发布的帖子/博客。"""
    try:
        aid = int(author_id)
    except (TypeError, ValueError):
        return True
    vid = None
    if viewer:
        try:
            vid = int(viewer.get("id"))
        except (TypeError, ValueError):
            vid = None
    if vid is not None and vid == aid:
        return True
    if admin or (viewer or {}).get("is_admin"):
        return True
    author = get(aid) or {}
    if vid is not None:
        # 双向屏蔽：对方屏蔽我，或我屏蔽对方，都不展示
        if vid in _id_list(author.get("blocked") or []):
            return False
        if aid in _id_list((viewer or {}).get("blocked") or []):
            return False
    if blocked and vid is not None and vid in _id_list(blocked):
        return False
    vis = normalize_scope(visibility)
    if vis["mode"] == "public":
        return True
    if vid is None:
        return False
    if vid in vis["users"]:
        return True
    groups = get_groups(aid)
    for g in vis["groups"]:
        if vid in _id_list(groups.get(g) or []):
            return True
    return False


# ---------------- 界面布局（个性化） ----------------

DEFAULT_LAYOUT = {
    "nav": ["home", "social", "blog", "mc", "activities", "chat", "federation", "ops", "cloud"],
    "rail": ["online", "topics", "server", "notices", "blog"],
}
LAYOUT_NAV_IDS = ("home", "social", "blog", "mc", "activities", "chat", "federation", "ops", "cloud")
LAYOUT_RAIL_IDS = ("online", "topics", "server", "notices", "blog")


def normalize_layout(raw):
    if not isinstance(raw, dict):
        return json.loads(json.dumps(DEFAULT_LAYOUT))
    nav = [x for x in (raw.get("nav") or []) if x in LAYOUT_NAV_IDS]
    rail = [x for x in (raw.get("rail") or []) if x in LAYOUT_RAIL_IDS]
    return {"nav": list(dict.fromkeys(nav)), "rail": list(dict.fromkeys(rail))}


def get_layout(uid, cfg_defaults=None):
    rec = get(uid) or {}
    if isinstance(rec.get("layout"), dict):
        return normalize_layout(rec.get("layout"))
    if isinstance(cfg_defaults, dict) and cfg_defaults:
        return normalize_layout(cfg_defaults)
    return normalize_layout(DEFAULT_LAYOUT)


def set_layout(uid, layout):
    clean = normalize_layout(layout)
    return _mutate(uid, lambda u: u.__setitem__("layout", clean))


# ---------------- API Token（AI / MCP / 第三方前端） ----------------

def _token_hash(raw):
    return hashlib.sha256(str(raw).encode("utf-8")).hexdigest()


def create_token(uid, name="API Token"):
    raw = "mu_" + secrets.token_urlsafe(32)
    rec = {"id": secrets.token_hex(6), "name": str(name or "API Token").strip()[:40] or "API Token",
           "hash": _token_hash(raw), "created": int(time.time()), "last_used": 0}
    _mutate(uid, lambda u: u.setdefault("api_tokens", []).append(rec))
    return raw, {"id": rec["id"], "name": rec["name"], "created": rec["created"],
                 "last_used": rec["last_used"]}


def list_tokens(uid):
    rec = get(uid) or {}
    out = []
    for t in rec.get("api_tokens") or []:
        out.append({"id": t.get("id"), "name": t.get("name", "API Token"),
                    "created": int(t.get("created") or 0),
                    "last_used": int(t.get("last_used") or 0)})
    out.sort(key=lambda x: -x["created"])
    return out


def revoke_token(uid, tid):
    tid = str(tid or "")
    removed = {"ok": False}

    def mutate(u):
        before = len(u.get("api_tokens") or [])
        u["api_tokens"] = [t for t in (u.get("api_tokens") or []) if str(t.get("id")) != tid]
        removed["ok"] = len(u["api_tokens"]) != before

    _mutate(uid, mutate)
    return removed["ok"]


def user_by_token(raw):
    key = str(raw or "").strip()
    if not key:
        return None
    h = _token_hash(key)
    now = int(time.time())
    with _lock:
        d = _load()
        for u in d["users"]:
            for t in u.get("api_tokens") or []:
                if secrets.compare_digest(str(t.get("hash") or ""), h):
                    if now - int(t.get("last_used") or 0) > 60:
                        t["last_used"] = now
                        _save(d)
                    return dict(u)
    return None


# ---------------- 客户端安装标记 ----------------

CLIENT_PLATFORMS = ("android", "windows", "desktop")


def mark_client_seen(uid, platform):
    platform = str(platform or "").strip().lower()
    if platform not in CLIENT_PLATFORMS or uid is None:
        return
    now = int(time.time())

    def mutate(u):
        if u.get("client_platform") == platform and now - int(u.get("client_seen") or 0) < 600:
            return
        u["client_platform"] = platform
        u["client_seen"] = now

    _mutate(uid, mutate)


def has_recent_client(user, days=60):
    if not user:
        return False
    seen = int(user.get("client_seen") or 0)
    return bool(user.get("client_platform")) and seen > 0 and (time.time() - seen) < days * 86400


def create_oauth(provider, external_id, name, avatar=""):
    """第三方登录首次进入：建一个无密码账号并绑定。"""
    base = re.sub(r"\s+", "", str(name or ""))[:12] or "成员"
    with _lock:
        d = _load()
        taken = {str(u.get("username", "")).lower() for u in d["users"]}
        username = base
        n = 1
        while username.lower() in taken:
            n += 1
            username = f"{base[:10]}{n}"
        uid = int(d.get("next_id", 1))
        d["next_id"] = uid + 1
        rec = {
            "id": uid, "username": username, "email": "", "phone": "", "pwhash": "",
            "signature": "", "hobbies": "", "avatar": "", "is_admin": False,
            "created": int(time.time()),
            "oauth": {provider: {"id": str(external_id), "name": str(name or ""),
                                 "avatar": str(avatar or "")}},
        }
        d["users"].append(rec)
        _save(d)
        return dict(rec)


def find_oauth(provider, external_id):
    ext = str(external_id or "")
    if not ext:
        return None
    with _lock:
        d = _load()
    for u in d["users"]:
        bound = (u.get("oauth") or {}).get(provider) or {}
        if str(bound.get("id") or "") == ext:
            return dict(u)
    return None


def bind_oauth(uid, provider, external_id, name="", avatar=""):
    """把第三方身份绑定到已有账号；冲突返回 False。"""
    other = find_oauth(provider, external_id)
    if other and other.get("id") != uid:
        return False
    with _lock:
        d = _load()
        for u in d["users"]:
            if u.get("id") == uid:
                u.setdefault("oauth", {})[provider] = {
                    "id": str(external_id), "name": str(name or ""),
                    "avatar": str(avatar or ""),
                }
                _save(d)
                return True
    return False


def oauth_bindings(uid):
    rec = get(uid) or {}
    return {k: v.get("name") or "" for k, v in (rec.get("oauth") or {}).items()}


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


# ---------------- 待验证 / 待审核注册 ----------------

def _load_pending():
    os.makedirs(DATA, exist_ok=True)
    if not os.path.exists(PENDING_PATH):
        return {"pending": []}
    try:
        with open(PENDING_PATH, "r", encoding="utf-8") as f:
            d = json.load(f)
    except Exception:
        return {"pending": []}
    d.setdefault("pending", [])
    return d


def _save_pending(d):
    os.makedirs(DATA, exist_ok=True)
    tmp = PENDING_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=2)
    os.replace(tmp, PENDING_PATH)


def _cleanup_pending(d):
    now = int(time.time())
    d["pending"] = [p for p in d.get("pending", []) if int(p.get("expires") or 0) > now]


def create_pending(username, email, pwhash, via="email", ttl=86400):
    """登记一条待验证注册，返回记录（含 token）。"""
    token = secrets.token_urlsafe(32)
    rec = {
        "token": token,
        "username": username.strip(),
        "email": (email or "").strip().lower(),
        "pwhash": pwhash,
        "via": via,
        "created": int(time.time()),
        "expires": int(time.time()) + max(600, int(ttl or 86400)),
    }
    with _lock:
        d = _load_pending()
        _cleanup_pending(d)
        # 同一邮箱/用户名只保留最新一条
        d["pending"] = [p for p in d["pending"]
                        if p.get("email") != rec["email"]
                        and str(p.get("username", "")).lower() != rec["username"].lower()]
        d["pending"].append(rec)
        _save_pending(d)
    return dict(rec)


def get_pending(token):
    with _lock:
        d = _load_pending()
        _cleanup_pending(d)
        _save_pending(d)
    for p in d["pending"]:
        if p.get("token") == token:
            return dict(p)
    return None


def list_pending():
    with _lock:
        d = _load_pending()
        _cleanup_pending(d)
        _save_pending(d)
    return sorted((dict(p) for p in d["pending"]),
                  key=lambda p: -int(p.get("created") or 0))


def _remove_pending(token):
    with _lock:
        d = _load_pending()
        before = len(d["pending"])
        d["pending"] = [p for p in d["pending"] if p.get("token") != token]
        if len(d["pending"]) != before:
            _save_pending(d)
            return True
    return False


def approve_pending(token):
    """通过待审核注册并创建正式用户；返回用户记录或 None。"""
    rec = get_pending(token)
    if not rec:
        return None
    if exists(username=rec.get("username", ""), email=rec.get("email", "")):
        _remove_pending(token)
        return None
    user = create(rec["username"], rec.get("email", ""), "", rec.get("pwhash", ""))
    _remove_pending(token)
    return user


def reject_pending(token):
    return _remove_pending(token)


# ---------------- 已登录用户绑定 / 更换邮箱 ----------------

def _load_email_bind():
    os.makedirs(DATA, exist_ok=True)
    if not os.path.exists(EMAIL_BIND_PATH):
        return {"items": []}
    try:
        with open(EMAIL_BIND_PATH, "r", encoding="utf-8") as f:
            d = json.load(f)
    except Exception:
        return {"items": []}
    d.setdefault("items", [])
    return d


def _save_email_bind(d):
    os.makedirs(DATA, exist_ok=True)
    tmp = EMAIL_BIND_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=2)
    os.replace(tmp, EMAIL_BIND_PATH)


def _cleanup_email_bind(d):
    now = int(time.time())
    d["items"] = [p for p in d.get("items", []) if int(p.get("expires") or 0) > now]


def create_email_bind(uid, email, ttl=86400):
    """登记一条邮箱绑定请求，返回记录（含 token）。"""
    token = secrets.token_urlsafe(32)
    now = int(time.time())
    rec = {
        "token": token,
        "uid": uid,
        "email": (email or "").strip().lower(),
        "created": now,
        "expires": now + max(600, int(ttl or 86400)),
    }
    with _lock:
        d = _load_email_bind()
        _cleanup_email_bind(d)
        # 同一用户只保留最新一条
        d["items"] = [p for p in d["items"] if p.get("uid") != uid]
        d["items"].append(rec)
        _save_email_bind(d)
    return dict(rec)


def get_email_bind(token):
    if not token:
        return None
    with _lock:
        d = _load_email_bind()
        _cleanup_email_bind(d)
        _save_email_bind(d)
    for p in d["items"]:
        if p.get("token") == token:
            return dict(p)
    return None


def remove_email_bind(token):
    with _lock:
        d = _load_email_bind()
        before = len(d["items"])
        d["items"] = [p for p in d["items"] if p.get("token") != token]
        if len(d["items"]) != before:
            _save_email_bind(d)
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
