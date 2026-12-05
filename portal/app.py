#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""家庭伺服器門戶：首頁、個人介紹、反向代理聊天室/雲盤、管理員後台。"""

import http.client
import json
import os
import socket
import shutil
import subprocess
import sys
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, quote, urlsplit

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import config as C  # noqa: E402
import ui  # noqa: E402

LISTEN_HOST = os.environ.get("PORTAL_HOST", "0.0.0.0")
LISTEN_PORT = int(os.environ.get("PORTAL_PORT", "8081"))
COOKIE = "portal_sess"

RESERVED = ("/portal.css", "/health", "/favicon.ico")


def _qs(handler):
    length = int(handler.headers.get("Content-Length", "0") or 0)
    raw = handler.rfile.read(length).decode("utf-8", "replace") if length else ""
    return {k: v[-1] for k, v in parse_qs(raw, keep_blank_values=True).items()}


def _mail_status(cfg):
    def listening(port):
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.settimeout(0.4)
        try:
            return s.connect_ex(("127.0.0.1", port)) == 0
        finally:
            s.close()

    maddy = bool(shutil.which("maddy") or os.path.exists("/usr/bin/maddy"))
    try:
        active = subprocess.run(["systemctl", "is-active", "maddy"], capture_output=True,
                                text=True, timeout=3).stdout.strip()
    except Exception:
        active = "unknown"
    return {
        "maddy（郵件服務）": ("已安裝" if maddy else "未安裝") + f" / {active}",
        "25 端口": "監聽中" if listening(25) else "未監聽",
        "587 端口": "監聽中" if listening(587) else "未監聽",
        "465 端口": "監聽中" if listening(465) else "未監聽",
        "993 端口": "監聽中" if listening(993) else "未監聽",
        "域名": cfg.get("mail_domain") or "未設定",
    }


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "A113N-Portal/1.0"

    # ---------- 基礎輸出 ----------
    def _send(self, status, body: str, ctype="text/html; charset=utf-8", extra=None, cookie=None):
        data = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        if cookie:
            self.send_header("Set-Cookie", cookie)
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def _redirect(self, location, cookie=None):
        extra = {"Location": location}
        self._send(302, "", extra=extra, cookie=cookie)

    def _json(self, status, payload):
        self._send(status, json.dumps(payload, ensure_ascii=False), "application/json; charset=utf-8")

    # ---------- 會話 ----------
    def _session_user(self):
        raw = self.headers.get("Cookie", "")
        cookie = SimpleCookie()
        try:
            cookie.load(raw)
        except Exception:
            return ""
        morsel = cookie.get(COOKIE)
        if not morsel:
            return ""
        return C.parse_session(morsel.value, C.load_config().get("secret", "")) or ""

    @staticmethod
    def _module_allowed(cfg, name, user):
        mod = cfg.get("modules", {}).get(name, {})
        if not mod.get("enabled", True):
            return False
        if mod.get("public", False):
            return True
        return bool(user)

    # ---------- 路由 ----------
    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        cfg = C.load_config()
        user = self._session_user()
        parsed = urlsplit(self.path)
        path = parsed.path

        if path == "/health":
            return self._send(200, "ok", "text/plain; charset=utf-8")
        if path == "/portal.css":
            return self._send(200, ui.CSS, "text/css; charset=utf-8")
        if path == "/favicon.ico":
            self.send_response(204)
            self.end_headers()
            return

        if path in ("/", "/home"):
            return self._send(200, ui.home_page(cfg, user))

        if path == "/intro":
            if not self._module_allowed(cfg, "intro", user):
                return self._redirect("/login?next=/intro")
            html = C.render_markdown(C.load_intro())
            return self._send(200, ui.intro_page(cfg, user, html))

        if path == "/login":
            nxt = parse_qs(parsed.query).get("next", ["/"])[0]
            return self._send(200, ui.login_page(cfg, next_url=nxt))

        if path == "/logout":
            cookie = f"{COOKIE}=; Path=/; Max-Age=0; HttpOnly; SameSite=Lax"
            return self._redirect("/", cookie=cookie)

        if path == "/admin" or path.startswith("/admin/"):
            if user != "admin":
                return self._send(200, ui.login_page(cfg, "請使用管理員帳號登入", "/admin"))
            view = dict(cfg)
            view["_intro"] = C.load_intro()
            view["_csrf"] = C.csrf_token("admin", cfg.get("secret", ""))
            tab = parse_qs(parsed.query).get("tab", ["modules"])[0]
            notice = parse_qs(parsed.query).get("ok", [""])[0]
            return self._send(200, ui.admin_page(view, user, notice=notice, tab=tab,
                                                  mail_status=_mail_status(cfg)))

        # 靜態資源之外的請求走反向代理
        if path == "/files" or path.startswith("/files/"):
            if not self._module_allowed(cfg, "cloud", user):
                return self._redirect("/login?next=/files")
            return self._proxy(cfg["upstream"]["cloud"], self.path)

        if not self._module_allowed(cfg, "chat", user):
            if path.startswith("/api/"):
                return self._json(401, {"error": {"message": "請先登入", "type": "auth_error"}})
            return self._redirect("/login?next=/chat")

        upstream_path = "/" if path == "/chat" else path
        if path == "/chat/":
            upstream_path = "/"
        if parsed.query:
            upstream_path += "?" + parsed.query
        return self._proxy(cfg["upstream"]["chat"], upstream_path)

    def do_POST(self):
        cfg = C.load_config()
        user = self._session_user()
        parsed = urlsplit(self.path)
        path = parsed.path

        if path == "/login":
            form = _qs(self)
            name = (form.get("username") or "").strip()
            pwd = form.get("password") or ""
            nxt = form.get("next") or "/"
            if not nxt.startswith("/"):
                nxt = "/"
            who = ""
            if name == cfg.get("admin_user") and C.verify_password(pwd, cfg.get("admin_pwhash", "")):
                who = "admin"
            elif name == "guest" and cfg.get("guest_pwhash") and C.verify_password(pwd, cfg["guest_pwhash"]):
                who = "guest"
            if not who:
                return self._send(401, ui.login_page(cfg, "帳號或密碼錯誤", nxt))
            token = C.issue_session(who, cfg.get("secret", ""))
            cookie = f"{COOKIE}={token}; Path=/; Max-Age=604800; HttpOnly; SameSite=Lax"
            return self._redirect(nxt, cookie=cookie)

        if path.startswith("/admin/"):
            if user != "admin":
                return self._json(403, {"error": "forbidden"})
            form = _qs(self)
            if not C.hmac.compare_digest(form.get("csrf", ""), C.csrf_token("admin", cfg.get("secret", ""))):
                return self._send(403, ui.login_page(cfg, "CSRF 校驗失敗，請重新登入", "/admin"))
            tab = form.get("tab") or "modules"

            if path == "/admin/save":
                if "site_title" in form:
                    cfg["site_title"] = form.get("site_title", "").strip() or C.DEFAULTS["site_title"]
                    cfg["owner_name"] = form.get("owner_name", "").strip() or C.DEFAULTS["owner_name"]
                    cfg["tagline"] = form.get("tagline", "").strip()
                    for key in ("chat", "cloud", "intro", "mail"):
                        cfg["modules"][key]["enabled"] = f"{key}_enabled" in form
                        cfg["modules"][key]["public"] = f"{key}_public" in form
                if "contact_email" in form:
                    cfg["contact_email"] = form.get("contact_email", "").strip()
                    cfg["mail_domain"] = form.get("mail_domain", "").strip()
                C.save_config(cfg)
                return self._redirect(f"/admin?tab={tab}&ok={quote('已保存')}")

            if path == "/admin/intro":
                C.save_intro(form.get("content", ""))
                return self._redirect(f"/admin?tab=intro&ok={quote('個人介紹已更新')}")

            if path == "/admin/password":
                current = form.get("current", "")
                new = form.get("new", "")
                if not C.verify_password(current, cfg.get("admin_pwhash", "")):
                    return self._redirect(f"/admin?tab=account&ok={quote('目前密碼不正確')}")
                if len(new) < 6:
                    return self._redirect(f"/admin?tab=account&ok={quote('新密碼至少 6 位')}")
                cfg["admin_pwhash"] = C.hash_password(new)
                C.save_config(cfg)
                return self._redirect(f"/admin?tab=account&ok={quote('密碼已更新')}")

            if path == "/admin/guest":
                pwd = form.get("guest_password", "")
                cfg["guest_pwhash"] = C.hash_password(pwd) if pwd else ""
                C.save_config(cfg)
                return self._redirect(f"/admin?tab=account&ok={quote('訪客設定已保存')}")

            return self._json(404, {"error": "unknown admin action"})

        # 其他 POST（聊天等）走聊天代理
        if not self._module_allowed(cfg, "chat", user):
            return self._json(401, {"error": {"message": "請先登入", "type": "auth_error"}})
        upstream_path = "/" if path == "/chat" else path
        if parsed.query:
            upstream_path += "?" + parsed.query
        return self._proxy(cfg["upstream"]["chat"], upstream_path)

    # ---------- 反向代理（串流，支援 SSE）----------
    def _proxy(self, base: str, path: str):
        u = urlsplit(base)
        try:
            conn = http.client.HTTPConnection(u.hostname, u.port or 80, timeout=600)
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

            body = None
            length = self.headers.get("Content-Length")
            if length:
                body = self.rfile.read(int(length))

            conn.request(self.command, path, body=body, headers=headers)
            resp = conn.getresponse()

            self.close_connection = True
            self.send_response_only(resp.status, resp.reason)
            for k, v in resp.getheaders():
                if k.lower() in {
                    "connection", "keep-alive", "transfer-encoding", "content-length",
                    "proxy-authenticate", "proxy-authorization", "te", "trailers", "upgrade",
                }:
                    continue
                self.send_header(k, v)
            self.send_header("Connection", "close")
            self.end_headers()
            while True:
                chunk = resp.read(8192)
                if not chunk:
                    break
                self.wfile.write(chunk)
                self.wfile.flush()
            conn.close()
        except (BrokenPipeError, ConnectionResetError):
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


def main():
    os.makedirs(os.path.join(C.ROOT, "logs"), exist_ok=True)
    C.load_config()
    if not os.path.exists(C.INTRO_PATH):
        C.save_intro("# 關於我\n\n你好，我是 A113N。\n\n- 這裡可以寫你的經歷\n- 你的技能\n- 你的聯絡方式\n")
    httpd = ThreadingHTTPServer((LISTEN_HOST, LISTEN_PORT), Handler)
    httpd.daemon_threads = True
    print(f"[portal] listening on {LISTEN_HOST}:{LISTEN_PORT}", flush=True)
    httpd.serve_forever()


if __name__ == "__main__":
    main()
