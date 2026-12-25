# -*- coding: utf-8 -*-
"""博客：Markdown 长文、封面与附件（纯标准库）。"""

import json
import mimetypes
import os
import re
import secrets
import threading
import time

import cloud as CL
import users as U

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
    return {"next_id": 1, "next_comment": 1, "posts": []}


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
    d.setdefault("next_comment", 1)
    return d


def _save(d):
    os.makedirs(DATA, exist_ok=True)
    tmp = STORE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=2)
    os.replace(tmp, STORE)


def save_upload(raw, filename, mime="", user=None):
    if len(raw) > MAX_UPLOAD:
        raise ValueError("文件超过 25MB")
    ext = os.path.splitext(filename or "")[1].lower()
    if ext not in IMG_EXT and ext not in FILE_EXT:
        raise ValueError("不支持该文件类型")
    stored = f"{int(time.time())}_{secrets.token_hex(6)}{ext}"
    if user and user.get("id") is not None:
        CL.save_user_upload(user, "blog", raw, stored)
    else:
        os.makedirs(UPLOAD_DIR, exist_ok=True)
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
    if os.path.isfile(p):
        return p
    return CL.find_user_upload("blog", stored)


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


def add_post(uid, username, title, md, cover="", media=None, visibility=None, blocked=None):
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
    scope = U.normalize_scope(visibility)
    bypass = U._id_list(blocked)[:300]
    with _lock:
        d = _load()
        pid = int(d.get("next_id", 1))
        d["next_id"] = pid + 1
        rec = {
            "id": pid, "uid": uid, "username": username,
            "title": title, "md": md, "cover": cover, "media": media,
            "created": int(time.time()), "updated": int(time.time()),
            "views": 0, "visibility": scope, "blocked": bypass,
        }
        d["posts"].append(rec)
        _save(d)
        return pid


def update_post(pid, uid, title=None, md=None, cover=None, media=None, admin=False,
                visibility=None, blocked=None):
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
        if visibility is not None:
            target["visibility"] = U.normalize_scope(visibility)
        if blocked is not None:
            target["blocked"] = U._id_list(blocked)[:300]
        if not target.get("cover"):
            target["cover"] = _first_image(target.get("md"), target.get("media"))
        target["updated"] = int(time.time())
        _save(d)
        return True


def get_post(pid, count_view=False, viewer=None):
    with _lock:
        d = _load()
        target = next((p for p in d["posts"] if p.get("id") == int(pid)), None)
        if not target:
            return None
        rec = dict(target)
        if viewer:
            try:
                vid = int(str(viewer).lstrip("u"))
            except (TypeError, ValueError):
                vid = None
            viewer_rec = U.get(vid) if vid is not None else None
            if not U.can_view_content(viewer_rec, rec.get("uid"), rec.get("visibility"),
                                      rec.get("blocked")):
                return None
        elif U.normalize_scope(rec.get("visibility"))["mode"] != "public":
            return None
        if count_view:
            target["views"] = int(target.get("views") or 0) + 1
            rec["views"] = target["views"]
            _save(d)
        out = _card(rec, detail=True, viewer=viewer)
        out["views"] = rec.get("views", 0)
        out["updated"] = rec.get("updated", 0)
        out["blocked"] = U._id_list(rec.get("blocked") or [])
        return out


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


def _card(p, detail=False, viewer=None):
    likes = p.get("likes") or []
    comments = p.get("comments") or []
    favs = p.get("favorites") or []
    return {
        "id": p.get("id"), "uid": p.get("uid"), "username": p.get("username", ""),
        "title": p.get("title", ""), "cover": p.get("cover", ""),
        "created": p.get("created", 0), "updated": p.get("updated", 0),
        "views": int(p.get("views") or 0),
        "like_count": len(likes),
        "comment_count": len(comments),
        "favorite_count": len(favs),
        "liked": bool(viewer and viewer in likes),
        "favorited": bool(viewer and viewer in favs),
        "excerpt": _excerpt(p.get("md")),
        "visibility": U.normalize_scope(p.get("visibility")),
        "blocked": U._id_list(p.get("blocked") or []),
        "media": p.get("media", []) if detail else [],
        "md": p.get("md", "") if detail else "",
        "comments": [_comment_view(c, viewer) for c in comments] if detail else [],
    }


def _comment_view(c, viewer=None):
    return {
        "id": c.get("id"), "uid": c.get("uid"),
        "username": c.get("username", ""), "md": c.get("md", ""),
        "created": c.get("created", 0),
        "parent_id": c.get("parent_id"), "reply_to": c.get("reply_to"),
        "reply_to_username": c.get("reply_to_username", ""),
        "mine": bool(viewer and c.get("uid") is not None
                     and viewer == f"u{c.get('uid')}"),
    }


def _viewer_record(viewer):
    if not viewer:
        return None
    try:
        vid = int(str(viewer).lstrip("u"))
    except (TypeError, ValueError):
        return None
    return U.get(vid)


