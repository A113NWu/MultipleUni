# -*- coding: utf-8 -*-
"""界面多语言：请求语言由 Cookie/查询参数决定，通过 ContextVar 传递。

页面里中文文案保持内联，英文从 STRINGS 取；这样中文页面零改动风险。
"""

import contextvars
import re

SUPPORTED = ("zh", "en")

_lang = contextvars.ContextVar("mu_lang", default="zh")

STRINGS = {
    # 顶部导航与通用
    "nav.home": "Home",
    "nav.social": "Feed",
    "nav.blog": "Blog",
    "nav.mc": "MC",
    "nav.activities": "Events",
    "nav.chat": "Chat",
    "nav.federation": "Federation",
    "nav.ops": "Ops",
    "nav.feedback": "Feedback",
    "nav.files": "Drive",
    "nav.admin": "Admin",
    "nav.logout": "Sign out",
    "nav.login": "Log in",
    "nav.register": "Sign up",
    "nav.inbox": "Messages",
    "nav.main": "Navigation",
    "nav.close": "Close",
    "nav.dm": "Messages",
    "nav.theme": "Toggle light/dark",
    "nav.lang": "中文",
    "nav.settings": "Settings",
    "nav.app": "Downloads",
    "nav.app_title": "Download the latest client",

    # 页脚与公告
    "footer.notice": "Server notice",
    "footer.events": "Events",
    "footer.mobile": "Mobile",
    "notice.kicker": "SERVER NOTICE",
    "notice.title": "About server uptime and power cost",
    "notice.p1": "Hi friend — our budget is not enough to keep the server running 24/7, "
                 "and we are truly sorry about that. Thank you for understanding.",
    "notice.p2": "From now on the server is online on weekdays only during 08:00–12:00 and "
                 "14:00–18:00, and sleeps the rest of the time to save power; "
                 "on weekends (Saturday and Sunday) it runs continuously for 48 hours. "
                 "We are sorry for the inconvenience.",
    "notice.p3": "If you would like to help with the electricity bill, any sponsorship is "
                 "deeply appreciated, even a tiny amount.",
    "notice.note": "This notice is shown automatically once; you can reopen it from the "
                   "footer link “Server notice”.",
    "notice.donate": "Donate · Support the server",
    "notice.ok": "Got it",

    # 聊天室
    "chat.title": "Chat",
    "chat.room": "# Lobby · Local + Federation",
    "chat.aize": "Ask Aize to speak",
    "chat.typing": "Aize is typing…",
    "chat.placeholder": "Type a message, @Aize to get a reply…",
    "chat.send": "Send",
    "chat.emoji": "Emoji",
    "chat.image": "Image",
    "chat.file": "File",

    # 首页
    "home.hi": "Hi, I'm {name}",
    "home.enter_social": "Open the feed",
    "home.enter_chat": "Enter chat",
    "home.join": "Join {title}",
    "home.look": "Browse the feed",
    "home.about": "About me",
    "home.about_ai": "About Humanaize",
    "home.release": "Latest release",
    "home.listen": "Listen to the latest single",
    "home.all_events": "All events",
    "home.all_events_desc": "See every running and finished event.",
    "home.events_center": "Events",
    "home.event": "Event",
    "home.event_desc": "Photo contest",
    "home.feed_sub": "Updates from people you follow, community discussions and new shares.",
    "home.online_now": "Users online",
    "home.active_hint": "Active in the last 5 minutes",
    "home.hot_topics": "Trending topics",
    "home.no_topics": "No topic activity yet",
    "home.server_info": "Server status",
    "home.notifications": "Notifications",
    "home.no_notifications": "No notifications yet",
    "home.hot_blog": "Trending article",
    "home.no_blog": "No articles yet",
    "home.view": "View",
    "home.view_all": "View all",
    "card.social": "Feed",
    "card.social_desc": "Post in Markdown with images, files, likes and comments.",
    "card.blog": "Blog",
    "card.blog_desc": "Long-form Markdown articles with covers and attachments.",
    "card.chat": "Chat room",
    "card.chat_desc": "Group chat with text, images, files and emoji.",
    "card.cloud": "Drive",
    "card.cloud_desc": "Private file storage: upload, preview and share.",
    "card.fed": "Federation",
    "card.fed_desc": "Invite other MultipleUni servers and relay chat across nodes.",

    # 博客
    "blog.title": "Blog",
    "blog.sub": "Markdown articles · covers · attachments",
    "blog.write": "Write",
    "blog.login_write": "Log in to write",
    "blog.all": "All",
    "blog.favorites": "My favorites",
    "blog.fav_title": "My favorites",
    "blog.fav_sub": "Articles you saved",
    "blog.empty": "No articles yet. Be the first to write one.",
    "blog.fav_empty": "You have not saved any article yet.",
    "blog.views": "{n} views",
    "blog.back": "Back to blog",
    "blog.author_home": "Author profile",
    "blog.like": "Like",
    "blog.fav": "Save",
    "blog.comment": "Comments",
    "blog.comments": "Comments",
    "blog.comment_empty": "No comments yet. Start the conversation.",
    "blog.comment_ph": "Write a comment… Markdown supported",
    "blog.comment_send": "Post comment",
    "blog.login_hint": "Log in to comment, like and save articles.",
    "blog.edit": "Edit",
    "blog.delete": "Delete",
    "blog.share": "Share",
    "blog.share_post": "Share to feed",

    # Minecraft
    "mc.title": "MC Server",
    "mc.join": "Join address",
    "mc.join_note": "Minecraft only accepts “host:port” — a web URL cannot launch the game. "
                    "Copy an address below into Multiplayer → Add Server.",
    "mc.lan": "LAN (same Wi-Fi)",
    "mc.ext": "Public address (requires a TCP tunnel)",
    "mc.ext_missing": "No public address configured yet. LAN only for now.",
    "mc.steps": "How to join",
    "mc.step1": "Install Forge 1.20.1, then download and extract the client modpack into .minecraft.",
    "mc.download": "Download client modpack",
    "mc.step2": "Launch the game, open Multiplayer, click Add Server.",
    "mc.step3": "Paste the address above and double-click to join.",
    "mc.players": "Players online",
    "mc.mods": "Mods",
    "mc.mods_note": "Forge 1.20.1 modpack — the client must install the same mods.",
    "mc.copy": "Copy",
    "mc.online": "Online",
    "mc.offline": "Offline",
    "mc.nobody": "No players online",
    "mc.status": "Status",
    "mc.unknown": "Unknown",

    # 登录
    "login.title": "Log in",
    "login.sub": "Chat, drive, blog and events require an account",
    "login.account": "Account",
    "login.account_ph": "Email / phone / username",
    "login.password": "Password",
    "login.btn": "Log in",
    "login.back": "Back to home",
    "login.no_account": "No account yet? Sign up on the home page.",

    # 动态文案
    "time.just_now": "Just now",
    "time.minutes_ago": "{n} min ago",
    "time.hours_ago": "{n} h ago",
    "time.days_ago": "{n} d ago",
    "time.now": "Immediately",
    "common.unset": "Not set",
    "profile.home_title": "{name}\u2019s profile",
    "profile.views": "{n} views",
    "profile.linked": "Linked · {name}",
    "social.following_n": "Following {n}",
    "post.comments": "💬 {n} comments",
    "activity.will_start": "The event starts at {time}. You can submit and vote after it starts.",
    "contest.voted": "You voted: {title}",
    "ops.disk": "Disk {pct}% used · {free} GB free",
    "ops.mem": "Memory {pct}% used",
    "ops.pending": "Pending approvals: {a} · Pending requests: {b}",
    "contest.start": "Start",
    "contest.deadline": "Deadline",
    "common.user": "User",
    "settings.unlimited": "Unlimited",
    "oauth.login": "{label} login",
    "admin.signed_in": "Signed in: {name} · Changes take effect immediately",
    "admin.home_entry": "Home: ",
    "admin.live": "Live: ",
    "admin.enable_named": "Enable {name}",
    "admin.site_url": "This site",
    "admin.sender_number": "sender number",
    "admin.sms_body": "SMS body",
    "common.on": "On",
    "common.off": "Off",
    "common.yes": "Yes",
    "common.no": "No",
    "mc.motd_fallback": "Minecraft Server",
}


