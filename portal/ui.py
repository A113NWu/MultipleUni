# -*- coding: utf-8 -*-
"""门户页面装配层：只准备数据与业务逻辑，HTML 模板位于 portal/frontend/pages/。"""

from html import escape
import json
import os
import re
import time
from urllib.parse import quote

import config as C
import dm as DM
import i18n as L
import notify as NT
import sys

from template import render as _render_template


def render(name, ctx=None):
    """渲染 frontend/pages/ 下的 HTML 模板（页面内容全部独立于 Python）。

    模板里的表达式与原来的 f-string 等价，因此需要能访问调用函数及其外层
    调用栈中 ui.py 函数的局部变量；这里沿调用栈合并 ui 模块帧的局部变量。
    """
    merged = {}
    try:
        frame = sys._getframe(1)
        frames = []
        while frame is not None:
            if frame.f_globals is globals():
                frames.append(frame)
            frame = frame.f_back
        for fr in reversed(frames):
            merged.update(fr.f_locals)
    except Exception:
        pass
    if ctx:
        merged.update(ctx)
    return _render_template(name, merged, globals())


def _user_layout(user, cfg):
    try:
        import users as _U
        if user and user.get("id") is not None:
            return _U.get_layout(user.get("id"), (cfg or {}).get("layout_defaults"))
        return _U.normalize_layout((cfg or {}).get("layout_defaults") or _U.DEFAULT_LAYOUT)
    except Exception:
        return {"nav": ["home", "social", "blog", "mc", "activities", "chat",
                        "federation", "ops", "cloud"],
                "rail": ["online", "topics", "server", "notices", "blog"]}


def _asset_names():
    dirs = [os.path.join(os.path.dirname(os.path.abspath(__file__)), "Assets"),
            os.path.join(C.DATA, "Assets")]
    out = []
    exts = (".gif", ".webp", ".png", ".jpg", ".jpeg", ".svg")
    for d in dirs:
        if not os.path.isdir(d):
            continue
        try:
            for name in sorted(os.listdir(d)):
                if name.lower().endswith(exts) and name not in out:
                    out.append(name)
        except OSError:
            continue
    return out


def _gif_cycle_ms(name, default_ms=2000):
    """解析 GIF 每帧延迟，返回完整播放一轮的毫秒数（供加载完成后的 loading-2 动画计时）。"""
    p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "Assets", name)
    try:
        with open(p, "rb") as f:
            d = f.read()
    except OSError:
        return default_ms
    if d[:3] != b"GIF":
        return default_ms
    i = 13
    flags = d[10] if len(d) > 10 else 0
    if flags & 0x80:
        i += 3 * (2 ** ((flags & 7) + 1))
    delays = []
    try:
        while i < len(d):
            b = d[i]
            if b == 0x3B:
                break
            if b == 0x21:
                label = d[i + 1]
                i += 2
                if label == 0xF9:
                    sz = d[i]
                    i += 1
                    if sz >= 4:
                        delays.append(d[i + 1] | (d[i + 2] << 8))
                    i += sz
                    if i < len(d) and d[i] == 0:
                        i += 1
                else:
                    while i < len(d) and d[i] != 0:
                        i += d[i] + 1
                    i += 1
            elif b == 0x2C:
                i += 1
                fl = d[i + 8] if i + 8 < len(d) else 0
                i += 9
                if fl & 0x80:
                    i += 3 * (2 ** ((fl & 7) + 1))
                i += 1
                while i < len(d) and d[i] != 0:
                    i += d[i] + 1
                i += 1
            else:
                break
    except (IndexError, ValueError):
        pass
    total = 0
    for cs in delays:
        # 帧延迟为 0/1 厘秒时浏览器按约 100ms 处理
        total += 100 if cs <= 1 else max(cs * 10, 20)
    return max(300, total) if total > 0 else default_ms


def _asset_version(name):
    dirs = [os.path.join(os.path.dirname(os.path.abspath(__file__)), "Assets"),
            os.path.join(C.DATA, "Assets")]
    for d in dirs:
        try:
            st = os.stat(os.path.join(d, name))
            return str(int(st.st_mtime))
        except OSError:
            continue
    return ""


def _loading_meta():
    urls = {}
    for name in ("loading-1.gif", "loading-2.gif"):
        v = _asset_version(name)
        urls[name] = f"/Assets/{quote(name)}" + (f"?v={v}" if v else "")
    return {
        "loading1": "loading-1.gif",
        "loading2": "loading-2.gif",
        "loading2_ms": _gif_cycle_ms("loading-2.gif", 2200),
        "loading1_ms": _gif_cycle_ms("loading-1.gif", 2400),
        "urls": urls,
    }


def loading_include(cfg, user=None):
    """供各页面（含静态设置页）注入加载配置与脚本。"""
    return render("includes/loading_ui.html", {"cfg": cfg or {}, "user": user})


_ASSET_DIRECTIVE = re.compile(r"\$\[assetsload\s+([^\s\]]+)\s+(left|right)\s*\]", re.I)
_RAW_IMG = re.compile(r"<img\b[^>]*>", re.I)


def _sanitize_img(tag):
    attrs = []
    for m in re.finditer(r'([a-zA-Z-]+)\s*=\s*(?:"([^"]*)"|\'([^\']*)\'|([^\s>]+))', tag):
        key = m.group(1).lower()
        val = m.group(2) or m.group(3) or m.group(4) or ""
        if key not in ("src", "alt", "class", "width", "height", "style"):
            continue
        if key == "src" and not val.startswith(("http://", "https://", "/")):
            continue
        if key == "style" and ("url(" in val.lower() or "script" in val.lower()):
            continue
        attrs.append(f'{key}="{escape(val, quote=True)}"')
    if not any(a.startswith("src=") for a in attrs):
        return ""
    return render("sanitize_img_1.html", locals()) + " ".join(attrs) + ">"


def assets_text_html(text, wrap=True):
    render("assets_text_html_1.html", locals())
    raw = str(text or "")
    if not raw:
        return ""
    tokens = []

    def hold(html):
        tokens.append(html)
        return f"\x00{len(tokens) - 1}\x00"

    def img_repl(m):
        safe = _sanitize_img(m.group(0))
        return hold(safe) if safe else escape(m.group(0))

    s = _RAW_IMG.sub(img_repl, raw)
    available = set(_asset_names())

    def dir_repl(m):
        name = os.path.basename(m.group(1).strip())
        side = m.group(2).lower()
        if not name or name not in available:
            return ""
        before = s[:m.start()].strip()
        after = s[m.end():].strip()
        if not before:
            place = f"top-{side}"
        elif not after:
            place = f"bottom-{side}"
        else:
            place = f"inline-{side}"
        return hold(render("dir_repl_1.html", locals()))

    s = _ASSET_DIRECTIVE.sub(dir_repl, s)
    out = []
    for part in re.split(r"(\x00\d+\x00)", s):
        m = re.fullmatch(r"\x00(\d+)\x00", part or "")
        if m:
            out.append(tokens[int(m.group(1))])
        else:
            out.append(escape(part))
    html = "".join(out).replace("\n", render("assets_text_html_2.html", locals()))
    return render("assets_text_html_3.html", locals()) if wrap else html


def _relation_options(user, cfg=None):
    groups, users = {}, []
    try:
        import users as _U
        uid = user.get("id") if user else None
        if uid is not None:
            groups = _U.get_groups(uid)
        for u in _U.all_users():
            if not u.get("id") or u.get("system") or u.get("id") == uid:
                continue
            users.append({"id": u.get("id"), "username": u.get("username", "用户")})
    except Exception:
        pass
    return groups, users


