# -*- coding: utf-8 -*-
"""MultipleUni 去中心化联邦。

每台服务器是一个独立节点：网盘和聊天室数据留在本地。聊天室里的消息会通过
联邦转发给其他节点；节点之间用邀请建立双向连接，并根据实测延迟选择最快的
服务器作为下一跳转发节点，没有中心服务器。
"""

import base64
import hashlib
import hmac
import json
import os
import secrets
import shutil
import threading
import time
import urllib.error
import urllib.request
import uuid

import chatroom as R

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FED_DIR = os.path.join(ROOT, "data", "federation")
IDENTITY_PATH = os.path.join(FED_DIR, "identity.json")
PEERS_PATH = os.path.join(FED_DIR, "peers.json")
INVITES_PATH = os.path.join(FED_DIR, "invites.json")
SHARED_DIR = os.path.join(FED_DIR, "shared")
SELF_URL_PATH = os.path.join(FED_DIR, "self_url.txt")
MAX_SHARED = 50 * 1024 * 1024

MAX_TEXT = 2000
INVITE_TTL = 7 * 86400
ONLINE_SECONDS = 120
DEFAULT_LATENCY = 9999
_lock = threading.RLock()
_forwarded = set()
_forwarded_lock = threading.Lock()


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


def _online(peer, now=None):
    now = int(now or time.time())
    try:
        return bool(peer.get("last_seen") and now - int(peer["last_seen"]) < ONLINE_SECONDS)
    except (TypeError, ValueError):
        return False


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
            "online": _online(p, now),
            "latency_ms": p.get("latency_ms"),
        })
    out.sort(key=lambda x: (not x["online"], x.get("latency_ms") or DEFAULT_LATENCY,
                            (x["name"] or "").lower()))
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


def _update_latency(node_id, latency_ms):
    """指数移动平均，避免单次抖动影响转发节点选择。"""
    with _lock:
        data = _peers()
        for p in data.get("peers", []):
            if p.get("id") != node_id:
                continue
            try:
                old = int(p.get("latency_ms"))
            except (TypeError, ValueError):
                old = None
            p["latency_ms"] = int(latency_ms if old is None else old * 0.6 + latency_ms * 0.4)
            p["last_seen"] = int(time.time())
            _save_peers(data)
            return


def _ordered_peers(exclude=None, path=None):
    """按在线状态与实测延迟排序，最快的节点排前面。"""
    blocked = set(path or [])
    now = int(time.time())
    peers = []
    for p in _peers().get("peers", []):
        if p.get("id") in blocked or p.get("id") == exclude:
            continue
        peers.append(dict(p))
    peers.sort(key=lambda p: (
        0 if _online(p, now) else 1,
        int(p.get("latency_ms") or DEFAULT_LATENCY),
        -int(p.get("last_seen") or 0),
    ))
    return peers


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
        "latency_ms": None,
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
    if auto_connect_enabled(cfg):
        threading.Thread(target=auto_discover, args=(cfg, base_url), daemon=True).start()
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
        "latency_ms": None,
    }
    with _lock:
        peers = _peers()
        peers["peers"] = [p for p in peers.get("peers", []) if p.get("id") != peer["id"]]
        peers["peers"].append(peer)
        _save_peers(peers)
    if auto_connect_enabled(cfg):
        threading.Thread(target=auto_discover, args=(cfg, my_url), daemon=True).start()
    return {"peer": {k: v for k, v in peer.items() if k != "secret"}}


# ---------------- 聊天室与低延迟转发 ----------------

def _identity_id():
    return _load(IDENTITY_PATH, {}).get("id") or ""


def _envelope(msg, relay="", path=None):
    return {
        "origin_id": str(msg.get("origin_id") or ""),
        "origin_node": str(msg.get("origin_node") or "")[:32],
        "origin_name": str(msg.get("origin_name") or "")[:64],
        "name": str(msg.get("name") or "成员")[:64],
        "text": str(msg.get("text") or "")[:MAX_TEXT],
        "ts": int(msg.get("ts") or time.time()),
        "relay": str(relay or ""),
        "path": list(path or []),
    }


def federated_messages(since_id=0):
    """聊天室中带联邦来源的消息（含本机用户发出的消息）。"""
    return [m for m in R.messages_since(since_id) if m.get("origin_id")]


def messages_since(since_id=0):
    return federated_messages(since_id)


def send_chat(cfg, user, text):
    """把聊天室消息写入本地，并交给最快的联邦节点转发。"""
    text = str(text or "").strip()[:MAX_TEXT]
    if not text:
        raise ValueError("消息为空")
    ident = identity(cfg)
    oid = f"{ident['id']}:{uuid.uuid4().hex}"
    role = "admin" if (user or {}).get("is_admin") else "member"
    msg = R.add_message(
        (user or {}).get("username") or "成员", role, text,
        uid=(user or {}).get("id"), avatar=(user or {}).get("avatar") or "",
        scope="federation", origin_id=oid,
        origin_node=ident["id"], origin_name=ident.get("name") or "MultipleUni",
    )
    threading.Thread(target=broadcast, args=(cfg, msg), daemon=True).start()
    return msg