def set_lang(code):
    code = (code or "").strip().lower()
    if code not in SUPPORTED:
        code = "zh"
    _lang.set(code)
    return code


def get_lang():
    return _lang.get()


def is_en():
    return _lang.get() == "en"


def tx(zh, key=None, **kwargs):
    """英文时取词表，否则返回传入的中文文案。"""
    text = zh
    if _lang.get() == "en" and key:
        text = STRINGS.get(key) or zh
    if kwargs:
        try:
            return text.format(**kwargs)
        except (KeyError, IndexError):
            return text
    return text


# ---------------- 渲染后文本替换（兜底覆盖模板与 JS 里的中文） ----------------

_CJK = re.compile(r"[\u4e00-\u9fff]")
_BLOCK = re.compile(
    r"(<style\b[^>]*>.*?</style>|<textarea\b[^>]*>.*?</textarea>|"
    r"<pre\b[^>]*>.*?</pre>|<code\b[^>]*>.*?</code>)", re.I | re.S)
_SCRIPT = re.compile(r"(<script\b[^>]*>)(.*?)(</script>)", re.I | re.S)
_TAG = re.compile(r"<[^>]+>")
_TRANS_ATTR = re.compile(
    r"""(\b(?:placeholder|title|aria-label|alt|data-confirm|data-msg|data-hint|data-title|data-text)\s*=\s*)(["'])(.*?)\2""",
    re.I | re.S)
