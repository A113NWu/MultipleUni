# -*- coding: utf-8 -*-
"""MultipleUni 原生网盘：每个用户在服务器上拥有独立目录。

与 FileBrowser 共用 data/files/users/u<id>，网页端和原生客户端看到同一份文件。
纯标准库实现，负责路径隔离、配额检查与签名下载链接。
"""

import base64
import hashlib
import hmac
import json
import os
import re
import shutil
import time

import users as U

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
FILES = os.path.join(DATA, "files")
USERS_DIR = os.path.join(FILES, "users")
MAX_NAME = 120


def _safe_name(name):
    name = os.path.basename((name or "").replace("\\", "/")).strip()
    name = re.sub(r"[\x00-\x1f]", "", name)
    if name in ("", ".", ".."):
        return ""
    return name[:MAX_NAME]


def user_root(user):
    """管理员使用 data/files 根目录，普通用户使用独立的 users/u<id>。"""
    if not user:
        return ""
    if user.get("is_admin"):
        return FILES
    uid = int(user.get("id") or 0)
    return os.path.join(USERS_DIR, f"u{uid}")


def ensure_root(user):
    root = user_root(user)
    if root:
        os.makedirs(root, exist_ok=True)
    return root


def normalize_rel(rel):
    """把客户端路径规范化为 /a/b 形式，拒绝 .. 与空段。"""
    raw = (rel or "/").replace("\\", "/")
    parts = []
    for seg in raw.split("/"):
        if seg in ("", "."):
            continue
        if seg == "..":
            raise ValueError("非法路径")
        parts.append(seg)
    return "/" + "/".join(parts)


def resolve(user, rel):
    root = ensure_root(user)
    if not root:
        raise ValueError("无网盘目录")
    clean = normalize_rel(rel)
    base = os.path.realpath(root)
    target = os.path.realpath(os.path.join(base, clean.lstrip("/")))
    if target != base and not target.startswith(base + os.sep):
        raise ValueError("非法路径")
    return target, clean


def _entry(path, rel):
    st = os.stat(path)
    is_dir = os.path.isdir(path)
    return {
        "name": os.path.basename(path),
        "path": rel,
        "dir": is_dir,
        "size": 0 if is_dir else int(st.st_size),
        "mtime": int(st.st_mtime),
    }


def list_dir(user, rel):
    target, clean = resolve(user, rel)
    if not os.path.isdir(target):
        raise ValueError("目录不存在")
    items = []
    for name in os.listdir(target):
        if name.startswith("."):
            continue
        path = os.path.join(target, name)
        if not os.path.isfile(path) and not os.path.isdir(path):
            continue
        child = (clean.rstrip("/") + "/" + name) if clean != "/" else "/" + name
        try:
            items.append(_entry(path, child))
        except OSError:
            continue
    items.sort(key=lambda x: (not x["dir"], x["name"].lower()))
    return clean, items


def mkdir(user, rel, name):
    target, clean = resolve(user, rel)
    if not os.path.isdir(target):
        raise ValueError("目录不存在")
    safe = _safe_name(name)
    if not safe:
        raise ValueError("目录名无效")
    dst = os.path.join(target, safe)
    if os.path.exists(dst):
        raise ValueError("同名文件已存在")
    os.makedirs(dst)
    return (clean.rstrip("/") + "/" + safe) if clean != "/" else "/" + safe


def delete(user, rel):
    target, clean = resolve(user, rel)
    if clean == "/":
        raise ValueError("不能删除根目录")
    if not os.path.exists(target):
        raise ValueError("文件不存在")
    if os.path.isdir(target):
        shutil.rmtree(target)
    else:
        os.remove(target)
    U.invalidate_usage((user or {}).get("id") or 0)


def rename(user, rel, name):
    target, clean = resolve(user, rel)
    if clean == "/":
        raise ValueError("不能重命名根目录")
    safe = _safe_name(name)
    if not safe:
        raise ValueError("名称无效")
    dst = os.path.join(os.path.dirname(target), safe)
    if os.path.exists(dst):
        raise ValueError("同名文件已存在")
    os.rename(target, dst)
    return (os.path.dirname(clean).rstrip("/") + "/" + safe).replace("//", "/")


