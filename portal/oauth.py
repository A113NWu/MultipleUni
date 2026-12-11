# -*- coding: utf-8 -*-
"""第三方登录（OAuth 2.0）：QQ / 微信 / 通用提供方（纯标准库）。"""

import base64
import hashlib
import hmac
import json
import secrets
import time
import urllib.parse
import urllib.request

PROVIDERS = ("github", "qq", "wechat", "generic")

GITHUB_AUTHORIZE = "https://github.com/login/oauth/authorize"
GITHUB_TOKEN = "https://github.com/login/oauth/access_token"
GITHUB_USERINFO = "https://api.github.com/user"

QQ_AUTHORIZE = "https://graph.qq.com/oauth2.0/authorize"
QQ_TOKEN = "https://graph.qq.com/oauth2.0/token"
QQ_OPENID = "https://graph.qq.com/oauth2.0/me"
QQ_USERINFO = "https://graph.qq.com/user/get_user_info"

WECHAT_AUTHORIZE = "https://open.weixin.qq.com/connect/qrconnect"
WECHAT_TOKEN = "https://api.weixin.qq.com/sns/oauth2/access_token"
WECHAT_USERINFO = "https://api.weixin.qq.com/sns/userinfo"

DEFAULT_LABELS = {"github": "GitHub", "qq": "QQ", "wechat": "微信", "generic": "第三方"}


def _provider(cfg, name):
    return ((cfg.get("oauth") or {}).get("providers") or {}).get(name) or {}


def enabled(cfg, name):
    oauth = cfg.get("oauth") or {}
    if not oauth.get("enabled", True):
        return False
    conf = _provider(cfg, name)
    if not conf.get("enabled"):
        return False
    if name == "generic":
        return bool(conf.get("client_id") and conf.get("authorize_url")
                    and conf.get("token_url") and conf.get("userinfo_url"))
    return bool(conf.get("client_id") and conf.get("client_secret"))


def enabled_list(cfg):
    """返回可在登录页展示的提供方列表。"""
    out = []
    for name in PROVIDERS:
        if enabled(cfg, name):
            conf = _provider(cfg, name)
            out.append({"key": name, "label": conf.get("label") or DEFAULT_LABELS[name]})
    return out


# ---------------- state 签名 ----------------

def _sign(secret, payload):
    return hmac.new(secret.encode(), payload.encode(), hashlib.sha256).hexdigest()[:32]


def make_state(secret, provider, uid=None, ttl=600):
    raw = json.dumps({"p": provider, "u": uid, "ts": int(time.time()),
                      "n": secrets.token_hex(8)},
                     separators=(",", ":")).encode()
    payload = base64.urlsafe_b64encode(raw).decode()
    return f"{payload}.{_sign(secret, payload)}"


def parse_state(secret, state):
    try:
        payload, sig = (state or "").split(".", 1)
    except (ValueError, AttributeError):
        return None
    if not hmac.compare_digest(_sign(secret, payload), sig):
        return None
    try:
        data = json.loads(base64.urlsafe_b64decode(payload.encode()).decode())
    except Exception:
        return None
    if int(time.time()) - int(data.get("ts") or 0) > 600:
        return None
    return data


# ---------------- HTTP ----------------