def _scope_picker_html(user, cfg, prefix="social", visibility=None):
    if not user:
        return ""
    groups, users = _relation_options(user, cfg)
    vis = visibility if isinstance(visibility, dict) else {}
    mode = "restricted" if str(vis.get("mode") or "") == "restricted" else "public"
    sel_groups = {str(g) for g in (vis.get("groups") or [])}
    sel_users = {int(x) for x in (vis.get("users") or []) if str(x).isdigit()}
    g_html = ""
    for g, members in groups.items():
        chk = " checked" if g in sel_groups else ""
        g_html += (render("scope_picker_html_1.html", locals()))
    if not g_html:
        g_html = render("scope_picker_html_2.html", locals())
    u_html = ""
    for u in users[:300]:
        chk = " checked" if int(u["id"]) in sel_users else ""
        u_html += (render("scope_picker_html_3.html", locals()))
    if not u_html:
        u_html = render("scope_picker_html_4.html", locals())
    pub_chk = " checked" if mode == "public" else ""
    res_chk = " checked" if mode == "restricted" else ""
    label = ("所有人" if mode == "public"
             else f"指定范围（{len(sel_groups)} 组 / {len(sel_users)} 人）")
    return render("scope_picker_html_5.html", locals())


def _blocked_picker_html(user, cfg, prefix="blog", blocked=None):
    if not user:
        return ""
    _, users = _relation_options(user, cfg)
    sel = {int(x) for x in (blocked or []) if str(x).isdigit()}
    u_html = ""
    for u in users[:300]:
        chk = " checked" if int(u["id"]) in sel else ""
        u_html += (render("blocked_picker_html_1.html", locals()))
    label = f"已屏蔽 {len(sel)} 人" if sel else "未屏蔽"
    return render("blocked_picker_html_2.html", locals())


def _user_banner_url(user):
    name = str((user or {}).get("banner") or "")
    if not name:
        return ""
    try:
        import users as _U
        if not _U.banner_path(name):
            return ""
    except Exception:
        return ""
    return "/user-banner/" + quote(name)







def _oauth_ready(conf, key):
    if key == "generic":
        return bool(conf.get("client_id") and conf.get("authorize_url")
                    and conf.get("token_url") and conf.get("userinfo_url"))
    return bool(conf.get("client_id") and conf.get("client_secret"))


def _oauth_buttons(cfg):
    oauth_cfg = cfg.get("oauth") or {}
    if not oauth_cfg.get("enabled", True):
        return ""
    labels = {"github": "GitHub", "qq": "QQ", "wechat": "微信", "generic": "第三方"}
    buttons = []
    for key in ("github", "qq", "wechat", "generic"):
        conf = (oauth_cfg.get("providers") or {}).get(key) or {}
        if not conf.get("enabled") or not _oauth_ready(conf, key):
            continue
        label = escape(conf.get("label") or labels[key])
        login_label = L.tx(f"{label} 登录", "oauth.login", label=label)
        buttons.append(
            render("oauth_buttons_1.html", locals()))
    if not buttons:
        return ""
    return (render("oauth_buttons_2.html", locals()) + "".join(buttons) + render("oauth_buttons_3.html", locals()))


def _oauth_bind_rows(cfg, user):
    oauth_cfg = cfg.get("oauth") or {}
    if not oauth_cfg.get("enabled", True):
        return ""
    labels = {"github": "GitHub", "qq": "QQ", "wechat": "微信", "generic": "第三方"}
    bound = user.get("oauth") or {}
    rows = []
    for key in ("github", "qq", "wechat", "generic"):
        conf = (oauth_cfg.get("providers") or {}).get(key) or {}
        if not conf.get("enabled") or not _oauth_ready(conf, key):
            continue
        label = escape(conf.get("label") or labels[key])
        rec = bound.get(key)
        if rec:
            _oname = escape(rec.get("name") or "")
            rows.append(render("oauth_bind_rows_1.html", locals()))
        else:
            rows.append(render("oauth_bind_rows_2.html", locals()))
    if not rows:
        return ""
    return (render("oauth_bind_rows_3.html", locals())
            + "".join(rows)
            + render("oauth_bind_rows_4.html", locals()))



def _fmt_size(n):
    n = float(n or 0)
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.0f} {unit}" if unit in ("B", "KB") else f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} GB"


def _sponsor_brief(u):
    """与 users.sponsor_state 一致的前端展示信息（避免 ui 依赖 users）。"""
    try:
        tier = int(u.get("sponsor_tier") or 0)
        until = int(u.get("sponsor_until") or 0)
    except (TypeError, ValueError):
        tier, until = 0, 0
    if tier not in (5, 10) or (until and until < time.time()):
        tier = 0
    title = ""
    if tier:
        title = str(u.get("sponsor_title") or ("咖啡赞助者" if tier == 5 else "星夜赞助者"))
    return {"tier": tier, "title": title, "until": until,
            "permanent": bool(tier and until == 0)}


def _avatar(user, size=26):
    name = (user or {}).get("avatar") or ""
    if name:
        return render("avatar_1.html", locals())
    initial = escape((user or {}).get("username", "?")[:1].upper() or "?")
    return render("avatar_2.html", locals())


def _brand_url(cfg, key):
    name = str((cfg or {}).get(key) or "")
    if not name or not C.brand_path(name):
        return ""
    return "/brand/" + quote(name)


def _rail_data(user):
    """右侧小组件数据：在线人数、话题热度、MC、通知、最火博客。"""
    online = 1 if user else 0
    try:
        import sys as _sys
        _main = _sys.modules.get("__main__")
        if _main is not None and hasattr(_main, "_online_count"):
            online = _main._online_count()
        else:
            import app as _app
            online = _app._online_count()
    except Exception:
        pass
    data = {"online": online, "topics": [], "server": {}, "notifications": [], "blog": None}
    uid = (user or {}).get("id")
    try:
        import blog as B
        import hobbies as H
        import minecraft as MC
        viewer = f"u{uid}" if uid is not None else None
        blogs = B.list_posts(limit=200, viewer=viewer)
        hot_blog = None
        if blogs:
            hot_blog = max(blogs, key=lambda p: int(p.get("views") or 0)
                           + int(p.get("like_count") or 0) * 8
                           + int(p.get("comment_count") or 0) * 5
                           + int(p.get("favorite_count") or 0) * 6)
            if L.is_en():
                import content_en as CE
                CE.localize_blog_cards([hot_blog])
        data.update({
            "topics": (H.learn().get("top") or [])[:5],
            "server": MC.status(),
            "notifications": NT.list_for(uid, 20) if uid is not None else [],
            "blog": hot_blog,
        })
    except Exception:
        pass
    return data


