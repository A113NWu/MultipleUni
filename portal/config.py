# -*- coding: utf-8 -*-
"""門戶設定、認證與 Markdown 渲染（純標準庫）。"""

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

DEFAULT_ADMIN = "A113N"
DEFAULT_PASSWORD = "110624wu"

DEFAULTS = {
    "site_title": "A113N · 個人空間",
    "owner_name": "A113N",
    "tagline": "本地模型 · 私有雲 · 屬於我自己的伺服器",
    "contact_email": "",
    "mail_domain": "",
    "admin_user": DEFAULT_ADMIN,
    "admin_pwhash": "",
    "guest_pwhash": "",
    "secret": "",
    "contest_deadline": "2026-12-31T23:59",
    "contest_ended": False,
    "modules": {
        "chat": {"enabled": True, "public": False},
        "cloud": {"enabled": True, "public": False},
        "intro": {"enabled": True, "public": True},
        "contest": {"enabled": True, "public": True},
        "mail": {"enabled": True, "public": True},
    },
    "upstream": {
        "chat": "http://127.0.0.1:8082",
        "cloud": "http://127.0.0.1:8090",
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
    # 補齊新增欄位
    changed = False
    for key, value in DEFAULTS.items():
        if key not in cfg:
            cfg[key] = json.loads(json.dumps(value))
            changed = True
    for name, opts in DEFAULTS["modules"].items():
        cfg.setdefault("modules", {}).setdefault(name, dict(opts))
    for key, value in DEFAULTS["upstream"].items():
        cfg.setdefault("upstream", {}).setdefault(key, value)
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
        return "# 關於我\n\n這裡是個人介紹，可在管理員頁面上傳 Markdown 文件。\n"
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
    return _load_text(HUMANAIZE_PATH, "# 關於 Humanaize\n\nHumanaize 是我打造的本機 AI 夥伴。\n")


def save_humanaize(text):
    _save_text(HUMANAIZE_PATH, text)


def load_rules():
    return _load_text(RULES_PATH, "# 鐵路攝影大賽規則\n\n1. 上傳原創鐵路攝影作品。\n2. 每位使用者可投票一次。\n3. 截止前票數最高者獲勝。\n")


def save_rules(text):
    _save_text(RULES_PATH, text)


# ---------------- 會話 ----------------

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
    text = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"<em>\1</em>", text)
    text = re.sub(
        r"\[([^\]]+)\]\((https?://[^)\s]+)\)",
        r'<a href="\2" target="_blank" rel="noopener">\1</a>',
        text,
    )
    return text


def render_markdown(source: str) -> str:
    """極簡 Markdown → HTML（已轉義，僅支援常用語法）。"""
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
