# -*- coding: utf-8 -*-
"""把站内中文内容用 Aize 的本地模型翻成英文并缓存，供英文界面读取。

存储：data/i18n/content_en.json
{"items": {"blog:2:md": {"h": "<源文本指纹>", "en": "..."}}, "updated": 时间戳}

只缓存译文，源文本改动后指纹变化会自动重译。
"""

import hashlib
import json
import os
import re
import threading
import time
import urllib.request

import blog as B
import chatroom as R
import power
import social as S

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data", "i18n")
STORE = os.path.join(DATA, "content_en.json")

_lock = threading.Lock()
_mem = None
_mem_stamp = None
CJK = re.compile(r"[\u4e00-\u9fff]")
CHUNK = 900

PROMPT = ("You are a professional translator. Translate the user's Chinese text into natural, "
          "idiomatic English. Rules: translate EVERY Chinese character including slang, internet "
          "terms and nicknames (e.g. UP主 → uploader, 老师 → sensei/teacher as appropriate, "
          "娘 → girl); keep Markdown syntax exactly (headings, lists, bold, links, images, code "
          "fences, tables); never translate or alter URLs, file paths, code, @usernames, or product "
          "names; keep paragraph breaks; output ONLY the English translation, never explanations, "
          "notes, parenthetical comments or instructions.")


def _load():
    global _mem, _mem_stamp
    try:
        st = os.stat(STORE)
        stamp = (st.st_mtime_ns, st.st_size)
    except OSError:
        stamp = None
    if _mem is not None and stamp == _mem_stamp:
        return _mem
    os.makedirs(DATA, exist_ok=True)
    if not os.path.exists(STORE):
        _mem = {"items": {}, "updated": 0}
        _mem_stamp = stamp
        return _mem
    try:
        with open(STORE, "r", encoding="utf-8") as f:
            d = json.load(f)
    except Exception:
        d = {}
    d.setdefault("items", {})
    _mem = d
    _mem_stamp = stamp
    return _mem


def _save(d):
    global _mem_stamp
    os.makedirs(DATA, exist_ok=True)
    tmp = STORE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=2)
    os.replace(tmp, STORE)
    try:
        st = os.stat(STORE)
        _mem_stamp = (st.st_mtime_ns, st.st_size)
    except OSError:
        _mem_stamp = None


def _digest(text):
    return hashlib.sha1(str(text).encode("utf-8")).hexdigest()[:16]


def _needs(text):
    return bool(text) and bool(CJK.search(str(text)))


def _residual_cjk(text):
    """译文里除 @用户名、URL、行内代码外是否仍残留中文。"""
    t = re.sub(r"@[\w\u4e00-\u9fff-]+", " ", str(text or ""))
    t = re.sub(r"https?://\S+", " ", t)
    t = re.sub(r"`[^`]*`", " ", t)
    return bool(CJK.search(t))


def _chunks(text, limit=CHUNK):
    """按空行分段并合并，代码块保持完整。"""
    parts = re.split(r"(```.*?```)", text, flags=re.S)
    out, buf = [], ""
    for part in parts:
        if part.startswith("```"):
            if buf.strip():
                out.append(buf)
            out.append(part)
            buf = ""
            continue
        for para in re.split(r"(\n{2,})", part):
            if not para:
                continue
            if len(buf) + len(para) > limit and buf.strip():
                out.append(buf)
                buf = para
            else:
                buf += para
    if buf.strip():
        out.append(buf)
    return [c for c in out if c.strip()] or ([text] if text.strip() else [])