def layout(title: str, body: str, cfg: dict, user: dict = None, active: str = "",
           show_rail: bool = True) -> str:
    site = escape(cfg.get("site_title", "个人空间"))
    logo_url = _brand_url(cfg, "site_logo")
    bg_url = _brand_url(cfg, "site_background")
    mark_html = (render("layout_1.html", locals())
                 if logo_url else render("layout_2.html", locals()))
    fav_html = render("layout_3.html", locals()) if logo_url else ''
    body_attrs = (f' class="has-site-bg" style="--site-bg-image:url(\'{escape(bg_url)}\')"'
                  if bg_url else '')

    NAV_ICONS = {"home": "⌂", "social": "◎", "blog": "▤", "mc": "⛏", "activities": "✦",
                 "chat": "✳", "federation": "⇄", "ops": "⚙", "feedback": "✎", "cloud": "☁"}

    def nav(href, label, key):
        cls = ' class="on"' if active == key else ""
        return (render("nav_1.html", locals()))

    theme_btn = (render("layout_4.html", locals()))
    lang_toggle = (render("layout_5.html", locals()))
    nav_map = {
        "home": nav("/", L.tx("首页", "nav.home"), "home"),
        "social": nav("/social", L.tx("动态", "nav.social"), "social"),
        "blog": nav("/blog", L.tx("博客", "nav.blog"), "blog"),
        "mc": nav("/MC-Server", L.tx("MC", "nav.mc"), "mc"),
        "activities": nav("/activities", L.tx("活动", "nav.activities"), "activities"),
        "chat": nav("/chat-room", L.tx("聊天室", "nav.chat"), "chat"),
        "federation": nav("/federation", L.tx("联邦", "nav.federation"), "federation"),
        "cloud": nav("/files", L.tx("云盘", "nav.files"), "cloud"),
    }
    if user:
        if user.get("is_admin"):
            nav_map["ops"] = nav("/ops", L.tx("运维", "nav.ops"), "ops")
        else:
            nav_map["ops"] = nav("/feedback", L.tx("反馈", "nav.feedback"), "feedback")
    _lay = _user_layout(user, cfg)
    nav_items = "".join(nav_map[k] for k in (_lay.get("nav") or []) if k in nav_map)

    if user:
        # 消息通知与私信合并：未读数相加，统一进入 /inbox
        msg_unread = NT.unread_count(user.get("id")) + DM.unread(user.get("id"))
        badge = (render("layout_6.html", locals())
                 if msg_unread else "")
        bell = (render("layout_7.html", locals()))
        right = (
            theme_btn + lang_toggle + bell
            + render("layout_8.html", locals())
            + render("layout_9.html", locals())
        )
    else:
        right = (
            render("layout_10.html", locals())
            + theme_btn + lang_toggle +
            render("layout_11.html", locals())
        )
    # 下载中心：站内页面汇总 Android / Windows 客户端
    right += (
        render("layout_12.html", locals())
    )
    # 右侧小组件：除首页（自带栏）与聊天室外，登录后其他页面统一显示
    rail_html = ""
    if show_rail and user and active not in ("home", "chat"):
        try:
            rail_html = home_rail(_rail_data(user), _lay.get("rail"))
        except Exception:
            rail_html = ""
    return render("layout.html", locals())


def activities_state_text(item):
    try:
        from activities import state as _state
        started, ended = _state(item)
    except Exception:
        return "进行中"
    if not item.get("enabled", True):
        return "未上线"
    return "已结束" if ended else ("进行中" if started else "即将开始")


def _module_card(key, icon, title, desc, enabled, public, href, online_hint):
    if not enabled:
        return render("module_card_1.html", locals())
    access = "公开" if public else "需登录"
    return render("module_card_2.html", locals())




def home_page(cfg: dict, user: dict, intro_html: str, humanaize_html: str, activities=None) -> str:
    mods = cfg.get("modules", {})
    owner = escape(cfg.get("owner_name", "我"))
    tagline = escape(cfg.get("tagline", ""))
    activities = activities or []
    cards = [
        _module_card("social", "◎", L.tx("社交动态", "card.social"),
                     L.tx("用 Markdown 发帖，图片、文件、点赞与评论；关注的人优先。", "card.social_desc"),
                     mods.get("social", {}).get("enabled", True), bool(user) or bool(mods.get("social", {}).get("public")),
                     "/social", L.tx("动态在线", "card.social")),
        _module_card("blog", "▤", L.tx("博客", "card.blog"),
                     L.tx("Markdown 长文、封面与附件，点击卡片阅读全文。", "card.blog_desc"),
                     mods.get("blog", {}).get("enabled", True), bool(user) or bool(mods.get("blog", {}).get("public")),
                     "/blog", L.tx("博客在线", "card.blog")),
        _module_card("chat", "✳", L.tx("聊天室", "card.chat"),
                     L.tx("群组聊天：文字、图片、文件、表情，Aize 也会参与。", "card.chat_desc"),
                     mods.get("chat", {}).get("enabled", True), bool(user), "/chat-room", L.tx("群聊在线", "card.chat")),
        _module_card("cloud", "☁", L.tx("云盘", "card.cloud"),
                     L.tx("私有文件管理，上传、预览、分享一键完成。", "card.cloud_desc"),
                     mods.get("cloud", {}).get("enabled", True), bool(user), "/files", L.tx("FileBrowser 在线", "card.cloud")),
        _module_card("federation", "⇄", L.tx("联邦节点", "card.fed"),
                     L.tx("邀请其他 MultipleUni 服务器入网；聊天消息会并入聊天室，按最快节点转发。", "card.fed_desc"),
                     (cfg.get("federation") or {}).get("enabled", True), bool(user),
                     "/federation", L.tx("联邦在线", "card.fed")),
    ]
    for a in activities[:3]:
        kind = a.get("kind")
        desc = escape(a.get("subtitle") or L.tx("摄影投稿与投票" if kind == "photo" else "图文活动",
                                               "home.event_desc"))
        cards.append(render("home_page_1.html", locals()))
    if activities:
        cards.append(render("home_page_2.html", locals()))
    hero_primary = activities[0] if activities else None
    hero_btn = (render("home_page_3.html", locals())
                if hero_primary else
                render("home_page_4.html", locals()))
    body = render("home_page_5.html", locals())
    return layout("首页", body, cfg, user, "home")


def profile_page(cfg: dict, viewer: dict, rec: dict, works,
                 is_following: bool = False, followers: int = 0,
                 following_n: int = 0, social_counts=None,
                 blog_posts=None, social_posts=None) -> str:
    name = escape(rec.get("username", "用户"))
    sig = escape(rec.get("signature") or "这个人很神秘，还没有留下签名。")
    role = "管理员" if rec.get("is_admin") else "成员"
    if rec.get("system"):
        role = "AI 成员 · 管理员"
    sp = _sponsor_brief(rec)
    if sp.get("title"):
        role += " · " + sp["title"]
    joined = ""
    try:
        joined = time.strftime("%Y-%m-%d", time.localtime(int(rec.get("created", 0))))
    except Exception:
        pass
    total_votes = sum(int(w.get("count", 0)) for w in works)
    cards = []
    for w in works:
        cards.append(render("profile_page_1.html", locals()))
    if not cards:
        cards.append(render("profile_page_2.html", locals()))
    blog_posts = blog_posts or []
    social_posts = social_posts or []
    blog_cards = []
    for p in blog_posts:
        cover = escape(p.get("cover") or "")
        cover_html = (render("profile_page_3.html", locals())
                      if cover else render("profile_page_4.html", locals()))
        blog_cards.append(render("profile_page_5.html", locals()))
    blog_html = (render("profile_page_6.html", locals()) + ''.join(blog_cards) + render("profile_page_7.html", locals())) if blog_cards \
        else render("profile_page_8.html", locals())
    social_html = ''.join(_post_html(p, viewer) for p in social_posts) if social_posts \
        else render("profile_page_9.html", locals())
    self_link = (render("profile_page_10.html", locals()) if viewer and viewer.get("id") == rec.get("id")
                 else "")
    follow_btn = ""
    if rec.get("id") is not None and (not viewer or viewer.get("id") != rec.get("id")):
        if viewer:
            on = " on" if is_following else ""
            follow_btn = (render("profile_page_11.html", locals()))
        else:
            follow_btn = render("profile_page_12.html", locals())
    social_counts = social_counts or {}
    banner_url = _user_banner_url(rec)
    banner_html = (render("profile_page_13.html", locals())
                   if banner_url else "")
    body = render("profile_page_14.html", locals())
    return layout(L.tx(f"{rec.get('username', '用户')} 的主页", "profile.home_title",
                       name=rec.get('username', L.tx("用户", "common.user"))),
                  body, cfg, viewer, "")


