# -*- coding: utf-8 -*-
"""MultipleUni 去中心化联邦。

每台服务器是一个独立节点：网盘和聊天室留在本地，只有“联邦大厅”的消息
通过邀请建立的双向连接在节点之间转发。没有中心服务器，也不依赖公网域名。
"""

import base64
import hashlib
import hmac
import json
import os
import secrets
import threading
import time
import urllib.error
import urllib.request
import uuid

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FED_DIR = os.path.join(ROOT, "data", "federation")
IDENTITY_PATH = os.path.join(FED_DIR, "identity.json")
PEERS_PATH = os.path.join(FED_DIR, "peers.json")
INVITES_PATH = os.path.join(FED_DIR, "invites.json")
MESSAGES_PATH = os.path.join(FED_DIR, "messages.json")

MAX_MESSAGES = 2000
MAX_TEXT = 2000
INVITE_TTL = 7 * 86400
ONLINE_SECONDS = 120
_lock = threading.RLock()


def _load(path, default):
    if not os.path.exists(path):
        return json.loads(json.dumps(default))
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return json.loads(json.dumps(default))


def _save(path, data):
    os.makedirs(FED_DIR, exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)


def _b64(raw):
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def _unb64(text):
    pad = "=" * (-len(text) % 4)
    return base64.urlsafe_b64decode((text + pad).encode())


def _norm_url(url):
    u = (url or "").strip().rstrip("/")
    if not u.startswith(("http://", "https://")):
        raise ValueError("节点地址必须以 http:// 或 https:// 开头")
    return u


def identity(cfg):
    """返回本节点身份；首次调用时生成并持久化。"""
    cfg = cfg or {}
    name = str((cfg.get("federation") or {}).get("name") or "").strip()
    if not name:
        name = str(cfg.get("site_title") or "MultipleUni").strip()
    with _lock:
        data = _load(IDENTITY_PATH, {})
        changed = False
        if not data.get("id"):
            data["id"] = secrets.token_hex(8)
            data["created"] = int(time.time())
            changed = True
        if not data.get("secret"):
            data["secret"] = secrets.token_hex(32)
            changed = True
        if name and data.get("name") != name:
            data["name"] = name
            changed = True
        if changed:
            _save(IDENTITY_PATH, data)
        return dict(data)


def _peers():
    return _load(PEERS_PATH, {"peers": []})


def _save_peers(data):
    _save(PEERS_PATH, data)


def public_peers():
    now = int(time.time())
    out = []
    for p in _peers().get("peers", []):
        out.append({
            "id": p.get("id"),
            "name": p.get("name") or p.get("id"),
            "url": p.get("url"),
            "added": p.get("added"),
            "last_seen": p.get("last_seen", 0),
            "online": bool(p.get("last_seen") and now - int(p["last_seen"]) < ONLINE_SECONDS),
        })
    out.sort(key=lambda x: (not x["online"], x["name"].lower()))
    return out


def peer_by_id(node_id):
    for p in _peers().get("peers", []):
        if p.get("id") == node_id:
            return dict(p)
    return None


def auth_peer(node_id, secret):
    peer = peer_by_id(node_id)
    if not peer or not secret:
        return None
    if not hmac.compare_digest(str(peer.get("secret") or ""), str(secret)):
        return None
    return peer


def touch_peer(node_id):
    with _lock:
        data = _peers()
        for p in data.get("peers", []):
            if p.get("id") == node_id:
                p["last_seen"] = int(time.time())
                _save_peers(data)
                return


def delete_peer(node_id):
    with _lock:
        data = _peers()
        before = len(data.get("peers", []))
        data["peers"] = [p for p in data.get("peers", []) if p.get("id") != node_id]
        if len(data["peers"]) != before:
            _save_peers(data)
            return True
    return False


def _pair_secret(invite_secret, node_a, node_b):
    key = "|".join(sorted([str(node_a), str(node_b)]))
    return hmac.new(str(invite_secret).encode(), key.encode(), hashlib.sha256).hexdigest()


def create_invite(cfg, base_url):
    """生成一次性邀请令牌；对方用它加入本节点。"""
    ident = identity(cfg)
    inv = {
        "id": secrets.token_hex(8),
        "secret": secrets.token_hex(24),
        "created": int(time.time()),
        "exp": int(time.time()) + INVITE_TTL,
        "used": False,
    }
    with _lock:
        data = _load(INVITES_PATH, {"invites": []})
        data["invites"] = (data.get("invites", []) + [inv])[-20:]
        _save(INVITES_PATH, data)
    token = _b64(json.dumps({
        "v": 1,
        "url": _norm_url(base_url),
        "node_id": ident["id"],
        "name": ident.get("name") or "MultipleUni",
        "iid": inv["id"],
        "secret": inv["secret"],
        "exp": inv["exp"],
    }, ensure_ascii=False).encode("utf-8"))
    return {"token": token, "expires": inv["exp"], "url": base_url}


