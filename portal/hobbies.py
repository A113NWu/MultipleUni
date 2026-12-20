# -*- coding: utf-8 -*-
"""Aize 的兴趣学习：从资料、动态、博客与互动反馈里归纳大家爱看什么。

和经验数据库一样，不只记「是谁喜欢什么」，还沿着兴趣链向上归纳：
关键词 → 爱好标签 → 更大的兴趣方向；互动越多，权重越高。
Aize 自己发的动态只有在收到点赞/评论时才计入，避免自说自话把兴趣带偏。
"""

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
CACHE_SECONDS = 600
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

# 兴趣链：具体爱好 → 更大的方向，用于给模型一整条联想，而不是孤立标签。
PARENTS = {
    "铁路摄影": "摄影",
    "音乐": "文化艺术",
    "阅读": "文化艺术",
    "电影": "文化艺术",
    "动漫": "次文化",
    "游戏": "娱乐",
    "编程": "科技创作",
    "科技": "数码生活",
    "手工": "创作",
    "旅行": "生活方式",
    "美食": "生活方式",
    "运动": "健康生活",
}


def _load():
    os.makedirs(DATA, exist_ok=True)
    if not os.path.exists(STORE):
        return {"updated": 0, "users": {}, "top": [], "aize_recent": []}
    try:
        with open(STORE, "r", encoding="utf-8") as f:
            d = json.load(f)
    except Exception:
        return {"updated": 0, "users": {}, "top": [], "aize_recent": []}
    d.setdefault("users", {})
    d.setdefault("top", [])
    d.setdefault("aize_recent", [])
    return d


def _save(d):
    os.makedirs(DATA, exist_ok=True)
    tmp = STORE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=2)
    os.replace(tmp, STORE)


def _split_hobbies(text):
    return [x.strip() for x in re.split(r"[,，、;；/\s]+", str(text or "")) if x.strip()]


def _count_keyword(text, word):
    """英文关键词按整词匹配，避免 "ai" 命中 "rain" 这类误判。"""
    w = str(word or "").lower()
    if not w:
        return 0
    if re.search(r"[a-z]", w) and re.fullmatch(r"[a-z0-9_+#.\- ]+", w):
        return len(re.findall(r"(?<![a-z0-9])" + re.escape(w) + r"(?![a-z0-9])", text))
    return text.count(w)


def _score_text(text):
    low = str(text or "").lower()
    score = {}
    for tag, words in TAXONOMY.items():
        hits = sum(_count_keyword(low, w) for w in words)
        if hits:
            score[tag] = hits
    return score


def _chain(tag):
    parent = PARENTS.get(tag)
    return [tag, parent] if parent else [tag]


def _ago(ts):
    try:
        seconds = max(0, int(time.time() - int(ts or 0)))
    except (TypeError, ValueError):
        return "之前"
    if seconds < 3600:
        return f"{max(1, seconds // 60)} 分钟前"
    if seconds < 86400:
        return f"{seconds // 3600} 小时前"
    return f"{seconds // 86400} 天前"


def _strength(score, top_score):
    if top_score <= 0:
        return "一般"
    ratio = float(score) / float(top_score)
    if ratio >= 0.7:
        return "很强"
    if ratio >= 0.35:
        return "较强"
    return "一般"


def _post_engagement(post):
    likes = int(post.get("like_count") or 0)
    comments = int(post.get("comment_count") or 0)
    return likes, comments, likes * 3 + comments * 4


