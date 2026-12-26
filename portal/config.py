# -*- coding: utf-8 -*-
"""门户设置、认证与 Markdown 渲染（纯标准库）。"""

import base64
import hashlib
import hmac
import json
import os
import re
import secrets
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
CONFIG_PATH = os.path.join(DATA, "portal.json")
INTRO_PATH = os.path.join(DATA, "intro.md")
HUMANAIZE_PATH = os.path.join(DATA, "humanaize.md")
RULES_PATH = os.path.join(DATA, "contest_rules.md")
TERMS_PATH = os.path.join(DATA, "terms.md")
BRAND_DIR = os.path.join(DATA, "brand")

DEFAULT_ADMIN = "A113N"
DEFAULT_PASSWORD = "110624wu"

DEFAULTS = {
    "site_title": "MultipleUni",
    "owner_name": "A113N",
    "site_logo": "",
    "site_background": "",
    "loading_texts": {},
    "tagline": "去中心化联邦 · 独立网盘 · 独立聊天室",
    "admin_user": DEFAULT_ADMIN,
    "admin_pwhash": "",
    "guest_pwhash": "",
    "secret": "",
    "contest_start": "",
    "contest_deadline": "2026-12-31T23:59",
    "contest_ended": False,
    # 爱发电自动发放（留空则不启用）
    "afdian_user_id": "",
    "afdian_token": "",
    # Aize 自主社交（默认关闭，管理员开启）
    "aize_social_enabled": False,
    "aize_social_interval": 3600,
    "aize_chat_enabled": True,
    "aize_chat_interval": 1800,
    "aize_feeds": [
        "https://hnrss.org/frontpage",
        "https://www.solidot.org/index.rss",
        "https://sspai.com/feed",
    ],
    # Aize 后台运维：定时健康检查、需求处理；敏感操作进入审批队列
    "aize_ops_enabled": True,
    "aize_ops_interval": 900,
    # 注册：邮箱验证；未配置 SMTP 时转为管理员审核
    "email_verification": True,
    "smtp": {
        "host": "",
        "port": 465,
        "user": "",
        "password": "",
        "from": "",
        "ssl": True,
        "starttls": False,
    },
    # 第三方登录（OAuth 2.0）
    "oauth": {
        "enabled": True,
        "providers": {
            "github": {"enabled": False, "client_id": "", "client_secret": "",
                       "scope": "read:user", "label": "GitHub"},
            "qq": {"enabled": False, "client_id": "", "client_secret": "",
                   "scope": "get_user_info", "label": "QQ"},
            "wechat": {"enabled": False, "client_id": "", "client_secret": "",
                       "scope": "snsapi_login", "label": "微信"},
            "generic": {"enabled": False, "label": "第三方", "client_id": "",
                        "client_secret": "", "authorize_url": "", "token_url": "",
                        "userinfo_url": "", "scope": "", "id_field": "id",
                        "name_field": "name", "avatar_field": "avatar"},
        },
    },
    # 手机号验证：用户向服务器号码发送含验证码的短信，服务器通过转发接口收信
    "sms": {
        "enabled": True,
        "receive_number": "",
        "token": "",
        "ttl": 900,
    },
    "modules": {
        "social": {"enabled": True, "public": False},
        "blog": {"enabled": True, "public": False},
        "chat": {"enabled": True, "public": False},
        "cloud": {"enabled": True, "public": False},
        "intro": {"enabled": True, "public": True},
        "contest": {"enabled": True, "public": True},
    },
    "upstream": {
        "chat": "http://127.0.0.1:8082",
        "cloud": "http://127.0.0.1:8090",
    },
    # 前后端分离：跨域与外部 API 前端设置
    "api": {
        "allowed_origins": ["*"],
    },
    # 管理员分发的默认界面布局（用户可在设置→个性化里覆盖）
    "layout_defaults": {
        "nav": ["home", "social", "blog", "mc", "activities", "chat",
                "federation", "ops", "cloud"],
        "rail": ["online", "topics", "server", "notices", "blog"],
    },
    # 去中心化联邦：每台服务器保留独立网盘与聊天室，仅联邦大厅跨节点转发
    "federation": {
        "enabled": True,
        "name": "",
        "public_url": "",
        "auto_connect": True,
        "share_storage": True,
    },
}


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode(), 200_000)
    return f"{salt}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        salt, digest = stored.split("$", 1)
    except (ValueError, AttributeError):
        return False
    calc = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode(), 200_000)
    return hmac.compare_digest(calc.hex(), digest)


def _seed():
    cfg = json.loads(json.dumps(DEFAULTS))
    cfg["admin_pwhash"] = hash_password(DEFAULT_PASSWORD)
    cfg["secret"] = secrets.token_hex(32)
    return cfg


