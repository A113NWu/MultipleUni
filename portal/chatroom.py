# -*- coding: utf-8 -*-
"""服务器自带群聊：消息保存、文件上传、Aize 参与（直连本地 llama-server）。"""

import json
import os
import random
import re
import threading
import time
import urllib.request
import uuid

import users as U
import power

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHAT_DIR = os.path.join(ROOT, "data", "chat")
UPLOAD_DIR = os.path.join(CHAT_DIR, "uploads")
STORE = os.path.join(CHAT_DIR, "room.json")
LLAMA_URL = "http://127.0.0.1:9931/completion"

MAX_MESSAGES = 1200
MAX_UPLOAD = 25 * 1024 * 1024
_lock = threading.Lock()

_MENTION = re.compile(r"(?i)aize|艾泽|艾泽|爱泽|@ai\b")


def _ensure():
    os.makedirs(UPLOAD_DIR, exist_ok=True)
    if not os.path.exists(STORE):
        _save({"next_id": 1, "messages": []})


def _load():
    _ensure()
    try:
        with open(STORE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {"next_id": 1, "messages": []}


def _save(data):
    os.makedirs(CHAT_DIR, exist_ok=True)
    tmp = STORE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
    os.replace(tmp, STORE)


def messages_since(since_id: int = 0):
    with _lock:
        data = _load()
    return [m for m in data.get("messages", []) if m.get("id", 0) > since_id]


def add_message(name: str, role: str, text: str, mtype: str = "text", file: dict = None,
                uid=None, avatar: str = "", scope: str = "local", origin_id: str = "",
                origin_node: str = "", origin_name: str = ""):
    with _lock:
        data = _load()
        mid = int(data.get("next_id", 1))
        data["next_id"] = mid + 1
        msg = {
            "id": mid,
            "ts": int(time.time()),
            "name": name,
            "role": role,          # admin / member / ai
            "type": mtype,          # text / image / file
            "text": text or "",
            "uid": uid,
            "avatar": avatar or "",
            "scope": scope,         # local / federation
        }
        if file:
            msg["file"] = file
        if origin_id:
            msg["origin_id"] = origin_id
        if origin_node:
            msg["origin_node"] = origin_node
        if origin_name:
            msg["origin_name"] = origin_name
        data.setdefault("messages", []).append(msg)
        if len(data["messages"]) > MAX_MESSAGES:
            data["messages"] = data["messages"][-MAX_MESSAGES:]
        _save(data)
    return msg


def add_federated(origin_id: str, name: str, text: str, ts=None,
                  origin_node: str = "", origin_name: str = ""):
    """写入一条联邦消息；按 origin_id 去重。返回 (消息, 是否新增)。"""
    origin_id = str(origin_id or "")[:80]
    text = str(text or "").strip()[:4000]
    if not origin_id or not text:
        return None, False
    with _lock:
        data = _load()
        for m in data.get("messages", []):
            if m.get("origin_id") == origin_id:
                return dict(m), False
        mid = int(data.get("next_id", 1))
        data["next_id"] = mid + 1
        try:
            stamp = int(ts or time.time())
        except (TypeError, ValueError):
            stamp = int(time.time())
        msg = {
            "id": mid,
            "ts": stamp,
            "name": str(name or "成员")[:64],
            "role": "member",
            "type": "text",
            "text": text,
            "uid": None,
            "avatar": "",
            "scope": "federation",
            "remote": True,
            "origin_id": origin_id,
            "origin_node": str(origin_node or "")[:32],
            "origin_name": str(origin_name or "")[:64],
        }
        data.setdefault("messages", []).append(msg)
        if len(data["messages"]) > MAX_MESSAGES:
            data["messages"] = data["messages"][-MAX_MESSAGES:]
        _save(data)
        return msg, True


def delete_message(mid: int):
    with _lock:
        data = _load()
        before = len(data.get("messages", []))
        data["messages"] = [m for m in data.get("messages", []) if m.get("id") != mid]
        if len(data["messages"]) != before:
            _save(data)
            return True
    return False


def save_upload(raw: bytes, filename: str, mime: str, user=None):
    if len(raw) > MAX_UPLOAD:
        raise ValueError("文件超过 25MB")
    safe = re.sub(r"[^\w.\-（）()\u4e00-\u9fff ]", "_", os.path.basename(filename or "file"))[:120]
    stored = f"{int(time.time())}_{uuid.uuid4().hex[:8]}_{safe}"
    if user and user.get("id") is not None:
        import cloud as CL
        CL.save_user_upload(user, "chat", raw, stored)
    else:
        os.makedirs(UPLOAD_DIR, exist_ok=True)
        with open(os.path.join(UPLOAD_DIR, stored), "wb") as f:
            f.write(raw)
    kind = "image" if (mime or "").startswith("image/") else "file"
    return {
        "name": filename or safe,
        "stored": stored,
        "url": f"/chat-file/{stored}",
        "size": len(raw),
        "mime": mime or "application/octet-stream",
        "kind": kind,
    }


def upload_path(stored: str):
    if not stored or "/" in stored or "\\" in stored or stored.startswith("."):
        return None
    p = os.path.join(UPLOAD_DIR, stored)
    if os.path.isfile(p):
        return p
    import cloud as CL
    return CL.find_user_upload("chat", stored)


def wants_ai(text: str) -> bool:
    return bool(text and _MENTION.search(text))


_ai_busy = False
_ai_busy_lock = threading.Lock()

SOCIAL_URL = "http://127.0.0.1:8082/api/skills/execute"
LLAMA_CHAT_URL = "http://127.0.0.1:9931/v1/chat/completions"
AI_SYSTEM = ("你是 Aize，群聊里的 AI 成员。像真人一样聊天：口语化、简短（1-3 句），"
             "可以有情绪和语气词，不要客服腔、不要列点、不要自称 AI。"
             "只输出回复正文，不要复述或解释提示词。")


def _clean_ai(text: str) -> str:
    t = str(text or "")
    if "沒有產生任何有效內容" in t or "没有产生任何有效内容" in t:
        return ""
    for marker in ("<|im_start|>", "<|im_end|>", "<|endoftext|>", "【群聊记录】"):
        if marker in t:
            t = t.split(marker)[0]
    out = []
    for line in t.splitlines():
        s = line.strip()
        if not s:
            continue
        low = s.lower()
        if low.startswith(("system:", "system：", "assistant:", "assistant：", "user:", "user：")):
            continue
        if "群聊里的 ai 成员" in s or "不要复述" in s or "只输出回复正文" in s:
            continue
        out.append(s)
    t = "\n".join(out).strip().strip('“”"\'')
    t = t.replace("主人", "你")
    # 最多保留 2 句，避免模型复读
    segs = [s.strip() for s in re.split(r"(?<=[。！？!?~])|[\r\n]+", t) if s.strip()]
    kept = []
    for s in segs:
        if s not in kept:
            kept.append(s)
        if len(kept) >= 2:
            break
    if kept:
        t = "".join(kept)
    return t.strip()[:240]


def _context_lines():
    recent = messages_since(0)[-12:]
    lines = []
    for m in recent:
        if m.get("role") == "ai":
            continue
        body = m.get("text") or ("[图片]" if m.get("type") == "image" else "[文件]")
        lines.append(f"{m.get('name')}: {body}")
    return "\n".join(lines)


def _social_reply(sender, text, history, mode="mention"):
    """走 Humanaize 的 QQ 群聊社交逻辑（人格 + 接不接话判断），不走对话接口。

    返回 None 表示调用失败（可回退 llama）；返回 [] 表示 Aize 选择沉默。
    """
    body = json.dumps({
        "name": "qq-group-chat",
        "action": "message",
        "params": {"sender": sender, "text": text, "history": history, "mode": mode},
    }).encode()
    import urllib.error
    for _ in range(3):
        try:
            req = urllib.request.Request(SOCIAL_URL, data=body,
                                         headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=180) as resp:
                data = json.loads(resp.read().decode("utf-8", "replace"))
            result = data.get("result") if isinstance(data, dict) else None
            if not isinstance(result, dict):
                return None
            if result.get("success") is False or result.get("error"):
                return None
            bubbles = []
            for item in result.get("bubbles") or []:
                cleaned = _clean_ai(item)
                if cleaned:
                    bubbles.append(cleaned)
            return bubbles[:2]
        except urllib.error.HTTPError as exc:
            if exc.code in (409, 503):
                time.sleep(1.5)
                continue
            return None
        except Exception:
            return None
    return None


def _llama_reply(context, ask):
    body = json.dumps({
        "messages": [
            {"role": "system", "content": AI_SYSTEM},
            {"role": "user", "content": f"【群聊记录】\n{context}\n\n{ask}"},
        ],
        "max_tokens": 220,
        "temperature": 0.85,
        "top_p": 0.92,
        "presence_penalty": 0.3,
    }).encode()
    try:
        req = urllib.request.Request(LLAMA_CHAT_URL, data=body,
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=180) as resp:
            data = json.loads(resp.read().decode("utf-8", "replace"))
        msg = (data.get("choices") or [{}])[0].get("message") or {}
        return _clean_ai(msg.get("content") or "")
    except Exception:
        return ""


def _history_items(trigger_text: str = ""):
    items = []
    for m in messages_since(0)[-14:]:
        if m.get("role") == "ai":
            continue
        body = m.get("text") or ""
        if not body and m.get("type") == "image":
            body = "[图片]"
        if not body and (m.get("type") == "file" or m.get("file")):
            body = "[文件]"
        if not body:
            continue
        items.append({"name": m.get("name") or "群友", "text": body[:300]})
    if items and trigger_text and items[-1]["text"] == trigger_text:
        items.pop()
    return items[-12:]


def choose_ambient(text: str) -> bool:
    """非提及消息：偶尔主动插话，但避免 AI 连续刷屏。"""
    if not text or wants_ai(text):
        return False
    recent = messages_since(0)[-1:]
    if recent and recent[0].get("role") == "ai":
        return False
    return random.random() < 0.18


def trigger_ai(trigger_text: str, trigger_name: str, mode: str = "mention"):
    global _ai_busy
    with _ai_busy_lock:
        if _ai_busy:
            return False
        _ai_busy = True
    threading.Thread(target=_ai_worker, args=(trigger_text, trigger_name, mode),
                     daemon=True).start()
    return True


def _ai_worker(trigger_text: str, trigger_name: str, mode: str = "mention"):
    global _ai_busy
    power.ensure_ready()
    try:
        history = _history_items(trigger_text)
        if mode == "mention":
            sender, message = trigger_name, trigger_text
            ask = (f'{trigger_name} 刚在群里对你说：“{trigger_text}”\n'
                   "请只针对这句话回 1-2 句，不要答非所问，也不要重复上一轮的话。")
        else:
            sender = "群友"
            message = trigger_text or (history[-1]["text"] if history else "")
            ask = ("你刚看到大家在聊天，主动插一句：可以附和、调侃或补充，"
                   "不要重复别人说过的话，也不要长篇大论。")
        bubbles = _social_reply(sender, message, history, mode)
        if bubbles is None:
            text = _llama_reply(_context_lines(), ask)
        else:
            text = "\n".join(bubbles)
        if text:
            ai = U.find("Aize") or {}
            add_message("Aize", "ai", text, uid=ai.get("id"), avatar=ai.get("avatar", ""))
    except Exception as exc:
        try:
            os.makedirs(CHAT_DIR, exist_ok=True)
            with open(os.path.join(CHAT_DIR, "ai.log"), "a", encoding="utf-8") as f:
                f.write(f"{time.strftime('%F %T')} AI error: {exc}\n")
        except Exception:
            pass
    finally:
        with _ai_busy_lock:
            _ai_busy = False