def _push_peer(peer, messages):
    t0 = time.monotonic()
    try:
        _post(peer["url"], "/federation/v1/push", {"messages": messages}, headers={
            "X-Node-Id": _identity_id(),
            "X-Node-Secret": peer.get("secret", ""),
        }, timeout=12)
        _update_latency(peer.get("id"), max(1, int((time.monotonic() - t0) * 1000)))
        return True
    except Exception:
        return False


def broadcast(cfg, msg, exclude=None, path=None):
    """选最快节点作为主转发节点；其余直连节点只收不发，避免重复风暴。

    如果最快的节点不可达，自动尝试下一快的节点。
    """
    if not (cfg.get("federation") or {}).get("enabled", True):
        return
    me = identity(cfg)["id"]
    path = list(path or [])
    peers = _ordered_peers(exclude=exclude, path=path)
    if not peers:
        return

    relay = None
    for peer in peers:
        if _push_peer(peer, [_envelope(msg, relay=peer["id"], path=path)]):
            relay = peer
            break
    if not relay:
        return

    for peer in peers:
        if peer["id"] == relay["id"]:
            continue
        threading.Thread(
            target=_push_peer,
            args=(peer, [_envelope(msg, relay=relay["id"], path=path)]),
            daemon=True,
        ).start()


def ingest(cfg, peer, messages):
    """接收联邦消息；只有被指定为 relay 的节点才继续向下一跳转发。"""
    me = identity(cfg)["id"]
    added = []
    for raw in (messages or [])[:200]:
        if not isinstance(raw, dict):
            continue
        origin_id = str(raw.get("origin_id") or "")
        msg, created = R.add_federated(
            origin_id, raw.get("name"), raw.get("text"), raw.get("ts"),
            raw.get("origin_node"), raw.get("origin_name"),
        )
        if created and msg:
            added.append((msg, raw))
        if not msg or str(raw.get("relay") or "") != me:
            continue
        # 即使消息已从其他路径到达，只要本次被指定为 relay，仍然继续转发一次。
        key = (origin_id, me)
        with _forwarded_lock:
            if key in _forwarded:
                continue
            if len(_forwarded) > 5000:
                _forwarded.clear()
            _forwarded.add(key)
        next_path = list(raw.get("path") or []) + [(peer or {}).get("id")]
        threading.Thread(
            target=broadcast,
            args=(cfg, msg),
            kwargs={"exclude": (peer or {}).get("id"), "path": next_path},
            daemon=True,
        ).start()
    if added:
        touch_peer((peer or {}).get("id"))
    return [m for m, _ in added]


def sync_payload():
    return [_envelope(m) for m in federated_messages(0)[-300:]]


def sync_peer(cfg, peer):
    try:
        result = _post(peer["url"], "/federation/v1/sync", {}, headers={
            "X-Node-Id": _identity_id(),
            "X-Node-Secret": peer.get("secret", ""),
        }, timeout=20)
        added = ingest(cfg, peer, result.get("messages") or [])
        if added:
            touch_peer(peer.get("id"))
        return len(added)
    except Exception:
        return 0


def sync_all(cfg):
    total = 0
    for peer in _peers().get("peers", []):
        total += sync_peer(cfg, peer)
    return total


def ping_peer(peer):
    t0 = time.monotonic()
    try:
        _post(peer["url"], "/federation/v1/ping", {}, headers={
            "X-Node-Id": _identity_id(),
            "X-Node-Secret": peer.get("secret", ""),
        }, timeout=8)
        _update_latency(peer.get("id"), max(1, int((time.monotonic() - t0) * 1000)))
        return True
    except Exception:
        return False


def heartbeat_loop(cfg_loader, interval=30):
    """周期性探活并更新到各节点的延迟，用于选择最快转发节点。"""
    tick = 0
    while True:
        try:
            cfg = cfg_loader() or {}
            if (cfg.get("federation") or {}).get("enabled", True):
                for peer in _peers().get("peers", []):
                    threading.Thread(target=ping_peer, args=(peer,), daemon=True).start()
                tick += 1
                if tick % 10 == 0 and auto_connect_enabled(cfg):
                    threading.Thread(target=auto_discover, args=(cfg,), daemon=True).start()
        except Exception:
            pass
        time.sleep(interval)


