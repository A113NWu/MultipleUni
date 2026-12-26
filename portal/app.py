#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""MultipleUni 门户：首页、账号、群聊、原生网盘、联邦转发、管理员后台。"""

import base64
import hashlib
import hmac
import http.client
import json
import mimetypes
import os
import re
import secrets
import sys
import threading
import time
from html import escape as _escape
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, quote, unquote, urlsplit

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import config as C  # noqa: E402
import activities as A  # noqa: E402
import afdian  # noqa: E402
import aize as Z  # noqa: E402
import blog as B  # noqa: E402
import content_en as CE  # noqa: E402
import chatroom as R  # noqa: E402
import cloud as CL  # noqa: E402
import dm as DM  # noqa: E402
import federation as FED  # noqa: E402
import hobbies as H  # noqa: E402
import i18n as L  # noqa: E402
import minecraft as MC  # noqa: E402
import contest as K  # noqa: E402
import mailer as M  # noqa: E402
import notify as NT  # noqa: E402
import oauth as OA  # noqa: E402
import ops as OPS  # noqa: E402
import power  # noqa: E402
import qr as QR  # noqa: E402
import sms as SMS  # noqa: E402
import social as S  # noqa: E402
import ui  # noqa: E402
import users as U  # noqa: E402

LISTEN_HOST = os.environ.get("PORTAL_HOST", "0.0.0.0")
LISTEN_PORT = int(os.environ.get("PORTAL_PORT", "8081"))
COOKIE = "portal_sess"
VOTER_COOKIE = "portal_voter"
MUSIC_DIR = os.path.join(C.ROOT, "data", "files", "New Music")
AUDIO_EXT = {".mp3", ".flac", ".wav", ".m4a", ".aac", ".ogg", ".opus", ".wma"}
CLOUD_PREFIX = "/files"
ONLINE_TTL = 300
_online_users = {}
_online_lock = threading.Lock()
ASSET_MIME = {".gif": "image/gif", ".webp": "image/webp", ".png": "image/png",
              ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".svg": "image/svg+xml"}
# 前后端分离：稳定的 /api/v1 别名，方便外部前端与第三方工具调用
API_V1_ALIASES = {
    "/api/v1/me": "/api/me",
    "/api/v1/sidebar": "/api/sidebar",
    "/api/v1/settings": "/api/settings",
    "/api/v1/settings/profile": "/api/settings/profile",
    "/api/v1/settings/password": "/api/settings/password",
    "/api/v1/settings/layout": "/api/settings/layout",
    "/api/v1/settings/loading-fx": "/api/settings/loading-fx",
    "/api/v1/settings/groups": "/api/settings/groups",
    "/api/v1/settings/blocked": "/api/settings/blocked",
    "/api/v1/settings/avatar": "/api/settings/avatar",
    "/api/v1/settings/banner": "/api/settings/banner",
    "/api/v1/settings/email": "/api/settings/email",
    "/api/v1/settings/tokens/create": "/api/settings/tokens/create",
    "/api/v1/settings/tokens/revoke": "/api/settings/tokens/revoke",
    "/api/v1/social/feed": "/social-api/feed",
    "/api/v1/social/post": "/social-api/post",
    "/api/v1/social/like": "/social-api/like",
    "/api/v1/social/comment": "/social-api/comment",
    "/api/v1/social/follow": "/social-api/follow",
    "/api/v1/social/upload": "/social-api/upload",
    "/api/v1/blog/list": "/blog-api/list",
    "/api/v1/blog/get": "/blog-api/get",
    "/api/v1/blog/save": "/blog-api/save",
    "/api/v1/blog/like": "/blog-api/like",
    "/api/v1/blog/favorite": "/blog-api/favorite",
    "/api/v1/blog/comment": "/blog-api/comment",
    "/api/v1/blog/upload": "/blog-api/upload",
    "/api/v1/activities": "/activities-api/list",
    "/api/v1/chat/messages": "/chat-api/messages",
    "/api/v1/chat/send": "/chat-api/send",
    "/api/v1/chat/upload": "/chat-api/upload",
    "/api/v1/notifications": "/notify-api/list",
    "/api/v1/dm/threads": "/dm-api/threads",
    "/api/v1/dm/thread": "/dm-api/thread",
    "/api/v1/dm/send": "/dm-api/send",
    "/api/v1/cloud/list": "/cloud-api/list",
    "/api/v1/cloud/upload": "/cloud-api/upload",
    "/api/v1/cloud/mkdir": "/cloud-api/mkdir",
    "/api/v1/cloud/delete": "/cloud-api/delete",
    "/api/v1/cloud/rename": "/cloud-api/rename",
    "/api/v1/mc/status": "/MC-Server-api/status",
    "/api/v1/federation/status": "/federation-api/status",
    "/api/v1/feedback/request": "/ops-api/request",
    "/api/v1/feedback/status": "/ops-api/status",
}


def asset_dirs():
    return [os.path.join(os.path.dirname(os.path.abspath(__file__)), "Assets"),
            os.path.join(C.DATA, "Assets")]


def asset_files():
    names = []
    for d in asset_dirs():
        if not os.path.isdir(d):
            continue
        try:
            for name in sorted(os.listdir(d)):
                if os.path.splitext(name)[1].lower() in ASSET_MIME and name not in names:
                    names.append(name)
        except OSError:
            continue
    return names


def asset_path(name):
    if not name or "/" in name or "\\" in name or name.startswith("."):
        return None
    if os.path.splitext(name)[1].lower() not in ASSET_MIME:
        return None
    for d in asset_dirs():
        p = os.path.join(d, name)
        if os.path.isfile(p):
            return p
    return None


def _fmt_bytes(n):
    n = float(n or 0)
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return (f"{n:.0f} {unit}" if unit in ("B", "KB") else f"{n:.1f} {unit}")
        n /= 1024
    return f"{n:.1f} GB"


def _touch_online(uid):
    if uid is None:
        return
    now = time.time()
    with _online_lock:
        _online_users[uid] = now
        expired = [key for key, seen in _online_users.items() if now - seen > ONLINE_TTL]
        for key in expired:
            _online_users.pop(key, None)


def _online_count():
    now = time.time()
    with _online_lock:
        return sum(1 for seen in _online_users.values() if now - seen <= ONLINE_TTL)


def _home_side_data(user):
    viewer = f"u{user['id']}" if user else None
    blogs = B.list_posts(limit=200, viewer=viewer)
    hot_blog = None
    if blogs:
        hot_blog = max(blogs, key=lambda p: int(p.get("views") or 0)
                       + int(p.get("like_count") or 0) * 8
                       + int(p.get("comment_count") or 0) * 5
                       + int(p.get("favorite_count") or 0) * 6)
        if L.is_en():
            CE.localize_blog_cards([hot_blog])
    return {
        "online": _online_count(),
        "topics": H.learn().get("top", [])[:5],
        "server": MC.status(),
        "notifications": NT.list_for(user.get("id"), 20),
        "blog": hot_blog,
    }


def _enrich_feed(feed):
    """补齐动态与评论的头像与身份标识。"""
    for p in feed:
        rec = U.get(p.get("uid")) if p.get("uid") is not None else None
        p["avatar"] = (rec or {}).get("avatar", "")
        p["is_ai"] = bool((rec or {}).get("system"))
        p["is_admin"] = bool((rec or {}).get("is_admin"))
        for c in p.get("comments", []):
            crec = U.get(c.get("uid")) if c.get("uid") is not None else None
            c["avatar"] = (crec or {}).get("avatar", "")
            c["is_ai"] = bool((crec or {}).get("system"))
            c["is_admin"] = bool((crec or {}).get("is_admin"))
    if L.is_en():
        CE.localize_feed(feed)
    return feed


_en_job = {"running": False, "last": None}


def _run_en_sync(force=False):
    """后台把全站内容翻成英文；同一时间只跑一个任务。"""
    if _en_job["running"]:
        return False
    _en_job["running"] = True

    def work():
        try:
            _en_job["last"] = CE.sync(force=force)
        except Exception as exc:
            _en_job["last"] = {"error": str(exc)}
        finally:
            _en_job["running"] = False

    threading.Thread(target=work, daemon=True, name="EnSync").start()
    return True


_fb_token = {"v": "", "t": 0.0}
_fb_lock = threading.Lock()
_fb_user_tokens = {}
_fb_user_lock = threading.Lock()
_fb_synced = set()


# ---------------- 小工具 ----------------

def _read_body(handler):
    """读取请求体，兼容 Content-Length 与 chunked 分块传输，并缓存结果。"""
    cached = getattr(handler, "_raw_body", None)
    if cached is not None:
        return cached
    transfer = (handler.headers.get("Transfer-Encoding") or "").lower()
    if "chunked" in transfer:
        chunks = []
        while True:
            line = handler.rfile.readline(65536).strip()
            if not line:
                continue
            try:
                size = int(line.split(b";")[0], 16)
            except ValueError:
                break
            if size == 0:
                while True:
                    tail = handler.rfile.readline(65536)
                    if tail in (b"\r\n", b"\n", b""):
                        break
                break
            chunks.append(handler.rfile.read(size))
            handler.rfile.read(2)
        raw = b"".join(chunks)
    else:
        length = int(handler.headers.get("Content-Length", "0") or 0)
        raw = handler.rfile.read(length) if length > 0 else b""
    handler._raw_body = raw
    return raw


def _qs(handler):
    raw = _read_body(handler).decode("utf-8", "replace")
    return {k: v[-1] for k, v in parse_qs(raw, keep_blank_values=True).items()}


def _json_body(handler):
    raw = _read_body(handler)
    try:
        return json.loads(raw or b"{}")
    except Exception:
        return {}


def _wants_json(handler):
    return "application/json" in (handler.headers.get("Content-Type") or "")


def _apply_lang(handler, parsed):
    """按 ?lang= 或 mu_lang Cookie 设定本次请求的界面语言。"""
    q = parse_qs(parsed.query)
    want = (q.get("lang", [""])[0] or "").strip().lower()
    if want in L.SUPPORTED:
        L.set_lang(want)
        return
    try:
        ck = SimpleCookie(handler.headers.get("Cookie") or "")
        jar = ck.get("mu_lang")
        L.set_lang(jar.value if jar else "zh")
    except Exception:
        L.set_lang("zh")


def list_music():
    if not os.path.isdir(MUSIC_DIR):
        return []
    out = []
    for name in os.listdir(MUSIC_DIR):
        p = os.path.join(MUSIC_DIR, name)
        if not os.path.isfile(p) or os.path.splitext(name)[1].lower() not in AUDIO_EXT:
            continue
        st = os.stat(p)
        out.append({"name": name, "url": "/music-file/" + quote(name),
                    "size": st.st_size, "mtime": int(st.st_mtime)})
    out.sort(key=lambda x: x["mtime"], reverse=True)
    return out


def music_path(name):
    base = os.path.realpath(MUSIC_DIR)
    p = os.path.realpath(os.path.join(base, name))
    if not p.startswith(base + os.sep) or not os.path.isfile(p):
        return None
    return p


# ---------------- FileBrowser 代登录 ----------------

def fb_login(base):
    try:
        with open(os.path.join(C.ROOT, "data", ".admin-password"), "r", encoding="utf-8") as f:
            pw = f.read().strip()
    except Exception:
        return ""
    if not pw:
        return ""
    u = urlsplit(base)
    try:
        conn = http.client.HTTPConnection(u.hostname, u.port or 80, timeout=10)
        body = json.dumps({"username": "admin", "password": pw}).encode()
        conn.request("POST", CLOUD_PREFIX + "/api/login", body=body,
                     headers={"Content-Type": "application/json"})
        resp = conn.getresponse()
        data = resp.read().decode("utf-8", "replace").strip()
        conn.close()
        if resp.status == 200 and data:
            if data.startswith("{"):
                try:
                    return json.loads(data).get("token", "")
                except Exception:
                    return ""
            return data
    except Exception:
        pass
    return ""


def fb_token(base, force=False):
    with _fb_lock:
        if not force and _fb_token["v"] and time.time() - _fb_token["t"] < 3600:
            return _fb_token["v"]
    tok = fb_login(base)
    with _fb_lock:
        _fb_token["v"] = tok
        _fb_token["t"] = time.time()
    return tok


# ---------------- FileBrowser 每用户空间 ----------------

def _fb_admin_password():
    try:
        with open(os.path.join(C.ROOT, "data", ".admin-password"), "r", encoding="utf-8") as f:
            return f.read().strip()
    except Exception:
        return ""


def fb_user_password(cfg, user):
    secret = str(cfg.get("secret") or "portal").encode("utf-8")
    msg = f"filebrowser:{user.get('id')}:{user.get('username', '')}".encode("utf-8")
    return base64.urlsafe_b64encode(hmac.new(secret, msg, hashlib.sha256).digest()).decode().rstrip("=")[:24]


def fb_username(user):
    name = str(user.get("username") or "").strip()
    if not name or name.lower() == "admin":
        return f"u{int(user.get('id') or 0)}"
    return name[:32]


def fb_scope(user):
    return f"/users/u{int(user.get('id') or 0)}"


def _fb_request(base, method, path, token="", payload=None):
    u = urlsplit(base)
    body = json.dumps(payload).encode() if payload is not None else None
    headers = {}
    if token:
        headers["X-Auth"] = token
    if body is not None:
        headers["Content-Type"] = "application/json"
    conn = http.client.HTTPConnection(u.hostname, u.port or 80, timeout=20)
    try:
        conn.request(method, CLOUD_PREFIX + path, body=body, headers=headers)
        resp = conn.getresponse()
        data = resp.read()
        return resp.status, data
    finally:
        conn.close()


def fb_login_as(base, username, password):
    try:
        status, data = _fb_request(base, "POST", "/api/login",
                                   payload={"username": username, "password": password})
        if status == 200 and data:
            text = data.decode("utf-8", "replace").strip()
            if text.startswith("{"):
                return json.loads(text).get("token", "")
            return text
    except Exception:
        pass
    return ""


def fb_user_token(base, username, password, force=False):
    with _fb_user_lock:
        cached = _fb_user_tokens.get(username)
        if not force and cached and time.time() - cached[1] < 3000:
            return cached[0]
    tok = fb_login_as(base, username, password)
    if tok:
        with _fb_user_lock:
            _fb_user_tokens[username] = (tok, time.time())
    return tok


def ensure_fb_user(base, cfg, user, force=False):
    """确保门户用户在 FileBrowser 里有独立账号和 /users/u<id> 空间。"""
    uid = int(user.get("id") or 0)
    username = fb_username(user)
    if uid <= 0 or not username:
        return False
    key = (uid, username)
    with _fb_user_lock:
        if not force and key in _fb_synced:
            return True
    admin_pw = _fb_admin_password()
    admin_tok = fb_token(base)
    if not admin_tok:
        return False
    try:
        status, data = _fb_request(base, "GET", "/api/users", admin_tok)
        if status != 200:
            return False
        users = json.loads(data.decode("utf-8", "replace") or "[]")
    except Exception:
        return False
    existing = next((x for x in users if str(x.get("username")) == username), None)
    if existing and existing.get("perm", {}).get("admin") and username.lower() != "admin":
        return False
    password = fb_user_password(cfg, user)
    scope = fb_scope(user)
    perm = {"admin": False, "execute": True, "create": True, "rename": True,
            "modify": True, "delete": True, "share": True, "download": True}
    try:
        if existing is None:
            payload = {
                "what": "user", "which": [], "current_password": admin_pw,
                "data": {"username": username, "password": password, "scope": scope,
                         "locale": "zh-cn", "lockPassword": True,
                         "viewMode": "list", "singleClick": False,
                         "redirectAfterCopyMove": False, "perm": perm,
                         "commands": [], "sorting": {"by": "name", "asc": False},
                         "rules": [], "hideDotfiles": False,
                         "dateFormat": False, "aceEditorTheme": ""},
            }
            status, _ = _fb_request(base, "POST", "/api/users", admin_tok, payload)
            ok = status in (200, 201)
        else:
            data_obj = dict(existing)
            data_obj.update({"password": password, "scope": scope, "perm": perm,
                             "lockPassword": True})
            payload = {
                "what": "user", "which": ["password", "scope", "perm", "lockPassword"],
                "current_password": admin_pw, "data": data_obj,
            }
            status, _ = _fb_request(base, "PUT", f"/api/users/{existing.get('id')}",
                                    admin_tok, payload)
            ok = status == 200
    except Exception:
        return False
    if ok:
        with _fb_user_lock:
            _fb_synced.add(key)
    return ok


def fb_token_for(base, user, cfg, force=False):
    if not user:
        return ""
    if user.get("is_admin"):
        return fb_token(base, force)
    if not ensure_fb_user(base, cfg, user, force):
        return ""
    return fb_user_token(base, fb_username(user), fb_user_password(cfg, user), force)


def delete_fb_user(base, user):
    """删除对应的 FileBrowser 账号；文件目录保留，避免误删数据。"""
    admin_pw = _fb_admin_password()
    admin_tok = fb_token(base)
    if not admin_tok:
        return False
    try:
        status, data = _fb_request(base, "GET", "/api/users", admin_tok)
        if status != 200:
            return False
        users = json.loads(data.decode("utf-8", "replace") or "[]")
        target = next((x for x in users if str(x.get("username")) == fb_username(user)), None)
        if not target or target.get("perm", {}).get("admin"):
            return False
        status, _ = _fb_request(base, "DELETE", f"/api/users/{target.get('id')}", admin_tok,
                                {"current_password": admin_pw})
        if status == 200:
            with _fb_user_lock:
                _fb_synced.discard((int(user.get("id") or 0), fb_username(user)))
                _fb_user_tokens.pop(fb_username(user), None)
            return True
    except Exception:
        pass
    return False


def sync_fb_users(cfg):
    base = cfg.get("upstream", {}).get("cloud", "")
    if not base:
        return
    time.sleep(3)
    for u in U.all_users():
        if u.get("id") and not u.get("is_admin"):
            try:
                ensure_fb_user(base, cfg, u)
            except Exception:
                pass


