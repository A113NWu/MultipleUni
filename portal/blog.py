# -*- coding: utf-8 -*-
"""博客：Markdown 长文、封面与附件（纯标准库）。"""

import json
import mimetypes
import os
import re
import secrets
import threading
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data", "blog")
UPLOAD_DIR = os.path.join(DATA, "uploads")
STORE = os.path.join(DATA, "posts.json")

MAX_UPLOAD = 25 * 1024 * 1024
IMG_EXT = {".jpg", ".jpeg", ".png", ".webp", ".gif"}
FILE_EXT = {".pdf", ".txt", ".md", ".zip", ".7z", ".rar", ".doc", ".docx",
            ".xls", ".xlsx", ".ppt", ".pptx", ".mp3", ".mp4", ".mov", ".wav"}
_lock = threading.Lock()


def _default():
    return {"next_id": 1, "posts": []}


def _load():
    os.makedirs(UPLOAD_DIR, exist_ok=True)
    if not os.path.exists(STORE):
        return _default()
    try:
        with open(STORE, "r", encoding="utf-8") as f:
            d = json.load(f)
    except Exception:
        return _default()
    d.setdefault("posts", [])
    d.setdefault("next_id", 1)
    return d


def _save(d):
    os.makedirs(DATA, exist_ok=True)
    tmp = STORE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=2)
    os.replace(tmp, STORE)


def save_upload(raw, filename, mime=""):
    if len(raw) > MAX_UPLOAD:
        raise ValueError("文件超过 25MB")
    ext = os.path.splitext(filename or "")[1].lower()
    if ext not in IMG_EXT and ext not in FILE_EXT:
        raise ValueError("不支持该文件类型")
    stored = f"{int(time.time())}_{secrets.token_hex(6)}{ext}"
    with open(os.path.join(UPLOAD_DIR, stored), "wb") as f:
        f.write(raw)
    return {
        "name": os.path.basename(filename or stored)[:120] or stored,
        "url": "/blog-file/" + stored,
        "size": len(raw),
        "mime": mime or mimetypes.guess_type(stored)[0] or "application/octet-stream",
        "kind": "image" if ext in IMG_EXT else "file",
    }


def upload_path(stored):
    if not stored or "/" in stored or "\\" in stored or stored.startswith("."):
        return None
    p = os.path.join(UPLOAD_DIR, stored)
    return p if os.path.isfile(p) else None


def _norm_media(media):
    out = []
    for m in media or []:
        if not isinstance(m, dict):
            continue
        url = str(m.get("url") or "")
        if not url.startswith("/blog-file/"):
            continue
        if not upload_path(url.rsplit("/", 1)[-1]):
            continue
        out.append({
            "name": str(m.get("name") or "file")[:120],
            "url": url,
            "size": int(m.get("size") or 0),
            "mime": str(m.get("mime") or "application/octet-stream"),
            "kind": "image" if m.get("kind") == "image" else "file",
        })
    return out[:12]


def _first_image(md, media):
    for m in media or []:
        if m.get("kind") == "image":
            return m.get("url")
    text = str(md or "")
    m = re.search(r"!\[[^\]]*\]\(((?:https?://|/)[^)\s]+)\)", text)
    if m:
        return m.group(1)
    m = re.search(r'<img[^>]+src=["\']([^"\']+)["\']', text, re.I)
    if m:
        return m.group(1)
    return ""


def _excerpt(md, limit=110):
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", str(md or ""))
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"<[^>]+>", "", text)
    text = re.sub(r"[#>*_`~\-]+", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text[:limit]


def add_post(uid, username, title, md, cover="", media=None):
    title = str(title or "").strip()[:80]
    md = str(md or "").strip()[:120000]
    media = _norm_media(media)
    if not title:
        raise ValueError("请填写文章标题")
    if not md and not media:
        raise ValueError("正文不能为空")
    cover = str(cover or "").strip()
    if cover and not (cover.startswith("/blog-file/") or cover.startswith("/social-file/")
                      or cover.startswith("http://") or cover.startswith("https://")):
        cover = ""
    if not cover:
        cover = _first_image(md, media)
    with _lock:
        d = _load()
        pid = int(d.get("next_id", 1))
        d["next_id"] = pid + 1
        rec = {
            "id": pid, "uid": uid, "username": username,
            "title": title, "md": md, "cover": cover, "media": media,
            "created": int(time.time()), "updated": int(time.time()),
            "views": 0,
        }
        d["posts"].append(rec)
        _save(d)
        return pid


def update_post(pid, uid, title=None, md=None, cover=None, media=None, admin=False):
    with _lock:
        d = _load()
        target = next((p for p in d["posts"] if p.get("id") == int(pid)), None)
        if not target:
            return False
        if not admin and target.get("uid") != uid:
            return False
        if title is not None:
            target["title"] = str(title or "").strip()[:80] or target.get("title", "")
        if md is not None:
            target["md"] = str(md or "").strip()[:120000]
        if media is not None:
            target["media"] = _norm_media(media)
        if cover is not None:
            target["cover"] = str(cover or "").strip()
        if not target.get("cover"):
            target["cover"] = _first_image(target.get("md"), target.get("media"))
        target["updated"] = int(time.time())
        _save(d)
        return True


def get_post(pid, count_view=False):
    with _lock:
        d = _load()
        target = next((p for p in d["posts"] if p.get("id") == int(pid)), None)
        if not target:
            return None
        rec = dict(target)
        if count_view:
            target["views"] = int(target.get("views") or 0) + 1
            rec["views"] = target["views"]
            _save(d)
        return rec


def delete_post(pid, uid=None, admin=False):
    with _lock:
        d = _load()
        target = next((p for p in d["posts"] if p.get("id") == int(pid)), None)
        if not target:
            return False
        if not admin and target.get("uid") != uid:
            return False
        d["posts"] = [p for p in d["posts"] if p.get("id") != int(pid)]
        _save(d)
    return True


def delete_by_user(uid):
    with _lock:
        d = _load()
        d["posts"] = [p for p in d["posts"] if p.get("uid") != uid]
        _save(d)


def _card(p, detail=False):
    return {
        "id": p.get("id"), "uid": p.get("uid"), "username": p.get("username", ""),
        "title": p.get("title", ""), "cover": p.get("cover", ""),
        "created": p.get("created", 0), "updated": p.get("updated", 0),
        "views": int(p.get("views") or 0),
        "excerpt": _excerpt(p.get("md")),
        "media": p.get("media", []) if detail else [],
        "md": p.get("md", "") if detail else "",
    }


def list_posts(limit=60, author_uid=None):
    with _lock:
        d = _load()
        posts = [dict(p) for p in d["posts"]]
    if author_uid is not None:
        posts = [p for p in posts if p.get("uid") == author_uid]
    posts.sort(key=lambda p: -int(p.get("created") or 0))
    return [_card(p) for p in posts[:limit]]


def all_posts_simple(limit=200):
    with _lock:
        d = _load()
        posts = [dict(p) for p in d["posts"]]
    posts.sort(key=lambda p: -int(p.get("created") or 0))
    return [{"id": p.get("id"), "title": p.get("title", ""),
             "username": p.get("username", ""), "uid": p.get("uid"),
             "created": p.get("created", 0)}
            for p in posts[:limit]]


def counts(uid):
    with _lock:
        d = _load()
    return sum(1 for p in d["posts"] if p.get("uid") == uid)