def load_config() -> dict:
    if not os.path.exists(CONFIG_PATH):
        cfg = _seed()
        save_config(cfg)
        return cfg
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        cfg = json.load(f)
    # 补齐新增栏位
    changed = False
    for key, value in DEFAULTS.items():
        if key not in cfg:
            cfg[key] = json.loads(json.dumps(value))
            changed = True
    for name, opts in DEFAULTS["modules"].items():
        cfg.setdefault("modules", {}).setdefault(name, dict(opts))
    for key, value in DEFAULTS["upstream"].items():
        cfg.setdefault("upstream", {}).setdefault(key, value)
    for key, value in DEFAULTS["federation"].items():
        cfg.setdefault("federation", {}).setdefault(key, value)
    for key, value in DEFAULTS["smtp"].items():
        cfg.setdefault("smtp", {}).setdefault(key, value)
    cfg.setdefault("oauth", {})
    cfg["oauth"].setdefault("enabled", True)
    providers = cfg["oauth"].setdefault("providers", {})
    for key, value in DEFAULTS["oauth"]["providers"].items():
        providers.setdefault(key, dict(value))
    for key, value in DEFAULTS["sms"].items():
        cfg.setdefault("sms", {}).setdefault(key, value)
    if not cfg.get("secret"):
        cfg["secret"] = secrets.token_hex(32)
        changed = True
    if not cfg.get("admin_pwhash"):
        cfg["admin_pwhash"] = hash_password(DEFAULT_PASSWORD)
        changed = True
    if changed:
        save_config(cfg)
    return cfg


def save_config(cfg: dict) -> None:
    os.makedirs(DATA, exist_ok=True)
    tmp = CONFIG_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)
    os.replace(tmp, CONFIG_PATH)
    os.chmod(CONFIG_PATH, 0o600)


def load_intro() -> str:
    if not os.path.exists(INTRO_PATH):
        return "# 关于我\n\n这里是个人介绍，可在管理员页面上传 Markdown 文件。\n"
    with open(INTRO_PATH, "r", encoding="utf-8") as f:
        return f.read()


def save_intro(text: str) -> None:
    os.makedirs(DATA, exist_ok=True)
    tmp = INTRO_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(text)
    os.replace(tmp, INTRO_PATH)


def _load_text(path, fallback):
    if not os.path.exists(path):
        return fallback
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


def _save_text(path, text):
    os.makedirs(DATA, exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(text)
    os.replace(tmp, path)


def load_humanaize():
    return _load_text(HUMANAIZE_PATH, "# 关于 Humanaize\n\nHumanaize 是我打造的本机 AI 伙伴。\n")


def save_humanaize(text):
    _save_text(HUMANAIZE_PATH, text)


def load_rules():
    return _load_text(RULES_PATH, "# 铁路摄影大赛规则\n\n1. 上传原创铁路摄影作品。\n2. 每位用户可投票一次。\n3. 截止前票数最高者获胜。\n")


def save_rules(text):
    _save_text(RULES_PATH, text)


def load_terms():
    return _load_text(
        TERMS_PATH,
        "# 用户协议\n\n欢迎使用 MultipleUni。请在注册前阅读并同意以下条款：\n\n"
        "1. 请勿发布违法、侵权或骚扰性内容。\n"
        "2. 请妥善保管账号与密码，账号行为由本人负责。\n"
        "3. 服务器会在必要时进行维护，并尽量提前公告。\n\n"
        "（管理员可在后台「用户协议」中替换本段文字。）\n",
    )


def save_terms(text):
    _save_text(TERMS_PATH, text)


# ---------------- 品牌图片 ----------------

_BRAND_MIME = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".gif": "image/gif",
    ".webp": "image/webp",
    ".bmp": "image/bmp",
    ".avif": "image/avif",
}


def _brand_image_ext(raw: bytes):
    if raw.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png"
    if raw.startswith(b"\xff\xd8"):
        return ".jpg"
    if raw.startswith((b"GIF87a", b"GIF89a")):
        return ".gif"
    if len(raw) >= 12 and raw[:4] == b"RIFF" and raw[8:12] == b"WEBP":
        return ".webp"
    if raw.startswith(b"BM"):
        return ".bmp"
    if len(raw) >= 12 and raw[4:8] == b"ftyp":
        brands = raw[8:min(len(raw), 64)]
        if b"avif" in brands or b"avis" in brands:
            return ".avif"
        if any(b in brands for b in (b"heic", b"heix", b"hevc", b"hevx", b"mif1", b"msf1")):
            raise ValueError("暂不支持 HEIC/HEIF，请先转换为 JPG 或 PNG 后上传")
    return None


def brand_mime(name: str) -> str:
    return _BRAND_MIME.get(os.path.splitext(name or "")[1].lower(), "application/octet-stream")


def save_brand_image(kind: str, raw: bytes, filename: str) -> str:
    if kind not in ("logo", "background"):
        raise ValueError("不支持的图片用途")
    if not raw:
        raise ValueError("图片为空")
    ext = _brand_image_ext(raw)
    if not ext:
        raise ValueError("无法识别的图片格式，请上传 PNG / JPG / WebP / GIF / BMP / AVIF 图片")
    os.makedirs(BRAND_DIR, exist_ok=True)
    name = f"{kind}_{int(time.time())}_{secrets.token_hex(5)}{ext}"
    with open(os.path.join(BRAND_DIR, name), "wb") as f:
        f.write(raw)
    return name