def status(cfg, base_url=""):
    if base_url and not (cfg.get("federation") or {}).get("public_url"):
        try:
            _save_self_url(base_url)
        except (OSError, ValueError):
            pass
    ident = identity(cfg)
    peers = public_peers()
    ordered = _ordered_peers()
    relay = None
    if ordered:
        best = ordered[0]
        relay = {
            "id": best.get("id"),
            "name": best.get("name") or best.get("id"),
            "url": best.get("url"),
            "latency_ms": best.get("latency_ms"),
        }
    return {
        "enabled": bool((cfg.get("federation") or {}).get("enabled", True)),
        "auto_connect": auto_connect_enabled(cfg),
        "share_storage": share_storage_enabled(cfg),
        "node": {
            "id": ident["id"],
            "name": ident.get("name") or "MultipleUni",
            "url": base_url,
        },
        "peers": peers,
        "peer_count": len(peers),
        "relay": relay,
        "message_count": len(federated_messages(0)),
        "storage": storage_stats(),
    }


# ---------------- 自动互联 ----------------

_auto_lock = threading.Lock()
_auto_attempts = {}
AUTO_RETRY = 600


def auto_connect_enabled(cfg):
    return bool((cfg.get("federation") or {}).get("auto_connect", True))


def share_storage_enabled(cfg):
    return bool((cfg.get("federation") or {}).get("share_storage", True))


def _save_self_url(url):
    url = _norm_url(url)
    if not url:
        return
    os.makedirs(FED_DIR, exist_ok=True)
    with open(SELF_URL_PATH, "w", encoding="utf-8") as f:
        f.write(url)


def my_public_url(cfg, base_url=""):
    fed = cfg.get("federation") or {}
    url = str(fed.get("public_url") or "").strip().rstrip("/")
    if url:
        return url
    if base_url:
        return str(base_url).strip().rstrip("/")
    try:
        with open(SELF_URL_PATH, "r", encoding="utf-8") as f:
            return f.read().strip().rstrip("/")
    except OSError:
        return ""


def gossip_payload(cfg, base_url=""):
    """返回本节点身份与已知节点，供邻居发现更多节点。"""
    ident = identity(cfg)
    return {
        "node": {"id": ident["id"], "name": ident.get("name") or "MultipleUni",
                 "url": my_public_url(cfg, base_url)},
        "peers": [{"id": p.get("id"), "name": p.get("name"), "url": p.get("url")}
                  for p in public_peers()],
    }


def autojoin_accept(cfg, payload, base_url=""):
    """其他节点自动握手：对方主动提供共享密钥，本节点记录为邻居。"""
    if not auto_connect_enabled(cfg):
        raise ValueError("本节点已关闭自动互联")
    remote_id = str((payload or {}).get("node_id") or "")[:64]
    secret = str((payload or {}).get("secret") or "")
    if not remote_id or len(secret) < 32:
        raise ValueError("节点信息无效")
    url = _norm_url((payload or {}).get("url"))
    me = identity(cfg)
    if remote_id == me["id"]:
        raise ValueError("不能连接自己")
    now = int(time.time())
    peer = {
        "id": remote_id,
        "name": str((payload or {}).get("name") or remote_id)[:64],
        "url": url,
        "secret": secret,
        "added": now,
        "last_seen": now,
        "latency_ms": None,
        "auto": True,
    }
    with _lock:
        peers = _peers()
        peers["peers"] = [p for p in peers.get("peers", []) if p.get("id") != peer["id"]]
        peers["peers"].append(peer)
        _save_peers(peers)
    threading.Thread(target=auto_discover, args=(cfg, base_url), daemon=True).start()
    return {"ok": True, "node": {"id": me["id"], "name": me.get("name") or "MultipleUni",
                                 "url": my_public_url(cfg, base_url)}}


def _autojoin_one(cfg, target, my_url):
    ident = identity(cfg)
    secret = secrets.token_hex(24)
    try:
        result = _post(target["url"], "/federation/v1/autojoin", {
            "node_id": ident["id"],
            "name": ident.get("name") or "MultipleUni",
            "url": my_url,
            "secret": secret,
        }, timeout=10)
    except Exception:
        return False
    node = result.get("node") or {}
    if not result.get("ok") or str(node.get("id") or "") != target["id"]:
        return False
    now = int(time.time())
    peer = {
        "id": target["id"],
        "name": node.get("name") or target.get("name") or target["id"],
        "url": _norm_url(node.get("url") or target["url"]),
        "secret": secret,
        "added": now,
        "last_seen": now,
        "latency_ms": None,
        "auto": True,
    }
    with _lock:
        peers = _peers()
        peers["peers"] = [p for p in peers.get("peers", []) if p.get("id") != peer["id"]]
        peers["peers"].append(peer)
        _save_peers(peers)
    return True