def contest_state(cfg):
    """返回 (是否已开始, 是否已结束, 开始时间戳, 截止时间戳)。"""
    now = time.time()

    def parse(v):
        try:
            return time.mktime(time.strptime(str(v), "%Y-%m-%dT%H:%M"))
        except Exception:
            return None

    start = parse(cfg.get("contest_start", ""))
    deadline = parse(cfg.get("contest_deadline", ""))
    started = start is None or now >= start
    ended = bool(cfg.get("contest_ended")) or (deadline is not None and now >= deadline)
    return started, ended, start, deadline


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "MultipleUni/2.0"

    # ---------- 输出 ----------
    def _close_after(self):
        """经反代/隧道转发时，POST 连接可能被复用导致请求体粘连；写完即关闭。"""
        if self.command not in ("GET", "HEAD"):
            self.close_connection = True
            self.send_header("Connection", "close")

    def _api_path(self, path=None):
        p = path if path is not None else urlsplit(self.path).path
        return p.startswith("/api/") or "-api/" in p or p in ("/mcp", "/mcp/")

    def _cors_headers(self):
        try:
            cfg = C.load_config()
        except Exception:
            cfg = {}
        allowed = ((cfg.get("api") or {}).get("allowed_origins") or ["*"])
        origin = (self.headers.get("Origin") or "").strip()
        if "*" in allowed:
            allow = "*"
        elif origin and origin in allowed:
            allow = origin
        else:
            return {}
        return {
            "Access-Control-Allow-Origin": allow,
            "Access-Control-Allow-Methods": "GET,POST,PUT,PATCH,DELETE,OPTIONS",
            "Access-Control-Allow-Headers": (
                "Authorization,Content-Type,X-API-Token,X-Filename,X-MU-Client"),
            "Access-Control-Max-Age": "600",
        }

    def do_OPTIONS(self):
        self.send_response(204)
        for k, v in self._cors_headers().items():
            self.send_header(k, v)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def _send(self, status, body: str, ctype="text/html; charset=utf-8", extra=None, cookie=None):
        if L.is_en() and ctype.startswith(("text/html", "text/plain")):
            body = L.localize(body)
        data = body.encode("utf-8")
        headers = dict(self._cors_headers() if self._api_path() else {})
        headers.update(extra or {})
        cache_ctl = headers.pop("Cache-Control", "no-store")
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", cache_ctl)
        if cookie:
            self.send_header("Set-Cookie", cookie)
        for k, v in headers.items():
            self.send_header(k, v)
        self._close_after()
        self.end_headers()
        if self.command != "HEAD":
            try:
                self.wfile.write(data)
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                self.close_connection = True

    def _send_bytes(self, status, data: bytes, ctype: str, extra=None):
        headers = dict(self._cors_headers() if self._api_path() else {})
        headers.update(extra or {})
        cache_ctl = headers.pop("Cache-Control", "no-store")
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", cache_ctl)
        for k, v in headers.items():
            self.send_header(k, v)
        self._close_after()
        self.end_headers()
        if self.command != "HEAD":
            try:
                self.wfile.write(data)
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                self.close_connection = True

    def _redirect(self, location, cookie=None):
        try:
            if isinstance(location, str) and (location == "/admin" or location.startswith("/admin?")):
                if "embed=1" not in location:
                    ref = self.headers.get("Referer") or ""
                    if "embed=1" in ref:
                        location += ("&" if "?" in location else "?") + "embed=1"
        except Exception:
            pass
        self._send(302, "", extra={"Location": location}, cookie=cookie)

    def _json(self, status, payload):
        if L.is_en():
            payload = L.localize_value(payload)
        self._send(status, json.dumps(payload, ensure_ascii=False),
                   "application/json; charset=utf-8")

    def _serve_audio(self, fp):
        size = os.path.getsize(fp)
        ctype = mimetypes.guess_type(fp)[0] or "audio/mpeg"
        start, end, status = 0, size - 1, 200
        rng = self.headers.get("Range", "")
        if rng.startswith("bytes="):
            try:
                s, _, e = rng[6:].partition("-")
                start = int(s) if s else 0
                if e:
                    end = int(e)
                if start >= size:
                    self.send_response(416)
                    self.send_header("Content-Range", f"bytes */{size}")
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return
                end = min(end, size - 1)
                status = 206
            except ValueError:
                start, end, status = 0, size - 1, 200
        length = end - start + 1
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(length))
        if status == 206:
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if self.command == "HEAD":
            return
        try:
            with open(fp, "rb") as f:
                f.seek(start)
                remain = length
                while remain > 0:
                    chunk = f.read(min(65536, remain))
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    remain -= len(chunk)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            # 浏览器拖动进度条/切歌时会主动断开 Range 请求，属于正常现象
            self.close_connection = True

    # ---------- 会话 ----------
    def _session_id(self):
        cookie = SimpleCookie()
        try:
            cookie.load(self.headers.get("Cookie", ""))
        except Exception:
            return ""
        m = cookie.get(COOKIE)
        if not m:
            return ""
        return C.parse_session(m.value, C.load_config().get("secret", "")) or ""

    def _cookie_value(self, name):
        cookie = SimpleCookie()
        try:
            cookie.load(self.headers.get("Cookie", ""))
        except Exception:
            return ""
        m = cookie.get(name)
        return m.value if m else ""

    def _oauth_redirect_uri(self, cfg, provider):
        return self._base_url(cfg) + f"/oauth/{provider}/callback"

    def _oauth_start(self, cfg, provider, user):
        if not OA.enabled(cfg, provider):
            return self._send(404, "该登录方式未开启", "text/plain; charset=utf-8")
        secret = cfg.get("secret", "")
        uid = user.get("id") if user else None
        state = OA.make_state(secret, provider, uid)
        cookie = f"mu_oauth_state={state}; Path=/; Max-Age=600; HttpOnly; SameSite=Lax"
        return self._redirect(
            OA.authorize_url(cfg, provider, self._oauth_redirect_uri(cfg, provider), state),
            cookie=cookie)

    def _oauth_callback(self, cfg, provider, parsed, user):
        if not OA.enabled(cfg, provider):
            return self._send(404, "该登录方式未开启", "text/plain; charset=utf-8")
        q = parse_qs(parsed.query)
        code = (q.get("code", [""])[0] or "").strip()
        state = (q.get("state", [""])[0] or "").strip()

        def fail(msg):
            return self._send(400, ui.oauth_result_page(False, msg),
                              "text/html; charset=utf-8")

        if not code:
            return fail((q.get("error_description", [""])[0]) or "授权被取消或未返回授权码")
        cookie_state = self._cookie_value("mu_oauth_state")
        if not state or not cookie_state or state != cookie_state:
            return fail("登录状态校验失败，请重新发起登录")
        data = OA.parse_state(cfg.get("secret", ""), state)
        if not data or data.get("p") != provider:
            return fail("登录请求已过期，请回到登录页重试")
        profile = OA.exchange(cfg, provider, code, self._oauth_redirect_uri(cfg, provider))
        if not profile:
            return fail("获取第三方账号信息失败，请稍后重试")
        target_uid = user.get("id") if user else data.get("u")
        clear = "mu_oauth_state=; Path=/; Max-Age=0; HttpOnly; SameSite=Lax"
        if target_uid is not None:
            if not U.bind_oauth(target_uid, provider, profile["external_id"],
                                profile.get("name", ""), profile.get("avatar", "")):
                return self._send(400, ui.oauth_result_page(
                    False, "该第三方账号已绑定到其他账号，请先解绑后再试"),
                    "text/html; charset=utf-8", cookie=clear)
            return self._redirect("/settings?ok=" + quote("第三方账号已绑定"), cookie=clear)
        rec = U.find_oauth(provider, profile["external_id"])
        if not rec:
            rec = U.create_oauth(provider, profile["external_id"],
                                 profile.get("name", ""), profile.get("avatar", ""))
        ck = self._login_cookie(f"u{rec['id']}") + "; " + clear
        return self._redirect("/", cookie=ck)

    def _track_client(self, rec):
        """记录已安装客户端（Android/Windows/Desktop）最近使用时间，用于决定是否发邮件通知。"""
        try:
            if not rec or rec.get("id") is None:
                return
            plat = (self.headers.get("X-MU-Client") or "").strip().lower()
            if plat not in U.CLIENT_PLATFORMS:
                ck = self._cookie_value("mu_client").strip().lower()
                if ck in U.CLIENT_PLATFORMS:
                    plat = ck
            if plat not in U.CLIENT_PLATFORMS:
                q = parse_qs(urlsplit(self.path).query)
                val = (q.get("client", [""])[0] or "").strip().lower()
                if val in U.CLIENT_PLATFORMS:
                    plat = val
            if plat in U.CLIENT_PLATFORMS:
                U.mark_client_seen(rec.get("id"), plat)
        except Exception:
            pass

    def _current_user(self, cfg):
        sess = self._session_id()
        rec = None
        if sess == "admin":
            rec = U.ensure_admin(cfg)
            rec.update({"username": cfg.get("admin_user", rec.get("username", "A113N")),
                        "is_admin": True})
        elif sess.startswith("u"):
            try:
                uid = int(sess[1:])
            except ValueError:
                uid = None
            if uid is not None:
                rec = U.get(uid)
                if rec:
                    rec["is_admin"] = bool(rec.get("is_admin"))
        if rec is None:
            # 外部前端 / AI / MCP 使用 Bearer Token 认证
            auth = (self.headers.get("Authorization") or "").strip()
            token = auth[7:].strip() if auth.lower().startswith("bearer ") else ""
            if not token:
                token = (self.headers.get("X-API-Token") or "").strip()
            if token:
                rec = U.user_by_token(token)
                if rec:
                    rec["is_admin"] = bool(rec.get("is_admin"))
        if rec:
            _touch_online(rec.get("id"))
            self._track_client(rec)
        return rec

    def _voter(self):
        cookie = SimpleCookie()
        try:
            cookie.load(self.headers.get("Cookie", ""))
        except Exception:
            pass
        m = cookie.get(VOTER_COOKIE)
        if m and m.value:
            return "anon-" + m.value, None
        val = secrets.token_hex(10)
        ck = f"{VOTER_COOKIE}={val}; Path=/; Max-Age=31536000; HttpOnly; SameSite=Lax"
        return "anon-" + val, ck

    def _login_cookie(self, sess):
        token = C.issue_session(sess, C.load_config().get("secret", ""))
        return f"{COOKIE}={token}; Path=/; Max-Age=604800; HttpOnly; SameSite=Lax"

    def _base_url(self, cfg):
        """本节点对外地址：优先 federation.public_url，否则从请求推断。"""
        conf = str((cfg.get("federation") or {}).get("public_url") or "").strip()
        if conf:
            return conf.rstrip("/")
        proto = self.headers.get("X-Forwarded-Proto") or "http"
        host = self.headers.get("Host") or f"127.0.0.1:{LISTEN_PORT}"
        return f"{proto}://{host}".rstrip("/")

    def _send_file(self, fp, ctype, filename, inline=False):
        size = os.path.getsize(fp)
        self.send_response(200)
        self.send_header("Content-Type", ctype or "application/octet-stream")
        self.send_header("Content-Length", str(size))
        disp = "inline" if inline else "attachment"
        self.send_header("Content-Disposition",
                         f"{disp}; filename*=UTF-8''{quote(os.path.basename(filename))}")
        self.send_header("Cache-Control", "private, max-age=60")
        self.end_headers()
        with open(fp, "rb") as f:
            while True:
                chunk = f.read(64 * 1024)
                if not chunk:
                    break
                try:
                    self.wfile.write(chunk)
                except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                    self.close_connection = True
                    return

    @staticmethod
    def _chat_ok(cfg):
        return bool(cfg.get("modules", {}).get("chat", {}).get("enabled", True))

    @staticmethod
    def _cloud_ok(cfg, user):
        mod = cfg.get("modules", {}).get("cloud", {})
        return bool(mod.get("enabled", True)) and (bool(mod.get("public")) or bool(user))

    @staticmethod
    def _contest_ok(cfg):
        return bool(cfg.get("modules", {}).get("contest", {}).get("enabled", True))

    @staticmethod
    def _social_ok(cfg, user):
        mod = cfg.get("modules", {}).get("social", {})
        return bool(mod.get("enabled", True)) and (bool(mod.get("public")) or bool(user))

    @staticmethod
    def _blog_ok(cfg, user):
        mod = cfg.get("modules", {}).get("blog", {})
        return bool(mod.get("enabled", True)) and (bool(mod.get("public")) or bool(user))

    def _activity_response(self, cfg, user, item, mobile=False):
        if L.is_en():
            CE.localize_activity(item)
        aid = int(item["id"])
        if item.get("kind") == "photo":
            voter = ("u%d" % user["id"]) if user else self._voter()[0]
            started, ended = A.state(item)
            entries = K.entries(voter, aid)
            for e in entries:
                rec = U.get(e.get("uid")) if e.get("uid") is not None else None
                e["avatar"] = (rec or {}).get("avatar", "")
            win = K.winner(aid, ended)
            rules_src = item.get("rules") or (
                CE.text("contest_rules", C.load_rules()) if L.is_en() else C.load_rules())
            rules_html = C.render_markdown(rules_src)
            page = ui.contest_page(
                cfg, user, entries, item.get("start", ""), item.get("deadline", ""),
                started, ended, win, rules_html, K.my_vote_id(voter, aid),
                aid=aid, title=item.get("title", "铁路摄影大赛"),
                subtitle=item.get("subtitle") or "", mobile=mobile)
        else:
            page = ui.article_activity_page(cfg, user, item, mobile=mobile)
        return self._send(200, page)

    # ---------- GET ----------
    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        cfg = C.load_config()
        user = self._current_user(cfg)
        parsed = urlsplit(self.path)
        path = parsed.path
        path = API_V1_ALIASES.get(path, path)
        _apply_lang(self, parsed)
        if path not in ("/health", "/power-api/status"):
            power.touch()

        if path.startswith("/lang/"):
            code = L.set_lang(path[len("/lang/"):].strip("/"))
            ref = self.headers.get("Referer") or ""
            back = urlsplit(ref).path or "/"
            if not back.startswith("/"):
                back = "/"
            return self._redirect(back, cookie=f"mu_lang={code}; Path=/; Max-Age=31536000; SameSite=Lax")

        if path == "/health":
            return self._send(200, "ok", "text/plain; charset=utf-8")
        if path == "/portal.css":
            _css_fp = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                   "frontend", "assets", "portal.css")
            if os.path.isfile(_css_fp):
                with open(_css_fp, "rb") as f:
                    return self._send_bytes(200, f.read(), "text/css; charset=utf-8")
            return self._send(404, "/* css not found */", "text/css; charset=utf-8")
        if path.startswith("/icons/"):
            icon_name = unquote(path[len("/icons/"):])
            if ("/" in icon_name or "\\" in icon_name or icon_name.startswith(".")
                    or not icon_name.lower().endswith(".svg")):
                return self._json(404, {"error": "not found"})
            fp = os.path.join(os.path.dirname(os.path.abspath(__file__)), "icons", icon_name)
            if not os.path.isfile(fp):
                return self._json(404, {"error": "not found"})
            with open(fp, "rb") as f:
                data = f.read()
            return self._send_bytes(200, data, "image/svg+xml")
        if path.startswith("/fonts/"):
            fname = unquote(path[len("/fonts/"):])
            if ("/" in fname or "\\" in fname or fname.startswith(".")
                    or not fname.lower().endswith((".ttf", ".otf", ".woff2", ".woff"))):
                return self._json(404, {"error": "not found"})
            fp = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts", fname)
            if not os.path.isfile(fp):
                return self._json(404, {"error": "not found"})
            mime = {".ttf": "font/ttf", ".otf": "font/otf",
                    ".woff2": "font/woff2", ".woff": "font/woff"}[os.path.splitext(fname)[1].lower()]
            with open(fp, "rb") as f:
                data = f.read()
            return self._send_bytes(200, data, mime)
        if path == "/favicon.ico":
            logo_name = cfg.get("site_logo") or ""
            fp = C.brand_path(logo_name) if logo_name else None
            if fp:
                with open(fp, "rb") as f:
                    data = f.read()
                return self._send_bytes(200, data, C.brand_mime(fp))
            self.send_response(204)
            self.end_headers()
            return
        if path.startswith("/brand/"):
            fp = C.brand_path(unquote(path[len("/brand/"):]))
            if not fp:
                return self._json(404, {"error": "not found"})
            with open(fp, "rb") as f:
                data = f.read()
            return self._send_bytes(200, data, C.brand_mime(fp))
        if path == "/manifest.webmanifest":
            logo_name = cfg.get("site_logo") or ""
            logo_fp = C.brand_path(logo_name) if logo_name else None
            icons = ([{"src": f"/brand/{quote(logo_name)}", "sizes": "any",
                       "type": C.brand_mime(logo_fp)}]
                     if logo_fp else
                     [{"src": "/app-icon.svg", "sizes": "any", "type": "image/svg+xml"}])
            manifest = {
                "name": cfg.get("site_title", "个人空间"),
                "short_name": cfg.get("owner_name", "空间"),
                "start_url": "/m", "scope": "/", "display": "standalone",
                "background_color": "#0e0e10", "theme_color": "#0e0e10",
                "icons": icons,
            }
            return self._send(200, json.dumps(manifest, ensure_ascii=False),
                              "application/manifest+json; charset=utf-8")
        if path == "/app-icon.svg":
            svg = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 192 192">'
                   '<rect width="192" height="192" rx="42" fill="#0e0e10"/>'
                   '<rect x="30" y="30" width="132" height="132" rx="34" fill="#a9b4ff"/>'
                   '<text x="96" y="126" font-size="86" font-family="Arial,sans-serif" '
                   'font-weight="800" text-anchor="middle" fill="#141420">M</text></svg>')
            return self._send(200, svg, "image/svg+xml; charset=utf-8")

        # 原生客户端：当前账号信息
        if path == "/api/me":
            if not user:
                return self._json(401, {"error": "auth"})
            sp = U.sponsor_state(user)
            return self._json(200, {
                "user": {
                    "id": user.get("id"),
                    "name": user.get("username", ""),
                    "avatar": user.get("avatar") or "",
                    "signature": user.get("signature") or "",
                    "is_admin": bool(user.get("is_admin")),
                    "sponsor": sp.get("title") or "",
                },
                "server": {
                    "title": cfg.get("site_title", "MultipleUni"),
                    "tagline": cfg.get("tagline", ""),
                },
                "quota": {
                    "used": U.usage_bytes(user.get("id")),
                    "limit": U.quota_for(user),
                },
                "federation": FED.status(cfg, self._base_url(cfg)),
            })

        # 原生客户端首页侧栏（在线人数、话题热度、服务器、通知、最火博客）
        if path == "/api/sidebar":
            if not user:
                return self._json(401, {"error": "auth"})
            data = _home_side_data(user)
            if L.is_en():
                CE.localize_notifications(data.get("notifications") or [])
            return self._json(200, data)

        if path == "/download":
            return self._send(200, ui.download_page(cfg, user))

        if path == "/api/docs":
            return self._send(200, ui.api_docs_page(cfg, user))
        if path == "/api/docs.json":
            return self._json(200, ui.api_docs_data(cfg, user))

        # 独立前端静态资源（前后端分离：/frontend 下的 HTML/CSS/JS 由后端原样提供）
        if path.startswith("/frontend/"):
            rel = unquote(path[len("/frontend/"):])
            base_dir = os.path.realpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "frontend"))
            fp = os.path.realpath(os.path.join(base_dir, rel))
            if not fp.startswith(base_dir + os.sep) or not os.path.isfile(fp):
                return self._json(404, {"error": "not found"})
            with open(fp, "rb") as f:
                data = f.read()
            ctype = mimetypes.guess_type(fp)[0] or "application/octet-stream"
            return self._send_bytes(200, data, ctype)

        # 设置页数据 API（独立前端页面 /frontend/settings 使用）
        if path in ("/api/settings", "/api/settings/"):
            if not user:
                return self._json(401, {"error": "auth"})
            uid = user.get("id")
            rec = U.get(uid) or user
            if rec.get("is_admin"):
                rec["username"] = cfg.get("admin_user", rec.get("username", ""))
            layout = U.get_layout(uid, cfg.get("layout_defaults"))
            default_layout = U.normalize_layout(cfg.get("layout_defaults") or U.DEFAULT_LAYOUT)
            groups = U.get_groups(uid)
            blocked = U.get_blocked(uid)
            tokens = U.list_tokens(uid)
            users = [{"id": u.get("id"), "username": u.get("username", "")}
                     for u in U.all_users()
                     if u.get("id") and not u.get("system") and u.get("id") != uid]
            avatar = rec.get("avatar") or ""
            banner = rec.get("banner") or ""
            banner_url = ("/user-banner/" + quote(banner)) if (banner and U.banner_path(banner)) else ""
            try:
                import hobbies as H
                topics = [x.get("tag") for x in (H.learn().get("top") or [])[:6]]
            except Exception:
                topics = []
            notices = [{"text": n.get("text", ""), "actor": n.get("actor", ""),
                        "created": n.get("created", 0), "read": bool(n.get("read"))}
                       for n in NT.list_for(uid, 5)]
            # 近 7 天社区互动趋势（动态/评论/博客/博客评论）
            try:
                from datetime import datetime, timedelta
                today = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
                buckets = [0] * 7

                def _bucket(ts):
                    try:
                        d = datetime.fromtimestamp(int(ts)).date()
                    except (TypeError, ValueError, OSError):
                        return -1
                    delta = (today.date() - d).days
                    return 6 - delta if 0 <= delta <= 6 else -1

                for p in S.feed(None, 1000):
                    idx = _bucket(p.get("created"))
                    if idx >= 0:
                        buckets[idx] += 1
                    for c in p.get("comments") or []:
                        ci = _bucket(c.get("created"))
                        if ci >= 0:
                            buckets[ci] += 1
                for p in B.list_posts(limit=500, viewer=None):
                    idx = _bucket(p.get("created"))
                    if idx >= 0:
                        buckets[idx] += 1
                trend_series = [{"label": (today - timedelta(days=6 - i)).strftime("%m-%d"),
                                 "count": buckets[i]} for i in range(7)]
            except Exception:
                trend_series = []
            sp = U.sponsor_state(rec)
            return self._json(200, {
                "user": {
                    "id": uid, "username": rec.get("username", ""),
                    "email": rec.get("email", ""), "phone": rec.get("phone", ""),
                    "phone_verified": bool(rec.get("phone_verified")),
                    "email_verified": bool(rec.get("email_verified")),
                    "signature": rec.get("signature", ""), "hobbies": rec.get("hobbies", ""),
                    "location": rec.get("location", ""), "birthday": rec.get("birthday", ""),
                    "is_admin": bool(rec.get("is_admin")),
                    "avatar": avatar,
                    "avatar_url": ("/avatar/" + quote(avatar)) if avatar else "",
                    "banner": banner, "banner_url": banner_url,
                },
                "sponsor": {"title": sp.get("title", ""), "tier": sp.get("tier", 0),
                            "until": sp.get("until", 0), "permanent": bool(sp.get("permanent"))},
                "quota": {"used": U.usage_bytes(uid), "limit": U.quota_for(rec)},
                "layout": layout, "default_layout": default_layout,
                "groups": groups, "blocked": blocked, "tokens": tokens, "users": users,
                "notifications": notices, "trends": topics, "trend_series": trend_series,
                "unread_notify": NT.unread_count(uid) + DM.unread(uid),
                "sms": {"enabled": bool((cfg.get("sms") or {}).get("enabled", True))},
                "oauth": U.oauth_bindings(uid),
                "lang": "en" if L.is_en() else "zh",
                "loading_fx": bool(rec.get("loading_fx", True)),
                "base_url": self._base_url(cfg),
            })

        # 加载动画等素材（来自 Assets 文件夹）
        if path in ("/Assets/list", "/Assets/list.json", "/assets-list"):
            return self._json(200, {"files": asset_files(),
                                    "urls": [f"/Assets/{quote(x)}" for x in asset_files()]})
        if path.startswith("/Assets/"):
            fname = unquote(path[len("/Assets/"):])
            fp = asset_path(fname)
            if not fp:
                return self._json(404, {"error": "not found"})
            with open(fp, "rb") as f:
                data = f.read()
            ctype = ASSET_MIME.get(os.path.splitext(fp)[1].lower(), "application/octet-stream")
            # 带版本号的资源可长期强缓存；直接访问的文件缓存 1 小时
            cached = "v" in parse_qs(parsed.query)
            cc = "public, max-age=31536000, immutable" if cached else "public, max-age=3600"
            return self._send_bytes(200, data, ctype, extra={"Cache-Control": cc})

        # 原生网盘 API
        if path == "/cloud-api/list":
            if not user:
                return self._json(401, {"error": "auth"})
            if not self._cloud_ok(cfg, user):
                return self._json(403, {"error": "云盘未开放"})
            q = parse_qs(parsed.query)
            rel = q.get("path", ["/"])[0]
            try:
                clean, items = CL.list_dir(user, rel)
            except ValueError as exc:
                return self._json(400, {"error": str(exc)})
            secret = cfg.get("secret", "")
            for item in items:
                if not item["dir"]:
                    try:
                        token, _ = CL.sign_download(user, item["path"], secret)
                        item["download"] = f"/cloud-api/dl?t={quote(token)}"
                    except ValueError:
                        item["download"] = ""
            return self._json(200, {
                "path": clean,
                "entries": items,
                "quota": {"used": U.usage_bytes(user.get("id")), "limit": U.quota_for(user)},
            })

        if path == "/cloud-api/dl":
            token = parse_qs(parsed.query).get("t", [""])[0]
            verified = CL.verify_download(token, cfg.get("secret", ""))
            if not verified:
                return self._send(403, "下载链接已失效", "text/plain; charset=utf-8")
            uid, rel = verified
            rec = U.ensure_admin(cfg) if uid == 0 else U.get(uid)
            if not rec:
                return self._send(404, "Not found", "text/plain; charset=utf-8")
            try:
                fp, _clean, _meta = CL.stat(rec, rel)
            except ValueError:
                return self._send(404, "Not found", "text/plain; charset=utf-8")
            ctype = mimetypes.guess_type(fp)[0] or "application/octet-stream"
            inline = ctype.startswith(("image/", "audio/", "video/")) or ctype == "application/pdf"
            return self._send_file(fp, ctype, os.path.basename(fp), inline=inline)

        # 联邦节点管理（聊天消息已并入聊天室）
        if path == "/federation":
            if not user:
                return self._redirect("/login?next=/federation")
            if not (cfg.get("federation") or {}).get("enabled", True):
                return self._send(404, "联邦未启用", "text/plain; charset=utf-8")
            return self._send(200, ui.federation_page(cfg, user, self._base_url(cfg)))
        if path.startswith("/federation-api/"):
            if not user:
                return self._json(401, {"error": "auth"})
            if not (cfg.get("federation") or {}).get("enabled", True):
                return self._json(403, {"error": "联邦未启用"})
            if path == "/federation-api/status":
                return self._json(200, FED.status(cfg, self._base_url(cfg)))
            if path == "/federation-api/peers":
                return self._json(200, {"peers": FED.public_peers()})
            if path == "/federation-api/messages":
                try:
                    since = int(parse_qs(parsed.query).get("since", ["0"])[0] or 0)
                except ValueError:
                    since = 0
                return self._json(200, {"messages": FED.messages_since(since)})
            if path == "/federation-api/shared":
                if not FED.share_storage_enabled(cfg):
                    return self._json(403, {"error": "本节点未开启存储共享"})
                me = FED.identity(cfg)
                nodes = [{
                    "node": {"id": me["id"], "name": me.get("name") or "MultipleUni",
                             "url": self._base_url(cfg)},
                    "files": FED.shared_list(),
                    "stats": FED.storage_stats(),
                    "local": True,
                }]
                for peer in FED.public_peers():
                    if not peer.get("online"):
                        continue
                    data = FED.fetch_peer_storage(cfg, peer)
                    if data:
                        data["local"] = False
                        nodes.append(data)
                total = {
                    "nodes": len(nodes),
                    "disk_total": sum(int(n.get("stats", {}).get("disk_total") or 0) for n in nodes),
                    "disk_free": sum(int(n.get("stats", {}).get("disk_free") or 0) for n in nodes),
                    "shared_files": sum(len(n.get("files") or []) for n in nodes),
                    "shared_bytes": sum(int(n.get("stats", {}).get("shared_bytes") or 0) for n in nodes),
                }
                return self._json(200, {"nodes": nodes, "total": total})
            return self._json(404, {"error": "Not found"})

        # 联邦共享文件下载（代理到对应节点）
        if path.startswith("/fed-storage/"):
            if not user:
                return self._redirect("/login?next=/federation")
            if not FED.share_storage_enabled(cfg):
                return self._send(403, "本节点未开启存储共享", "text/plain; charset=utf-8")
            rest = path[len("/fed-storage/"):]
            peer_id, _, stored = rest.partition("/")
            peer_id = unquote(peer_id)
            stored = unquote(stored)
            if not stored:
                return self._send(404, "文件不存在", "text/plain; charset=utf-8")
            if peer_id == FED.identity(cfg)["id"]:
                fp = FED.shared_path(stored)
                if not fp:
                    return self._send(404, "文件不存在", "text/plain; charset=utf-8")
                ctype = mimetypes.guess_type(fp)[0] or "application/octet-stream"
                with open(fp, "rb") as f:
                    data = f.read()
                return self._send_bytes(200, data, ctype, {
                    "Content-Disposition":
                        "attachment; filename*=UTF-8''" + quote(os.path.basename(stored)),
                })
            peer = FED.peer_by_id(peer_id)
            if not peer:
                return self._send(404, "文件不存在", "text/plain; charset=utf-8")
            try:
                data, ctype = FED.fetch_peer_file(cfg, peer, stored)
            except Exception:
                return self._send(502, "对方节点暂时不可用", "text/plain; charset=utf-8")
            return self._send_bytes(200, data, ctype, {
                "Content-Disposition":
                    "attachment; filename*=UTF-8''" + quote(os.path.basename(unquote(stored))),
            })

        if path == "/home-api/sidebar":
            if not user:
                return self._json(401, {"error": "auth"})
            layout = U.get_layout(user["id"], cfg.get("layout_defaults")).get("rail")
            return self._json(200, {"html": ui.home_rail(_home_side_data(user), layout)})

        # 社交动态
        if path == "/social":
            if not self._social_ok(cfg, user):
                return self._redirect("/login?next=/social")
            feed = _enrich_feed(S.feed(user.get("id") if user else None))
            follow_n = len(S.following(user.get("id"))) if user else 0
            return self._send(200, ui.social_page(cfg, user, feed, follow_n))
        if path.startswith("/social-file/"):
            fp = S.upload_path(unquote(path[len("/social-file/"):]))
            if not fp:
                return self._json(404, {"error": "not found"})
            ctype = mimetypes.guess_type(fp)[0] or "application/octet-stream"
            disp = "inline" if ctype.startswith("image/") else "attachment"
            with open(fp, "rb") as f:
                data = f.read()
            return self._send_bytes(200, data, ctype,
                                    {"Content-Disposition":
                                     f"{disp}; filename*=UTF-8''{quote(os.path.basename(fp))}"})

        # 社交动态（原生客户端 JSON）
        if path == "/social-api/feed":
            if not self._social_ok(cfg, user):
                return self._json(401, {"error": "auth"})
            feed = _enrich_feed(S.feed(user.get("id") if user else None))
            return self._json(200, {"posts": feed})

        # 博客（原生客户端 JSON）
        if path == "/blog-api/list":
            if not self._blog_ok(cfg, user):
                return self._json(401, {"error": "auth"})
            q = parse_qs(parsed.query)
            try:
                author = int(q.get("author", ["0"])[0] or 0)
            except ValueError:
                author = 0
            viewer = f"u{user['id']}" if user else None
            posts = B.list_posts(limit=80, author_uid=author or None, viewer=viewer)
            if L.is_en():
                CE.localize_blog_cards(posts)
            return self._json(200, {"posts": posts})
        if path == "/blog-api/favorites":
            if not user:
                return self._json(401, {"error": "auth"})
            posts = B.favorites_of(f"u{user['id']}")
            if L.is_en():
                CE.localize_blog_cards(posts)
            return self._json(200, {"posts": posts})
        if path == "/blog-api/get":
            if not self._blog_ok(cfg, user):
                return self._json(401, {"error": "auth"})
            try:
                pid = int(parse_qs(parsed.query).get("id", ["0"])[0] or 0)
            except ValueError:
                pid = 0
            viewer = f"u{user['id']}" if user else None
            post = B.get_post(pid, count_view=True, viewer=viewer)
            if not post:
                return self._json(404, {"error": "文章不存在"})
            if L.is_en():
                CE.localize_blog_post(post)
            return self._json(200, {"post": post})

        # Minecraft 服务器状态页
        if path in ("/MC-Server", "/MC-Server/"):
            return self._send(200, ui.minecraft_page(cfg, user, MC.status()))
        if path == "/content-en-api/stats":
            if not user or not user.get("is_admin"):
                return self._json(403, {"error": "auth"})
            out = CE.stats()
            out["running"] = bool(_en_job.get("running"))
            out["last"] = _en_job.get("last")
            return self._json(200, out)
        if path == "/MC-Server-api/status":
            return self._json(200, MC.status())

        # 博客
        if path in ("/blog", "/blog/"):
            if not self._blog_ok(cfg, user):
                return self._redirect("/login?next=/blog")
            q = parse_qs(parsed.query)
            try:
                author = int(q.get("author", ["0"])[0] or 0)
            except ValueError:
                author = 0
            viewer = f"u{user['id']}" if user else None
            only_fav = q.get("fav", ["0"])[0] in ("1", "true", "on")
            if only_fav and viewer:
                posts = B.favorites_of(viewer)
            else:
                posts = B.list_posts(limit=80, author_uid=author or None, viewer=viewer)
            if L.is_en():
                CE.localize_blog_cards(posts)
            return self._send(200, ui.blog_page(cfg, user, posts,
                                                 author_uid=author or None,
                                                 only_fav=only_fav and bool(viewer)))
        if path == "/blog/new":
            if not user:
                return self._redirect("/login?next=/blog/new")
            if not self._blog_ok(cfg, user):
                return self._send(404, "博客未开放", "text/plain; charset=utf-8")
            return self._send(200, ui.blog_editor_page(cfg, user))
        if path.startswith("/blog/") and path.endswith("/edit"):
            if not user:
                return self._redirect("/login?next=" + quote(path))
            try:
                pid = int(path[len("/blog/"):-len("/edit")].strip("/"))
            except ValueError:
                pid = -1
            post = B.get_post(pid, viewer=f"u{user['id']}")
            if not post:
                return self._send(404, "文章不存在", "text/plain; charset=utf-8")
            if not (user.get("is_admin") or post.get("uid") == user.get("id")):
                return self._send(403, "无权编辑这篇文章", "text/plain; charset=utf-8")
            if not self._blog_ok(cfg, user):
                return self._send(404, "博客未开放", "text/plain; charset=utf-8")
            return self._send(200, ui.blog_editor_page(cfg, user, post))
        if path.startswith("/blog/"):
            try:
                pid = int(path[len("/blog/"):].strip("/"))
            except ValueError:
                pid = -1
            post = B.get_post(pid, count_view=True,
                              viewer=f"u{user['id']}" if user else None)
            if not post:
                return self._send(404, "文章不存在", "text/plain; charset=utf-8")
            if not self._blog_ok(cfg, user):
                return self._redirect("/login?next=/blog")
            if L.is_en():
                CE.localize_blog_post(post)
            author = U.get(post.get("uid")) if post.get("uid") is not None else None
            return self._send(200, ui.blog_detail_page(cfg, user, post, author))
        if path.startswith("/blog-file/"):
            fp = B.upload_path(unquote(path[len("/blog-file/"):]))
            if not fp:
                return self._json(404, {"error": "not found"})
            ctype = mimetypes.guess_type(fp)[0] or "application/octet-stream"
            disp = "inline" if ctype.startswith("image/") else "attachment"
            with open(fp, "rb") as f:
                data = f.read()
            return self._send_bytes(200, data, ctype,
                                    {"Content-Disposition":
                                     f"{disp}; filename*=UTF-8''{quote(os.path.basename(fp))}"})

        # 活动
        if path == "/activities":
            items = A.enabled_items()
            if L.is_en():
                for a in items:
                    CE.localize_activity(a)
            return self._send(200, ui.activities_page(cfg, user, items))
        if path == "/activities-api/list":
            items = A.enabled_items()
            if L.is_en():
                for a in items:
                    CE.localize_activity(a)
            return self._json(200, {"items": items})
        if path.startswith("/activity/"):
            try:
                aid = int(path[len("/activity/"):].strip("/"))
            except ValueError:
                aid = -1
            item = A.get(aid)
            if not item or not item.get("enabled", True):
                return self._send(404, "活动不存在", "text/plain; charset=utf-8")
            return self._activity_response(cfg, user, item)

        # 手机版
        if path in ("/m", "/m/"):
            if not self._social_ok(cfg, user):
                return self._redirect("/login?next=/m")
            feed = _enrich_feed(S.feed(user.get("id") if user else None))
            return self._send(200, ui.mobile_social_page(cfg, user, feed))
        if path in ("/m/activity", "/m/activity/"):
            items = A.enabled_items()
            if L.is_en():
                for a in items:
                    CE.localize_activity(a)
            return self._send(200, ui.mobile_activities_page(cfg, user, items))
        if path.startswith("/m/activity/"):
            try:
                aid = int(path[len("/m/activity/"):].strip("/"))
            except ValueError:
                aid = -1
            item = A.get(aid)
            if not item or not item.get("enabled", True):
                return self._send(404, "活动不存在", "text/plain; charset=utf-8")
            return self._activity_response(cfg, user, item, mobile=True)

        # 相容旧快取：云盘页面以根路径呼叫 API
        ref = self.headers.get("Referer", "")
        if (path.startswith("/api/") or path.startswith("/static/")) and "/files" in ref:
            if self._cloud_ok(cfg, user):
                return self._proxy_cloud(cfg, user, "/files" + self.path)
            return self._json(401, {"error": "auth"})

        if path in ("/", "/home"):
            if user and self._social_ok(cfg, user):
                feed = _enrich_feed(S.feed(user.get("id")))
                follow_n = len(S.following(user.get("id")))
                return self._send(200, ui.social_page(
                    cfg, user, feed, follow_n, home=True, rail=_home_side_data(user)))
            intro_md = C.load_intro()
            hum_md = C.load_humanaize()
            if L.is_en():
                intro_md = CE.text("intro", intro_md)
                hum_md = CE.text("humanaize", hum_md)
                cfg = dict(cfg)
                cfg["tagline"] = CE.text("tagline", cfg.get("tagline", ""))
            intro = C.render_markdown(intro_md)
            hum = C.render_markdown(hum_md)
            home_items = A.home_items()
            if L.is_en():
                for a in home_items:
                    CE.localize_activity(a)
            return self._send(200, ui.home_page(cfg, user, intro, hum, home_items))
        if path == "/intro":
            return self._redirect("/#about")
        if path == "/register":
            return self._redirect("/#register")
        if path == "/sms-qr":
            q = parse_qs(parsed.query)
            number = (q.get("number", [""])[0] or "")[:40]
            code = (q.get("code", [""])[0] or "")[:20]
            body = (q.get("body", ["验证码 " + code])[0] or "")[:100]
            if not number or not code:
                return self._send(400, "缺少号码或验证码", "text/plain; charset=utf-8")
            data = QR.svg(QR.sms_uri(number, body), size=5)
            if not data:
                return self._send(404, "二维码生成不可用", "text/plain; charset=utf-8")
            return self._send_bytes(200, data, "image/svg+xml")
        if path == "/sms-api/status":
            vid = parse_qs(parsed.query).get("id", [""])[0]
            rec = SMS.get(vid) if str(vid).isdigit() else None
            if not rec:
                return self._json(404, {"error": "not found"})
            return self._json(200, {"id": rec["id"], "status": rec["status"]})
        if path == "/terms-api":
            terms = C.load_terms()
            if L.is_en():
                terms = CE.text("terms", terms)
            return self._json(200, {"markdown": terms,
                                    "html": C.render_markdown(terms)})
        if path == "/verify":
            token = parse_qs(parsed.query).get("token", [""])[0]
            rec = U.get_pending(token) if token else None
            if not rec:
                return self._send(400, ui.verify_result_page(False, "验证链接无效或已过期"),
                                  "text/html; charset=utf-8")
            user = U.approve_pending(token)
            if not user:
                return self._send(400, ui.verify_result_page(
                    False, "该账号已存在或注册信息已失效，请重新注册"),
                    "text/html; charset=utf-8")
            try:
                threading.Thread(target=ensure_fb_user,
                                 args=(cfg["upstream"]["cloud"], cfg, user),
                                 daemon=True).start()
            except Exception:
                pass
            ck = self._login_cookie(f"u{user['id']}")
            return self._send(200, ui.verify_result_page(True, "邮箱验证成功，正在进入…",
                                                         next_url="/"),
                              "text/html; charset=utf-8", cookie=ck)
        if path.startswith("/oauth/"):
            parts = path.strip("/").split("/")
            if len(parts) >= 3 and parts[0] == "oauth":
                provider, action = parts[1], parts[2]
                if provider not in OA.PROVIDERS:
                    return self._send(404, "未知登录方式", "text/plain; charset=utf-8")
                if action == "start":
                    return self._oauth_start(cfg, provider, user)
                if action == "callback":
                    return self._oauth_callback(cfg, provider, parsed, user)
            return self._send(404, "Not found", "text/plain; charset=utf-8")
        if path == "/login":
            nxt = parse_qs(parsed.query).get("next", ["/"])[0]
            return self._send(200, ui.login_page(cfg, next_url=nxt))
        if path == "/logout":
            return self._redirect("/", cookie=f"{COOKIE}=; Path=/; Max-Age=0; HttpOnly; SameSite=Lax")

        if path == "/settings/email/verify":
            token = parse_qs(parsed.query).get("token", [""])[0]
            rec_bind = U.get_email_bind(token) if token else None
            if not rec_bind or not U.get(rec_bind.get("uid")):
                return self._send(400, ui.verify_result_page(
                    False, "验证链接无效或已过期", next_url="/settings"))
            U.update(rec_bind.get("uid"), email=rec_bind.get("email", ""),
                     email_verified=True)
            U.remove_email_bind(token)
            return self._send(200, ui.verify_result_page(
                True, "邮箱绑定成功，正在返回设置…", next_url="/settings?pane=email"))

        if path == "/settings":
            if not user:
                return self._redirect("/login?next=/settings")
            fp = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                              "frontend", "settings", "index.html")
            if os.path.isfile(fp):
                with open(fp, "r", encoding="utf-8") as f:
                    html = f.read()
                inc = ui.loading_include(cfg, user)
                if "<!--MU_LOADING-->" in html:
                    html = html.replace("<!--MU_LOADING-->", inc, 1)
                else:
                    html = html.replace("</head>", inc + "</head>", 1)
                return self._send_bytes(200, html.encode("utf-8"), "text/html; charset=utf-8")
            return self._send(500, "设置页静态文件缺失", "text/plain; charset=utf-8")

        if path.startswith("/avatar/"):
            fp = U.avatar_path(unquote(path[len("/avatar/"):]))
            if not fp:
                return self._json(404, {"error": "not found"})
            with open(fp, "rb") as f:
                data = f.read()
            return self._send_bytes(200, data, mimetypes.guess_type(fp)[0] or "image/png")

        if path.startswith("/user-banner/"):
            fp = U.banner_path(unquote(path[len("/user-banner/"):]))
            if not fp:
                return self._json(404, {"error": "not found"})
            with open(fp, "rb") as f:
                data = f.read()
            return self._send_bytes(200, data, mimetypes.guess_type(fp)[0] or "image/png")

        # 音乐
        if path == "/music-api/list":
            return self._json(200, {"tracks": list_music()})
        if path.startswith("/music-file/"):
            fp = music_path(unquote(path[len("/music-file/"):]))
            if not fp:
                return self._json(404, {"error": "not found"})
            return self._serve_audio(fp)
        if path == "/power-api/status":
            return self._json(200, power.status())

        # 私信
        if path == "/dm":
            if not user:
                return self._redirect("/login?next=/dm")
            q = parse_qs(parsed.query)
            to_name = (q.get("to", [""])[0] or "").strip()
            if to_name:
                rec = U.find(to_name)
                if rec and rec.get("id") != user.get("id"):
                    return self._redirect(f"/dm/{rec['id']}")
            return self._send(200, ui.dm_page(cfg, user, DM.threads(user.get("id"))))
        if path.startswith("/dm/"):
            if not user:
                return self._redirect("/login?next=/dm")
            try:
                peer_id = int(path[len("/dm/"):].strip("/"))
            except ValueError:
                peer_id = -1
            peer = U.get(peer_id)
            if not peer:
                return self._send(404, "用户不存在", "text/plain; charset=utf-8")
            msgs = DM.conversation(user.get("id"), peer_id, 200)
            DM.mark_read(user.get("id"), peer_id)
            return self._send(200, ui.dm_thread_page(cfg, user, peer, msgs))
        if path == "/dm-api/thread":
            if not user:
                return self._json(401, {"error": "auth"})
            q = parse_qs(parsed.query)
            try:
                peer_id = int(q.get("id", ["0"])[0] or 0)
            except ValueError:
                peer_id = 0
            try:
                after = int(q.get("after", ["0"])[0] or 0)
            except ValueError:
                after = 0
            msgs = DM.conversation(user.get("id"), peer_id, 200, after=after)
            DM.mark_read(user.get("id"), peer_id)
            return self._json(200, {"messages": msgs})
        if path == "/dm-api/threads":
            if not user:
                return self._json(401, {"error": "auth"})
            return self._json(200, {"threads": DM.threads(user.get("id")),
                                    "unread": DM.unread(user.get("id"))})

        # 收件箱
        if path == "/inbox":
            if not user:
                return self._redirect("/login?next=/inbox")
            items = NT.list_for(user.get("id"), 80)
            if L.is_en():
                CE.localize_notifications(items)
            return self._send(200, ui.inbox_page(cfg, user, items, DM.threads(user.get("id"))))
        if path == "/notify-api/list":
            if not user:
                return self._json(401, {"error": "auth"})
            items = NT.list_for(user.get("id"), 80)
            if L.is_en():
                CE.localize_notifications(items)
            return self._json(200, {"items": items,
                                    "unread": NT.unread_count(user.get("id"))})
        if path == "/notify-api/unread":
            if not user:
                return self._json(401, {"error": "auth"})
            items = NT.list_for(user.get("id"), 1)
            return self._json(200, {"unread": NT.unread_count(user.get("id")),
                                    "latest_id": (items[0]["id"] if items else 0)})

        # Aize 运维与需求
        if path == "/feedback":
            if not user:
                return self._redirect("/login?next=/feedback")
            state = OPS.list_state()
            mine = [r for r in (state.get("requests") or [])
                    if r.get("uid") == user.get("id")]
            return self._send(200, ui.feedback_page(cfg, user, mine))
        if path == "/ops":
            if not user:
                return self._redirect("/login?next=/ops")
            if not user.get("is_admin"):
                return self._redirect("/feedback")
            state = OPS.list_state()
            return self._send(200, ui.ops_page(cfg, user, OPS.health(), state))
        if path == "/ops-api/status":
            if not user:
                return self._json(401, {"error": "auth"})
            return self._json(200, {"health": OPS.health(), **OPS.list_state()})

        # 摄影大赛（兼容旧入口，统一走活动）
        if path == "/contest-rules-api":
            photo = A.default_photo() or {}
            rules = photo.get("rules") or C.load_rules()
            return self._json(200, {"rules": rules, "html": C.render_markdown(rules),
                                    "deadline": photo.get("deadline", ""),
                                    "ended": bool(photo.get("ended"))})
        if path == "/contest-file/":
            return self._json(404, {"error": "not found"})
        if path.startswith("/contest-file/"):
            fp = K.file_path(unquote(path[len("/contest-file/"):]))
            if not fp:
                return self._json(404, {"error": "not found"})
            with open(fp, "rb") as f:
                data = f.read()
            return self._send_bytes(200, data, mimetypes.guess_type(fp)[0] or "image/jpeg")
        if path == "/contest":
            photo = A.default_photo()
            if not self._contest_ok(cfg) or not photo or not photo.get("enabled", True):
                return self._send(404, "活动未上线")
            return self._redirect(f"/activity/{photo['id']}")
        if path == "/contest-api/list":
            aid = A.default_photo()
            return self._json(200, {"entries": K.entries(aid=aid["id"] if aid else 1)})

        # 群聊（必须登录）
        if path == "/chat-room":
            if not self._chat_ok(cfg) or not user:
                return self._redirect("/login?next=/chat-room")
            return self._send(200, ui.chatroom_page(cfg, user))
        if path == "/chat-api/members":
            if not user:
                return self._json(401, {"error": "auth"})
            ai = U.find("Aize")
            members = []
            if ai:
                members.append({"id": ai.get("id"), "name": ai.get("username", "Aize"),
                                "avatar": ai.get("avatar") or "", "ai": True,
                                "admin": bool(ai.get("is_admin")),
                                "title": U.sponsor_state(ai)["title"]})
            else:
                members.append({"id": None, "name": "Aize", "avatar": "", "ai": True})
            for u in U.all_users():
                if ai and u.get("id") == ai.get("id"):
                    continue
                name = str(u.get("username") or "").strip()
                if name:
                    members.append({"id": u.get("id"), "name": name,
                                    "avatar": u.get("avatar") or "",
                                    "title": U.sponsor_state(u)["title"]})
            return self._json(200, {"members": members})
        if path == "/chat-api/messages":
            if not user:
                return self._json(401, {"error": "auth"})
            try:
                since = int(parse_qs(parsed.query).get("since", ["0"])[0] or 0)
            except ValueError:
                since = 0
            msgs = R.messages_since(since)
            ai = U.find("Aize")
            for m in msgs:
                rec = None
                if m.get("uid") is None:
                    # 联邦消息不套用本机同名用户，保留来源节点信息
                    if m.get("scope") != "federation":
                        rec = ai if m.get("role") == "ai" else U.find(m.get("name", ""))
                    if rec:
                        m["uid"] = rec.get("id")
                        m["avatar"] = rec.get("avatar", "")
                elif m.get("role") != "ai":
                    rec = U.get(m.get("uid"))
                if m.get("role") == "ai" and ai:
                    m["admin"] = bool(ai.get("is_admin"))
                    rec = ai
                title = U.sponsor_state(rec)["title"] if rec else ""
                if title:
                    m["title"] = title
            if L.is_en():
                CE.localize_chat(msgs)
            return self._json(200, {"messages": msgs})
        if path.startswith("/chat-file/"):
            if not user:
                return self._json(401, {"error": "auth"})
            fp = R.upload_path(unquote(path[len("/chat-file/"):]))
            if not fp:
                return self._json(404, {"error": "not found"})
            ctype = mimetypes.guess_type(fp)[0] or "application/octet-stream"
            disp = "inline" if ctype.startswith("image/") else "attachment"
            with open(fp, "rb") as f:
                data = f.read()
            return self._send_bytes(200, data, ctype,
                                    {"Content-Disposition":
                                     f"{disp}; filename*=UTF-8''{quote(os.path.basename(fp))}"})

        # 管理员
        if path == "/admin" or path.startswith("/admin/"):
            if not user or not user.get("is_admin"):
                return self._send(200, ui.login_page(cfg, "请使用管理员账号登录", "/admin"))
            view = dict(cfg)
            view["_intro"] = C.load_intro()
            view["_humanaize"] = C.load_humanaize()
            view["_rules"] = C.load_rules()
            view["_terms"] = C.load_terms()
            view["_csrf"] = C.csrf_token("admin", cfg.get("secret", ""))
            view["_base_url"] = self._base_url(cfg)
            q = parse_qs(parsed.query)
            tab = q.get("tab", ["modules"])[0]
            embed = q.get("embed", [""])[0] == "1"
            notice = q.get("ok", [""])[0]
            edit_item = {}
            try:
                aid = int(q.get("aid", ["0"])[0] or 0)
            except ValueError:
                aid = 0
            if aid:
                edit_item = A.get(aid) or {}
            social_list = S.all_posts_simple()
            blog_list = B.all_posts_simple()
            if L.is_en():
                for p in social_list:
                    if p.get("md"):
                        en = CE.text_loose(f"social:{p.get('id')}:md", "")
                        if en:
                            p["md"] = en.replace("\n", " ")
                CE.localize_blog_cards(blog_list)
            return self._send(200, ui.admin_page(
                view, user, notice=notice, tab=tab,
                users_list=U.all_users(), entries_list=K.entries(),
                activities_list=A.all_items(), social_list=social_list,
                blog_list=blog_list,
                edit_item=edit_item, pending_list=U.list_pending(),
                sms_pending=SMS.list_pending(), embed=embed))

        # 用户主页（聊天室/大赛头像点入）
        if path.startswith("/user/"):
            try:
                uid = int(path[len("/user/"):].strip("/"))
            except ValueError:
                uid = -1
            rec = U.get(uid)
            if not rec:
                return self._send(404, "用户不存在", "text/plain; charset=utf-8")
            works = [e for e in K.entries() if e.get("uid") == uid]
            viewer_uid = user.get("id") if user else None
            is_following = (viewer_uid is not None
                            and rec.get("id") in S.following(viewer_uid))
            blog_posts = B.list_posts(limit=30, author_uid=uid,
                                      viewer=f"u{user['id']}" if user else None)
            social_posts = _enrich_feed([p for p in S.feed(viewer_uid, 200)
                                         if p.get("uid") == uid][:20])
            if L.is_en():
                rec = dict(rec)
                CE.localize_profile(rec)
                CE.localize_blog_cards(blog_posts)
            return self._send(200, ui.profile_page(
                cfg, user, rec, works,
                is_following=is_following,
                followers=S.followers_count(rec.get("id")),
                following_n=len(S.following(rec.get("id"))),
                social_counts=S.counts(rec.get("id")),
                blog_posts=blog_posts,
                social_posts=social_posts))

        # 云盘
        if path in ("/files/login", "/files/login/"):
            return self._redirect("/files/")
        if path == "/files" or path.startswith("/files/"):
            if not self._cloud_ok(cfg, user):
                return self._redirect("/login?next=/files")
            return self._proxy_cloud(cfg, user, self.path)

        # Humanaize 面板与其静态资源
        if self._chat_ok(cfg) and user:
            upstream = "/" if path in ("/chat", "/chat/") else path
            if parsed.query:
                upstream += "?" + parsed.query
            if not power.ensure_ready():
                return self._send(503, "服务正在唤醒，请稍后重试", "text/plain; charset=utf-8")
            return self._proxy(power.humanaize_url() or cfg["upstream"]["chat"], upstream)

        return self._send(404, "Not found", "text/plain; charset=utf-8")

    # ---------- MCP（Model Context Protocol） ----------
    def _mcp_one(self, cfg, user, req):
        if not isinstance(req, dict):
            return {"jsonrpc": "2.0", "id": None,
                    "error": {"code": -32600, "message": "Invalid Request"}}
        rid = req.get("id")
        method = str(req.get("method") or "")
        params = req.get("params") if isinstance(req.get("params"), dict) else {}

        def ok(result):
            return {"jsonrpc": "2.0", "id": rid, "result": result}

        def err(code, msg):
            return {"jsonrpc": "2.0", "id": rid, "error": {"code": code, "message": msg}}

        if method == "initialize":
            return ok({
                "protocolVersion": "2024-11-05",
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": {"name": "MultipleUni", "version": "3.0"},
            })
        if method in ("notifications/initialized", "initialized", "notifications/cancelled"):
            return None
        if method == "ping":
            return ok({})
        if method == "tools/list":
            return ok({"tools": [
                {"name": "home_sidebar", "description": "获取社区总览：在线人数、话题热度、MC 服务器、通知与最火博客",
                 "inputSchema": {"type": "object", "properties": {}}},
                {"name": "social_feed", "description": "获取社交动态列表",
                 "inputSchema": {"type": "object", "properties": {"limit": {"type": "integer", "default": 20}}}},
                {"name": "create_post", "description": "发布一条社交动态（Markdown）",
                 "inputSchema": {"type": "object", "properties": {"md": {"type": "string"}}, "required": ["md"]}},
                {"name": "list_blogs", "description": "获取博客文章列表",
                 "inputSchema": {"type": "object", "properties": {"limit": {"type": "integer", "default": 20}}}},
                {"name": "get_blog", "description": "读取一篇博客正文",
                 "inputSchema": {"type": "object", "properties": {"id": {"type": "integer"}}, "required": ["id"]}},
                {"name": "list_activities", "description": "获取活动列表",
                 "inputSchema": {"type": "object", "properties": {}}},
            ]})
        if method == "tools/call":
            tool = str(params.get("name") or "")
            args = params.get("arguments") if isinstance(params.get("arguments"), dict) else {}
            try:
                if tool == "home_sidebar":
                    payload = _home_side_data(user)
                elif tool == "social_feed":
                    limit = max(1, min(100, int(args.get("limit") or 20)))
                    payload = {"posts": _enrich_feed(S.feed(user.get("id"), limit))}
                elif tool == "create_post":
                    md = str(args.get("md") or "").strip()
                    if not md:
                        raise ValueError("md 不能为空")
                    pid = S.add_post(user.get("id"), user.get("username", "成员"), md, [],
                                     visibility=args.get("visibility"))
                    payload = {"ok": True, "id": pid}
                elif tool == "list_blogs":
                    limit = max(1, min(50, int(args.get("limit") or 20)))
                    payload = {"posts": B.list_posts(limit=limit, viewer=f"u{user['id']}")}
                elif tool == "get_blog":
                    pid = int(args.get("id") or 0)
                    post = B.get_post(pid, count_view=False, viewer=f"u{user['id']}")
                    if not post:
                        raise ValueError("文章不存在或无权访问")
                    payload = post
                elif tool == "list_activities":
                    payload = {"items": A.enabled_items()}
                else:
                    return ok({"content": [{"type": "text", "text": f"未知工具：{tool}"}],
                               "isError": True})
                return ok({"content": [{"type": "text",
                                        "text": json.dumps(payload, ensure_ascii=False, indent=2)}],
                           "isError": False})
            except Exception as exc:
                return ok({"content": [{"type": "text", "text": str(exc)}], "isError": True})
        return err(-32601, f"Method not found: {method}")

    def _handle_mcp(self, cfg, user, parsed):
        if not user:
            return self._json(401, {"error": "需要 API Token：Authorization: Bearer <token>"})
        raw = _read_body(self)
        try:
            req = json.loads(raw.decode("utf-8") or "{}")
        except Exception:
            return self._json(400, {"jsonrpc": "2.0", "id": None,
                                    "error": {"code": -32700, "message": "Parse error"}})
        if isinstance(req, list):
            out = []
            for item in req:
                res = self._mcp_one(cfg, user, item)
                if res is not None:
                    out.append(res)
            return self._json(200, out)
        res = self._mcp_one(cfg, user, req)
        if res is None:
            return self._send(202, "", "application/json")
        return self._json(200, res)

    # ---------- POST ----------
    def do_POST(self):
        cfg = C.load_config()
        user = self._current_user(cfg)
        parsed = urlsplit(self.path)
        path = parsed.path
        path = API_V1_ALIASES.get(path, path)
        power.touch()

        # 先把请求体完整读入并缓存，避免分块/未读余量污染后续请求行
        _read_body(self)

        if path in ("/mcp", "/mcp/"):
            return self._handle_mcp(cfg, user, parsed)

        # 设置页独立前端 API：个人资料更新 + 统一别名到 /settings/*
        if path in ("/api/settings/profile", "/settings/profile"):
            if not user:
                return self._json(401, {"error": "auth"})
            data = _json_body(self)
            name = str(data.get("username") or user.get("username") or "").strip()
            if not (1 <= len(name) <= 16):
                return self._json(400, {"error": "用户名称需 1–16 个字"})
            dup = U.exists(username=name)
            if dup and name.lower() != str(user.get("username", "")).lower():
                return self._json(400, {"error": "该用户名称已被使用"})
            U.update(user["id"], username=name,
                     signature=str(data.get("signature") or "")[:120],
                     hobbies=str(data.get("hobbies") or "")[:160],
                     location=str(data.get("location") or "")[:60],
                     birthday=str(data.get("birthday") or "")[:20])
            if user.get("is_admin"):
                cfg["admin_user"] = name
                C.save_config(cfg)
            return self._json(200, {"ok": True})
        if path.startswith("/api/settings/"):
            path = "/settings/" + path[len("/api/settings/"):]
        if path == "/api/settings":
            return self._json(200, {"ok": True})

        # 节点间协议：无 Cookie，使用节点身份与共享密钥认证
        if path.startswith("/federation/v1/"):
            if not (cfg.get("federation") or {}).get("enabled", True):
                return self._json(403, {"error": "联邦未启用"})
            if path == "/federation/v1/join":
                payload = _json_body(self)
                try:
                    result = FED.accept_join(cfg, str(payload.get("token") or ""),
                                             payload, self._base_url(cfg))
                except ValueError as exc:
                    return self._json(400, {"error": str(exc)})
                return self._json(200, result)
            if path == "/federation/v1/autojoin":
                payload = _json_body(self)
                try:
                    result = FED.autojoin_accept(cfg, payload, self._base_url(cfg))
                except ValueError as exc:
                    return self._json(403 if "关闭" in str(exc) else 400, {"error": str(exc)})
                return self._json(200, result)
            peer = FED.auth_peer(self.headers.get("X-Node-Id", ""),
                                 self.headers.get("X-Node-Secret", ""))
            if not peer:
                return self._json(401, {"error": "peer auth"})
            if path == "/federation/v1/ping":
                FED.touch_peer(peer.get("id"))
                return self._json(200, {"ok": True, "node_id": FED.identity(cfg)["id"]})
            if path == "/federation/v1/gossip":
                return self._json(200, FED.gossip_payload(cfg, self._base_url(cfg)))
            if path == "/federation/v1/storage/list":
                if not FED.share_storage_enabled(cfg):
                    return self._json(403, {"error": "本节点未开启存储共享"})
                return self._json(200, {"files": FED.shared_list(),
                                        "stats": FED.storage_stats()})
            if path == "/federation/v1/storage/get":
                if not FED.share_storage_enabled(cfg):
                    return self._json(403, {"error": "本节点未开启存储共享"})
                payload = _json_body(self)
                fp = FED.shared_path(payload.get("path") or "")
                if not fp:
                    return self._json(404, {"error": "文件不存在"})
                ctype = mimetypes.guess_type(fp)[0] or "application/octet-stream"
                with open(fp, "rb") as f:
                    data = f.read()
                return self._send_bytes(200, data, ctype, {
                    "Content-Disposition":
                        "attachment; filename*=UTF-8''" + quote(os.path.basename(fp)),
                })
            if path == "/federation/v1/push":
                payload = _json_body(self)
                added = FED.ingest(cfg, peer, payload.get("messages") or [])
                return self._json(200, {"ok": True, "added": len(added)})
            if path == "/federation/v1/sync":
                return self._json(200, {"messages": FED.sync_payload()})
            return self._json(404, {"error": "Not found"})

        # 登录
        if path == "/login":
            data = _json_body(self) if _wants_json(self) else _qs(self)
            ident = (data.get("identifier") or data.get("username") or "").strip()
            pwd = data.get("password") or ""
            nxt = data.get("next") or "/"
            if not isinstance(nxt, str) or not nxt.startswith("/"):
                nxt = "/"
            sess = ""
            if ident.lower() == str(cfg.get("admin_user", "")).lower() and \
                    C.verify_password(pwd, cfg.get("admin_pwhash", "")):
                sess = "admin"
            else:
                rec = U.find(ident)
                if rec:
                    # 管理员账号（id=0）的密码哈希保存在 portal.json 的 admin_pwhash
                    use_admin_pw = rec.get("id") == 0 or (rec.get("is_admin") and not rec.get("pwhash"))
                    pwhash = cfg.get("admin_pwhash", "") if use_admin_pw else rec.get("pwhash", "")
                    if C.verify_password(pwd, pwhash):
                        sess = "admin" if rec.get("id") == 0 else f"u{rec['id']}"
            if not sess:
                if _wants_json(self):
                    return self._json(401, {"error": "账号或密码错误"})
                return self._send(401, ui.login_page(cfg, "账号或密码错误", nxt))
            ck = self._login_cookie(sess)
            if _wants_json(self):
                return self._send(200, json.dumps({"ok": True}), "application/json; charset=utf-8",
                                  cookie=ck)
            return self._redirect(nxt, cookie=ck)

        # 注册：先进入待验证（SMTP 可用时发验证邮件）或待管理员审核
        if path == "/register":
            data = _json_body(self) if _wants_json(self) else _qs(self)
            username = (data.get("username") or "").strip()
            email = (data.get("email") or "").strip()
            phone = (data.get("phone") or "").strip()
            pwd = data.get("password") or ""
            agree = data.get("agree") in (True, "on", "true", "1")

            def fail(msg):
                if _wants_json(self):
                    return self._json(400, {"error": msg})
                return self._redirect("/#register")

            if not agree:
                return fail("请先阅读并同意用户协议")
            if not (2 <= len(username) <= 16):
                return fail("用户名称需 2–16 个字")
            if len(pwd) < 6:
                return fail("密码至少 6 位")
            if (data.get("via") or "").strip() == "phone":
                if not U.valid_phone(phone):
                    return fail("请填写有效的手机号")
                if not SMS.verified_phone(phone):
                    return fail("请先完成手机号短信验证")
                dup = U.exists(username=username, phone=phone)
                if dup:
                    return fail(f"该{dup}已被使用")
                rec = U.create(username, "", phone, C.hash_password(pwd))
                U.update(rec["id"], phone_verified=True)
                try:
                    threading.Thread(target=ensure_fb_user,
                                     args=(cfg["upstream"]["cloud"], cfg, rec),
                                     daemon=True).start()
                except Exception:
                    pass
                ck = self._login_cookie(f"u{rec['id']}")
                if _wants_json(self):
                    return self._send(200, json.dumps({"ok": True}),
                                      "application/json; charset=utf-8", cookie=ck)
                return self._redirect("/", cookie=ck)
            if not U.valid_email(email):
                return fail("请填写有效的邮箱（用于接收验证邮件）")
            dup = U.exists(username=username, email=email,
                           phone=phone if U.valid_phone(phone) else "")
            if dup:
                return fail(f"该{dup}已被使用")
            pwhash = C.hash_password(pwd)
            if not cfg.get("email_verification", True):
                rec = U.create(username, email, phone if U.valid_phone(phone) else "", pwhash)
                try:
                    threading.Thread(target=ensure_fb_user,
                                     args=(cfg["upstream"]["cloud"], cfg, rec),
                                     daemon=True).start()
                except Exception:
                    pass
                ck = self._login_cookie(f"u{rec['id']}")
                if _wants_json(self):
                    return self._send(200, json.dumps({"ok": True}), "application/json; charset=utf-8",
                                      cookie=ck)
                return self._redirect("/", cookie=ck)

            pending = U.create_pending(username, email, pwhash,
                                       via="email" if M.configured(cfg) else "admin",
                                       ttl=86400)
            sent = False
            if M.configured(cfg):
                link = f"{self._base_url(cfg)}/verify?token={quote(pending['token'])}"
                sent = M.send_verification(cfg, email, link, username)
            msg = ("验证邮件已发送，请到邮箱点击链接完成注册。" if sent
                   else "注册申请已提交，等待管理员审核通过后即可登录。")
            if _wants_json(self):
                return self._json(200, {"ok": True, "pending": True,
                                        "email_sent": bool(sent),
                                        "message": msg})
            return self._send(200, ui.register_pending_page(cfg, msg),
                              "text/html; charset=utf-8")

        if path == "/settings":
            if not user:
                return self._redirect("/login?next=/settings")
            form = _qs(self)
            name = (form.get("username") or "").strip()
            sig = (form.get("signature") or "").strip()[:120]
            hobbies = (form.get("hobbies") or "").strip()[:160]
            location = (form.get("location") or "").strip()[:60]
            birthday = (form.get("birthday") or "").strip()[:20]
            if not (1 <= len(name) <= 16):
                return self._redirect("/settings?err=" + quote("用户名称需 1–16 个字"))
            dup = U.exists(username=name)
            if dup and name.lower() != user.get("username", "").lower():
                return self._redirect("/settings?err=" + quote("该用户名称已被使用"))
            U.update(user["id"], username=name, signature=sig, hobbies=hobbies,
                     location=location, birthday=birthday)
            if user.get("is_admin"):
                cfg["admin_user"] = name
                C.save_config(cfg)
            return self._redirect("/settings?ok=" + quote("已保存"))

        if path == "/settings/avatar":
            if not user:
                return self._json(401, {"error": "auth"})
            length = len(_read_body(self))
            if length <= 0 or length > 6 * 1024 * 1024:
                return self._json(400, {"error": "bad size"})
            raw = _read_body(self)
            fname = unquote(self.headers.get("X-Filename", "avatar.png"))
            U.save_avatar(user["id"], raw, fname)
            return self._json(200, {"ok": True})

        if path == "/settings/banner":
            if not user:
                return self._json(401, {"error": "auth"})
            raw = _read_body(self)
            if not raw or len(raw) > 8 * 1024 * 1024:
                return self._json(400, {"error": "图片大小需在 8MB 以内"})
            fname = unquote(self.headers.get("X-Filename", "banner.png"))
            name = U.save_banner(user["id"], raw, fname)
            return self._json(200, {"ok": True, "banner": name})

        if path == "/settings/email":
            if not user:
                return self._json(401, {"error": "auth"})
            data = _json_body(self)
            email = str(data.get("email") or "").strip().lower()
            if not U.valid_email(email):
                return self._json(400, {"error": "请填写有效的邮箱地址"})
            dup = U.exists(email=email)
            if dup and email != str(user.get("email") or "").lower():
                return self._json(400, {"error": "该邮箱已被其他账号使用"})
            uid = user.get("id")
            if not M.configured(cfg):
                U.update(uid, email=email, email_verified=False)
                return self._json(200, {"ok": True, "verified": False,
                                        "message": "邮箱已保存（服务器未配置邮件服务，未发送验证邮件）"})
            rec_bind = U.create_email_bind(uid, email)
            link = f"{self._base_url(cfg)}/settings/email/verify?token={quote(rec_bind['token'])}"
            sent = M.send_verification(cfg, email, link, user.get("username", ""))
            if not sent:
                return self._json(500, {"error": "验证邮件发送失败，请稍后重试或检查服务器 SMTP 配置"})
            return self._json(200, {"ok": True, "pending": True,
                                    "message": f"验证邮件已发送到 {email}，请点击邮件中的链接完成绑定（24 小时内有效）"})

        if path == "/settings/password":
            if not user:
                return self._json(401, {"error": "auth"})
            data = _json_body(self)
            old = str(data.get("old_password") or "")
            new = str(data.get("new_password") or "")
            confirm = str(data.get("confirm_password") if data.get("confirm_password") is not None else new)
            if len(new) < 6:
                return self._json(400, {"error": "新密码至少 6 位"})
            if new != confirm:
                return self._json(400, {"error": "两次输入的新密码不一致"})
            if user.get("is_admin") or user.get("id") == 0:
                if not C.verify_password(old, cfg.get("admin_pwhash", "")):
                    return self._json(400, {"error": "当前密码错误"})
                cfg["admin_pwhash"] = C.hash_password(new)
                C.save_config(cfg)
            else:
                rec = U.get(user["id"]) or {}
                if not C.verify_password(old, rec.get("pwhash", "")):
                    return self._json(400, {"error": "当前密码错误"})
                U.set_password(user["id"], C.hash_password(new))
            return self._json(200, {"ok": True})

        if path == "/settings/layout":
            if not user:
                return self._json(401, {"error": "auth"})
            data = _json_body(self)
            layout = U.normalize_layout(data.get("layout") or {})
            U.set_layout(user["id"], layout)
            if data.get("publish_default") and user.get("is_admin"):
                cfg["layout_defaults"] = layout
                C.save_config(cfg)
            return self._json(200, {"ok": True, "layout": layout})

        if path == "/settings/loading-fx":
            if not user:
                return self._json(401, {"error": "auth"})
            data = _json_body(self)
            enabled = data.get("enabled", True)
            if isinstance(enabled, str):
                enabled = enabled.strip().lower() not in ("0", "false", "off", "no", "")
            rec = U.set_loading_fx(user["id"], bool(enabled))
            return self._json(200, {"ok": True,
                                    "loading_fx": bool((rec or {}).get("loading_fx", True))})

        if path == "/settings/groups":
            if not user:
                return self._json(401, {"error": "auth"})
            data = _json_body(self)
            groups = data.get("groups")
            if not isinstance(groups, dict):
                return self._json(400, {"error": "分组数据无效"})
            rec = U.set_groups(user["id"], groups)
            return self._json(200, {"ok": True, "groups": (rec or {}).get("groups") or {}})

        if path == "/settings/blocked":
            if not user:
                return self._json(401, {"error": "auth"})
            data = _json_body(self)
            rec = U.set_blocked(user["id"], data.get("blocked") or [])
            return self._json(200, {"ok": True, "blocked": (rec or {}).get("blocked") or []})

        if path == "/settings/tokens/create":
            if not user:
                return self._json(401, {"error": "auth"})
            data = _json_body(self)
            raw_tok, item = U.create_token(user["id"], data.get("name") or "API Token")
            return self._json(200, {"ok": True, "token": raw_tok, "item": item})

        if path == "/settings/tokens/revoke":
            if not user:
                return self._json(401, {"error": "auth"})
            data = _json_body(self)
            ok = U.revoke_token(user["id"], data.get("id"))
            return self._json(200 if ok else 404, {"ok": ok})

        # 摄影大赛投稿（活动 id 见 query）
        if path == "/contest-api/upload":
            if not user:
                return self._json(401, {"error": "请先登录"})
            if not self._contest_ok(cfg):
                return self._json(404, {"error": "活动未上线"})
            q = parse_qs(parsed.query)
            try:
                aid = int(q.get("aid", ["0"])[0] or 0)
            except ValueError:
                aid = 0
            item = A.get(aid) if aid else A.default_photo()
            if not item or not item.get("enabled", True):
                return self._json(404, {"error": "活动不存在"})
            started, ended = A.state(item)
            if not started:
                return self._json(403, {"error": "活动尚未开始"})
            if ended:
                return self._json(403, {"error": "活动已结束"})
            length = len(_read_body(self))
            if length <= 0:
                return self._json(400, {"error": "empty"})
            title = q.get("title", [""])[0]
            raw = _read_body(self)
            fname = unquote(self.headers.get("X-Filename", "photo.jpg"))
            try:
                eid = K.add_entry(user["id"], user.get("username", ""), title, raw, fname,
                                  aid=item["id"], user=user)
            except ValueError as exc:
                return self._json(400, {"error": str(exc)})
            K.ai_vote_async(item["id"], eid)
            return self._json(200, {"ok": True, "id": eid})

        if path == "/contest-api/vote":
            data = _json_body(self)
            try:
                eid = int(data.get("id"))
            except (TypeError, ValueError):
                return self._json(400, {"error": "bad id"})
            entry = K.find(eid)
            item = A.get(entry.get("aid") if entry else 0)
            if entry and item:
                started, ended = A.state(item)
                if not started:
                    return self._json(403, {"error": "活动尚未开始"})
                if ended:
                    return self._json(403, {"error": "活动已结束"})
            voter, set_ck = (("u%d" % user["id"]), None) if user else self._voter()
            ok = K.vote(voter, eid)
            if not ok:
                return self._json(404, {"error": "not found"})
            return self._send(200, json.dumps({"ok": True}),
                              "application/json; charset=utf-8", cookie=set_ck)

        if path == "/contest-api/delete":
            if not user:
                return self._json(401, {"error": "请先登录"})
            data = _json_body(self)
            try:
                eid = int(data.get("id"))
            except (TypeError, ValueError):
                return self._json(400, {"error": "bad id"})
            ok = K.delete_own(eid, user["id"])
            if not ok and user.get("is_admin"):
                ok = K.delete_entry(eid)
            if not ok:
                return self._json(403, {"error": "只能删除自己的作品"})
            return self._json(200, {"ok": True})

        # 手机号短信验证
        if path.startswith("/sms-api/"):
            sms_cfg = cfg.get("sms") or {}
            if not sms_cfg.get("enabled", True):
                return self._json(403, {"error": "手机号验证未开启"})
            if path == "/sms-api/inbound":
                token = str(sms_cfg.get("token") or "")
                given = self.headers.get("X-Sms-Token", "")
                if not token or not hmac.compare_digest(token, given):
                    return self._json(403, {"error": "token"})
                data = _json_body(self)
                rec = SMS.inbound(data.get("from", ""), data.get("text", ""))
                return self._json(200, {"ok": True, "matched": bool(rec),
                                        "id": (rec or {}).get("id")})
            data = _json_body(self)
            if path == "/sms-api/start":
                number = str(sms_cfg.get("receive_number") or "").strip()
                if not number:
                    return self._json(400, {"error": "管理员尚未配置接收短信的号码"})
                try:
                    rec = SMS.start(user.get("id") if user else None,
                                    data.get("phone", ""),
                                    int(sms_cfg.get("ttl") or 900))
                except ValueError as exc:
                    return self._json(400, {"error": str(exc)})
                return self._json(200, {"id": rec["id"], "code": rec["code"],
                                        "number": number,
                                        "expires_in": rec["expires"] - rec["created"]})
            return self._json(404, {"error": "Not found"})

        # 私信 API
        if path.startswith("/dm-api/"):
            if not user:
                return self._json(401, {"error": "请先登录"})
            data = _json_body(self)
            if path == "/dm-api/send":
                try:
                    to_uid = int(data.get("to"))
                except (TypeError, ValueError):
                    return self._json(400, {"error": "收信人无效"})
                if not U.get(to_uid):
                    return self._json(404, {"error": "用户不存在"})
                first = DM.unread_from(to_uid, user.get("id")) == 0
                try:
                    rec = DM.send(user.get("id"), to_uid, data.get("text", ""))
                except ValueError as exc:
                    return self._json(400, {"error": str(exc)})
                if first:
                    snippet = str(rec.get("text") or "")[:60]
                    NT.add(to_uid, "dm",
                           f"{user.get('username','成员')} 给你发了私信：{snippet}",
                           f"/dm/{user.get('id')}", user.get("username", ""))
                return self._json(200, {"ok": True, "id": rec["id"]})
            if path == "/dm-api/read":
                try:
                    DM.mark_read(user.get("id"), int(data.get("uid")))
                except (TypeError, ValueError):
                    return self._json(400, {"error": "bad uid"})
                return self._json(200, {"ok": True})
            return self._json(404, {"error": "Not found"})

        # 通知 API
        if path.startswith("/notify-api/"):
            if not user:
                return self._json(401, {"error": "auth"})
            data = _json_body(self)
            if path == "/notify-api/read":
                nid = data.get("id")
                NT.mark_read(user.get("id"), nid if nid not in (None, "") else None)
                return self._json(200, {"ok": True})
            if path == "/notify-api/delete":
                try:
                    ok = NT.delete(user.get("id"), int(data.get("id")))
                except (TypeError, ValueError):
                    ok = False
                return self._json(200 if ok else 404, {"ok": ok})
            return self._json(404, {"error": "Not found"})

        # Aize 运维 API
        if path.startswith("/ops-api/"):
            if not user:
                return self._json(401, {"error": "auth"})
            data = _json_body(self)
            if path == "/ops-api/request":
                res = OPS.submit_request(user.get("id"), user.get("username", "成员"),
                                         data.get("text", ""),
                                         bool(user.get("is_admin")))
                return self._json(200 if res.get("ok") else 400, res)
            if path in ("/ops-api/approve", "/ops-api/reject"):
                if not user.get("is_admin"):
                    return self._json(403, {"error": "forbidden"})
                try:
                    aid = int(data.get("id"))
                except (TypeError, ValueError):
                    return self._json(400, {"error": "bad id"})
                if path.endswith("approve"):
                    ok, out = OPS.approve(aid, user.get("username", "管理员"))
                    return self._json(200 if ok else 400, {"ok": ok, "output": out})
                ok = OPS.reject(aid, user.get("username", "管理员"))
                return self._json(200 if ok else 400, {"ok": ok})
            if path == "/ops-api/exec":
                if not user.get("is_admin"):
                    return self._json(403, {"error": "forbidden"})
                action = str(data.get("action") or "")[:40]
                command = str(data.get("command") or "")[:300]
                if not action and not command:
                    return self._json(400, {"error": "缺少动作或命令"})
                res = OPS.request_action(action=action, command=command,
                                         requester=user.get("username", "管理员"),
                                         reason="管理员控制台")
                return self._json(200, res)
            return self._json(404, {"error": "Not found"})

        # 博客 API
        if path.startswith("/blog-api/"):
            if not self._blog_ok(cfg, user):
                return self._json(401, {"error": "auth"})
            if path == "/blog-api/upload":
                if not user:
                    return self._json(401, {"error": "请先登录"})
                length = len(_read_body(self))
                if length <= 0:
                    return self._json(400, {"error": "empty"})
                if length > B.MAX_UPLOAD:
                    return self._json(413, {"error": "文件超过 25MB"})
                raw = _read_body(self)
                fname = unquote(self.headers.get("X-Filename", "file"))
                mime = self.headers.get("Content-Type", "application/octet-stream")
                try:
                    return self._json(200, B.save_upload(raw, fname, mime, user=user))
                except ValueError as exc:
                    return self._json(413, {"error": str(exc)})
            if not user:
                return self._json(401, {"error": "请先登录"})
            data = _json_body(self)
            if path == "/blog-api/preview":
                return self._json(200, {"html": C.render_markdown(str(data.get("md") or ""))})
            if path == "/blog-api/save":
                title = str(data.get("title") or "").strip()
                if not title:
                    return self._json(400, {"error": "请填写文章标题"})
                if data.get("id"):
                    try:
                        pid = int(data.get("id"))
                    except (TypeError, ValueError):
                        return self._json(400, {"error": "文章无效"})
                    ok = B.update_post(pid, user.get("id"), title=title,
                                       md=data.get("md", ""), cover=data.get("cover", ""),
                                       media=data.get("media"),
                                       admin=bool(user.get("is_admin")),
                                       visibility=data.get("visibility"),
                                       blocked=data.get("blocked"))
                    if not ok:
                        return self._json(403, {"error": "无权修改这篇文章"})
                    CE.translate_async(f"blog:{pid}:title", title)
                    CE.translate_async(f"blog:{pid}:md", data.get("md", ""))
                    return self._json(200, {"ok": True, "id": pid})
                try:
                    pid = B.add_post(user.get("id"), user.get("username", "成员"),
                                     title, data.get("md", ""),
                                     data.get("cover", ""), data.get("media"),
                                     visibility=data.get("visibility"),
                                     blocked=data.get("blocked"))
                except ValueError as exc:
                    return self._json(400, {"error": str(exc)})
                CE.translate_async(f"blog:{pid}:title", title)
                CE.translate_async(f"blog:{pid}:md", data.get("md", ""))
                for follower in S.followers(user.get("id")):
                    if follower != user.get("id"):
                        NT.add(follower, "follow_update",
                               f"{user.get('username', '成员')} 发布了新博客：{title}",
                               f"/blog/{pid}", user.get("username", ""))
                return self._json(200, {"ok": True, "id": pid})
            if path == "/blog-api/share":
                try:
                    pid = int(data.get("id"))
                except (TypeError, ValueError):
                    return self._json(400, {"error": "文章无效"})
                post = B.get_post(pid, viewer=f"u{user['id']}")
                if not post:
                    return self._json(404, {"error": "文章不存在"})
                title = str(post.get("title") or "无标题").replace("\n", " ")[:80]
                md = f"分享博客：**{title}**\n\n[阅读全文](/blog/{pid})"
                try:
                    sid = S.add_post(user.get("id"), user.get("username", "成员"), md, [])
                except ValueError as exc:
                    return self._json(400, {"error": str(exc)})
                return self._json(200, {"ok": True, "social_id": sid})
            if path == "/blog-api/delete":
                try:
                    ok = B.delete_post(int(data.get("id")), uid=user.get("id"),
                                       admin=bool(user.get("is_admin")))
                except (TypeError, ValueError):
                    ok = False
                return self._json(200 if ok else 403, {"ok": ok})
            if path == "/blog-api/like":
                try:
                    res = B.toggle_like(int(data.get("id")), "u%d" % user["id"])
                except (TypeError, ValueError):
                    res = None
                if res is None:
                    return self._json(404, {"error": "文章不存在"})
                if res.get("liked"):
                    brief = B.post_brief(data.get("id")) or {}
                    if brief.get("uid") is not None and brief["uid"] != user.get("id"):
                        NT.add(brief["uid"], "like",
                               f"{user.get('username','成员')} 赞了你的文章：{brief.get('title','')}",
                               f"/blog/{data.get('id')}",
                               user.get("username", ""))
                return self._json(200, res)
            if path == "/blog-api/favorite":
                try:
                    res = B.toggle_favorite(int(data.get("id")), "u%d" % user["id"])
                except (TypeError, ValueError):
                    res = None
                if res is None:
                    return self._json(404, {"error": "文章不存在"})
                return self._json(200, res)
            if path == "/blog-api/comment":
                try:
                    pid_val = int(data.get("id"))
                except (TypeError, ValueError):
                    return self._json(400, {"error": "文章无效"})
                reply_to = data.get("reply_to")
                try:
                    rec = B.add_comment(pid_val, user.get("id"),
                                        user.get("username", "成员"),
                                        data.get("md", ""), reply_to=reply_to)
                except ValueError as exc:
                    return self._json(400, {"error": str(exc)})
                if not rec:
                    return self._json(404, {"error": "文章不存在"})
                CE.translate_async(f"blog:{pid_val}:c:{rec['id']}", data.get("md", ""))
                snippet = str(data.get("md") or "").strip().replace("\n", " ")[:60]
                brief = B.post_brief(pid_val) or {}
                if brief.get("uid") is not None and brief["uid"] != user.get("id"):
                    NT.add(brief["uid"], "comment",
                           f"{user.get('username','成员')} 评论了你的文章：{snippet}",
                           f"/blog/{pid_val}", user.get("username", ""))
                if reply_to not in (None, "", 0):
                    target = B.comment_brief(pid_val, reply_to) or {}
                    if (target.get("uid") is not None and target.get("uid") != user.get("id")
                            and target.get("uid") != brief.get("uid")):
                        NT.add(target["uid"], "comment",
                               f"{user.get('username','成员')} 回复了你的评论：{snippet}",
                               f"/blog/{pid_val}", user.get("username", ""))
                return self._json(200, {"ok": True, "id": rec["id"],
                                        "comment": B._comment_view(rec, f"u{user['id']}")})
            if path == "/blog-api/comment-delete":
                try:
                    ok = B.delete_comment(int(data.get("id")), int(data.get("cid")),
                                          uid=user.get("id"),
                                          admin=bool(user.get("is_admin")))
                except (TypeError, ValueError):
                    ok = False
                return self._json(200 if ok else 403, {"ok": ok})
            return self._json(404, {"error": "Not found"})

        # 社交动态 API
        if path.startswith("/social-api/"):
            if not self._social_ok(cfg, user):
                return self._json(401, {"error": "auth"})

            if path == "/social-api/upload":
                length = len(_read_body(self))
                if length <= 0:
                    return self._json(400, {"error": "empty"})
                if length > S.MAX_UPLOAD:
                    return self._json(413, {"error": "文件超过 20MB"})
                raw = _read_body(self)
                fname = unquote(self.headers.get("X-Filename", "file"))
                mime = self.headers.get("Content-Type", "application/octet-stream")
                try:
                    return self._json(200, S.save_upload(raw, fname, mime, user=user))
                except ValueError as exc:
                    return self._json(413, {"error": str(exc)})

            data = _json_body(self)
            if path == "/social-api/post":
                if not user:
                    return self._json(401, {"error": "请先登录"})
                try:
                    pid = S.add_post(user.get("id"), user.get("username", "成员"),
                                     data.get("md", ""), data.get("media"),
                                     visibility=data.get("visibility"))
                except ValueError as exc:
                    return self._json(400, {"error": str(exc)})
                CE.translate_async(f"social:{pid}:md", data.get("md", ""))
                return self._json(200, {"ok": True, "id": pid})

            if path == "/social-api/like":
                if not user:
                    return self._json(401, {"error": "请先登录"})
                try:
                    res = S.toggle_like(int(data.get("id")), "u%d" % user["id"])
                except (TypeError, ValueError):
                    res = None
                if res is None:
                    return self._json(404, {"error": "not found"})
                if res.get("liked"):
                    brief = S.post_brief(data.get("id")) or {}
                    if brief.get("uid") is not None and brief["uid"] != user.get("id"):
                        NT.add(brief["uid"], "like",
                               f"{user.get('username','成员')} 赞了你的动态：{brief.get('title','')}",
                               "/social", user.get("username", ""))
                return self._json(200, res)

            if path == "/social-api/comment":
                if not user:
                    return self._json(401, {"error": "请先登录"})
                reply_to = data.get("reply_to")
                try:
                    rec = S.add_comment(int(data.get("id")), user.get("id"),
                                        user.get("username", "成员"),
                                        data.get("md", ""), data.get("media"), reply_to=reply_to)
                except (TypeError, ValueError) as exc:
                    return self._json(400, {"error": str(exc) or "bad"})
                if not rec:
                    return self._json(404, {"error": "not found"})
                CE.translate_async(f"social:{data.get('id')}:c:{rec['id']}", data.get("md", ""))
                snippet = str(data.get("md") or "").strip().replace("\n", " ")[:60]
                brief = S.post_brief(data.get("id")) or {}
                if brief.get("uid") is not None and brief["uid"] != user.get("id"):
                    NT.add(brief["uid"], "comment",
                           f"{user.get('username','成员')} 评论了你的动态：{snippet}",
                           "/social", user.get("username", ""))
                if reply_to not in (None, "", 0):
                    target = S.comment_brief(data.get("id"), reply_to) or {}
                    if (target.get("uid") is not None and target.get("uid") != user.get("id")
                            and target.get("uid") != brief.get("uid")):
                        NT.add(target["uid"], "comment",
                               f"{user.get('username','成员')} 回复了你的评论：{snippet}",
                               "/social", user.get("username", ""))
                return self._json(200, {"ok": True, "id": rec["id"]})

            if path == "/social-api/comment-delete":
                if not user:
                    return self._json(401, {"error": "请先登录"})
                try:
                    ok = S.delete_comment(int(data.get("id")), int(data.get("cid")),
                                          uid=user["id"], admin=bool(user.get("is_admin")))
                except (TypeError, ValueError):
                    ok = False
                return self._json(200 if ok else 403, {"ok": ok})

            if path == "/social-api/follow":
                if not user:
                    return self._json(401, {"error": "请先登录"})
                try:
                    target = int(data.get("uid"))
                except (TypeError, ValueError):
                    return self._json(400, {"error": "bad uid"})
                if not U.get(target):
                    return self._json(404, {"error": "用户不存在"})
                S.set_follow(user["id"], target, bool(data.get("follow", True)))
                if data.get("follow", True) and target != user.get("id"):
                    NT.add(target, "follow",
                           f"{user.get('username','成员')} 关注了你",
                           f"/user/{user['id']}", user.get("username", ""))
                return self._json(200, {"ok": True})

            if path == "/social-api/delete":
                if not user:
                    return self._json(401, {"error": "请先登录"})
                try:
                    ok = S.delete_post(int(data.get("id")), uid=user["id"],
                                       admin=bool(user.get("is_admin")))
                except (TypeError, ValueError):
                    ok = False
                return self._json(200 if ok else 403, {"ok": ok})

            return self._json(404, {"error": "Not found"})

        # 群聊
        if path == "/chat-api/send":
            if not user:
                return self._json(401, {"error": "auth"})
            payload = _json_body(self)
            text = str(payload.get("text") or "")[:4000]
            mtype = payload.get("type") if payload.get("type") in ("text", "image", "file") else "text"
            file = payload.get("file") if isinstance(payload.get("file"), dict) else None
            if file:
                url = str(file.get("url") or "")
                if not url.startswith("/chat-file/") or not R.upload_path(url.rsplit("/", 1)[-1]):
                    return self._json(400, {"error": "invalid file"})
                file = {"name": str(file.get("name") or "file")[:120], "url": url,
                        "size": int(file.get("size") or 0),
                        "mime": str(file.get("mime") or "application/octet-stream")}
            if not text and not file:
                return self._json(400, {"error": "empty"})
            fed = bool((cfg.get("federation") or {}).get("enabled", True))
            if fed and text and not file:
                # 联邦聊天已并入聊天室：文字消息写入本地并交给最快节点转发
                msg = FED.send_chat(cfg, user, text)
            else:
                role = "admin" if user.get("is_admin") else "member"
                msg = R.add_message(user.get("username", "成员"), role, text, mtype, file,
                                    uid=user.get("id"), avatar=user.get("avatar", ""))
            if R.wants_ai(text):
                R.trigger_ai(text, user.get("username", "成员"), mode="mention")
            elif R.choose_ambient(text):
                R.trigger_ai(text, user.get("username", "成员"), mode="ambient")
            if isinstance(msg, dict) and msg.get("id") and text:
                CE.translate_async(f"chat:{msg.get('id')}:text", text)
            title = U.sponsor_state(user)["title"]
            if title:
                msg["title"] = title
            return self._json(200, {"message": msg})

        if path == "/chat-api/ai":
            if not user:
                return self._json(401, {"error": "auth"})
            started = R.trigger_ai("", user.get("username", "成员"), mode="ambient")
            return self._json(200, {"ok": bool(started)})

        if path == "/chat-api/upload":
            if not user:
                return self._json(401, {"error": "auth"})
            length = len(_read_body(self))
            if length <= 0:
                return self._json(400, {"error": "empty"})
            if length > R.MAX_UPLOAD:
                return self._json(413, {"error": "too large"})
            raw = _read_body(self)
            fname = unquote(self.headers.get("X-Filename", "file"))
            mime = self.headers.get("Content-Type", "application/octet-stream")
            try:
                meta = R.save_upload(raw, fname, mime, user=user)
            except ValueError as exc:
                return self._json(413, {"error": str(exc)})
            return self._json(200, meta)

        if path == "/chat-api/delete":
            if not user or not user.get("is_admin"):
                return self._json(403, {"error": "forbidden"})
            payload = _json_body(self)
            try:
                ok = R.delete_message(int(payload.get("id")))
            except (TypeError, ValueError):
                ok = False
            return self._json(200 if ok else 404, {"ok": ok})

        # 原生网盘写操作
        if path.startswith("/cloud-api/"):
            if not user:
                return self._json(401, {"error": "auth"})
            if not self._cloud_ok(cfg, user):
                return self._json(403, {"error": "云盘未开放"})
            if path == "/cloud-api/upload":
                try:
                    length = int(self.headers.get("Content-Length") or 0)
                except ValueError:
                    length = 0
                if length <= 0:
                    return self._json(400, {"error": "空文件"})
                q = parse_qs(parsed.query)
                target_dir = q.get("dir", ["/"])[0]
                filename = unquote(q.get("name", ["upload.bin"])[0])
                try:
                    entry, used, quota = CL.save_stream(
                        user, target_dir, filename, self.rfile, length)
                except OverflowError:
                    used, quota = U.quota_allow(user)[1:]
                    return self._json(507, {"error": "云盘空间不足", "used": used, "quota": quota})
                except ValueError as exc:
                    return self._json(400, {"error": str(exc)})
                return self._json(200, {"entry": entry, "quota": {"used": used, "limit": quota}})
            payload = _json_body(self)
            try:
                if path == "/cloud-api/mkdir":
                    rel = CL.mkdir(user, payload.get("path") or "/", payload.get("name") or "")
                    return self._json(200, {"ok": True, "path": rel})
                if path == "/cloud-api/delete":
                    CL.delete(user, payload.get("path") or "/")
                    return self._json(200, {"ok": True})
                if path == "/cloud-api/rename":
                    rel = CL.rename(user, payload.get("path") or "/", payload.get("name") or "")
                    return self._json(200, {"ok": True, "path": rel})
            except ValueError as exc:
                return self._json(400, {"error": str(exc)})
            return self._json(404, {"error": "Not found"})

        # 联邦节点操作
        if path.startswith("/federation-api/"):
            if not user:
                return self._json(401, {"error": "auth"})
            if not (cfg.get("federation") or {}).get("enabled", True):
                return self._json(403, {"error": "联邦未启用"})
            if path == "/federation-api/shared-upload":
                if not FED.share_storage_enabled(cfg):
                    return self._json(403, {"error": "本节点未开启存储共享"})
                length = len(_read_body(self))
                if length <= 0:
                    return self._json(400, {"error": "文件为空"})
                if length > 50 * 1024 * 1024:
                    return self._json(413, {"error": "文件超过 50MB"})
                raw = _read_body(self)
                fname = unquote(self.headers.get("X-Filename", "file"))
                try:
                    info = FED.shared_add(fname, raw)
                except ValueError as exc:
                    return self._json(400, {"error": str(exc)})
                return self._json(200, {"ok": True, "file": info})
            payload = _json_body(self)
            if path == "/federation-api/chat":
                try:
                    msg = FED.send_chat(cfg, user, payload.get("text") or "")
                except ValueError as exc:
                    return self._json(400, {"error": str(exc)})
                return self._json(200, {"message": msg})
            if path == "/federation-api/invite":
                if not user.get("is_admin"):
                    return self._json(403, {"error": "forbidden"})
                return self._json(200, FED.create_invite(cfg, self._base_url(cfg)))
            if path == "/federation-api/join":
                if not user.get("is_admin"):
                    return self._json(403, {"error": "forbidden"})
                try:
                    result = FED.join(cfg, str(payload.get("token") or ""),
                                      self._base_url(cfg))
                except (ValueError, OSError) as exc:
                    return self._json(400, {"error": str(exc)})
                except Exception as exc:
                    return self._json(502, {"error": f"无法连接对方节点: {exc}"})
                FED.sync_all(cfg)
                return self._json(200, result)
            if path == "/federation-api/sync":
                return self._json(200, {"added": FED.sync_all(cfg)})
            if path == "/federation-api/peer-delete":
                if not user.get("is_admin"):
                    return self._json(403, {"error": "forbidden"})
                return self._json(200, {"ok": FED.delete_peer(str(payload.get("id") or ""))})
            return self._json(404, {"error": "Not found"})

        # 管理员操作
        if path.startswith("/admin/"):
            if not user or not user.get("is_admin"):
                return self._json(403, {"error": "forbidden"})
            if path == "/admin/broadcast":
                form = _qs(self)
                token = form.get("csrf", "")
                if not C.hmac.compare_digest(token, C.csrf_token("admin", cfg.get("secret", ""))):
                    return self._redirect("/admin?tab=modules&err=" + quote("CSRF 校验失败"))
                text = str(form.get("text") or "").strip()[:280]
                link = str(form.get("link") or "").strip()[:200] or "/download"
                if not text:
                    return self._redirect("/admin?tab=modules&err=" + quote("通知内容不能为空"))
                count = 0
                for u in U.all_users():
                    if u.get("system"):
                        continue
                    if NT.add(u.get("id"), "system", text, link, user.get("username", "管理员")):
                        count += 1
                return self._redirect("/admin?tab=modules&ok=" + quote(f"已向 {count} 位用户发送通知"))
            if path == "/admin/brand-upload":
                q = parse_qs(parsed.query)
                token = self.headers.get("X-CSRF") or q.get("csrf", [""])[0]
                if not C.hmac.compare_digest(token,
                                             C.csrf_token("admin", cfg.get("secret", ""))):
                    return self._json(403, {"error": "csrf"})
                kind = q.get("kind", [""])[0]
                if kind not in ("logo", "background"):
                    return self._json(400, {"error": "无效的图片用途"})
                limit = 4 * 1024 * 1024 if kind == "logo" else 20 * 1024 * 1024
                raw = _read_body(self)
                if not raw:
                    return self._json(400, {"error": "图片为空"})
                if len(raw) > limit:
                    return self._json(413, {"error": "站标不能超过 4MB" if kind == "logo"
                                            else "背景图不能超过 20MB"})
                fname = unquote(self.headers.get("X-Filename", "image.png"))
                try:
                    name = C.save_brand_image(kind, raw, fname)
                except ValueError as exc:
                    return self._json(400, {"error": str(exc)})
                key = "site_logo" if kind == "logo" else "site_background"
                old = cfg.get(key) or ""
                cfg[key] = name
                C.save_config(cfg)
                if old and old != name:
                    C.delete_brand_image(old)
                return self._json(200, {"ok": True, "name": name, "url": f"/brand/{name}"})
            form = _qs(self)
            if not C.hmac.compare_digest(form.get("csrf", ""),
                                         C.csrf_token("admin", cfg.get("secret", ""))):
                return self._json(403, {"error": "csrf"})
            tab = form.get("tab") or "modules"

            if path == "/admin/brand-clear":
                kind = form.get("kind", "")
                key = {"logo": "site_logo", "background": "site_background"}.get(kind)
                if key:
                    old = cfg.get(key) or ""
                    cfg[key] = ""
                    C.save_config(cfg)
                    if old:
                        C.delete_brand_image(old)
                return self._redirect(f"/admin?tab=brand&ok={quote('已移除')}")

            if path == "/admin/loading-texts":
                texts = {}
                prefix = "text::"
                for k, v in form.items():
                    if not k.startswith(prefix):
                        continue
                    name = k[len(prefix):]
                    val = str(v or "").strip()[:80]
                    if name and val:
                        texts[name] = val
                cfg["loading_texts"] = texts
                C.save_config(cfg)
                return self._redirect(f"/admin?tab=brand&ok={quote('加载文字已保存')}")

            if path == "/admin/translate-en":
                started = _run_en_sync(force=form.get("force") == "1")
                return self._json(200, {"ok": True, "started": started,
                                        "stats": CE.stats()})

            if path == "/admin/save":
                if "site_title" in form:
                    cfg["site_title"] = form.get("site_title", "").strip() or C.DEFAULTS["site_title"]
                    cfg["owner_name"] = form.get("owner_name", "").strip() or C.DEFAULTS["owner_name"]
                    cfg["tagline"] = form.get("tagline", "").strip()
                    for key in ("social", "blog", "chat", "cloud", "intro"):
                        cfg["modules"].setdefault(key, {}).setdefault("enabled", True)
                        cfg["modules"].setdefault(key, {}).setdefault("public", False)
                        cfg["modules"][key]["enabled"] = f"{key}_enabled" in form
                        cfg["modules"][key]["public"] = f"{key}_public" in form
                    cfg["modules"].setdefault("chat", {})["public"] = False
                    cfg["modules"].setdefault("intro", {})["public"] = True
                    fed_cfg = cfg.setdefault("federation", {})
                    fed_cfg["auto_connect"] = "fed_auto_connect" in form
                    fed_cfg["share_storage"] = "fed_share_storage" in form
                    fed_cfg["public_url"] = (form.get("fed_public_url") or "").strip().rstrip("/")
                    fed_url = fed_cfg["public_url"]
                    if fed_url:
                        try:
                            FED._save_self_url(fed_url)
                        except Exception:
                            pass
                C.save_config(cfg)
                return self._redirect(f"/admin?tab={tab}&ok={quote('已保存')}")

            if path == "/admin/content":
                C.save_intro(form.get("intro", ""))
                C.save_humanaize(form.get("humanaize", ""))
                if "terms" in form:
                    C.save_terms(form.get("terms", ""))
                return self._redirect(f"/admin?tab=content&ok={quote('首页内容与用户协议已更新')}")

            if path == "/admin/smtp":
                cfg["email_verification"] = form.get("email_verification") == "on"
                smtp = cfg.setdefault("smtp", {})
                smtp["host"] = (form.get("smtp_host") or "").strip()
                try:
                    smtp["port"] = int(form.get("smtp_port") or 465)
                except ValueError:
                    smtp["port"] = 465
                smtp["user"] = (form.get("smtp_user") or "").strip()
                new_pw = form.get("smtp_password") or ""
                if new_pw:
                    smtp["password"] = new_pw
                if form.get("clear_smtp_password") == "1":
                    smtp["password"] = ""
                smtp["from"] = (form.get("smtp_from") or "").strip()
                smtp["ssl"] = form.get("smtp_ssl") == "on"
                smtp["starttls"] = form.get("smtp_starttls") == "on"
                C.save_config(cfg)
                return self._redirect(f"/admin?tab=register&ok={quote('邮件与注册设置已保存')}")

            if path == "/admin/sms":
                sms_cfg = cfg.setdefault("sms", {})
                sms_cfg["enabled"] = form.get("sms_enabled") == "on"
                sms_cfg["receive_number"] = (form.get("sms_number") or "").strip()
                token = (form.get("sms_token") or "").strip()
                if not token:
                    token = str(sms_cfg.get("token") or "") or secrets.token_hex(16)
                sms_cfg["token"] = token
                try:
                    sms_cfg["ttl"] = max(120, int(form.get("sms_ttl") or 15) * 60)
                except ValueError:
                    sms_cfg["ttl"] = 900
                C.save_config(cfg)
                return self._redirect(f"/admin?tab=register&ok={quote('短信验证设置已保存')}")

            if path in ("/admin/sms-confirm", "/admin/sms-reject"):
                vid = form.get("id", "")
                if path.endswith("confirm"):
                    rec = SMS.confirm(vid, user.get("username", "管理员"))
                    msg = f"已确认手机号 {rec.get('phone','')} 的验证" if rec else "记录不存在"
                else:
                    SMS.reject(vid)
                    msg = "已忽略该验证请求"
                return self._redirect(f"/admin?tab=register&ok={quote(msg)}")

            if path == "/admin/oauth":
                oauth_cfg = cfg.setdefault("oauth", {})
                oauth_cfg["enabled"] = form.get("oauth_enabled") == "on"
                providers = oauth_cfg.setdefault("providers", {})
                for name in ("github", "qq", "wechat", "generic"):
                    conf = providers.setdefault(name, {})
                    conf["enabled"] = form.get(f"oauth_{name}_enabled") == "on"
                    for field in ("client_id", "client_secret", "scope", "label",
                                  "authorize_url", "token_url", "userinfo_url",
                                  "id_field", "name_field", "avatar_field"):
                        key = f"oauth_{name}_{field}"
                        if key not in form:
                            continue
                        value = (form.get(key) or "").strip()
                        if field == "client_secret":
                            # 留空表示保留已保存的密钥，避免再次保存时被清空
                            if value:
                                conf["client_secret"] = value
                            continue
                        conf[field] = value
                C.save_config(cfg)
                return self._redirect(f"/admin?tab=register&ok={quote('第三方登录设置已保存')}")

            if path in ("/admin/pending-approve", "/admin/pending-reject"):
                token = form.get("token", "")
                pending = U.get_pending(token)
                if not pending:
                    msg = "该申请已失效"
                elif path.endswith("approve"):
                    rec = U.approve_pending(token)
                    if rec:
                        try:
                            threading.Thread(target=ensure_fb_user,
                                             args=(cfg["upstream"]["cloud"], cfg, rec),
                                             daemon=True).start()
                        except Exception:
                            pass
                        msg = f"已通过 {rec.get('username', '')} 的注册"
                    else:
                        msg = "账号或邮箱已被占用，申请已移除"
                else:
                    U.reject_pending(token)
                    msg = "已拒绝该注册申请"
                return self._redirect(f"/admin?tab=register&ok={quote(msg)}")

            if path == "/admin/contest":
                action = form.get("action", "save")
                if action == "end":
                    cfg["contest_ended"] = True
                elif action == "reopen":
                    cfg["contest_ended"] = False
                if "start" in form:
                    cfg["contest_start"] = form.get("start", "").strip()
                if form.get("deadline"):
                    cfg["contest_deadline"] = form.get("deadline")
                if "rules" in form:
                    C.save_rules(form.get("rules", ""))
                C.save_config(cfg)
                return self._redirect(f"/admin?tab=contest&ok={quote('活动设置已更新')}")

            if path == "/admin/contest-delete":
                try:
                    K.delete_entry(int(form.get("id")))
                except (TypeError, ValueError):
                    pass
                return self._redirect(f"/admin?tab=contest&ok={quote('作品已删除')}")

            if path == "/admin/activity-save":
                fields = {
                    "title": form.get("title", ""),
                    "kind": form.get("kind", "photo"),
                    "subtitle": form.get("subtitle", ""),
                    "desc": form.get("desc", ""),
                    "rules": form.get("rules", ""),
                    "start": form.get("start", ""),
                    "deadline": form.get("deadline", ""),
                    "ended": form.get("ended") == "on",
                    "enabled": form.get("enabled") == "on",
                    "show_home": form.get("show_home") == "on",
                }
                try:
                    aid = int(form.get("aid", "0") or 0)
                except ValueError:
                    aid = 0
                try:
                    A.save_item(fields, aid or None)
                    msg = "活动已保存"
                except ValueError as exc:
                    msg = str(exc)
                return self._redirect(f"/admin?tab=activities&ok={quote(msg)}")

            if path == "/admin/activity-delete":
                try:
                    aid = int(form.get("aid", "0") or 0)
                except ValueError:
                    aid = 0
                if aid:
                    A.delete(aid)
                    K.delete_by_activity(aid)
                return self._redirect(f"/admin?tab=activities&ok={quote('活动已删除')}")

            if path == "/admin/social-delete":
                try:
                    pid = int(form.get("id", "0") or 0)
                except ValueError:
                    pid = 0
                if pid:
                    S.delete_post(pid, admin=True)
                return self._redirect(f"/admin?tab=social&ok={quote('动态已删除')}")

            if path == "/admin/blog-delete":
                try:
                    pid = int(form.get("id", "0") or 0)
                except ValueError:
                    pid = 0
                if pid:
                    B.delete_post(pid, admin=True)
                return self._redirect(f"/admin?tab=social&ok={quote('博客文章已删除')}")

            if path == "/admin/aize-save":
                cfg["aize_social_enabled"] = form.get("aize_social_enabled") == "on"
                cfg["aize_chat_enabled"] = form.get("aize_chat_enabled") == "on"
                cfg["aize_ops_enabled"] = form.get("aize_ops_enabled") == "on"
                try:
                    cfg["aize_ops_interval"] = max(120, int(form.get("aize_ops_min") or 15) * 60)
                except ValueError:
                    cfg["aize_ops_interval"] = 900
                try:
                    cfg["aize_social_interval"] = max(5, int(float(form.get("aize_social_min", "60")))) * 60
                except ValueError:
                    cfg["aize_social_interval"] = 3600
                try:
                    cfg["aize_chat_interval"] = max(5, int(float(form.get("aize_chat_min", "30")))) * 60
                except ValueError:
                    cfg["aize_chat_interval"] = 1800
                feeds = [ln.strip() for ln in (form.get("aize_feeds", "") or "").splitlines()
                         if ln.strip().startswith("http")]
                cfg["aize_feeds"] = feeds
                C.save_config(cfg)
                return self._redirect(f"/admin?tab=aize&ok={quote('Aize 社交设置已保存')}")

            if path == "/admin/aize-run":
                kind = form.get("kind", "post")
                threading.Thread(target=Z.run, args=(kind,), daemon=True).start()
                label = {"post": "冲浪分享", "comment": "评论", "like": "点赞",
                         "chat": "去聊天室说话"}.get(kind, kind)
                return self._redirect(f"/admin?tab=aize&ok={quote('已让 Aize ' + label + '，稍后查看效果')}")

            if path == "/admin/password":
                current, new = form.get("current", ""), form.get("new", "")
                if not C.verify_password(current, cfg.get("admin_pwhash", "")):
                    return self._redirect(f"/admin?tab=account&ok={quote('目前密码不正确')}")
                if len(new) < 6:
                    return self._redirect(f"/admin?tab=account&ok={quote('新密码至少 6 位')}")
                cfg["admin_pwhash"] = C.hash_password(new)
                C.save_config(cfg)
                return self._redirect(f"/admin?tab=account&ok={quote('密码已更新')}")

            if path == "/admin/user-sponsor":
                try:
                    uid = int(form.get("uid"))
                    tier = int(form.get("tier", "0"))
                except (TypeError, ValueError):
                    uid, tier = 0, 0
                try:
                    days = int(form.get("days", "30"))
                except (TypeError, ValueError):
                    days = 30
                if tier not in (0, 5, 10) or not U.get(uid):
                    msg = "赞助设置无效"
                else:
                    U.set_sponsor(uid, tier, days=days,
                                  title=form.get("title", ""), source="manual")
                    msg = {0: "已取消赞助", 5: "已设为咖啡赞助者", 10: "已设为星夜赞助者"}[tier]
                return self._redirect(f"/admin?tab=users&ok={quote(msg)}")

            if path == "/admin/sponsor-config":
                cfg["afdian_user_id"] = form.get("afdian_user_id", "").strip()
                new_token = form.get("afdian_token", "").strip()
                if new_token:
                    cfg["afdian_token"] = new_token
                if form.get("clear_token") == "1":
                    cfg["afdian_token"] = ""
                C.save_config(cfg)
                return self._redirect(f"/admin?tab=sponsor&ok={quote('爱发电配置已保存')}")

            if path == "/admin/user-role":
                try:
                    uid = int(form.get("uid"))
                except (TypeError, ValueError):
                    uid = 0
                flag = form.get("admin") == "1"
                target = U.get(uid)
                if not target or target.get("system") or uid == 0:
                    msg = "该账号不可修改"
                elif user and user.get("id") == uid:
                    msg = "不能修改自己的管理员权限"
                else:
                    U.set_admin(uid, flag)
                    msg = "已设为管理员" if flag else "已取消管理员"
                return self._redirect(f"/admin?tab=users&ok={quote(msg)}")

            if path == "/admin/user-delete":
                try:
                    uid = int(form.get("uid"))
                except (TypeError, ValueError):
                    uid = 0
                if uid:
                    target = U.get(uid)
                    if target and target.get("system"):
                        return self._redirect(f"/admin?tab=users&ok={quote('系统账号不可删除')}")
                    if target:
                        try:
                            delete_fb_user(cfg["upstream"]["cloud"], target)
                        except Exception:
                            pass
                    K.delete_by_user(uid)
                    S.delete_by_user(uid)
                    B.delete_by_user(uid)
                    NT.delete_by_user(uid)
                    DM.delete_by_user(uid)
                    U.delete(uid)
                return self._redirect(f"/admin?tab=users&ok={quote('用户已删除')}")

            return self._json(404, {"error": "unknown admin action"})

        # 云盘（含登录等 POST）
        if path == "/files" or path.startswith("/files/"):
            if not self._cloud_ok(cfg, user):
                return self._json(401, {"error": "auth"})
            return self._proxy_cloud(cfg, user, self.path)

        # 其他 POST 走 Humanaize 代理（需登录）
        if self._chat_ok(cfg) and user:
            upstream = "/" if path == "/chat" else path
            if parsed.query:
                upstream += "?" + parsed.query
            if not power.ensure_ready():
                return self._json(503, {"error": "服务正在唤醒，请稍后重试"})
            return self._proxy(power.humanaize_url() or cfg["upstream"]["chat"], upstream)
        return self._json(404, {"error": "Not found"})

    # ---------- DELETE / PUT / PATCH（云盘与 Humanaize 都需要） ----------
    def do_DELETE(self):
        self._handle_write_method()

    def do_PUT(self):
        self._handle_write_method()

    def do_PATCH(self):
        self._handle_write_method()

    def _handle_write_method(self):
        cfg = C.load_config()
        user = self._current_user(cfg)
        parsed = urlsplit(self.path)
        path = parsed.path
        power.touch()

        ref = self.headers.get("Referer", "")
        if (path.startswith("/api/") or path.startswith("/static/")) and "/files" in ref:
            if not self._cloud_ok(cfg, user):
                return self._json(401, {"error": "auth"})
            return self._proxy_cloud(cfg, user, "/files" + self.path)

        if path == "/files" or path.startswith("/files/"):
            if not self._cloud_ok(cfg, user):
                return self._json(401, {"error": "auth"})
            return self._proxy_cloud(cfg, user, self.path)

        if self._chat_ok(cfg) and user:
            upstream = path
            if parsed.query:
                upstream += "?" + parsed.query
            if not power.ensure_ready():
                return self._json(503, {"error": "服务正在唤醒，请稍后重试"})
            return self._proxy(power.humanaize_url() or cfg["upstream"]["chat"], upstream)
        return self._json(404, {"error": "Not found"})

    def _proxy_cloud(self, cfg, user, path):
        base = cfg["upstream"]["cloud"]
        uid = (user or {}).get("id")
        if user and not user.get("is_admin") and self.command in ("POST", "PUT", "PATCH"):
            try:
                length = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                length = 0
            allowed, used, quota = U.quota_allow(user, length)
            if not allowed:
                msg = (f"云盘空间不足：已用 {_fmt_bytes(used)} / 上限 {_fmt_bytes(quota)}。"
                       f"在爱发电赞助 ￥10/月 可扩容到 2GB。")
                return self._json(507, {"error": msg, "used": used, "quota": quota})
        tok = fb_token_for(base, user, cfg)
        banner = ""
        if user and not user.get("is_admin"):
            used = U.usage_bytes(uid)
            quota = U.quota_for(user)
            state = U.sponsor_state(user)
            tier = f" · {_escape(state['title'])}" if state.get("title") else ""
            pct = min(100, int(used * 100 / quota)) if quota else 0
            banner = (
                '<div id="hzQuota" style="position:fixed;right:16px;bottom:16px;z-index:2147483000;'
                'background:rgba(14,17,28,.92);color:#dfe3ff;border:1px solid rgba(167,178,255,.28);'
                'border-radius:12px;padding:9px 13px;font:12px/1.6 -apple-system,BlinkMacSystemFont,'
                "'Segoe UI',sans-serif;box-shadow:0 8px 28px rgba(0,0,0,.45);backdrop-filter:blur(10px)\">"
                f'云盘 <b style="color:#fff">{_fmt_bytes(used)}</b> / {_fmt_bytes(quota)}{tier}'
                f'<div style="height:5px;border-radius:9px;background:rgba(255,255,255,.13);margin:6px 0 4px;'
                f'overflow:hidden"><div style="height:100%;width:{pct}%;background:linear-gradient(90deg,#7c8bff,#b78bff)"></div></div>'
                '<a href="/settings" style="color:#a9b4ff;text-decoration:none">查看赞助与扩容 &gt;</a></div>'
            )
        resp = self._proxy(base, path, cloud=True, token=tok,
                           token_factory=lambda force: fb_token_for(base, user, cfg, force),
                           extra_html=banner)
        if self.command in ("POST", "PUT", "PATCH", "DELETE"):
            U.invalidate_usage(uid)
        return resp

    # ---------- 反向代理 ----------
    def _proxy(self, base: str, path: str, cloud: bool = False,
               token: str = "", token_factory=None, extra_html: str = ""):
        u = urlsplit(base)
        try:
            headers = {}
            for k, v in self.headers.items():
                if k.lower() in {
                    "host", "connection", "keep-alive", "proxy-authenticate",
                    "proxy-authorization", "te", "trailers", "transfer-encoding", "upgrade",
                }:
                    continue
                headers[k] = v
            headers["X-Forwarded-Host"] = self.headers.get("Host", "")
            headers["X-Forwarded-Proto"] = "https" if self.headers.get("X-Forwarded-Proto") == "https" else "http"

            raw_body = _read_body(self)
            body = raw_body if raw_body else None

            def attempt(tok):
                h = dict(headers)
                if cloud and tok:
                    h["X-Auth"] = tok
                c = http.client.HTTPConnection(u.hostname, u.port or 80, timeout=600)
                c.request(self.command, path, body=body, headers=h)
                return c, c.getresponse()

            tok = token if cloud else ""
            conn, resp = attempt(tok)
            if cloud and resp.status == 401:
                resp.read()
                conn.close()
                tok = (token_factory(True) if token_factory else fb_token(base, force=True)) or ""
                conn, resp = attempt(tok)

            self.close_connection = True
            self.send_response_only(resp.status, resp.reason)
            ctype = resp.getheader("Content-Type", "") or ""
            is_html = "text/html" in ctype
            for k, v in resp.getheaders():
                if k.lower() in {
                    "connection", "keep-alive", "transfer-encoding", "content-length",
                    "proxy-authenticate", "proxy-authorization", "te", "trailers", "upgrade",
                }:
                    continue
                if k.lower() == "cache-control" and is_html:
                    continue
                self.send_header(k, v)
            if is_html:
                self.send_header("Cache-Control", "no-store")
            self.send_header("Connection", "close")
            self.end_headers()

            # 云盘页面：注入 JWT（跳过二次登录）与配额浮层
            if cloud and is_html and (tok or extra_html):
                raw = resp.read()
                html = raw.decode("utf-8", "replace")
                if tok:
                    snippet = ('<script>try{localStorage.setItem("jwt",%s)}catch(e){}</script>'
                               % json.dumps(tok))
                    if "<head>" in html:
                        html = html.replace("<head>", "<head>" + snippet, 1)
                    else:
                        html = snippet + html
                if extra_html:
                    if "</body>" in html:
                        html = html.replace("</body>", extra_html + "</body>", 1)
                    else:
                        html += extra_html
                self.wfile.write(html.encode("utf-8"))
                self.wfile.flush()
                conn.close()
                return

            while True:
                chunk = resp.read(8192)
                if not chunk:
                    break
                self.wfile.write(chunk)
                self.wfile.flush()
            conn.close()
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            self.close_connection = True
        except Exception as exc:
            self.close_connection = True
            try:
                self._json(502, {"error": {"message": f"上游不可用: {exc}", "type": "upstream_error"}})
            except Exception:
                pass

    def log_message(self, fmt, *args):
        try:
            with open(os.path.join(C.ROOT, "logs", "portal.log"), "a", encoding="utf-8") as f:
                f.write("%s %s\n" % (self.log_date_time_string(), fmt % args))
        except Exception:
            pass