_JS_STR = re.compile(r"""'(?:[^'\\\n]|\\.)*'|"(?:[^"\\\n]|\\.)*"|`(?:[^`\\]|\\.)*`""")
_phrases = None
_DYN = [
    (re.compile(r"^(\d+)\s*票$"), r"\1 votes"),
    (re.compile(r"^(\d+)\s*赞$"), r"\1 likes"),
    (re.compile(r"^(\d+)\s*评论$"), r"\1 comments"),
    (re.compile(r"^(\d+)\s*次阅读$"), r"\1 views"),
    (re.compile(r"^共\s*(\d+)\s*件作品$"), r"\1 works"),
    (re.compile(r"^💬\s*(\d+)\s*评论$"), r"💬 \1 comments"),
    (re.compile(r"^已关注\s*(\d+)\s*人$"), r"Following \1"),
    (re.compile(r"^你已投票：(.+)$"), r"You voted: \1"),
    (re.compile(r"^活动将于\s*(.+?)\s*开始，届时可投稿与投票。$"),
     r"The event starts at \1. You can submit and vote after it begins."),
    (re.compile(r"^开始[： ]\s*(.+)$"), r"Start: \1"),
    (re.compile(r"^截止[： ]\s*(.+)$"), r"Deadline: \1"),
    (re.compile(r"^(.+?)\s*的主页$"), "\\1\u2019s profile"),
    (re.compile(r"^(.+?)\s*/\s*不限$"), r"\1 / Unlimited"),
    (re.compile(r"^磁盘\s*([\d.]+)%\s*已用\s*·\s*剩余\s*([\d.]+)\s*GB$"),
     r"Disk \1% used · \2 GB free"),
    (re.compile(r"^内存\s*([\d.]+)%\s*已用$"), r"Memory \1% used"),
    (re.compile(r"^待审批\s*(\d+)\s*·\s*待处理需求\s*(\d+)$"),
     r"Pending approvals: \1 · Pending requests: \2"),
]


def _phrase_data():
    global _phrases
    if _phrases is None:
        try:
            from ui_en import PHRASES
        except Exception:
            PHRASES = {}
        _phrases = (PHRASES, None)
    return _phrases