def contest_page(cfg: dict, user: dict, entries, start_time: str, deadline: str,
                 started: bool, ended: bool, winner_info, rules_html: str, my_vote,
                 aid: int = 1, title: str = "铁路摄影大赛",
                 subtitle: str = "上传你拍下的铁路瞬间，让大家投票。截止前票数最高者获胜。",
                 active: str = "activities", mobile: bool = False) -> str:
    cards = []
    for i, e in enumerate(entries, 1):
        voted = " on" if e["voted"] else ""
        label = "已投" if e["voted"] else "投票"
        mine = user and e.get("uid") == user.get("id")
        dis = " disabled" if (ended or mine or not started) else ""
        btn_text = "自己的作品" if mine else label
        rank = render("contest_page_1.html", locals()) if i <= 3 else ""
        del_btn = (render("contest_page_2.html", locals())
                   if mine else "")
        author_av = _avatar({"avatar": e.get("avatar", ""), "username": e.get("username", "")}, 20)
        if e.get("uid") is not None:
            author = (render("contest_page_3.html", locals()))
        else:
            author = render("contest_page_4.html", locals())
        cards.append(render("contest_page_5.html", locals()))
    if not cards:
        cards.append(render("contest_page_6.html", locals()))
    upload = ""
    if user and started and not ended:
        upload = render("contest_page_7.html", locals())
    elif not started:
        _st = escape(start_time.replace("T", " "))
        upload = (render("contest_page_8.html", locals()))
    elif ended:
        upload = render("contest_page_9.html", locals())
    else:
        upload = render("contest_page_10.html", locals())
    winner_html = ""
    if winner_info:
        winner_html = render("contest_page_11.html", locals())
    if not started:
        state, cls = "即将开始", "off"
    elif ended:
        state, cls = "已结束", "off"
    else:
        state, cls = "进行中", "ok"
    my_note = ""
    if my_vote:
        for e in entries:
            if e["id"] == my_vote:
                _et = escape(e["title"])
                my_note = (render("contest_page_12.html", locals()))
    body = render("contest_page_13.html", locals())
    if mobile:
        return mobile_layout(title, body, cfg, user, "activity")
    return layout(title, body, cfg, user, active)




def chatroom_page(cfg: dict, user: dict) -> str:
    me = {"name": user.get("username", "成员"), "is_admin": bool(user.get("is_admin"))}
    me_json = json.dumps(me, ensure_ascii=False).replace("</", "<\\/")
    emojis = ["😀", "😁", "😂", "🤣", "😊", "😍", "😘", "😎", "🤔", "😴",
              "😭", "😡", "🥺", "👍", "👎", "👏", "🙏", "💪", "🎉", "❤️",
              "💔", "🔥", "✨", "🌸", "🍀", "☕", "🐱", "🐶", "🌙", "⭐"]
    emoji_html = "".join(render("chatroom_page_1.html", locals()) for e in emojis)
    body = render("chatroom_page_2.html", locals())
    return layout(L.tx("群聊", "chat.title"), body, cfg, user, "chat")




def federation_page(cfg: dict, user: dict, base_url: str = "") -> str:
    me = {"name": user.get("username", "成员"), "is_admin": bool(user.get("is_admin"))}
    me_json = json.dumps(me, ensure_ascii=False).replace("</", "<\\/")
    body = render("federation_page_1.html", locals())
    return layout("联邦", body, cfg, user, "federation")


def login_page(cfg: dict, error: str = "", next_url: str = "/") -> str:
    err = (render("login_page_1.html", locals())
           if error else "")
    body = render("login_page_2.html", locals())
    logo_url = _brand_url(cfg, "site_logo")
    bg_url = _brand_url(cfg, "site_background")
    fav_html = render("login_page_3.html", locals()) if logo_url else ''
    body_attrs = (f' class="has-site-bg" style="--site-bg-image:url(\'{escape(bg_url)}\')"'
                  if bg_url else '')
    return render("login_page_4.html", locals())


def verify_result_page(ok: bool, message: str, next_url: str = "/", cookie: str = "") -> str:
    site = "MultipleUni"
    icon = "✓" if ok else "!"
    color = "var(--ok)" if ok else "var(--danger)"
    jump = (render("verify_result_page_1.html", locals())
            if ok else render("verify_result_page_2.html", locals()))
    return render("verify_result_page_3.html", locals())


def oauth_result_page(ok: bool, message: str, next_url: str = "/") -> str:
    icon = "✓" if ok else "!"
    color = "var(--ok)" if ok else "var(--danger)"
    jump = (render("oauth_result_page_1.html", locals())
            if ok else render("oauth_result_page_2.html", locals()))
    return render("oauth_result_page_3.html", locals())


def register_pending_page(cfg: dict, message: str) -> str:
    logo_url = _brand_url(cfg, "site_logo")
    bg_url = _brand_url(cfg, "site_background")
    fav_html = render("register_pending_page_1.html", locals()) if logo_url else ''
    body_attrs = (f' class="has-site-bg" style="--site-bg-image:url(\'{escape(bg_url)}\')"'
                  if bg_url else '')
    return render("register_pending_page_2.html", locals())


def _contest_status(cfg):
    if cfg.get("contest_ended"):
        return "已结束"
    now = time.time()

    def ts(v):
        try:
            return time.mktime(time.strptime(str(v), "%Y-%m-%dT%H:%M"))
        except Exception:
            return None

    start, end = ts(cfg.get("contest_start", "")), ts(cfg.get("contest_deadline", ""))
    if start and now < start:
        return "即将开始"
    if end and now >= end:
        return "已结束"
    return "进行中"