def _get(url, params, timeout=15):
    full = url + ("&" if "?" in url else "?") + urllib.parse.urlencode(params)
    req = urllib.request.Request(full, headers={"Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", "replace")


def _json_or_none(text):
    text = (text or "").strip()
    try:
        return json.loads(text)
    except Exception:
        pass
    start, end = text.find("{"), text.rfind("}")
    if start >= 0 and end > start:
        try:
            return json.loads(text[start:end + 1])
        except Exception:
            return None
    return None


def authorize_url(cfg, provider, redirect_uri, state):
    conf = _provider(cfg, provider)
    if provider == "github":
        return GITHUB_AUTHORIZE + "?" + urllib.parse.urlencode({
            "client_id": conf.get("client_id", ""),
            "redirect_uri": redirect_uri, "state": state,
            "scope": conf.get("scope") or "read:user",
        })
    if provider == "qq":
        return QQ_AUTHORIZE + "?" + urllib.parse.urlencode({
            "response_type": "code", "client_id": conf.get("client_id", ""),
            "redirect_uri": redirect_uri, "state": state,
            "scope": conf.get("scope") or "get_user_info",
        })
    if provider == "wechat":
        query = urllib.parse.urlencode({
            "appid": conf.get("client_id", ""), "redirect_uri": redirect_uri,
            "response_type": "code", "scope": conf.get("scope") or "snsapi_login",
            "state": state,
        })
        return WECHAT_AUTHORIZE + "?" + query + "#wechat_redirect"
    return conf.get("authorize_url", "") + "?" + urllib.parse.urlencode({
        "response_type": "code", "client_id": conf.get("client_id", ""),
        "redirect_uri": redirect_uri, "state": state,
        "scope": conf.get("scope") or "",
    })


def exchange(cfg, provider, code, redirect_uri):
    """用授权码换用户资料：{external_id, name, avatar, raw}；失败返回 None。"""
    conf = _provider(cfg, provider)
    try:
        if provider == "github":
            text = _get(GITHUB_TOKEN, {
                "client_id": conf.get("client_id", ""),
                "client_secret": conf.get("client_secret", ""),
                "code": code, "redirect_uri": redirect_uri,
            })
            token = _json_or_none(text) or {}
            access = token.get("access_token")
            if not access:
                return None
            req = urllib.request.Request(
                GITHUB_USERINFO,
                headers={"Authorization": f"token {access}",
                         "Accept": "application/vnd.github+json",
                         "User-Agent": "MultipleUni"})
            with urllib.request.urlopen(req, timeout=15) as resp:
                info = json.loads(resp.read().decode("utf-8", "replace"))
            if not info.get("id"):
                return None
            return {"external_id": str(info.get("id")),
                    "name": str(info.get("login") or "GitHub 用户")[:16],
                    "avatar": str(info.get("avatar_url") or ""), "raw": info}
        if provider == "qq":
            text = _get(QQ_TOKEN, {
                "grant_type": "authorization_code",
                "client_id": conf.get("client_id", ""),
                "client_secret": conf.get("client_secret", ""),
                "code": code, "redirect_uri": redirect_uri, "fmt": "json",
            })
            token = _json_or_none(text) or {}
            access = token.get("access_token")
            if not access:
                return None
            me = _json_or_none(_get(QQ_OPENID,
                                    {"access_token": access, "fmt": "json"})) or {}
            openid = me.get("openid")
            if not openid:
                return None
            info = _json_or_none(_get(QQ_USERINFO, {
                "access_token": access,
                "oauth_consumer_key": conf.get("client_id", ""),
                "openid": openid, "fmt": "json",
            })) or {}
            avatar = info.get("figureurl_qq_1") or info.get("figureurl_qq_2") or ""
            return {"external_id": str(openid),
                    "name": str(info.get("nickname") or "QQ用户")[:16],
                    "avatar": avatar, "raw": info}
        if provider == "wechat":
            token = _json_or_none(_get(WECHAT_TOKEN, {
                "appid": conf.get("client_id", ""),
                "secret": conf.get("client_secret", ""),
                "code": code, "grant_type": "authorization_code",
            })) or {}
            access, openid = token.get("access_token"), token.get("openid")
            if not access or not openid:
                return None
            info = _json_or_none(_get(WECHAT_USERINFO,
                                      {"access_token": access, "openid": openid})) or {}
            return {"external_id": str(openid),
                    "name": str(info.get("nickname") or "微信用户")[:16],
                    "avatar": str(info.get("headimgurl") or ""), "raw": info}
        token = _json_or_none(_get(conf.get("token_url", ""), {
            "grant_type": "authorization_code",
            "client_id": conf.get("client_id", ""),
            "client_secret": conf.get("client_secret", ""),
            "code": code, "redirect_uri": redirect_uri,
        })) or {}
        access = token.get("access_token")
        if not access:
            return None
        info = _json_or_none(_get(conf.get("userinfo_url", ""),
                                  {"access_token": access})) or {}
        ext = info.get(conf.get("id_field") or "id")
        if not ext:
            return None
        return {"external_id": str(ext),
                "name": str(info.get(conf.get("name_field") or "name") or "成员")[:16],
                "avatar": str(info.get(conf.get("avatar_field") or "avatar") or ""),
                "raw": info}
    except Exception:
        return None