def brand_path(name: str):
    if not name or "/" in name or "\\" in name or name.startswith("."):
        return None
    p = os.path.join(BRAND_DIR, name)
    return p if os.path.isfile(p) else None


def delete_brand_image(name: str) -> None:
    p = brand_path(name)
    if p:
        try:
            os.remove(p)
        except OSError:
            pass


# ---------------- 会话 ----------------

def issue_session(user: str, secret: str, ttl: int = 7 * 86400) -> str:
    payload = base64.urlsafe_b64encode(
        json.dumps({"u": user, "exp": int(time.time()) + ttl}).encode()
    ).decode()
    sig = hmac.new(secret.encode(), payload.encode(), hashlib.sha256).hexdigest()[:32]
    return f"{payload}.{sig}"


def parse_session(token: str, secret: str):
    try:
        payload, sig = token.split(".", 1)
    except (ValueError, AttributeError):
        return None
    expect = hmac.new(secret.encode(), payload.encode(), hashlib.sha256).hexdigest()[:32]
    if not hmac.compare_digest(sig, expect):
        return None
    try:
        data = json.loads(base64.urlsafe_b64decode(payload.encode()))
    except Exception:
        return None
    if int(data.get("exp", 0)) < time.time():
        return None
    return data.get("u")


def csrf_token(user: str, secret: str) -> str:
    return hmac.new(secret.encode(), f"csrf:{user}".encode(), hashlib.sha256).hexdigest()[:32]


# ---------------- Markdown ----------------

def _escape(text: str) -> str:
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def _inline(text: str) -> str:
    text = re.sub(r"`([^`]+)`", r"<code>\1</code>", text)
    text = re.sub(r"~~([^~]+)~~", r"<del>\1</del>", text)
    text = re.sub(r"__([^_]+)__", r"<em>\1</em>", text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"<em>\1</em>", text)
    # 图片在前，避免被链接语法先匹配
    text = re.sub(
        r"!\[([^\]]*)\]\(((?:https?://|/)[^)\s]+)\)",
        r'<img src="\2" alt="\1" loading="lazy">',
        text,
    )
    text = re.sub(
        r"\[([^\]]+)\]\(((?:https?://|/)[^)\s]+)\)",
        r'<a href="\2" target="_blank" rel="noopener">\1</a>',
        text,
    )
    # 裸链接自动成链（跳过已在 href/src 中的地址）
    text = re.sub(
        r'(?<!["\'=<>])(https?://[^\s<>"\'）)]+)',
        r'<a href="\1" target="_blank" rel="noopener">\1</a>',
        text,
    )
    return text


def render_markdown(source: str) -> str:
    """极简 Markdown → HTML（已转义，仅支持常用语法）。"""
    lines = _escape(source.replace("\r\n", "\n")).split("\n")
    out, buf, in_code, in_ul, in_ol = [], [], False, False, False

    def flush_para():
        if buf:
            out.append("<p>" + _inline(" ".join(buf)) + "</p>")
            buf.clear()

    def close_lists():
        nonlocal in_ul, in_ol
        if in_ul:
            out.append("</ul>")
            in_ul = False
        if in_ol:
            out.append("</ol>")
            in_ol = False

    for raw in lines:
        line = raw.rstrip()
        if line.strip().startswith("```"):
            if in_code:
                out.append("</code></pre>")
                in_code = False
            else:
                flush_para()
                close_lists()
                out.append("<pre><code>")
                in_code = True
            continue
        if in_code:
            out.append(line)
            continue
        if not line.strip():
            flush_para()
            close_lists()
            continue
        m = re.match(r"^(#{1,6})\s+(.*)$", line)
        if m:
            flush_para()
            close_lists()
            level = len(m.group(1))
            out.append(f"<h{level}>{_inline(m.group(2))}</h{level}>")
            continue
        m = re.match(r"^\s*[-*]\s+(.*)$", line)
        if m:
            flush_para()
            if in_ol:
                out.append("</ol>")
                in_ol = False
            if not in_ul:
                out.append("<ul>")
                in_ul = True
            out.append(f"<li>{_inline(m.group(1))}</li>")
            continue
        m = re.match(r"^\s*\d+\.\s+(.*)$", line)
        if m:
            flush_para()
            if in_ul:
                out.append("</ul>")
                in_ul = False
            if not in_ol:
                out.append("<ol>")
                in_ol = True
            out.append(f"<li>{_inline(m.group(1))}</li>")
            continue
        if line.startswith("&gt;"):
            flush_para()
            close_lists()
            out.append(f"<blockquote>{_inline(line[4:].strip())}</blockquote>")
            continue
        buf.append(line.strip())
    if in_code:
        out.append("</code></pre>")
    flush_para()
    close_lists()
    return "\n".join(out)