def _translate_core(core, phrases, depth=0):
    if not core:
        return None
    en = phrases.get(core)
    if en is not None:
        return en
    for rx, rep in _DYN:
        m = rx.match(core)
        if m:
            return m.expand(rep)
    if depth < 4:
        # 处理“A · B”这类由静态文案与动态值拼成的节点
        if " · " in core:
            parts = core.split(" · ")
            out, changed = [], False
            for p in parts:
                q = _translate_core(p.strip(), phrases, depth + 1)
                if q is not None:
                    changed = True
                    out.append(q)
                else:
                    out.append(p.strip())
            if changed:
                return " · ".join(out)
        # 处理“标签：值”这类节点（值可以是数字、英文或另一条词条）
        if "：" in core:
            left, _, right = core.partition("：")
            l_en = _translate_core(left.strip(), phrases, depth + 1)
            r_en = _translate_core(right.strip(), phrases, depth + 1)
            if l_en is None and left.strip() and not _CJK.search(left):
                l_en = left.strip()
            if r_en is None and right.strip() and not _CJK.search(right):
                r_en = right.strip()
            if l_en is not None and r_en is not None:
                return l_en + ": " + r_en
        # 处理前缀符号（如 · 描述）
        for pref in ("· ", "• "):
            if core.startswith(pref):
                q = _translate_core(core[len(pref):].strip(), phrases, depth + 1)
                if q is not None:
                    return pref + q
    return None


def _sub_text(text, phrases, rx=None):
    """只做整段精确匹配，避免把用户正文里的词替换掉。"""
    if not text or not _CJK.search(text) or not phrases:
        return text
    m = re.match(r"^(\s*)(.*?)(\s*)$", text, re.S)
    core = m.group(2)
    en = _translate_core(core, phrases)
    if en is None:
        return text
    return m.group(1) + en + m.group(3)


def localize_text(text):
    """英文模式下替换一段文本中的已知中文界面文案。"""
    if _lang.get() != "en" or not isinstance(text, str) or not text:
        return text
    phrases, rx = _phrase_data()
    return _sub_text(text, phrases, rx)


def localize_value(obj):
    """递归翻译 JSON 对象里的界面提示（仅整串精确匹配，避免误伤正文）。"""
    if _lang.get() != "en":
        return obj
    if isinstance(obj, str):
        s = obj.strip()
        phrases, _ = _phrase_data()
        return phrases.get(s, obj) if s in phrases else obj
    if isinstance(obj, list):
        return [localize_value(x) for x in obj]
    if isinstance(obj, dict):
        return {k: localize_value(v) for k, v in obj.items()}
    return obj


def localize(html):
    """英文模式下本地化整页 HTML（正文、属性与脚本字符串），跳过 style/pre/code。"""
    if _lang.get() != "en" or not html or not _CJK.search(html):
        return html
    phrases, rx = _phrase_data()
    if not phrases:
        return html

    def sub_tag(tag):
        if not _CJK.search(tag):
            return tag

        def sub_attr(am):
            val = am.group(3)
            if not _CJK.search(val):
                return am.group(0)
            return am.group(1) + am.group(2) + _sub_text(val, phrases) + am.group(2)

        return _TRANS_ATTR.sub(sub_attr, tag)

    def tr_segment(s):
        """处理一段可能内嵌 HTML 标签的文本（用于 JS 字符串里的 HTML 片段）。"""
        segs = re.split(r"(<[^>]+>)", s)
        for i, seg in enumerate(segs):
            if not seg or not _CJK.search(seg):
                continue
            segs[i] = sub_tag(seg) if seg.startswith("<") else _sub_text(seg, phrases)
        return "".join(segs)

    def sub_js_literal(m):
        lit = m.group(0)
        inner = lit[1:-1]
        if not _CJK.search(inner):
            return lit
        if "<" in inner or ">" in inner:
            inner = tr_segment(inner)
        else:
            inner = _sub_text(inner, phrases)
        return lit[0] + inner + lit[0]

    def sub_script(m):
        open_, code, close_ = m.group(1), m.group(2), m.group(3)
        if _CJK.search(code):
            code = _JS_STR.sub(sub_js_literal, code)
        return open_ + code + close_

    html = _SCRIPT.sub(sub_script, html)
    saved = []

    def keep(m):
        saved.append(m.group(0))
        return f"<!--MU-KEEP-{len(saved) - 1}-->"

    html = _BLOCK.sub(keep, html)
    html = tr_segment(html)
    for i, block in enumerate(saved):
        html = html.replace(f"<!--MU-KEEP-{i}-->", block)
    return html