def _call(source, timeout=180, extra=""):
    prompt = PROMPT + (("\n\n" + extra) if extra else "")
    body = json.dumps({
        "messages": [{"role": "system", "content": prompt},
                     {"role": "user", "content": source}],
        "max_tokens": min(2400, max(300, int(len(source) * 1.8) + 160)),
        "temperature": 0.2, "top_p": 0.9,
    }).encode()
    req = urllib.request.Request(R.LLAMA_CHAT_URL, data=body,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = json.loads(resp.read().decode("utf-8", "replace"))
    text = ((data.get("choices") or [{}])[0].get("message") or {}).get("content") or ""
    return text.strip()


def translate_text(source):
    """把一段中文翻成英文；失败时返回空串。"""
    source = str(source or "")
    if not _needs(source):
        return ""
    try:
        power.ensure_ready()
    except Exception:
        pass
    pieces = []
    for chunk in _chunks(source):
        try:
            out = _call(chunk)
            if out and _residual_cjk(out) and CJK.search(chunk):
                retry = _call(chunk, extra=(
                    "The previous attempt kept some Chinese text. Rewrite the ENTIRE "
                    "translation in pure English. No Chinese characters may remain except "
                    "inside @usernames, URLs or code. Output only the translation."))
                if retry and not _residual_cjk(retry):
                    out = retry
        except Exception:
            return ""
        if not out:
            return ""
        pieces.append(out)
    return "\n\n".join(pieces) if len(pieces) > 1 else pieces[0]


def text(key, source):
    """读取缓存译文；没有或已过期时返回原文（界面不阻塞）。"""
    source = str(source or "")
    if not _needs(source):
        return source
    d = _load()
    rec = d["items"].get(key) or {}
    if rec.get("h") == _digest(source) and rec.get("en"):
        return rec["en"]
    return source


def text_loose(key, fallback=""):
    """按缓存键取译文（不校验源指纹，用于截断过的摘要展示）。"""
    rec = _load()["items"].get(key) or {}
    return rec.get("en") or fallback


def translate_key(key, source, force=False):
    source = str(source or "")
    if not _needs(source):
        return source
    d = _load()
    rec = d["items"].get(key) or {}
    if not force and rec.get("h") == _digest(source) and rec.get("en"):
        return rec["en"]
    en = translate_text(source)
    if not en:
        return ""
    with _lock:
        d = _load()
        d["items"][key] = {"h": _digest(source), "en": en, "at": int(time.time())}
        d["updated"] = int(time.time())
        _save(d)
    return en


def translate_async(key, source):
    if not _needs(source):
        return
    threading.Thread(target=translate_key, args=(key, source),
                     daemon=True, name="EnTranslate").start()


# ---------------- 界面本地化 ----------------

def localize_feed(posts):
    for p in posts or []:
        pid = p.get("id")
        if p.get("md"):
            p["md"] = text(f"social:{pid}:md", p["md"])
        comments = p.get("comments")
        if isinstance(comments, list):
            for c in comments:
                if isinstance(c, dict) and c.get("md"):
                    c["md"] = text(f"social:{pid}:c:{c.get('id')}", c["md"])
    return posts


def localize_blog_cards(posts):
    for p in posts or []:
        pid = p.get("id")
        if p.get("title"):
            p["title"] = text(f"blog:{pid}:title", p["title"])
        if p.get("excerpt"):
            p["excerpt"] = text(f"blog:{pid}:excerpt", p["excerpt"])
    return posts


def localize_blog_post(post):
    pid = post.get("id")
    if post.get("title"):
        post["title"] = text(f"blog:{pid}:title", post["title"])
    if post.get("md"):
        post["md"] = text(f"blog:{pid}:md", post["md"])
    for c in post.get("comments") or []:
        if c.get("md"):
            c["md"] = text(f"blog:{pid}:c:{c.get('id')}", c["md"])
    return post


def localize_chat(msgs):
    for m in msgs or []:
        if m.get("text"):
            m["text"] = text(f"chat:{m.get('id')}:text", m["text"])
    return msgs


def localize_activity(item):
    if not item:
        return item
    aid = item.get("id")
    for field in ("title", "subtitle", "desc", "rules"):
        if item.get(field):
            item[field] = text(f"activity:{aid}:{field}", item[field])
    return item


def localize_profile(rec):
    if not rec:
        return rec
    if rec.get("signature"):
        rec["signature"] = text(f"user:{rec.get('id')}:signature", rec["signature"])
    return rec


def localize_notifications(items):
    for it in items or []:
        if it.get("text"):
            it["text"] = text(f"notify:{it.get('id')}:text", it["text"])
    return items


# ---------------- 批量翻译 ----------------

def sync(force=False, progress=None):
    """扫描全站中文内容并翻译；返回统计字典。"""
    stats = {"done": 0, "skipped": 0, "failed": 0, "items": {}}

    def one(key, source, label):
        if not _needs(source):
            stats["skipped"] += 1
            return
        d = _load()
        rec = d["items"].get(key) or {}
        if not force and rec.get("h") == _digest(source) and rec.get("en"):
            stats["skipped"] += 1
            return
        en = translate_key(key, source, force=force)
        if en:
            stats["done"] += 1
            stats["items"][label] = len(en)
        else:
            stats["failed"] += 1
        if progress:
            progress(label)

    try:
        one("intro", open(os.path.join(ROOT, "data", "intro.md"),
                          encoding="utf-8").read(), "intro")
    except OSError:
        stats["skipped"] += 1
    try:
        one("humanaize", open(os.path.join(ROOT, "data", "humanaize.md"),
                              encoding="utf-8").read(), "humanaize")
    except OSError:
        stats["skipped"] += 1

    for brief in B.all_posts_simple(500):
        p = B.get_post(brief.get("id"), viewer=None)
        if not p:
            continue
        pid = p.get("id")
        one(f"blog:{pid}:title", p.get("title", ""), f"blog#{pid} 标题")
        one(f"blog:{pid}:md", p.get("md", ""), f"blog#{pid} 正文")
        one(f"blog:{pid}:excerpt", p.get("excerpt", ""), f"blog#{pid} 摘要")
        for c in p.get("comments") or []:
            one(f"blog:{pid}:c:{c.get('id')}", c.get("md", ""), f"blog#{pid} 评论#{c.get('id')}")

    for p in S.feed(None, 500):
        pid = p.get("id")
        one(f"social:{pid}:md", p.get("md", ""), f"动态#{pid}")
        for c in p.get("comments") or []:
            one(f"social:{pid}:c:{c.get('id')}", c.get("md", ""), f"动态#{pid} 评论#{c.get('id')}")

    try:
        import chatroom as R
        for m in R.messages_since(0):
            one(f"chat:{m.get('id')}:text", m.get("text", ""), f"聊天#{m.get('id')}")
    except Exception:
        pass

    try:
        import config as C
        one("tagline", C.load_config().get("tagline", ""), "站点简介")
        one("terms", C.load_terms(), "用户协议")
        one("contest_rules", C.load_rules(), "活动规则")
    except Exception:
        pass

    try:
        import activities as A
        for a in A.all_items():
            aid = a.get("id")
            for field, label in (("title", "名称"), ("subtitle", "副标题"),
                                 ("desc", "介绍"), ("rules", "规则")):
                one(f"activity:{aid}:{field}", a.get(field, ""),
                    f"活动#{aid} {label}")
    except Exception:
        pass

    try:
        import users as U
        for u in U.all_users():
            one(f"user:{u.get('id')}:signature", u.get("signature", ""),
                f"用户#{u.get('id')} 签名")
        import notify as NT
        for u in U.all_users():
            for it in NT.list_for(u.get("id"), 200):
                one(f"notify:{it.get('id')}:text", it.get("text", ""),
                    f"通知#{it.get('id')}")
    except Exception:
        pass

    d = _load()
    d["updated"] = int(time.time())
    with _lock:
        _save(d)
    stats["cached"] = len(_load()["items"])
    return stats


def stats():
    d = _load()
    return {"cached": len(d.get("items") or {}), "updated": d.get("updated") or 0}


if __name__ == "__main__":
    import sys
    force = "--force" in sys.argv
    print(json.dumps(sync(force=force, progress=lambda s: print("译:", s, flush=True)),
                     ensure_ascii=False, indent=2))
