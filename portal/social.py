# -*- coding: utf-8 -*-
"""社交动态：Markdown 帖子、图片/文件、点赞、评论、关注（纯标准库）。"""

import json
import mimetypes
import os
import secrets
import threading
import time

import notify as NT
import cloud as CL
import users as U

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data", "social")
UPLOAD_DIR = os.path.join(DATA, "uploads")
STORE = os.path.join(DATA, "posts.json")
FOLLOWS = os.path.join(DATA, "follows.json")

MAX_UPLOAD = 20 * 1024 * 1024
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


def _load_follows():
    if not os.path.exists(FOLLOWS):
        return {}
    try:
        with open(FOLLOWS, "r", encoding="utf-8") as f:
            return json.load(f) or {}
    except Exception:
        return {}


def _save_follows(d):
    os.makedirs(DATA, exist_ok=True)
    tmp = FOLLOWS + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=2)
    os.replace(tmp, FOLLOWS)


def save_upload(raw, filename, mime="", user=None):
    if len(raw) > MAX_UPLOAD:
        raise ValueError("文件超过 20MB")
    ext = os.path.splitext(filename or "")[1].lower()
    if ext not in IMG_EXT and ext not in FILE_EXT:
        raise ValueError("不支持该文件类型")
    stored = f"{int(time.time())}_{secrets.token_hex(6)}{ext}"
    if user and user.get("id") is not None:
        CL.save_user_upload(user, "social", raw, stored)
    else:
        os.makedirs(UPLOAD_DIR, exist_ok=True)
        with open(os.path.join(UPLOAD_DIR, stored), "wb") as f:
            f.write(raw)
    return {
        "name": os.path.basename(filename or stored)[:120] or stored,
        "url": "/social-file/" + stored,
        "size": len(raw),
        "mime": mime or mimetypes.guess_type(stored)[0] or "application/octet-stream",
        "kind": "image" if ext in IMG_EXT else "file",
        "stored": stored,
    }


def upload_path(stored):
    if not stored or "/" in stored or "\\" in stored or stored.startswith("."):
        return None
    p = os.path.join(UPLOAD_DIR, stored)
    if os.path.isfile(p):
        return p
    return CL.find_user_upload("social", stored)


def _unlink_media(media):
    for m in media or []:
        try:
            name = str(m.get("url", "")).rsplit("/", 1)[-1]
            p = upload_path(name)
            if p:
                os.remove(p)
        except Exception:
            pass


def _norm_media(media):
    out = []
    for m in media or []:
        if not isinstance(m, dict):
            continue
        url = str(m.get("url") or "")
        if not url.startswith("/social-file/"):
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
    return out[:9]


def add_post(uid, username, md, media, visibility=None):
    md = str(md or "").strip()[:20000]
    media = _norm_media(media)
    if not md and not media:
        raise ValueError("内容不能为空")
    scope = U.normalize_scope(visibility)
    with _lock:
        d = _load()
        pid = int(d.get("next_id", 1))
        d["next_id"] = pid + 1
        rec = {
            "id": pid, "uid": uid, "username": username,
            "md": md, "media": media, "created": int(time.time()),
            "likes": [], "comments": [], "visibility": scope,
        }
        d["posts"].append(rec)
        _save(d)
    snippet = md.strip().replace("\n", " ")[:60]
    for follower in followers(uid):
        if follower != uid:
            viewer = U.get(follower)
            if not U.can_view_content(viewer, uid, scope):
                continue
            NT.add(follower, "follow_update",
                   f"{username} 发布了新动态" + (f"：{snippet}" if snippet else ""),
                   "/social", username)
    return pid


def add_comment(pid, uid, username, md, media=None, reply_to=None):
    md = str(md or "").strip()[:4000]
    media = _norm_media(media)
    if not md and not media:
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
               "md": md, "media": media, "created": int(time.time())}
        if parent:
            # 二级评论：统一挂在根评论下，记录被回复的具体楼层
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


def post_brief(pid):
    """取动态的作者与摘要，用于通知。"""
    try:
        pid = int(pid)
    except (TypeError, ValueError):
        return None
    with _lock:
        d = _load()
    for p in d["posts"]:
        if p.get("id") == pid:
            text = str(p.get("md") or "").strip().replace("\n", " ")
            return {"uid": p.get("uid"), "title": text[:40] or "一条动态"}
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
        _unlink_media(target.get("media"))
        for c in target.get("comments", []):
            _unlink_media(c.get("media"))
    return True


def delete_comment(pid, cid, uid=None, admin=False):
    removed = []
    with _lock:
        d = _load()
        post = next((p for p in d["posts"] if p.get("id") == int(pid)), None)
        if not post:
            return False
        cid = int(cid)
        target = next((c for c in post.get("comments", []) if c.get("id") == cid), None)
        if not target:
            return False
        if not admin and target.get("uid") != uid:
            return False
        gone_ids = {cid}
        if not target.get("parent_id"):
            gone_ids |= {c.get("id") for c in post.get("comments", []) if c.get("parent_id") == cid}
        removed = [c for c in post.get("comments", []) if c.get("id") in gone_ids]
        post["comments"] = [c for c in post.get("comments", []) if c.get("id") not in gone_ids]
        _save(d)
    for c in removed:
        _unlink_media(c.get("media"))
    return True


