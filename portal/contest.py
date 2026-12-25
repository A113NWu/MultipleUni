# -*- coding: utf-8 -*-
"""铁路摄影大赛：作品、投票、AI 投票。"""

import json
import os
import random
import re
import threading
import time
import urllib.request
import uuid

import power

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data", "contest")
UPLOAD_DIR = os.path.join(DATA, "uploads")
STORE = os.path.join(DATA, "contest.json")
LLAMA_URL = "http://127.0.0.1:9931/completion"

MAX_UPLOAD = 15 * 1024 * 1024
IMG_EXT = {".jpg", ".jpeg", ".png", ".webp", ".gif"}
_lock = threading.Lock()


def _load():
    os.makedirs(UPLOAD_DIR, exist_ok=True)
    if not os.path.exists(STORE):
        return {"next_id": 1, "entries": [], "ai_voted": False}
    try:
        with open(STORE, "r", encoding="utf-8") as f:
            d = json.load(f)
    except Exception:
        return {"next_id": 1, "entries": [], "ai_voted": False}
    d.setdefault("entries", [])
    d.setdefault("next_id", 1)
    d.setdefault("ai_voted", False)
    return d


def _save(d):
    os.makedirs(DATA, exist_ok=True)
    tmp = STORE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=2)
    os.replace(tmp, STORE)


def entries(voter="", aid=None):
    with _lock:
        d = _load()
    out = []
    for e in d["entries"]:
        if aid is not None and int(e.get("aid") or 1) != int(aid):
            continue
        votes = e.get("votes", [])
        out.append({
            "id": e["id"], "aid": int(e.get("aid") or 1),
            "uid": e.get("uid"), "username": e.get("username", ""),
            "title": e.get("title", ""), "url": e.get("url", ""),
            "created": e.get("created", 0), "count": len(votes),
            "voted": bool(voter) and voter in votes,
            "is_ai": str(e.get("username", "")).lower() == "aize",
        })
    out.sort(key=lambda x: (-x["count"], -x["created"]))
    return out


def my_vote_id(voter, aid=None):
    if not voter:
        return None
    with _lock:
        d = _load()
    for e in d["entries"]:
        if aid is not None and int(e.get("aid") or 1) != int(aid):
            continue
        if voter in e.get("votes", []):
            return e["id"]
    return None


def add_entry(uid, username, title, raw, filename, aid=1, user=None):
    ext = os.path.splitext(filename or "")[1].lower()
    if ext not in IMG_EXT:
        raise ValueError("仅支持 JPG / PNG / WEBP / GIF")
    if len(raw) > MAX_UPLOAD:
        raise ValueError("图片超过 15MB")
    stored = f"{int(time.time())}_{uuid.uuid4().hex[:8]}{ext}"
    if user and user.get("id") is not None:
        import cloud as CL
        CL.save_user_upload(user, "contest", raw, stored)
    else:
        os.makedirs(UPLOAD_DIR, exist_ok=True)
        with open(os.path.join(UPLOAD_DIR, stored), "wb") as f:
            f.write(raw)
    with _lock:
        d = _load()
        eid = int(d.get("next_id", 1))
        d["next_id"] = eid + 1
        d["entries"].append({
            "id": eid, "aid": int(aid or 1), "uid": uid, "username": username,
            "title": (title or "").strip()[:80] or "无题",
            "file": stored, "url": f"/contest-file/{stored}",
            "created": int(time.time()), "votes": [],
        })
        _save(d)
    return eid


def find(entry_id):
    try:
        entry_id = int(entry_id)
    except (TypeError, ValueError):
        return None
    with _lock:
        d = _load()
    for e in d["entries"]:
        if e["id"] == entry_id:
            return dict(e)
    return None


def file_path(stored):
    if not stored or "/" in stored or "\\" in stored or stored.startswith("."):
        return None
    p = os.path.join(UPLOAD_DIR, stored)
    if os.path.isfile(p):
        return p
    import cloud as CL
    return CL.find_user_upload("contest", stored)


def vote(voter, entry_id):
    """一人一票（同一活动内）；改投时自动转移。"""
    if not voter:
        return False
    with _lock:
        d = _load()
        target = next((e for e in d["entries"] if e["id"] == entry_id), None)
        if not target:
            _save(d)
            return False
        aid = int(target.get("aid") or 1)
        for e in d["entries"]:
            if int(e.get("aid") or 1) != aid:
                continue
            votes = e.setdefault("votes", [])
            if voter in votes:
                votes.remove(voter)
        target.setdefault("votes", []).append(voter)
        _save(d)
    return True


