# -*- coding: utf-8 -*-
"""Aize 的兴趣学习：从资料、动态与博客里归纳大家的爱好。"""

import json
import os
import re
import threading
import time

import blog as B
import social as S
import users as U

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data", "aize")
STORE = os.path.join(DATA, "hobbies.json")
_lock = threading.Lock()

# 关键词 -> 爱好标签。命中越多，说明用户越可能喜欢这个方向。
TAXONOMY = {
    "铁路摄影": ["铁路", "火车", "高铁", "动车", "机车", "摄影", "相机", "胶片", "站台", "铁轨"],
    "音乐": ["音乐", "歌", "专辑", "乐队", "吉他", "钢琴", "livehouse", "演唱会", "耳机"],
    "游戏": ["游戏", "steam", "switch", "ps5", "原神", "我的世界", "minecraft", "联机", "电竞"],
    "编程": ["编程", "代码", "python", "linux", "开源", "github", "算法", "服务器", "部署"],
    "动漫": ["动漫", "番剧", "漫画", "二次元", "手办", "cos", "轻小说"],
    "阅读": ["书", "阅读", "小说", "文学", "散文", "诗歌", "作者", "读完"],
    "旅行": ["旅行", "旅游", "徒步", "露营", "自驾", "风景", "城市", "拍车"],
    "美食": ["美食", "做饭", "咖啡", "奶茶", "火锅", "烘焙", "餐厅", "探店"],
    "运动": ["跑步", "健身", "篮球", "足球", "羽毛球", "骑行", "游泳", "爬山"],
    "电影": ["电影", "影院", "导演", "影评", "纪录片", "剧集"],
    "科技": ["科技", "ai", "模型", "芯片", "数码", "手机", "电脑", "硬件"],
    "手工": ["手工", "模型", "拼装", "木工", "绘画", "画画", "设计"],
}


def _load():
    os.makedirs(DATA, exist_ok=True)
    if not os.path.exists(STORE):
        return {"updated": 0, "users": {}, "top": []}
    try:
        with open(STORE, "r", encoding="utf-8") as f:
            d = json.load(f)
    except Exception:
        return {"updated": 0, "users": {}, "top": []}
    d.setdefault("users", {})
    d.setdefault("top", [])
    return d


def _save(d):
    os.makedirs(DATA, exist_ok=True)
    tmp = STORE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=2)
    os.replace(tmp, STORE)


def _split_hobbies(text):
    return [x.strip() for x in re.split(r"[,，、;；/\s]+", str(text or "")) if x.strip()]


def _score_text(text):
    low = str(text or "").lower()
    score = {}
    for tag, words in TAXONOMY.items():
        hits = sum(low.count(w) for w in words)
        if hits:
            score[tag] = hits
    return score


def learn():
    """重新归纳所有用户的爱好，返回聚合摘要。"""
    user_map = {}
    users = [u for u in U.all_users() if not u.get("system")]
    by_uid = {u.get("id"): u for u in users}
    scores = {u.get("id"): {} for u in users}
    for u in users:
        for tag in _split_hobbies(u.get("hobbies")):
            scores[u.get("id")][tag] = scores[u.get("id")].get(tag, 0) + 5
    # 动态
    for post in S.feed(None, 300):
        uid = post.get("uid")
        if uid not in scores:
            continue
        for tag, n in _score_text(post.get("md", "")).items():
            scores[uid][tag] = scores[uid].get(tag, 0) + n
    # 博客
    for card in B.list_posts(300):
        uid = card.get("uid")
        if uid not in scores:
            continue
        full = B.get_post(card.get("id")) or {}
        text = f"{card.get('title', '')} {full.get('md', '')}"
        for tag, n in _score_text(text).items():
            scores[uid][tag] = scores[uid].get(tag, 0) + n * 2
    aggregate = {}
    for uid, tags in scores.items():
        rec = by_uid.get(uid) or {}
        top = sorted(tags.items(), key=lambda kv: -kv[1])[:6]
        user_map[str(uid)] = {
            "name": rec.get("username", ""),
            "explicit": _split_hobbies(rec.get("hobbies")),
            "tags": [{"tag": t, "score": n} for t, n in top],
        }
        for t, n in top:
            aggregate[t] = aggregate.get(t, 0) + n
    top = sorted(aggregate.items(), key=lambda kv: -kv[1])[:10]
    data = {
        "updated": int(time.time()),
        "users": user_map,
        "top": [{"tag": t, "score": n} for t, n in top],
    }
    with _lock:
        _save(data)
    return data


def summary():
    """返回给模型/前端看的爱好摘要。"""
    data = _load()
    if not data.get("updated") or time.time() - int(data.get("updated") or 0) > 21600:
        try:
            data = learn()
        except Exception:
            pass
    lines = []
    top = data.get("top") or []
    if top:
        lines.append("大家最近的共同爱好：" + "、".join(
            f"{x.get('tag')}({x.get('score')})" for x in top))
    for uid, rec in (data.get("users") or {}).items():
        tags = [t.get("tag") for t in (rec.get("tags") or []) if t.get("tag")]
        if tags:
            lines.append(f"{rec.get('name') or ('用户' + uid)}：" + "、".join(tags))
    return "\n".join(lines)


def match_score(text):
    data = _load()
    weights = {x.get("tag"): int(x.get("score") or 0) for x in (data.get("top") or [])}
    total = 0
    low = str(text or "").lower()
    for tag, words in TAXONOMY.items():
        hits = sum(low.count(w) for w in words)
        if hits:
            total += hits * (1 + weights.get(tag, 0))
    return total


def top_tags(limit=8):
    data = _load()
    return [x.get("tag") for x in (data.get("top") or [])][:limit]