def admin_page(cfg: dict, user: dict, notice: str = "", error: str = "", tab: str = "modules",
               users_list=None, entries_list=None, activities_list=None,
               social_list=None, edit_item=None, pending_list=None,
               blog_list=None, sms_pending=None, embed: bool = False) -> str:
    mods = cfg.get("modules", {})
    users_list = users_list or []
    entries_list = entries_list or []
    activities_list = activities_list or []
    social_list = social_list or []
    pending_list = pending_list or []
    blog_list = blog_list or []
    sms_pending = sms_pending or []
    edit_item = edit_item or {}
    notice_msg = notice or error
    notice_html = (render("admin_page_1.html", locals()) if notice_msg else "")

    def chk(name, label, checked):
        return (render("chk_1.html", locals()))

    module_rows = ""
    for key, label, desc in [
        ("social", "社交动态", "Markdown 帖子、点赞评论、关注"),
        ("blog", "博客", "Markdown 长文、封面上传、文章详情"),
        ("chat", "聊天室", "群聊（需登录）"),
        ("cloud", "云盘", "FileBrowser 文件管理"),
        ("intro", "个人介绍", "首页第一章内容"),
    ]:
        m = mods.get(key, {})
        module_rows += render("admin_page_2.html", locals())

    fed = cfg.get("federation") or {}
    module_rows += render("admin_page_3.html", locals())

    user_rows = ""
    csrf = escape(cfg.get("_csrf", ""))
    for u in users_list:
        who = escape(u.get("username", ""))
        sub = escape(u.get("email") or u.get("phone") or "")
        role = "管理员" if u.get("is_admin") else "成员"
        if u.get("system"):
            role += " · 系统账号"
        sp = _sponsor_brief(u)
        if sp.get("title"):
            role += " · " + sp["title"]
        del_form = ""
        if not u.get("is_admin"):
            del_form = (
                render("admin_page_4.html", locals())
            )
        role_form = ""
        if u.get("id") and u.get("id") != 0 and not u.get("system"):
            is_adm = bool(u.get("is_admin"))
            role_form = (
                render("admin_page_5.html", locals())
                + ('data-confirm="取消该用户的管理员权限？"' if is_adm else '')
                + render("admin_page_6.html", locals())
            )
        sponsor_form = ""
        if u.get("id") and not u.get("system"):
            tier_now = sp.get("tier") or 0
            opts = "".join(
                render("admin_page_7.html", locals())
                for v, label in ((0, "无赞助"), (5, "￥5 咖啡"), (10, "￥10 星夜")))
            if sp.get("permanent"):
                until_txt = "永久"
            elif sp.get("until"):
                try:
                    until_txt = time.strftime("%Y-%m-%d", time.localtime(int(sp["until"])))
                except Exception:
                    until_txt = "—"
            else:
                until_txt = "—"
            sponsor_form = render("admin_page_8.html", locals())
        user_rows += render("admin_page_9.html", locals())

    entry_rows = ""
    for e in entries_list:
        entry_rows += render("admin_page_10.html", locals())
    if not entry_rows:
        entry_rows = render("admin_page_11.html", locals())

    activity_rows = ""
    for a in activities_list:
        state = L.localize_text(activities_state_text(a))
        _home_v = L.tx("开", "common.on") if a.get('show_home') else L.tx("关", "common.off")
        _live_v = L.tx("是", "common.yes") if a.get('enabled', True) else L.tx("否", "common.no")
        activity_rows += render("admin_page_12.html", locals())
    if not activity_rows:
        activity_rows = render("admin_page_13.html", locals())

    social_rows = ""
    for p in social_list:
        social_rows += render("admin_page_14.html", locals())
    if not social_rows:
        social_rows = render("admin_page_15.html", locals())

    blog_rows = ""
    for p in blog_list:
        blog_rows += render("admin_page_16.html", locals())
    if not blog_rows:
        blog_rows = render("admin_page_17.html", locals())

    pending_rows = ""
    for p in pending_list:
        who = escape(p.get("username", ""))
        mail = escape(p.get("email", ""))
        when = ""
        try:
            when = time.strftime("%Y-%m-%d %H:%M", time.localtime(int(p.get("created") or 0)))
        except Exception:
            pass
        via = "邮件验证" if p.get("via") == "email" else "管理员审核"
        pending_rows += render("admin_page_18.html", locals())
    if not pending_rows:
        pending_rows = render("admin_page_19.html", locals())
    smtp = cfg.get("smtp") or {}
    smtp_ready = bool(str(smtp.get("host") or "").strip() and str(smtp.get("from") or "").strip())
    sms = cfg.get("sms") or {}
    sms_rows = ""
    for p in sms_pending:
        when = _rel_time(p.get("created"))
        sms_rows += render("admin_page_20.html", locals())
    if not sms_rows:
        sms_rows = render("admin_page_21.html", locals())
    sms_form = render("admin_page_22.html", locals())
    oauth_cfg = cfg.get("oauth") or {}
    oauth_providers = oauth_cfg.get("providers") or {}

    def _oauth_conf(name):
        return oauth_providers.get(name) or {}

    def _oauth_form(name, title, hint, generic=False):
        conf = _oauth_conf(name)
        has_secret = bool(str(conf.get("client_secret") or "").strip())
        ready = _oauth_ready(conf, name)
        warn = ""
        if conf.get("enabled") and not ready:
            warn = render("oauth_form_1.html", locals())
        secret_placeholder = "留空保持不变（已保存）" if has_secret else "必填"
        extra = ""
        if generic:
            extra = render("oauth_form_2.html", locals())
        return render("oauth_form_3.html", locals())

    oauth_form = render("admin_page_23.html", locals())

    logo_url = _brand_url(cfg, "site_logo")
    bg_url = _brand_url(cfg, "site_background")
    brand_logo_preview = (render("admin_page_24.html", locals()) if logo_url
                          else render("admin_page_25.html", locals()))
    brand_remove_logo = (render("admin_page_26.html", locals()) if logo_url else "")
    brand_remove_bg = (render("admin_page_27.html", locals()) if bg_url else "")
    brand_bg_style = (f' style="background-image:url(\'{escape(bg_url)}\')"' if bg_url else "")
    loading_gifs = [n for n in _asset_names() if n.lower().endswith(".gif")]
    loading_rows = "".join(render("admin_loading_row.html", locals()) for name in loading_gifs)
    if not loading_rows:
        loading_rows = render("admin_loading_empty.html", locals())

    is_edit = bool(edit_item.get("id"))
    kind_opts = "".join(
        render("admin_page_28.html", locals())
        for k, label in (("photo", "摄影比赛（投稿+投票）"), ("article", "图文活动（Markdown 页面）")))
    activity_form = render("admin_page_29.html", locals())

    body = render("admin_page_30.html", locals())
    if embed:
        return render("admin_embed.html", locals())
    return layout("管理员", body, cfg, user, "", show_rail=False)


# ---------------- 社交动态 ----------------

