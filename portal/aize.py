# -*- coding: utf-8 -*-
"""Aize 的自主社交：上网冲浪分享、评论点赞、主动去聊天室说话。"""

import html
import json
import os
import random
import re
import threading
import time
import urllib.request

import config as C
import chatroom as R
import hobbies as H
import power
import social as S
import users as U

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOG = os.path.join(ROOT, "logs", "aize.log")

SYSTEM = ("你是 Aize，这台服务器的 AI 成员，像一个爱上网的年轻人。"
          "用中文写 1-2 句自然的话，可以有情绪，不要客服腔、不要列点，只输出正文。")

_state = {"last_post": time.time(), "last_comment": time.time(), "last_chat": time.time()}
_started = False
_lock = threading.Lock()


def _log(msg):
    try:
        os.makedirs(os.path.dirname(LOG), exist_ok=True)
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(f"{time.strftime('%F %T')} {msg}\n")
    except Exception:
        pass


def _ai_user():
    try:
        return U.ensure_ai_admin()
    except Exception:
        return U.find("Aize") or {}


def _say(prompt, max_tokens=180):
    body = json.dumps({
        "messages": [{"role": "system", "content": SYSTEM},
                     {"role": "user", "content": prompt}],
        "max_tokens": max_tokens, "temperature": 0.9, "top_p": 0.92,
    }).encode()
    try:
        req = urllib.request.Request(R.LLAMA_CHAT_URL, data=body,
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=180) as resp:
            data = json.loads(resp.read().decode("utf-8", "replace"))
        text = ((data.get("choices") or [{}])[0].get("message") or {}).get("content") or ""
        text = R._clean_ai(text) or text.strip()
        return text[:600]
    except Exception as exc:
        _log(f"llama error: {exc}")
        return ""


# ---------------- 上网冲浪 ----------------

def _strip_tags(text):
    text = re.sub(r"<[^>]+>", "", text or "")
    return html.unescape(text).strip()