def delete_by_user(uid):
    with _lock:
        d = _load()
        gone = [p for p in d["posts"] if p.get("uid") == uid]
        if not gone:
            return
        d["posts"] = [p for p in d["posts"] if p.get("uid") != uid]
        for p in d["posts"]:
            gone = {c.get("id") for c in p.get("comments", []) if c.get("uid") == uid}
            p["comments"] = [c for c in p.get("comments", [])
                             if c.get("uid") != uid and c.get("parent_id") not in gone]
        _save(d)
    for p in gone:
        _unlink_media(p.get("media"))
        for c in p.get("comments", []):
            _unlink_media(c.get("media"))


# ---------------- 关注 ----------------

def _fkey(uid):
    return str(int(uid))


def following(uid):
    if uid is None:
        return []
    try:
        return [int(x) for x in _load_follows().get(_fkey(uid), [])]
    except (TypeError, ValueError):
        return []


def followers(target):
    """返回关注了 target 的用户 ID。"""
    try:
        target = int(target)
    except (TypeError, ValueError):
        return []
    out = []
    for uid, targets in _load_follows().items():
        try:
            if target in [int(x) for x in targets]:
                out.append(int(uid))
        except (TypeError, ValueError):
            continue
    return out


def set_follow(uid, target, flag=True):
    if uid is None or target is None or int(uid) == int(target):
        return False
    uid, target = int(uid), int(target)
    with _lock:
        d = _load_follows()
        cur = set(d.get(_fkey(uid), []))
        if flag:
            cur.add(target)
        else:
            cur.discard(target)
        d[_fkey(uid)] = sorted(int(x) for x in cur)
        _save_follows(d)
    return True


def followers_count(target):
    try:
        target = int(target)
    except (TypeError, ValueError):
        return 0
    d = _load_follows()
    return sum(1 for v in d.values() if target in [int(x) for x in v])


def counts(uid):
    with _lock:
        d = _load()
    posts = sum(1 for p in d["posts"] if p.get("uid") == uid)
    likes = sum(len(p.get("likes", [])) for p in d["posts"] if p.get("uid") == uid)
    return {"posts": posts, "likes": likes}


# ---------------- 读取 ----------------

def _view(post, viewer_key, followed_ids):
    likes = post.get("likes", [])
    comments = []
    for c in post.get("comments", []):
        comments.append({
            "id": c.get("id"), "uid": c.get("uid"),
            "username": c.get("username", ""), "md": c.get("md", ""),
            "media": c.get("media", []), "created": c.get("created", 0),
            "parent_id": c.get("parent_id"), "reply_to": c.get("reply_to"),
            "reply_to_username": c.get("reply_to_username", ""),
            "mine": viewer_key is not None and c.get("uid") is not None
            and viewer_key == f"u{c.get('uid')}",
        })
    return {
        "id": post.get("id"), "uid": post.get("uid"),
        "username": post.get("username", ""), "md": post.get("md", ""),
        "media": post.get("media", []), "created": post.get("created", 0),
        "like_count": len(likes),
        "liked": bool(viewer_key and viewer_key in likes),
        "comments": comments,
        "comment_count": len(comments),
        "visibility": U.normalize_scope(post.get("visibility")),
        "mine": viewer_key is not None and post.get("uid") is not None
        and viewer_key == f"u{post.get('uid')}",
        "followed": bool(followed_ids and post.get("uid") in followed_ids),
    }


def feed(viewer_uid=None, limit=80):
    """关注的人优先展示，其余按时间倒序；按可见范围与屏蔽关系过滤。"""
    followed_ids = set(following(viewer_uid)) if viewer_uid is not None else set()
    viewer_key = f"u{int(viewer_uid)}" if viewer_uid is not None else None
    viewer = U.get(viewer_uid) if viewer_uid is not None else None
    with _lock:
        d = _load()
        posts = [dict(p) for p in d["posts"]]
    posts = [p for p in posts
             if U.can_view_content(viewer, p.get("uid"), p.get("visibility"))]
    posts.sort(key=lambda p: (0 if p.get("uid") in followed_ids else 1,
                              -int(p.get("created") or 0)))
    return [_view(p, viewer_key, followed_ids) for p in posts[:limit]]


def all_posts_simple(limit=200):
    with _lock:
        d = _load()
        posts = [dict(p) for p in d["posts"]]
    posts.sort(key=lambda p: -int(p.get("created") or 0))
    return [{"id": p.get("id"), "username": p.get("username", ""),
             "md": (p.get("md") or "")[:80], "created": p.get("created", 0),
             "comments": len(p.get("comments", [])),
             "likes": len(p.get("likes", [])),
             "uid": p.get("uid"), "media": len(p.get("media", []))}
            for p in posts[:limit]]