def _rel_time(ts):
    try:
        ts = int(ts or 0)
    except (TypeError, ValueError):
        return ""
    if not ts:
        return ""
    diff = time.time() - ts
    if diff < 60:
        return L.tx("刚刚", "time.just_now")
    if diff < 3600:
        n = int(diff // 60)
        return L.tx(f"{n} 分钟前", "time.minutes_ago", n=n)
    if diff < 86400:
        n = int(diff // 3600)
        return L.tx(f"{n} 小时前", "time.hours_ago", n=n)
    if diff < 86400 * 7:
        n = int(diff // 86400)
        return L.tx(f"{n} 天前", "time.days_ago", n=n)
    try:
        return time.strftime("%Y-%m-%d", time.localtime(ts))
    except Exception:
        return ""


def _media_html(media):
    media = media or []
    imgs = [m for m in media if m.get("kind") == "image"]
    files = [m for m in media if m.get("kind") != "image"]
    html = ""
    if imgs:
        cells = "".join(
            render("media_html_1.html", locals())
            for m in imgs)
        html += render("media_html_2.html", locals())
    if files:
        chips = "".join(
            render("media_html_3.html", locals())
            for m in files)
        html += render("media_html_4.html", locals())
    return html


def _post_html(post, viewer, mobile=False):
    who = escape(post.get("username", "成员"))
    uid = post.get("uid")

    def _av(avatar, name, user_id):
        inner = (render("av_1.html", locals()) if avatar
                 else escape((name or "?")[:1].upper()))
        if user_id is not None:
            return render("av_2.html", locals())
        return render("av_3.html", locals())

    av = _av(post.get("avatar", ""), post.get("username", ""), uid)
    name = (render("post_html_1.html", locals()) if uid is not None else render("post_html_2.html", locals()))
    if post.get("is_ai"):
        name += render("post_html_3.html", locals())
    elif post.get("is_admin"):
        name += render("post_html_4.html", locals())
    follow_btn = ""
    if viewer and uid is not None and uid != viewer.get("id"):
        on = " on" if post.get("followed") else ""
        follow_btn = (render("post_html_5.html", locals()))
    like_cls = " on" if post.get("liked") else ""
    del_btn = ""
    if viewer and (post.get("mine") or viewer.get("is_admin")):
        del_btn = render("post_html_6.html", locals())
    all_comments = post.get("comments", [])
    replies_map = {}
    for c in all_comments:
        if c.get("parent_id"):
            replies_map.setdefault(c.get("parent_id"), []).append(c)

    def _comment_html(c, reply=False, extra=""):
        cav = _av(c.get("avatar", ""), c.get("username", ""), c.get("uid"))
        cdel = ""
        if viewer and (c.get("mine") or viewer.get("is_admin")):
            cdel = render("comment_html_1.html", locals())
        cname = (render("comment_html_2.html", locals())
                 if c.get("uid") is not None else render("comment_html_3.html", locals()))
        to_name = c.get("reply_to_username")
        to_html = render("comment_html_4.html", locals()) if to_name else ""
        rbtn = ""
        rbox = ""
        if viewer:
            rbtn = render("comment_html_5.html", locals())
            rbox = (render("comment_html_6.html", locals()))
        return (render("comment_html_7.html", locals()))

    comments = ""
    all_comment_ids = {c.get("id") for c in all_comments}
    root_comments = [c for c in all_comments if not c.get("parent_id")]
    for root in root_comments:
        sub = replies_map.get(root.get("id")) or []
        sub_html = ""
        if sub:
            sub_html = render("post_html_7.html", locals()) + "".join(
                _comment_html(c, reply=True) for c in sub) + render("post_html_8.html", locals())
        comments += _comment_html(root, extra=sub_html)
    # 兜底：仅当父评论已经不存在时，才把该回复当作普通评论展示
    for c in all_comments:
        if c.get("parent_id") and c.get("parent_id") not in all_comment_ids:
            comments += _comment_html(c)
    comment_form = ""
    if viewer:
        comment_form = render("post_html_9.html", locals())
    else:
        comment_form = render("post_html_10.html", locals())
    body_cls = "post-body article" if post.get("md") else "post-body"
    cls = "post" + (" followed" if post.get("followed") and not post.get("mine") else "")
    return render("post_html_11.html", locals())




def _social_composer(user, cfg=None):
    if not user:
        return render("social_composer_1.html", locals())
    scope_html = _scope_picker_html(user, cfg, "social")
    return render("social_composer_2.html", locals())


def _social_feed_html(user, feed, cfg=None):
    posts = "".join(_post_html(p, user) for p in feed)
    if not posts:
        posts = render("social_feed_html_1.html", locals())
    return _social_composer(user, cfg) + posts


def home_rail(data, layout=None) -> str:
    topics = data.get("topics") or []
    if topics:
        top_score = max([float(t.get("score") or 0) for t in topics] or [0]) or 1.0
        chart_w, chart_h = 220.0, 112.0
        pad_l, pad_r, pad_t, pad_b = 22.0, 22.0, 18.0, 26.0
        n = len(topics)
        coords = []
        for i, topic in enumerate(topics):
            score = float(topic.get("score") or 0)
            cx = pad_l + (chart_w - pad_l - pad_r) * (i / (n - 1) if n > 1 else 0.5)
            cy = pad_t + (chart_h - pad_t - pad_b) * (1 - score / top_score)
            coords.append({"x": cx, "y": cy, "score": score,
                           "label": str(topic.get("tag") or "")})
        chart_line = " ".join(f"{c['x']:.1f},{c['y']:.1f}" for c in coords)
        chart_base = chart_h - pad_b
        chart_area = f"{pad_l:.1f},{chart_base:.1f} {chart_line} {chart_w - pad_r:.1f},{chart_base:.1f}"
        chart_grid = "".join(
            render("home_rail_grid.html", locals())
            for gy in [pad_t + (chart_h - pad_t - pad_b) * g / 2 for g in range(3)])
        chart_dots = "".join(render("home_rail_dot.html", locals()) for c in coords)
        chart_vals = "".join(render("home_rail_val.html", locals()) for c in coords)
        chart_labels = "".join(render("home_rail_label.html", locals()) for c in coords)
        topic_html = render("home_rail_chart.html", locals())
    else:
        topic_html = render("home_rail_2.html", locals())

    server = data.get("server") or {}
    server_online = bool(server.get("online"))
    server_address = str(server.get("public") or server.get("lan") or "")
    server_state = L.tx("在线", "mc.online") if server_online else L.tx("离线", "mc.offline")

    notice_html = ""
    for item in data.get("notifications") or []:
        link = str(item.get("link") or "/inbox")
        if not link.startswith("/"):
            link = "/inbox"
        unread = " unread" if not item.get("read") else ""
        notice_html += render("home_rail_3.html", locals())
    if not notice_html:
        notice_html = render("home_rail_4.html", locals())

    blog = data.get("blog") or None
    if blog:
        views = int(blog.get("views") or 0)
        blog_html = render("home_rail_5.html", locals())
    else:
        blog_html = render("home_rail_6.html", locals())

    sections = {
        "online": render("home_rail_7.html", locals()),
        "topics": render("home_rail_8.html", locals()),
        "server": render("home_rail_9.html", locals()),
        "notices": render("home_rail_10.html", locals()),
        "blog": render("home_rail_11.html", locals()),
    }
    order = [x for x in (layout or ["online", "topics", "server", "notices", "blog"]) if x in sections]
    return render("home_rail_12.html", locals()) + "".join(sections[x] for x in order) + render("home_rail_13.html", locals())




def social_page(cfg: dict, user: dict, feed, following_count=0, home=False, rail=None) -> str:
    if home:
        body = render("social_page_1.html", locals())
        return layout(L.tx("首页", "nav.home"), body, cfg, user, "home")
    body = render("social_page_2.html", locals())
    return layout("社交动态", body, cfg, user, "social")






def _blog_cards(posts):
    cards = []
    for p in posts:
        cover = escape(p.get("cover") or "")
        cover_html = (render("blog_cards_1.html", locals())
                      if cover else render("blog_cards_2.html", locals()))
        cards.append(render("blog_cards_3.html", locals()))
    return "".join(cards)


def blog_page(cfg: dict, user: dict, posts, author_uid=None, only_fav=False) -> str:
    if only_fav:
        intro = L.tx("我收藏的文章", "blog.fav_sub")
    else:
        intro = (L.tx("TA 的博客文章", "blog.sub") if author_uid
                 else L.tx("Markdown 长文 · 封面 · 文件附件", "blog.sub"))
    editor_btn = (render("blog_page_1.html", locals()) if user else
                  render("blog_page_2.html", locals()))
    tabs = ""
    if user and not author_uid:
        tabs = (render("blog_page_3.html", locals()))
    empty = (L.tx("还没有收藏的文章。", "blog.fav_empty") if only_fav
             else L.tx("还没有文章，来写第一篇吧。", "blog.empty"))
    grid = _blog_cards(posts) if posts else render("blog_page_4.html", locals())
    body = render("blog_page_5.html", locals())
    return layout("博客", body, cfg, user, "blog")


def blog_editor_page(cfg: dict, user: dict, post: dict = None) -> str:
    post = post or {}
    editing = bool(post.get("id"))
    init = {
        "id": post.get("id") or 0,
        "cover": ({"url": post.get("cover"), "name": "封面"} if post.get("cover") else None),
        "media": post.get("media") or [],
    }
    init_json = json.dumps(init, ensure_ascii=False).replace("</", "<\\/")
    heading = "编辑文章" if editing else "写文章"
    kicker = "EDIT ARTICLE" if editing else "NEW ARTICLE"
    btn_label = "保存修改" if editing else "发布文章"
    body = render("blog_editor_page_1.html", locals())
    return layout(heading, body, cfg, user, "blog")


def blog_detail_page(cfg: dict, user: dict, post: dict, author: dict = None) -> str:
    author = author or {}
    cover = escape(post.get("cover") or "")
    cover_html = (render("blog_detail_page_1.html", locals())
                  if cover else "")
    media_html = _media_html(post.get("media"))
    can_del = bool(user and (user.get("id") == post.get("uid") or user.get("is_admin")))
    del_btn = (render("blog_detail_page_2.html", locals())
               if can_del else "")
    edit_btn = (render("blog_detail_page_3.html", locals())
                if can_del else "")
    share_btns = (render("blog_detail_page_4.html", locals())
                  + (render("blog_detail_page_5.html", locals()) if user else ""))
    author_link = (render("blog_detail_page_6.html", locals())
                   if post.get("uid") is not None else render("blog_detail_page_7.html", locals()))
    liked = bool(post.get("liked"))
    favorited = bool(post.get("favorited"))
    like_count = int(post.get("like_count") or 0)
    fav_count = int(post.get("favorite_count") or 0)
    comments = post.get("comments") or []
    can_mod = bool(user and (user.get("is_admin") or post.get("uid") == user.get("id")))

    replies_map = {}
    for c in comments:
        if c.get("parent_id"):
            replies_map.setdefault(c.get("parent_id"), []).append(c)

    def _blog_comment_html(c, reply=False, extra=""):
        del_c = ""
        if user and (user.get("is_admin") or c.get("mine") or can_mod):
            del_c = (render("blog_comment_html_1.html", locals()))
        to_name = c.get("reply_to_username")
        to_html = render("blog_comment_html_2.html", locals()) if to_name else ""
        reply_btn = (render("blog_comment_html_3.html", locals())
                     if user else "")
        reply_box = ""
        if user:
            reply_box = (render("blog_comment_html_4.html", locals()))
        return render("blog_comment_html_5.html", locals())

    comment_rows = ""
    all_comment_ids = {c.get("id") for c in comments}
    for root in [c for c in comments if not c.get("parent_id")]:
        sub = replies_map.get(root.get("id")) or []
        sub_html = ""
        if sub:
            sub_html = (render("blog_detail_page_8.html", locals()) +
                        "".join(_blog_comment_html(c, reply=True) for c in sub) + render("blog_detail_page_9.html", locals()))
        comment_rows += _blog_comment_html(root, extra=sub_html)
    # 兜底：仅当父评论已经不存在时，才把该回复当作普通评论展示
    for c in comments:
        if c.get("parent_id") and c.get("parent_id") not in all_comment_ids:
            comment_rows += _blog_comment_html(c, reply=True)
    if not comment_rows:
        comment_rows = (render("blog_detail_page_10.html", locals()))
    if user:
        comment_form = render("blog_detail_page_11.html", locals())
    else:
        comment_form = (render("blog_detail_page_12.html", locals()))

    body = render("blog_detail_page_13.html", locals())
    return layout(post.get("title", "文章"), body, cfg, user, "blog")




def minecraft_page(cfg: dict, user: dict, st: dict) -> str:
    online = bool(st.get("online"))
    addr = str(st.get("address") or "25565")
    lan_addr = str(st.get("lan") or f"127.0.0.1:{addr}")
    ext_addr = str(st.get("public") or "")

    favicon = st.get("favicon") or ""
    favicon_html = (render("minecraft_page_1.html", locals())
                    if favicon else
                    render("minecraft_page_2.html", locals()))

    sample = st.get("sample") or []
    players_html = ("".join(
        render("minecraft_page_3.html", locals()) for p in sample)
        if sample else render("minecraft_page_4.html", locals()))

    mods = st.get("mod_names") or []
    if L.is_en():
        try:
            from ui_en import MOD_NAMES
            _mod_keys = sorted(MOD_NAMES, key=len, reverse=True)

            def _tr_mod(m):
                for zh in _mod_keys:
                    if zh in m:
                        m = m.replace(zh, MOD_NAMES[zh])
                return m

            mods = [_tr_mod(m) for m in mods]
        except Exception:
            pass
    mods_html = "".join(render("minecraft_page_5.html", locals()) for m in mods[:60])

    def addr_box(label, value, hint=""):
        return render("addr_box_1.html", locals())

    ext_html = (addr_box(L.tx("外网地址（需服务器侧 TCP 隧道已开启）", "mc.ext"), ext_addr)
                if ext_addr else
                render("minecraft_page_6.html", locals()))

    players_empty = L.tx("当前没有玩家在线", "mc.nobody")
    players_html = ("".join(
        render("minecraft_page_7.html", locals()) for p in sample)
        if sample else render("minecraft_page_8.html", locals()))

    body = render("minecraft_page_9.html", locals())
    return layout("MC 服务器", body, cfg, user, "mc")




def ops_page(cfg: dict, user: dict, health: dict, state: dict) -> str:
    def good(v):
        return "正常" if v else "未运行"

    disk = health.get("disk") or {}
    mem = health.get("memory") or {}
    checks = [
        ("门户", health.get("portal")),
        ("云盘", health.get("cloud")),
        ("Humanaize", health.get("humanaize")),
        ("llama", health.get("llama")),
    ]
    check_html = "".join(
        render("ops_page_1.html", locals()) for name, v in checks)
    if disk:
        disk_html = L.tx(f"磁盘 {disk.get('percent')}% 已用 · 剩余 "
                         f"{round(disk.get('free', 0) / 1024 ** 3, 1)} GB", "ops.disk",
                         pct=disk.get('percent'),
                         free=round(disk.get('free', 0) / 1024 ** 3, 1))
    else:
        disk_html = "磁盘信息不可用"
    mem_html = (L.tx(f"内存 {mem.get('percent')}% 已用", "ops.mem", pct=mem.get('percent'))
                if mem else "内存信息不可用")
    approval_rows = ""
    for a in state.get("approvals") or []:
        label = a.get("action") or a.get("command") or "操作"
        approval_rows += render("ops_page_2.html", locals())
    if not approval_rows:
        approval_rows = render("ops_page_3.html", locals())
    request_rows = ""
    for r in (state.get("requests") or [])[:20]:
        request_rows += render("ops_page_4.html", locals())
    if not request_rows:
        request_rows = render("ops_page_5.html", locals())
    log_rows = ""
    for item in (state.get("log") or [])[:20]:
        cls = "bad" if item.get("kind") == "err" else ""
        log_rows += render("ops_page_6.html", locals())
    if not log_rows:
        log_rows = render("ops_page_7.html", locals())
    admin_block = ""
    if user.get("is_admin"):
        admin_block = render("ops_page_8.html", locals())
    body = render("ops_page_9.html", locals())
    return layout("Aize 运维", body, cfg, user, "ops")




def _dm_thread_rows(threads):
    rows = ""
    for t in threads or []:
        peer = None
        try:
            import users as _U
            peer = _U.get(int(t.get("peer")))
        except Exception:
            peer = None
        name = escape((peer or {}).get("username") or "已注销用户")
        last = escape(t.get("last_text") or "")
        unread = int(t.get("unread") or 0)
        rows += render("dm_thread_rows_1.html", locals())
    return rows


def inbox_page(cfg: dict, user: dict, items, threads=None) -> str:
    icons = {"like": "♥", "comment": "💬", "follow": "＋", "system": "•", "sms": "✆"}
    rows = []
    for it in items:
        kind = it.get("kind") or "system"
        link = it.get("link") or "/"
        unread = not it.get("read")
        rows.append(render("inbox_page_1.html", locals()))
    if not rows:
        rows.append(render("inbox_page_2.html", locals()))
    dm_rows = _dm_thread_rows(threads)
    if not dm_rows:
        dm_rows = render("inbox_page_3.html", locals())
    body = render("inbox_page_4.html", locals())
    return layout("消息通知", body, cfg, user, "inbox")


def feedback_page(cfg: dict, user: dict, requests) -> str:
    rows = ""
    for r in requests[:30]:
        rows += render("feedback_page_1.html", locals())
    if not rows:
        rows = render("feedback_page_2.html", locals())
    body = render("feedback_page_3.html", locals())
    return layout("反馈", body, cfg, user, "feedback")




def dm_page(cfg: dict, user: dict, threads) -> str:
    rows = _dm_thread_rows(threads)
    if not rows:
        rows = render("dm_page_1.html", locals())
    body = render("dm_page_2.html", locals())
    return layout("私信", body, cfg, user, "dm")


def dm_thread_page(cfg: dict, user: dict, peer: dict, messages) -> str:
    msgs_html = []
    for m in messages:
        mine = str(m.get("from")) == str(user.get("id"))
        msgs_html.append(
            render("dm_thread_page_1.html", locals()))
    last_id = int(messages[-1]["id"]) if messages else 0
    title = escape(peer.get("username") or "私信")
    body = render("dm_thread_page_2.html", locals())
    return layout("私信 · " + (peer.get("username") or ""), body, cfg, user, "dm")


APP_RELEASE_BASE = "https://github.com/A113NWu/MultipleUni/releases/latest/download"
APP_RELEASE_PAGE = "https://github.com/A113NWu/MultipleUni/releases/latest"


def download_page(cfg: dict, user: dict) -> str:
    android_url = f"{APP_RELEASE_BASE}/MultipleUni-Android.apk"
    windows_url = f"{APP_RELEASE_BASE}/MultipleUni-Setup.exe"
    body = render("download_page_1.html", locals())
    return layout("下载中心", body, cfg, user, "download")


def api_docs_data(cfg: dict, user: dict) -> dict:
    base = str((cfg.get("federation") or {}).get("public_url") or "").rstrip("/")
    endpoints = [
        {"method": "GET", "path": "/api/me", "desc": "当前用户、服务器、云盘配额与联邦信息"},
        {"method": "GET", "path": "/api/sidebar", "desc": "首页侧栏数据：在线人数、话题、MC 状态、通知、最火博客"},
        {"method": "GET", "path": "/social-api/feed", "desc": "社交动态列表（按可见范围与屏蔽过滤）"},
        {"method": "POST", "path": "/social-api/post", "desc": "发布动态 {md, media, visibility}"},
        {"method": "POST", "path": "/social-api/like", "desc": "点赞/取消点赞 {id}"},
        {"method": "POST", "path": "/social-api/comment", "desc": "评论或回复 {id, md, reply_to?}"},
        {"method": "POST", "path": "/social-api/follow", "desc": "关注/取消关注 {uid, follow}"},
        {"method": "GET", "path": "/blog-api/list", "desc": "博客列表"},
        {"method": "GET", "path": "/blog-api/get?id=", "desc": "博客详情（含评论、可见范围）"},
        {"method": "POST", "path": "/blog-api/save", "desc": "新建/编辑博客 {id?, title, md, visibility, blocked}"},
        {"method": "POST", "path": "/blog-api/comment", "desc": "博客评论/回复 {id, md, reply_to?}"},
        {"method": "POST", "path": "/blog-api/like", "desc": "博客点赞 {id}"},
        {"method": "POST", "path": "/blog-api/favorite", "desc": "博客收藏 {id}"},
        {"method": "GET", "path": "/activities-api/list", "desc": "活动列表"},
        {"method": "GET", "path": "/contest-api/list", "desc": "摄影比赛作品列表"},
        {"method": "POST", "path": "/contest-api/vote", "desc": "为作品投票 {id}"},
        {"method": "GET", "path": "/MC-Server-api/status", "desc": "Minecraft 服务器状态"},
        {"method": "GET", "path": "/chat-api/messages?since=", "desc": "聊天室消息（含联邦消息）"},
        {"method": "POST", "path": "/chat-api/send", "desc": "发送聊天消息 {text, type, file?}"},
        {"method": "GET", "path": "/cloud-api/list?path=", "desc": "用户云盘列表与配额"},
        {"method": "POST", "path": "/cloud-api/upload?dir=&name=", "desc": "上传文件（原始字节流）"},
        {"method": "GET", "path": "/notify-api/list", "desc": "消息通知列表"},
        {"method": "GET", "path": "/dm-api/threads", "desc": "私信会话列表"},
        {"method": "GET", "path": "/dm-api/thread?id=&after=", "desc": "私信对话消息"},
        {"method": "POST", "path": "/dm-api/send", "desc": "发送私信 {to, text}"},
        {"method": "GET", "path": "/federation-api/status", "desc": "联邦节点状态"},
        {"method": "POST", "path": "/mcp", "desc": "MCP JSON-RPC 端点（tools/list、tools/call）"},
    ]
    return {
        "name": "MultipleUni API",
        "version": "3.0",
        "auth": {
            "cookie": "网页登录会话（Cookie portal_sess）",
            "token": "Authorization: Bearer <token> 或 X-API-Token: <token>（在 设置 → AI 与 MCP 创建）",
        },
        "cors": (cfg.get("api") or {}).get("allowed_origins") or ["*"],
        "docs_url": (base + "/api/docs") if base else "/api/docs",
        "mcp_url": (base + "/mcp") if base else "/mcp",
        "endpoints": endpoints,
    }


def api_docs_page(cfg: dict, user: dict) -> str:
    data = api_docs_data(cfg, user)
    rows = ""
    for e in data["endpoints"]:
        rows += (render("api_docs_page_1.html", locals()))
    body = render("api_docs_page_2.html", locals())
    return layout("API 文档", body, cfg, user, "")


def activities_page(cfg: dict, user: dict, items) -> str:
    cards = []
    for a in items:
        state = activities_state_text(a)
        cls = "" if a.get("enabled", True) else " disabled"
        pill_cls = "ok" if state == "进行中" else "off"
        start = escape((a.get("start") or "").replace("T", " ") or L.tx("立即", "time.now"))
        deadline = escape((a.get("deadline") or "").replace("T", " ") or L.tx("未设置", "common.unset"))
        cards.append(render("activities_page_1.html", locals()))
    if not cards:
        cards.append(render("activities_page_2.html", locals()))
    body = render("activities_page_3.html", locals())
    return layout("活动中心", body, cfg, user, "activities")


def article_activity_page(cfg: dict, user: dict, item, mobile: bool = False) -> str:
    started, ended = (True, False)
    try:
        from activities import state as _state
        started, ended = _state(item)
    except Exception:
        pass
    state = "已结束" if ended else ("进行中" if started else "即将开始")
    cls = "ok" if state == "进行中" else "off"
    desc = C.render_markdown(item.get("desc") or item.get("subtitle") or "")
    rules = C.render_markdown(item.get("rules") or "")
    body = render("article_activity_page_1.html", locals())
    return mobile_layout(item.get("title", "活动"), body, cfg, user, "activity") if mobile \
        else layout(item.get("title", "活动"), body, cfg, user, "activities")


# ---------------- 手机版 ----------------

def mobile_layout(title: str, body: str, cfg: dict, user: dict = None, tab: str = "social") -> str:
    site = escape(cfg.get("site_title", "个人空间"))
    logo_url = _brand_url(cfg, "site_logo")
    bg_url = _brand_url(cfg, "site_background")
    mark_html = (render("mobile_layout_1.html", locals())
                 if logo_url else render("mobile_layout_2.html", locals()))
    fav_html = render("mobile_layout_3.html", locals()) if logo_url else ''
    body_cls = "mobile has-site-bg" if bg_url else "mobile"
    body_style = f' style="--site-bg-image:url(\'{escape(bg_url)}\')"' if bg_url else ''
    av = _avatar(user, 26) if user else render("mobile_layout_4.html", locals())
    unread = (NT.unread_count(user.get("id")) + DM.unread(user.get("id"))) if user else 0
    m_badge = (render("mobile_layout_5.html", locals())
               if unread else "")
    m_bell = (render("mobile_layout_6.html", locals())) if user else ""

    def nav(href, icon, label, key):
        on = ' class="on"' if tab == key else ""
        return render("nav_2.html", locals())

    return render("mobile_layout_7.html", locals())


def mobile_social_page(cfg: dict, user: dict, feed) -> str:
    body = render("mobile_social_page_1.html", locals())
    return mobile_layout("动态", body, cfg, user, "social")


def mobile_activities_page(cfg: dict, user: dict, items) -> str:
    cards = []
    for a in items:
        state = activities_state_text(a)
        pill_cls = "ok" if state == "进行中" else "off"
        cards.append(render("mobile_activities_page_1.html", locals()))
    if not cards:
        cards.append(render("mobile_activities_page_2.html", locals()))
    body = render("mobile_activities_page_3.html", locals())
    return mobile_layout("活动", body, cfg, user, "activity")