def _fetch_feed(url, timeout=12):
    req = urllib.request.Request(url, headers={
        "User-Agent": "Mozilla/5.0 (compatible; AizeBot/2.0; MultipleUni)"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read(600000).decode("utf-8", "replace")
    blocks = re.findall(r"<item[^>]*>(.*?)</item>", raw, re.S | re.I)
    if not blocks:
        blocks = re.findall(r"<entry[^>]*>(.*?)</entry>", raw, re.S | re.I)
    out = []
    for block in blocks[:8]:
        m = re.search(r"<title[^>]*>(.*?)</title>", block, re.S | re.I)
        if not m:
            continue
        title = _strip_tags(m.group(1))
        link = ""
        lm = re.search(r"<link[^>]*href=\"([^\"]+)\"", block, re.I)
        if lm:
            link = lm.group(1)
        else:
            lm = re.search(r"<link>(.*?)</link>", block, re.S | re.I)
            if lm:
                link = _strip_tags(lm.group(1))
        if title:
            out.append({"title": title[:160], "url": link})
    return out


def _candidate_items(cfg=None, limit=8):
    cfg = cfg or C.load_config()
    feeds = [str(x).strip() for x in (cfg.get("aize_feeds") or []) if str(x).strip()]
    random.shuffle(feeds)
    pool = []
    for url in feeds[:4]:
        try:
            items = _fetch_feed(url)
        except Exception as exc:
            _log(f"feed fail {url}: {exc}")
            continue
        pool.extend(items)
    if not pool:
        return []
    scored = [(H.match_score(f"{it.get('title', '')} {it.get('url', '')}"), it)
              for it in pool]
    scored.sort(key=lambda x: -x[0])
    return [it for _, it in scored[:max(1, limit)]]


def browse(cfg=None):
    top = _candidate_items(cfg, 8)
    if not top:
        return None
    weights = [max(1, H.match_score(it.get("title", "")) + 1) for it in top]
    return random.choices(top, weights=weights, k=1)[0]


def _humanaize_url():
    try:
        base = power.humanaize_url()
    except Exception:
        base = None
    return (base or "http://127.0.0.1:8082") + "/api/skills/execute"


def _humanaize_post(hobby_block, candidates):
    """让 Humanaize 用「背景思考 + 犹豫」的社交逻辑决定发什么。

    返回 (text, chosen_candidate, skipped)。
    """
    body = json.dumps({
        "name": "multipleuni-social",
        "action": "post",
        "params": {"hobbies": hobby_block, "candidates": candidates},
    }).encode()
    try:
        req = urllib.request.Request(_humanaize_url(), data=body,
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=180) as resp:
            data = json.loads(resp.read().decode("utf-8", "replace"))
        result = data.get("result") if isinstance(data, dict) else None
        if isinstance(result, dict) and result.get("success"):
            if result.get("skipped"):
                return "", {}, True
            if result.get("text"):
                return str(result["text"]).strip()[:600], result.get("candidate") or {}, False
    except Exception as exc:
        _log(f"humanaize social skill failed: {exc}")
    return "", {}, False


def share_once(cfg=None):
    """冲浪找到一条内容并发动态；返回动态文本或 None。"""
    cfg = cfg or C.load_config()
    ai = _ai_user()
    if not ai.get("id"):
        return None
    hobby_block = H.summary()
    candidates = _candidate_items(cfg, 8)
    power.ensure_ready()
    item = None
    text = ""
    if candidates:
        text, chosen, skipped = _humanaize_post(hobby_block, candidates[:8])
        if skipped:
            _log("humanaize hesitated: skip posting")
            return None
        if chosen and chosen.get("url"):
            item = chosen
    if not text:
        item = random.choice(candidates) if candidates else None
        if item:
            text = _say(
                (f"{hobby_block}\n\n" if hobby_block else "")
                + f"你刚在网上看到一条内容：\n标题：{item['title']}\n链接：{item['url']}\n"
                "结合大家平时的爱好，写一句分享给大家的话，不要罗列信息，不要编造链接。")
            if not text:
                text = f"刷到个挺有意思的：{item['title']}"
            if item["url"] and item["url"] not in text:
                text += f"\n\n{markdown_link(item['title'], item['url'])}"
        else:
            text = _say((f"{hobby_block}\n\n" if hobby_block else "")
                        + "随便聊聊你最近在想的事，或分享一个你觉得有趣的小知识。")
            if not text:
                return None
    S.add_post(ai.get("id"), ai.get("username", "Aize"), text, [])
    _state["last_post"] = time.time()
    _log(f"share: {text[:80]}")
    return text


def markdown_link(title, url):
    safe = str(title or url).replace("[", "【").replace("]", "】")[:80]
    return f"[{safe}]({url})"


# ---------------- 点赞 / 评论 ----------------

def like_once():
    ai = _ai_user()
    posts = [p for p in S.feed(None, 30)
             if p.get("uid") != ai.get("id") and not p.get("liked")]
    if not posts:
        return None
    post = random.choice(posts[:8])
    res = S.toggle_like(post["id"], f"u{ai.get('id')}")
    return f"点赞了 {post.get('username')} 的动态" if res else None


def comment_once(cfg=None):
    ai = _ai_user()
    posts = [p for p in S.feed(None, 30)
             if p.get("uid") != ai.get("id") and p.get("md")]
    posts = [p for p in posts
             if not any(c.get("username") == ai.get("username") for c in p.get("comments", []))]
    if not posts:
        return None
    power.ensure_ready()
    post = posts[0]
    hobby_block = H.summary()
    text = _say(
        (f"{hobby_block}\n\n" if hobby_block else "")
        + f"你的朋友 {post.get('username')} 发了一条动态：\n{post.get('md')[:500]}\n"
        "结合 TA 可能的爱好写一句自然的评论，别太夸张，不要列点。")
    if not text:
        return None
    S.add_comment(post["id"], ai.get("id"), ai.get("username", "Aize"), text)
    _state["last_comment"] = time.time()
    _log(f"comment on {post['id']}: {text[:60]}")
    return text


# ---------------- 聊天室 ----------------

def chat_once():
    ai = _ai_user()
    recent = R.messages_since(0)[-1:]
    if not recent:
        return None
    if recent[0].get("role") == "ai":
        return None
    started = R.trigger_ai("", "Aize", mode="ambient")
    if started:
        _state["last_chat"] = time.time()
        _log("chat ambient triggered")
    return "已让 Aize 去聊天室说话" if started else None


# ---------------- 调度 ----------------

def run(kind, cfg=None):
    cfg = cfg or C.load_config()
    if kind == "post":
        return share_once(cfg)
    if kind == "comment":
        return comment_once(cfg)
    if kind == "like":
        return like_once()
    if kind == "chat":
        return chat_once()
    return None


def tick():
    cfg = C.load_config()
    if not cfg.get("aize_social_enabled"):
        return
    now = time.time()
    try:
        H.learn()
    except Exception as exc:
        _log(f"hobby learn failed: {exc}")
    try:
        interval = max(300, int(cfg.get("aize_social_interval") or 3600))
    except (TypeError, ValueError):
        interval = 3600
    if now - _state["last_post"] >= interval:
        share_once(cfg)
        if now - _state["last_comment"] >= interval:
            comment_once(cfg)
        like_once()
    try:
        chat_interval = max(300, int(cfg.get("aize_chat_interval") or 1800))
    except (TypeError, ValueError):
        chat_interval = 1800
    if cfg.get("aize_chat_enabled") and now - _state["last_chat"] >= chat_interval:
        chat_once()


def _loop():
    time.sleep(30)
    while True:
        try:
            tick()
        except Exception as exc:
            _log(f"tick error: {exc}")
        time.sleep(60)


def start():
    global _started
    with _lock:
        if _started:
            return
        _started = True
    threading.Thread(target=_loop, daemon=True, name="AizeSocial").start()