def auto_discover(cfg, base_url=""):
    """向邻居询问其节点列表，与未知节点自动建立双向连接。"""
    if not auto_connect_enabled(cfg):
        return 0
    if not (cfg.get("federation") or {}).get("enabled", True):
        return 0
    my_url = my_public_url(cfg, base_url)
    if not my_url:
        return 0
    me = identity(cfg)["id"]
    known = {p.get("id") for p in _peers().get("peers", [])}
    known.add(me)
    candidates = {}
    for peer in list(_peers().get("peers", [])):
        try:
            data = _post(peer["url"], "/federation/v1/gossip", {}, headers={
                "X-Node-Id": _identity_id(),
                "X-Node-Secret": peer.get("secret", ""),
            }, timeout=8)
        except Exception:
            continue
        for item in (data.get("peers") or [])[:80]:
            try:
                nid = str(item.get("id") or "")[:64]
                if not nid or nid in known or nid in candidates:
                    continue
                candidates[nid] = {"id": nid, "name": item.get("name"),
                                   "url": _norm_url(item.get("url"))}
            except ValueError:
                continue
    added = 0
    now = time.time()
    with _auto_lock:
        for nid, target in list(candidates.items())[:5]:
            last = _auto_attempts.get(nid, 0)
            if now - last < AUTO_RETRY:
                continue
            _auto_attempts[nid] = now
            if _autojoin_one(cfg, target, my_url):
                added += 1
        if len(_auto_attempts) > 2000:
            _auto_attempts.clear()
    return added


# ---------------- 存储共享 ----------------

def _safe_rel(rel):
    rel = str(rel or "").replace("\\", "/").strip("/")
    if not rel or ".." in rel.split("/") or rel.startswith("."):
        return ""
    return rel


def shared_add(name, raw):
    """写入本节点共享目录；返回文件信息。"""
    name = os.path.basename(str(name or "file")).replace("/", "_")[:120] or "file"
    if len(raw) > MAX_SHARED:
        raise ValueError("文件超过 50MB")
    os.makedirs(SHARED_DIR, exist_ok=True)
    stored = f"{int(time.time())}_{secrets.token_hex(4)}_{name}"
    with open(os.path.join(SHARED_DIR, stored), "wb") as f:
        f.write(raw)
    return {"name": name, "stored": stored, "size": len(raw)}


def shared_list():
    os.makedirs(SHARED_DIR, exist_ok=True)
    out = []
    for entry in sorted(os.listdir(SHARED_DIR))[:500]:
        path = os.path.join(SHARED_DIR, entry)
        if not os.path.isfile(path):
            continue
        try:
            st = os.stat(path)
        except OSError:
            continue
        out.append({"name": entry, "size": st.st_size, "mtime": int(st.st_mtime)})
    return out


def shared_path(stored):
    name = _safe_rel(stored)
    if not name or "/" in name:
        return None
    path = os.path.join(SHARED_DIR, name)
    return path if os.path.isfile(path) else None


def storage_stats():
    try:
        os.makedirs(SHARED_DIR, exist_ok=True)
        usage = shutil.disk_usage(ROOT)
        total, used, free = usage.total, usage.used, usage.free
    except OSError:
        total = used = free = 0
    files = shared_list()
    return {
        "disk_total": total,
        "disk_used": used,
        "disk_free": free,
        "shared_files": len(files),
        "shared_bytes": sum(int(f.get("size") or 0) for f in files),
    }


def _with_secret(peer):
    if peer and not peer.get("secret"):
        return next((p for p in _peers().get("peers", [])
                     if p.get("id") == peer.get("id")), None)
    return peer


def fetch_peer_storage(cfg, peer, timeout=8):
    peer = _with_secret(peer)
    if not peer:
        return None
    try:
        data = _post(peer["url"], "/federation/v1/storage/list", {}, headers={
            "X-Node-Id": _identity_id(),
            "X-Node-Secret": peer.get("secret", ""),
        }, timeout=timeout)
    except Exception:
        return None
    return {
        "node": {"id": peer.get("id"), "name": peer.get("name") or peer.get("id"),
                 "url": peer.get("url")},
        "files": data.get("files") or [],
        "stats": data.get("stats") or {},
    }


def fetch_peer_file(cfg, peer, stored, timeout=30):
    peer = _with_secret(peer)
    if not peer:
        raise ValueError("节点不存在")
    body = json.dumps({"path": stored}).encode("utf-8")
    req = urllib.request.Request(
        _norm_url(peer["url"]) + "/federation/v1/storage/get",
        data=body, method="POST",
        headers={"Content-Type": "application/json; charset=utf-8",
                 "X-Node-Id": _identity_id(),
                 "X-Node-Secret": peer.get("secret", "")},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read(), resp.headers.get("Content-Type") or "application/octet-stream"