def list_posts(limit=60, author_uid=None, viewer=None):
    with _lock:
        d = _load()
        posts = [dict(p) for p in d["posts"]]
    if author_uid is not None:
        posts = [p for p in posts if p.get("uid") == author_uid]
    viewer_rec = _viewer_record(viewer)
    posts = [p for p in posts
             if U.can_view_content(viewer_rec, p.get("uid"), p.get("visibility"),
                                   p.get("blocked"))]
    posts.sort(key=lambda p: -int(p.get("created") or 0))
    return [_card(p, viewer=viewer) for p in posts[:limit]]


def favorites_of(voter, limit=60):
    if not voter:
        return []
    with _lock:
        d = _load()
        posts = [dict(p) for p in d["posts"] if voter in (p.get("favorites") or [])]
    viewer_rec = _viewer_record(voter)
    posts = [p for p in posts
             if U.can_view_content(viewer_rec, p.get("uid"), p.get("visibility"),
                                   p.get("blocked"))]
    posts.sort(key=lambda p: -int(p.get("created") or 0))
    return [_card(p, viewer=voter) for p in posts[:limit]]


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


# ---------------- 互动：点赞 / 收藏 / 评论 ----------------

def post_brief(pid):
    """取文章作者与标题，用于通知。"""
    try:
        pid = int(pid)
    except (TypeError, ValueError):
        return None
    with _lock:
        d = _load()
        for p in d["posts"]:
            if p.get("id") == pid:
                return {"uid": p.get("uid"), "title": p.get("title", "")}
    return None


def toggle_like(pid, voter):
    if not voter:
        return None
    with _lock:
        d = _load()
        post = next((p for p in d["posts"] if p.get("id") == int(pid)), None)
        if not post:
            return None
        likes = post.setdefault("likes", [])
        if voter in likes:
            likes.remove(voter)
            liked = False
        else:
            likes.append(voter)
            liked = True
        _save(d)
        return {"liked": liked, "count": len(likes)}


def toggle_favorite(pid, voter):
    if not voter:
        return None
    with _lock:
        d = _load()
        post = next((p for p in d["posts"] if p.get("id") == int(pid)), None)
        if not post:
            return None
        favs = post.setdefault("favorites", [])
        if voter in favs:
            favs.remove(voter)
            favorited = False
        else:
            favs.append(voter)
            favorited = True
        _save(d)
        return {"favorited": favorited, "count": len(favs)}


def add_comment(pid, uid, username, md, reply_to=None):
    md = str(md or "").strip()[:2000]
    if not md:
        raise ValueError("评论不能为空")
    with _lock:
        d = _load()
        post = next((p for p in d["posts"] if p.get("id") == int(pid)), None)
        if not post:
            return None
        parent = None
        if reply_to not in (None, "", 0):
            try:
                reply_to = int(reply_to)
            except (TypeError, ValueError):
                raise ValueError("回复的评论无效")
            parent = next((c for c in post.get("comments", []) if c.get("id") == reply_to), None)
            if not parent:
                raise ValueError("回复的评论不存在")
        cid = int(d.get("next_comment", 1))
        d["next_comment"] = cid + 1
        rec = {"id": cid, "uid": uid, "username": username,
               "md": md, "created": int(time.time())}
        if parent:
            rec["parent_id"] = parent.get("parent_id") or parent.get("id")
            rec["reply_to"] = parent.get("id")
            rec["reply_to_username"] = parent.get("username", "")
        post.setdefault("comments", []).append(rec)
        _save(d)
        return rec


def comment_brief(pid, cid):
    """取评论作者的 uid 与用户名，用于回复通知。"""
    try:
        pid, cid = int(pid), int(cid)
    except (TypeError, ValueError):
        return None
    with _lock:
        d = _load()
    post = next((p for p in d["posts"] if p.get("id") == pid), None)
    if not post:
        return None
    c = next((x for x in post.get("comments", []) if x.get("id") == cid), None)
    if not c:
        return None
    return {"uid": c.get("uid"), "username": c.get("username", "")}


def delete_comment(pid, cid, uid=None, admin=False):
    with _lock:
        d = _load()
        post = next((p for p in d["posts"] if p.get("id") == int(pid)), None)
        if not post:
            return False
        cid = int(cid)
        target = next((c for c in post.get("comments", []) if c.get("id") == cid), None)
        if not target:
            return False
        if not admin and target.get("uid") != uid and post.get("uid") != uid:
            return False
        gone_ids = {cid}
        if not target.get("parent_id"):
            gone_ids |= {c.get("id") for c in post.get("comments", []) if c.get("parent_id") == cid}
        post["comments"] = [c for c in post.get("comments", [])
                            if c.get("id") not in gone_ids and c.get("parent_id") not in {cid}]
        _save(d)
    return True