def _unlink(entry):
    try:
        p = file_path(entry.get("file", ""))
        if p:
            os.remove(p)
    except Exception:
        pass


def delete_entry(entry_id):
    with _lock:
        d = _load()
        before = len(d["entries"])
        gone = [e for e in d["entries"] if e["id"] == entry_id]
        d["entries"] = [e for e in d["entries"] if e["id"] != entry_id]
        if len(d["entries"]) != before:
            _save(d)
            for e in gone:
                _unlink(e)
            return True
    return False


def delete_own(entry_id, uid):
    """仅允许删除属于该用户的作品。"""
    with _lock:
        d = _load()
        target = next((e for e in d["entries"] if e["id"] == entry_id), None)
        if not target or target.get("uid") != uid:
            return False
        d["entries"] = [e for e in d["entries"] if e["id"] != entry_id]
        _save(d)
        _unlink(target)
    return True


def delete_by_user(uid):
    with _lock:
        d = _load()
        gone = [e for e in d["entries"] if e.get("uid") == uid]
        d["entries"] = [e for e in d["entries"] if e.get("uid") != uid]
        _save(d)
        for e in gone:
            _unlink(e)


def delete_by_activity(aid):
    try:
        aid = int(aid)
    except (TypeError, ValueError):
        return
    with _lock:
        d = _load()
        gone = [e for e in d["entries"] if int(e.get("aid") or 1) == aid]
        d["entries"] = [e for e in d["entries"] if int(e.get("aid") or 1) != aid]
        _save(d)
        for e in gone:
            _unlink(e)


def winner(aid, ended):
    if not ended:
        return None
    with _lock:
        d = _load()
    items = [e for e in d["entries"] if int(e.get("aid") or 1) == int(aid or 1)]
    if not items:
        return None
    best = max(items, key=lambda e: len(e.get("votes", [])))
    if not best.get("votes"):
        return None
    return {"id": best["id"], "username": best.get("username", ""),
            "title": best.get("title", ""), "url": best.get("url", ""),
            "count": len(best.get("votes", []))}


def ai_vote_async(aid=1, new_entry_id=None):
    threading.Thread(target=_ai_worker, args=(aid, new_entry_id), daemon=True).start()


def _ai_worker(aid, new_entry_id):
    power.ensure_ready()
    try:
        with _lock:
            d = _load()
        done = set(d.get("ai_voted_aids") or [])
        items = [e for e in d["entries"] if int(e.get("aid") or 1) == int(aid or 1)]
        if int(aid) in done or not items:
            return
        listing = "\n".join(
            f'{e["id"]}. 《{e.get("title") or "无题"}》 by {e.get("username")}'
            for e in items
        )
        prompt = (
            "<|im_start|>system\n你是 Aize，一位懂摄影的 AI 评审。"
            "只能回复一个作品编号数字，不要解释。<|im_end|>\n"
            f"<|im_start|>user\n铁路摄影大赛作品：\n{listing}\n\n"
            "你最喜欢哪一张？只回复编号。<|im_end|>\n<|im_start|>assistant\n"
        )
        payload = json.dumps({
            "prompt": prompt, "n_predict": 16, "temperature": 0.9,
            "stop": ["<|im_end|>", "<|im_start|>", "\n"],
        }).encode()
        req = urllib.request.Request(LLAMA_URL, data=payload,
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=120) as resp:
            text = json.loads(resp.read().decode("utf-8", "replace")).get("content", "")
        ids = [e["id"] for e in items]
        m = re.search(r"\d+", text or "")
        choice = int(m.group()) if m else None
        if choice not in ids:
            choice = new_entry_id if new_entry_id in ids else random.choice(ids)
        vote("ai", choice)
        with _lock:
            d2 = _load()
            aids = set(d2.get("ai_voted_aids") or [])
            aids.add(int(aid))
            d2["ai_voted_aids"] = sorted(aids)
            _save(d2)
    except Exception as exc:
        try:
            with open(os.path.join(DATA, "ai.log"), "a", encoding="utf-8") as f:
                f.write(f"{time.strftime('%F %T')} contest ai error: {exc}\n")
        except Exception:
            pass