def user_upload_dir(user, subdir):
    """用户云盘空间内的上传子目录（社交/博客/聊天/头像/横幅/活动等共用）。"""
    root = ensure_root(user)
    if not root:
        raise ValueError("无网盘目录")
    clean_sub = _safe_name(subdir) or "uploads"
    d = os.path.join(root, clean_sub)
    os.makedirs(d, exist_ok=True)
    return d


def save_user_upload(user, subdir, raw, stored_name):
    """把用户上传内容写入其云盘空间的指定子目录。"""
    d = user_upload_dir(user, subdir)
    path = os.path.join(d, stored_name)
    with open(path, "wb") as f:
        f.write(raw)
    U.invalidate_usage((user or {}).get("id") or 0)
    return path


def find_user_upload(subdir, stored):
    """在管理员根目录与所有用户的云盘子目录中查找已上传文件（兼容旧目录）。"""
    if not stored or "/" in stored or "\\" in stored or stored.startswith("."):
        return None
    clean_sub = _safe_name(subdir)
    if not clean_sub:
        return None
    p = os.path.join(FILES, clean_sub, stored)
    if os.path.isfile(p):
        return p
    if os.path.isdir(USERS_DIR):
        try:
            for name in os.listdir(USERS_DIR):
                if not name.startswith("u"):
                    continue
                p = os.path.join(USERS_DIR, name, clean_sub, stored)
                if os.path.isfile(p):
                    return p
        except OSError:
            pass
    return None


def save_stream(user, dir_rel, filename, fileobj, length):
    """分块写入上传文件；返回条目与配额信息。"""
    target, clean = resolve(user, dir_rel)
    if not os.path.isdir(target):
        raise ValueError("目录不存在")
    safe = _safe_name(filename)
    if not safe:
        raise ValueError("文件名无效")
    length = max(0, int(length or 0))
    allowed, used, quota = U.quota_allow(user, length)
    if not allowed:
        raise OverflowError((used, quota))
    dst = os.path.join(target, safe)
    tmp = dst + ".upload-"
    written = 0
    with open(tmp, "wb") as f:
        while written < length:
            chunk = fileobj.read(min(1024 * 1024, length - written))
            if not chunk:
                break
            f.write(chunk)
            written += len(chunk)
        f.flush()
        os.fsync(f.fileno())
    if written != length:
        os.remove(tmp)
        raise ValueError("上传中断")
    os.replace(tmp, dst)
    U.invalidate_usage((user or {}).get("id") or 0)
    child = (clean.rstrip("/") + "/" + safe) if clean != "/" else "/" + safe
    return _entry(dst, child), U.usage_bytes((user or {}).get("id") or 0), U.quota_for(user)


def stat(user, rel):
    target, clean = resolve(user, rel)
    if not os.path.isfile(target):
        raise ValueError("文件不存在")
    return target, clean, _entry(target, clean)


# ---------------- 签名下载链接 ----------------

def _b64(raw):
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def _unb64(text):
    pad = "=" * (-len(text) % 4)
    return base64.urlsafe_b64decode((text + pad).encode())


def sign_download(user, rel, secret, ttl=900):
    target, clean = resolve(user, rel)
    if not os.path.isfile(target):
        raise ValueError("文件不存在")
    payload = _b64(json.dumps({
        "u": int((user or {}).get("id") or 0),
        "p": clean,
        "e": int(time.time()) + int(ttl),
    }, ensure_ascii=False).encode("utf-8"))
    sig = hmac.new(str(secret or "").encode(), payload.encode(), hashlib.sha256).hexdigest()[:32]
    return f"{payload}.{sig}", clean


def verify_download(token, secret):
    try:
        payload, sig = (token or "").split(".", 1)
    except (ValueError, AttributeError):
        return None
    expect = hmac.new(str(secret or "").encode(), payload.encode(), hashlib.sha256).hexdigest()[:32]
    if not hmac.compare_digest(sig, expect):
        return None
    try:
        data = json.loads(_unb64(payload))
    except Exception:
        return None
    if int(data.get("e") or 0) < time.time():
        return None
    try:
        uid = int(data.get("u"))
        rel = normalize_rel(data.get("p"))
    except (TypeError, ValueError):
        return None
    return uid, rel