def learn(force=False):
    """重新归纳所有用户的兴趣，返回聚合摘要。

    互动权重：别人点赞/评论越多，越能说明大家爱看这个方向；
    Aize 自己的动态只有收到互动才算数，避免把她的自言自语当成大家兴趣。
    """
    cached = _load()
    if (not force and cached.get("updated")
            and time.time() - int(cached.get("updated") or 0) < CACHE_SECONDS):
        return cached

    ai = U.find("Aize") or {}
    ai_id = ai.get("id")
    users = [u for u in U.all_users() if not u.get("system")]
    by_uid = {u.get("id"): u for u in users}
    scores = {u.get("id"): {} for u in users}
    aggregate = {}

    for u in users:
        for tag in _split_hobbies(u.get("hobbies")):
            scores[u.get("id")][tag] = scores[u.get("id")].get(tag, 0) + 8
            aggregate[tag] = aggregate.get(tag, 0) + 8

    posts = S.feed(None, 300)
    recent_ai = []
    for post in posts:
        uid = post.get("uid")
        is_ai = ai_id is not None and uid == ai_id
        likes, comments, engagement = _post_engagement(post)
        if is_ai:
            recent_ai.append({
                "text": (post.get("md") or "")[:160],
                "likes": likes,
                "comments": comments,
                "created": post.get("created", 0),
            })
            if engagement <= 0:
                continue
            weight = min(25.0, (1.0 + engagement) * 0.9)
        else:
            if uid not in scores:
                continue
            weight = min(25.0, 1.0 + engagement)
        for tag, n in _score_text(post.get("md", "")).items():
            if is_ai:
                aggregate[tag] = aggregate.get(tag, 0) + n * weight
            elif uid in scores:
                scores[uid][tag] = scores[uid].get(tag, 0) + n * weight
                aggregate[tag] = aggregate.get(tag, 0) + n * weight
        # 评论内容也是观众兴趣的直接反馈；Aize 自己的评论不算观众兴趣。
        for c in post.get("comments") or []:
            if ai_id is not None and c.get("uid") == ai_id:
                continue
            for tag, n in _score_text(c.get("md", "")).items():
                aggregate[tag] = aggregate.get(tag, 0) + n * 1.5

    for card in B.list_posts(300):
        uid = card.get("uid")
        if ai_id is not None and uid == ai_id:
            continue
        if uid not in scores:
            continue
        full = B.get_post(card.get("id")) or {}
        text = f"{card.get('title', '')} {full.get('md', '')}"
        for tag, n in _score_text(text).items():
            scores[uid][tag] = scores[uid].get(tag, 0) + n * 2
            aggregate[tag] = aggregate.get(tag, 0) + n * 2

    user_map = {}
    for uid, tags in scores.items():
        rec = by_uid.get(uid) or {}
        top = sorted(tags.items(), key=lambda kv: -kv[1])[:6]
        user_map[str(uid)] = {
            "name": rec.get("username", ""),
            "explicit": _split_hobbies(rec.get("hobbies")),
            "tags": [{"tag": t, "score": n} for t, n in top],
        }

    top = sorted(aggregate.items(), key=lambda kv: -kv[1])[:10]
    top_score = top[0][1] if top else 0
    recent_ai.sort(key=lambda x: -int(x.get("created") or 0))
    data = {
        "updated": int(time.time()),
        "users": user_map,
        "top": [{
            "tag": t,
            "score": n,
            "strength": _strength(n, top_score),
            "chain": _chain(t),
        } for t, n in top],
        "aize_recent": recent_ai[:6],
    }
    with _lock:
        _save(data)
    return data


def summary():
    """返回给模型/前端看的兴趣摘要，含兴趣链与 Aize 最近动态的互动反馈。"""
    data = _load()
    if not data.get("updated") or time.time() - int(data.get("updated") or 0) > 21600:
        try:
            data = learn()
        except Exception:
            pass
    lines = []
    top = data.get("top") or []
    if top:
        lines.append("大家最近的共同兴趣：" + "、".join(
            f"{x.get('tag')}({x.get('strength') or '一般'})" for x in top[:8]))
        chains = []
        for x in top[:4]:
            chain = x.get("chain") or _chain(x.get("tag") or "")
            if len(chain) > 1:
                chains.append(" → ".join(chain))
        if chains:
            lines.append("兴趣链：" + "；".join(chains))
    else:
        lines.append("大家暂时还没有表现出明确的共同兴趣")

    for uid, rec in list((data.get("users") or {}).items())[:8]:
        tags = [t.get("tag") for t in (rec.get("tags") or []) if t.get("tag")]
        if tags:
            lines.append(f"{rec.get('name') or ('用户' + uid)}：" + "、".join(tags))

    recent = data.get("aize_recent") or []
    if recent:
        lines.append("Aize 最近发过的动态（看时间与互动，别重复、也别太频繁）：")
        for item in recent[:4]:
            text = re.sub(r"\s+", " ", str(item.get("text") or ""))[:90]
            lines.append(f"- {_ago(item.get('created'))}：{text}"
                         f"（赞 {item.get('likes', 0)} / 评 {item.get('comments', 0)}）")
    return "\n".join(lines)


def match_score(text):
    data = _load()
    weights = {x.get("tag"): int(x.get("score") or 0) for x in (data.get("top") or [])}
    total = 0
    low = str(text or "").lower()
    for tag, words in TAXONOMY.items():
        hits = sum(_count_keyword(low, w) for w in words)
        if hits:
            total += hits * (1 + weights.get(tag, 0))
    return total


def top_tags(limit=8):
    data = _load()
    return [x.get("tag") for x in (data.get("top") or [])][:limit]