def ensure_ai_identity():
    """确保 Aize 有管理员账号；首次创建时生成随机密码并保存到本地。"""
    rec = U.ensure_ai_admin()
    if not rec.get("pwhash"):
        pw = secrets.token_urlsafe(12)
        U.set_password(rec["id"], C.hash_password(pw))
        path = os.path.join(C.ROOT, "data", ".aize-password")
        try:
            with open(path, "w", encoding="utf-8") as f:
                f.write(pw)
            os.chmod(path, 0o600)
        except OSError:
            pass
        rec = U.get(rec["id"]) or rec
    return rec


def main():
    os.makedirs(os.path.join(C.ROOT, "logs"), exist_ok=True)
    os.makedirs(MUSIC_DIR, exist_ok=True)
    cfg = C.load_config()
    U.ensure_admin(cfg)
    FED.identity(cfg)
    ensure_ai_identity()
    for _dir in asset_dirs():
        try:
            os.makedirs(_dir, exist_ok=True)
        except OSError:
            pass
    try:
        NT.broadcast_once(
            "app_clients_2026", "system",
            "MultipleUni 手机版与 Windows 电脑版客户端已经发布，可在下载中心下载安装。",
            "/download")
    except Exception:
        pass
    try:
        threading.Thread(target=sync_fb_users, args=(cfg,), daemon=True).start()
    except Exception:
        pass
    if not os.path.exists(C.INTRO_PATH):
        C.save_intro("# 关于我\n\n你好，我是 A113N。\n\n- 这里可以写你的经历\n- 你的技能\n- 你的联络方式\n")
    if not os.path.exists(C.HUMANAIZE_PATH):
        C.save_humanaize(
            "# 关于 Humanaize\n\nHumanaize 是我打造的本机 AI 伙伴：\n\n"
            "- 30B 模型直接跑在这台服务器的 GPU 上\n"
            "- 支持语音、闲时思考与长期记忆\n"
            "- 资料留在自己手中，不经过云端\n"
        )
    if not os.path.exists(C.RULES_PATH):
        C.save_rules(
            "# 铁路摄影大赛规则\n\n"
            "1. 上传原创铁路摄影作品，禁止盗用他人照片。\n"
            "2. 每位用户可投一票，截止前可改投。\n"
            "3. 截止后票数最高者获胜。\n"
            "4. 主办方保留最终解释权。\n"
        )
    # 迁移旧的摄影大赛设置到活动记录
    photo = A.default_photo()
    if photo:
        patch = {}
        if not photo.get("rules"):
            patch["rules"] = C.load_rules()
        if not photo.get("start") and cfg.get("contest_start"):
            patch["start"] = cfg.get("contest_start", "")
        if not photo.get("deadline") and cfg.get("contest_deadline"):
            patch["deadline"] = cfg.get("contest_deadline", "")
        if patch:
            merged = dict(photo)
            merged.update(patch)
            try:
                A.save_item(merged, photo["id"])
            except ValueError:
                pass
    power.start()
    afdian.start()
    Z.start()
    OPS.start()
    try:
        threading.Thread(target=FED.heartbeat_loop, args=(C.load_config,), daemon=True).start()
    except Exception:
        pass

    def _en_loop():
        """定期把新增内容补译成英文（已缓存的条目会被跳过）。"""
        time.sleep(180)
        while True:
            try:
                CE.sync()
            except Exception:
                pass
            time.sleep(900)

    try:
        threading.Thread(target=_en_loop, daemon=True, name="EnSyncLoop").start()
    except Exception:
        pass
    httpd = ThreadingHTTPServer((LISTEN_HOST, LISTEN_PORT), Handler)
    httpd.daemon_threads = True
    print(f"[portal] listening on {LISTEN_HOST}:{LISTEN_PORT}", flush=True)
    httpd.serve_forever()


if __name__ == "__main__":
    main()