def _parse_invite(token):
    try:
        data = json.loads(_unb64((token or "").strip()))
    except Exception:
        raise ValueError("邀请码格式无效")
    if data.get("v") != 1 or not data.get("iid") or not data.get("secret"):
        raise ValueError("邀请码格式无效")
    if int(data.get("exp") or 0) < time.time():
        raise ValueError("邀请码已过期")
    return data


def accept_join(cfg, token, payload, base_url):
    """收到其他节点用邀请码发来的入网请求。payload 是对方的节点身份。"""
    data = _parse_invite(token)
    remote = {
        "node_id": str((payload or {}).get("node_id") or "")[:32],
        "name": str((payload or {}).get("name") or "")[:64],
        "url": _norm_url((payload or {}).get("url")),
    }
    if not remote["node_id"]:
        raise ValueError("节点身份无效")
    if remote["node_id"] == identity(cfg)["id"]:
        raise ValueError("不能加入自己")
    with _lock:
        invites = _load(INVITES_PATH, {"invites": []})
        target = None
        for inv in invites.get("invites", []):
            if inv.get("id") == data["iid"]:
                target = inv
                break
        if not target or target.get("used"):
            raise ValueError("邀请码已使用")
        if not hmac.compare_digest(str(target.get("secret")), str(data.get("secret"))):
            raise ValueError("邀请码无效")
        if int(target.get("exp") or 0) < time.time():
            raise ValueError("邀请码已过期")

    my = identity(cfg)
    secret = _pair_secret(data["secret"], my["id"], remote["node_id"])
    now = int(time.time())
    peer = {
        "id": remote["node_id"],
        "name": remote.get("name") or remote["node_id"],
        "url": _norm_url(remote.get("url")),
        "secret": secret,
        "added": now,
        "last_seen": now,
    }
    with _lock:
        peers = _peers()
        peers["peers"] = [p for p in peers.get("peers", []) if p.get("id") != peer["id"]]
        peers["peers"].append(peer)
        _save_peers(peers)
        invites = _load(INVITES_PATH, {"invites": []})
        for inv in invites.get("invites", []):
            if inv.get("id") == data["iid"]:
                inv["used"] = True
        _save(INVITES_PATH, invites)
    return {"ok": True, "node_id": my["id"], "name": my.get("name") or "MultipleUni",
            "url": base_url}


