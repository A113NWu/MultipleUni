# -*- coding: utf-8 -*-
"""界面多语言：请求语言由 Cookie/查询参数决定，通过 ContextVar 传递。

页面里中文文案保持内联，英文从 STRINGS 取；这样中文页面零改动风险。
"""

import contextvars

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
    "nav.inbox": "Notifications",
    "nav.dm": "Messages",
    "nav.theme": "Toggle light/dark",
    "nav.lang": "中文",
    "nav.settings": "Settings",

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
    "mc.step1": "Install Forge 1.20.1 and the same mods as the server.",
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
