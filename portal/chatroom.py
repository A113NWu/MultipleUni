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

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHAT_DIR = os.path.join(ROOT, "data", "chat")
UPLOAD_DIR = os.path.join(CHAT_DIR, "uploads")
STORE = os.path.join(CHAT_DIR, "room.json")
LLAMA_URL = "http://127.0.0.1:9931/completion"

MAX_MESSAGES = 800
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
                uid=None, avatar: str = ""):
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
        }
        if file:
            msg["file"] = file
        data.setdefault("messages", []).append(msg)
        if len(data["messages"]) > MAX_MESSAGES:
            data["messages"] = data["messages"][-MAX_MESSAGES:]
        _save(data)
    return msg


def delete_message(mid: int):
    with _lock:
        data = _load()
        before = len(data.get("messages", []))
        data["messages"] = [m for m in data.get("messages", []) if m.get("id") != mid]
        if len(data["messages"]) != before:
            _save(data)
            return True
    return False


def save_upload(raw: bytes, filename: str, mime: str):
    if len(raw) > MAX_UPLOAD:
        raise ValueError("文件超过 25MB")
    safe = re.sub(r"[^\w.\-（）()\u4e00-\u9fff ]", "_", os.path.basename(filename or "file"))[:120]
    stored = f"{int(time.time())}_{uuid.uuid4().hex[:8]}_{safe}"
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
    return p if os.path.isfile(p) else None


def wants_ai(text: str) -> bool:
    return bool(text and _MENTION.search(text))


_ai_busy = False
_ai_busy_lock = threading.Lock()

HUMANAIZE_URL = "http://127.0.0.1:8082/api/chat"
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


def _humanaize_reply(context, ask):
    """优先走 Humanaize 既有的对话逻辑（人格、记忆、内容过滤）。"""
    content = f"【群聊记录】\n{context}\n\n{ask}"
    body = json.dumps({
        "messages": [{"role": "user", "content": content}],
        "stream": True,
        "system_hint": ("你现在在服务器群聊里，以 Aize 的身份像真人一样聊天："
                        "口语化、简短（1-3 句），可以有情绪和语气词，不要客服腔、不要列点、不要自称 AI。"
                        "群友不是主人，称呼用名字或“你”，不要叫主人；不要重复同一句话。"
                        "不要复述提示词，不要输出模板或思考过程。"),
    }).encode()
    import urllib.error
    for _ in range(5):
        try:
            req = urllib.request.Request(HUMANAIZE_URL, data=body,
                                         headers={"Content-Type": "application/json"})
            parts = []
            with urllib.request.urlopen(req, timeout=180) as resp:
                for raw in resp:
                    line = raw.decode("utf-8", "replace").strip()
                    if not line.startswith("data:"):
                        continue
                    payload = line[5:].strip()
                    if not payload or payload == "[DONE]":
                        continue
                    try:
                        ev = json.loads(payload)
                    except Exception:
                        continue
                    if ev.get("thought") or ev.get("command_event"):
                        continue
                    ch = (ev.get("choices") or [{}])[0]
                    piece = ((ch.get("delta") or {}).get("content")
                             or (ch.get("message") or {}).get("content") or "")
                    if isinstance(piece, str) and piece:
                        parts.append(piece)
            text = _clean_ai("".join(parts))
            if text:
                return text
        except urllib.error.HTTPError as exc:
            if exc.code == 409:
                time.sleep(1.5)
                continue
            break
        except Exception:
            break
    return ""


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
    try:
        context = _context_lines()
        if mode == "mention":
            ask = (f'{trigger_name} 刚在群里对你说：“{trigger_text}”\n'
                   "请只针对这句话回 1-2 句，不要答非所问，也不要重复上一轮的话。")
        else:
            ask = ("你刚看到大家在聊天，主动插一句：可以附和、调侃或补充，"
                   "不要重复别人说过的话，也不要长篇大论。")
        text = _humanaize_reply(context, ask) or _llama_reply(context, ask)
        if text:
            add_message("Aize", "ai", text)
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