def _post(url, path, payload, headers=None, timeout=15):
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    h = {"Content-Type": "application/json; charset=utf-8"}
    h.update(headers or {})
    req = urllib.request.Request(_norm_url(url) + path, data=body, headers=h, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read()
    return json.loads(raw.decode("utf-8", "replace") or "{}")


def join(cfg, token, my_url):
    """用对方邀请码把本节点加入联邦。"""
    data = _parse_invite(token)
    if data.get("node_id") == identity(cfg)["id"]:
        raise ValueError("不能加入自己")
    my = identity(cfg)
    result = _post(data["url"], "/federation/v1/join", {
        "token": token,
        "node_id": my["id"],
        "name": my.get("name") or "MultipleUni",
        "url": _norm_url(my_url),
    })
    if not result.get("ok"):
        raise ValueError(result.get("error") or "对方拒绝了入网请求")
    secret = _pair_secret(data["secret"], my["id"], data["node_id"])
    now = int(time.time())
    peer = {
        "id": data["node_id"],
        "name": result.get("name") or data.get("name") or data["node_id"],
        "url": _norm_url(result.get("url") or data["url"]),
        "secret": secret,
        "added": now,
        "last_seen": now,
    }
    with _lock:
        peers = _peers()
        peers["peers"] = [p for p in peers.get("peers", []) if p.get("id") != peer["id"]]
        peers["peers"].append(peer)
        _save_peers(peers)
    return {"peer": {k: v for k, v in peer.items() if k != "secret"}}


# ---------------- 联邦聊天消息 ----------------

def _load_messages():
    return _load(MESSAGES_PATH, {"messages": []})


def messages_since(since_id=0):
    try:
        since_id = int(since_id or 0)
    except (TypeError, ValueError):
        since_id = 0
    with _lock:
        msgs = _load_messages().get("messages", [])
    return [m for m in msgs if int(m.get("id") or 0) > since_id]


def _append(messages):
    """按 origin_id 去重追加，返回真正新增的消息。"""
    with _lock:
        data = _load_messages()
        existing = {m.get("origin_id") for m in data.get("messages", [])}
        next_id = max([int(m.get("id") or 0) for m in data.get("messages", [])] + [0]) + 1
        added = []
        for raw in messages:
            oid = str(raw.get("origin_id") or "")
            text = str(raw.get("text") or "")[:MAX_TEXT]
            if not oid or oid in existing or not text:
                continue
            msg = {
                "id": next_id,
                "origin_id": oid,
                "origin_node": str(raw.get("origin_node") or "")[:32],
                "origin_name": str(raw.get("origin_name") or "")[:64],
                "name": str(raw.get("name") or "成员")[:64],
                "text": text,
                "ts": int(raw.get("ts") or time.time()),
            }
            data.setdefault("messages", []).append(msg)
            existing.add(oid)
            added.append(msg)
            next_id += 1
        if added:
            data["messages"] = data["messages"][-MAX_MESSAGES:]
            _save(MESSAGES_PATH, data)
        return added


def add_local(cfg, user, text):
    text = str(text or "").strip()[:MAX_TEXT]
    if not text:
        raise ValueError("消息为空")
    ident = identity(cfg)
    msg = {
        "origin_id": f"{ident['id']}:{uuid.uuid4().hex}",
        "origin_node": ident["id"],
        "origin_name": ident.get("name") or "MultipleUni",
        "name": str((user or {}).get("username") or "成员")[:64],
        "text": text,
        "ts": int(time.time()),
    }
    added = _append([msg])
    if added:
        broadcast(added)
        return added[0]
    raise ValueError("消息未写入")


def ingest(peer, messages):
    """接收并去重；返回新增消息，供继续转发。"""
    if not isinstance(messages, list):
        return []
    safe = []
    for m in messages[:200]:
        if isinstance(m, dict):
            safe.append(m)
    added = _append(safe)
    if added:
        touch_peer((peer or {}).get("id"))
    return added


def _push_peer(peer, messages):
    try:
        _post(peer["url"], "/federation/v1/push", {"messages": messages}, headers={
            "X-Node-Id": _identity_id(),
            "X-Node-Secret": peer.get("secret", ""),
        }, timeout=12)
        touch_peer(peer.get("id"))
    except Exception:
        pass


def _identity_id():
    return _load(IDENTITY_PATH, {}).get("id") or ""


def broadcast(messages, exclude=None):
    """异步把消息推给所有直连节点，实现多跳转发。"""
    if not messages:
        return
    peers = [p for p in _peers().get("peers", []) if p.get("id") != exclude]
    for peer in peers:
        threading.Thread(target=_push_peer, args=(peer, messages), daemon=True).start()


def sync_peer(peer):
    try:
        result = _post(peer["url"], "/federation/v1/sync", {}, headers={
            "X-Node-Id": _identity_id(),
            "X-Node-Secret": peer.get("secret", ""),
        }, timeout=20)
        added = ingest(peer, result.get("messages") or [])
        if added:
            # 同步来的历史消息不再广播，避免全网红包风暴
            touch_peer(peer.get("id"))
        return len(added)
    except Exception:
        return 0


def sync_all():
    total = 0
    for peer in _peers().get("peers", []):
        total += sync_peer(peer)
    return total


def ping_peer(peer):
    try:
        _post(peer["url"], "/federation/v1/ping", {}, headers={
            "X-Node-Id": _identity_id(),
            "X-Node-Secret": peer.get("secret", ""),
        }, timeout=8)
        touch_peer(peer.get("id"))
        return True
    except Exception:
        return False


def heartbeat_loop(cfg_loader, interval=60):
    """周期性探活，让联邦页面能区分在线/离线节点。"""
    while True:
        try:
            cfg = cfg_loader() or {}
            if (cfg.get("federation") or {}).get("enabled", True):
                for peer in _peers().get("peers", []):
                    threading.Thread(target=ping_peer, args=(peer,), daemon=True).start()
        except Exception:
            pass
        time.sleep(interval)


def status(cfg, base_url=""):
    ident = identity(cfg)
    peers = public_peers()
    return {
        "enabled": bool((cfg.get("federation") or {}).get("enabled", True)),
        "node": {
            "id": ident["id"],
            "name": ident.get("name") or "MultipleUni",
            "url": base_url,
        },
        "peers": peers,
        "peer_count": len(peers),
        "message_count": len(_load_messages().get("messages", [])),
    }
