# -*- coding: utf-8 -*-
"""门户页面模板（沿用 Humanaize 的深色视觉语言）。"""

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
    return "<img " + " ".join(attrs) + ">"


def assets_text_html(text, wrap=True):
    """通知/提示富文本：支持 $[assetsload 文件名 left|right] 与原始 <img> 标签。
    指令位于文本最顶部时吸附左上/右上角，位于最末尾时吸附左下/右下角。
    """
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
        return hold(f'<img class="asset-load {place}" src="/Assets/{quote(name)}" alt="">')

    s = _ASSET_DIRECTIVE.sub(dir_repl, s)
    out = []
    for part in re.split(r"(\x00\d+\x00)", s):
        m = re.fullmatch(r"\x00(\d+)\x00", part or "")
        if m:
            out.append(tokens[int(m.group(1))])
        else:
            out.append(escape(part))
    html = "".join(out).replace("\n", "<br>")
    return f'<div class="asset-text-wrap">{html}</div>' if wrap else html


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
        g_html += (f'<label><input type="checkbox" name="{prefix}ScopeGroup" '
                   f'value="{escape(g)}"{chk}> {escape(g)}（{len(members or [])} 人）</label>')
    if not g_html:
        g_html = '<p class="small muted">还没有分组，可在「设置 → 隐私与屏蔽」创建。</p>'
    u_html = ""
    for u in users[:300]:
        chk = " checked" if int(u["id"]) in sel_users else ""
        u_html += (f'<label><input type="checkbox" name="{prefix}ScopeUser" '
                   f'value="{u["id"]}"{chk}> {escape(u["username"])} '
                   f'<span class="small muted">#{u["id"]}</span></label>')
    if not u_html:
        u_html = '<p class="small muted">暂无其他用户。</p>'
    pub_chk = " checked" if mode == "public" else ""
    res_chk = " checked" if mode == "restricted" else ""
    label = ("所有人" if mode == "public"
             else f"指定范围（{len(sel_groups)} 组 / {len(sel_users)} 人）")
    return f"""<details class="scope-box" id="{prefix}Scope">
  <summary>可见范围：<b id="{prefix}ScopeLabel">{escape(label)}</b>（点击设置）</summary>
  <div class="scope-inner">
    <div class="scope-row">
      <label><input type="radio" name="{prefix}ScopeMode" value="public"{pub_chk}> 所有人可见</label>
      <label><input type="radio" name="{prefix}ScopeMode" value="restricted"{res_chk}> 仅指定分组 / 用户可见</label>
    </div>
    <div class="small muted" style="margin:8px 0 4px">分组</div>
    <div class="pick-grid" style="max-height:120px">{g_html}</div>
    <div class="small muted" style="margin:8px 0 4px">指定用户</div>
    <div class="pick-grid" style="max-height:150px">{u_html}</div>
  </div>
</details>"""


def _blocked_picker_html(user, cfg, prefix="blog", blocked=None):
    if not user:
        return ""
    _, users = _relation_options(user, cfg)
    sel = {int(x) for x in (blocked or []) if str(x).isdigit()}
    u_html = ""
    for u in users[:300]:
        chk = " checked" if int(u["id"]) in sel else ""
        u_html += (f'<label><input type="checkbox" name="{prefix}BlockedUser" '
                   f'value="{u["id"]}"{chk}> {escape(u["username"])}</label>')
    label = f"已屏蔽 {len(sel)} 人" if sel else "未屏蔽"
    return f"""<details class="scope-box" id="{prefix}Blocked">
  <summary>本篇屏蔽用户：<b id="{prefix}BlockedLabel">{label}</b>（仅本篇文章生效）</summary>
  <div class="scope-inner"><div class="pick-grid">{u_html or '<p class="small muted">暂无其他用户。</p>'}</div></div>
</details>"""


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


LOADING_UI = r"""<div class="mu-load" id="muLoad"><div class="mu-load-box"><div class="mu-load-imgs" id="muLoadImgs"></div><div class="mu-load-txt">加载中…</div></div></div>
<script>window.MU_ASSETS=__MU_ASSETS__;</script>
<script>
(function(){
  try{
    var q=new URLSearchParams(location.search).get('client');
    if(q && /^(android|windows|desktop)$/i.test(q)) document.cookie='mu_client='+q.toLowerCase()+'; path=/; max-age=31536000; SameSite=Lax';
  }catch(e){}
  var ov=document.getElementById('muLoad'), box=document.getElementById('muLoadImgs');
  var assets=window.MU_ASSETS||[];
  if(box && assets.length){ assets.slice(0,6).forEach(function(n){ var im=document.createElement('img'); im.src='/Assets/'+encodeURIComponent(n); im.alt=''; box.appendChild(im); }); }
  function hide(){ if(ov) ov.classList.add('hide'); }
  if(document.readyState==='complete') setTimeout(hide,220); else window.addEventListener('load', function(){ setTimeout(hide,220); });
  document.addEventListener('click', function(e){
    if(!ov) return;
    var a=e.target && e.target.closest ? e.target.closest('a[href]') : null;
    if(!a || a.target==='_blank' || a.hasAttribute('download')) return;
    var href=a.getAttribute('href')||'';
    if(!href || href.charAt(0)==='#' || href.indexOf('javascript:')===0 || href.indexOf('mailto:')===0 || a.dataset.noload!==undefined) return;
    ov.classList.remove('hide');
  }, true);
  document.addEventListener('submit', function(e){
    var f=e.target; if(!ov || !f || f.dataset.noload!==undefined) return;
    ov.classList.remove('hide');
  }, true);
  window.addEventListener('pageshow', hide);
})();
</script>"""

CSS = r"""
:root{
  --bg:#0e0e10;--bg-elev:#161619;--bg-sidebar:#17171a;--bg-input:#1d1d21;
  --bg-hover:#242429;--border:#2a2a2f;--border-strong:#35353b;
  --text:#ececef;--muted:#98989f;--accent:#a9b4ff;--accent-deep:#7d8cf0;
  --danger:#f2685e;--ok:#63d2a5;--radius:12px;
  --shadow:0 18px 50px rgba(0,0,0,.45);
  --ease:cubic-bezier(.2,.8,.2,1);
}
*{box-sizing:border-box}
html,body{margin:0;padding:0}
body{
  background:radial-gradient(1200px 700px at 80% -10%,rgba(169,180,255,.10),transparent 60%),var(--bg);
  color:var(--text);font-family:"Inter","Noto Sans SC",-apple-system,"Segoe UI",Roboto,"PingFang SC","Microsoft YaHei",sans-serif;
  min-height:100vh;line-height:1.6;-webkit-font-smoothing:antialiased;
}
a{color:var(--accent);text-decoration:none}
a:hover{color:#c3caff}
.topbar{
  position:sticky;top:0;z-index:20;display:flex;align-items:center;gap:10px;flex-wrap:nowrap;
  height:56px;padding:0 20px;background:rgba(14,14,16,.82);backdrop-filter:blur(14px);
  border-bottom:1px solid var(--border);
}
@font-face{font-family:"Orbitron";src:url("/fonts/Orbitron.ttf") format("truetype");font-weight:400 900;font-style:normal;font-display:swap}
.brand{display:flex;align-items:center;gap:10px;font-weight:700;letter-spacing:.14em;font-size:13px;flex:none}
.brand .wordmark{font-family:"Orbitron","Inter",sans-serif;font-size:25px;line-height:1;letter-spacing:.02em;font-weight:800;color:#fff;white-space:nowrap}
[data-theme="light"] .brand .wordmark{color:#000}
.brand .mark{
  width:30px;height:30px;border-radius:9px;display:grid;place-items:center;font-size:15px;
  background:linear-gradient(145deg,var(--accent),var(--accent-deep));color:#141420;font-weight:800;
  overflow:hidden;flex:none;
}
.brand .mark.has-logo{padding:0;background:var(--bg-input)}
.brand .mark.has-logo img{width:100%;height:100%;object-fit:contain;display:block}
.nav{display:flex;gap:2px;margin-left:6px;flex-wrap:nowrap;min-width:0;flex:0 1 auto;overflow-x:auto;scrollbar-width:none}
.nav::-webkit-scrollbar{display:none}
.nav a{padding:6px 10px;border-radius:9px;color:var(--muted);font-size:13px;white-space:nowrap}
.nav a:hover{background:var(--bg-hover);color:var(--text)}
.nav a.on{background:var(--bg-hover);color:var(--text)}
.spacer{flex:1}
.layout-shell{display:flex;align-items:flex-start;justify-content:center;gap:22px;max-width:none;margin:0;padding:0 24px 0 214px}
.layout-shell > main{flex:1 1 auto;min-width:0;margin:0}
.side-nav{display:flex;flex-direction:column;gap:6px;flex:none;width:190px;position:fixed;left:0;top:56px;bottom:0;z-index:19;padding:16px 12px 20px;background:var(--bg-elev);border:0;border-right:1px solid var(--border);border-radius:0;box-shadow:none;overflow-y:auto;scrollbar-width:none}
.side-nav::-webkit-scrollbar{display:none}
.side-nav-links{display:flex;flex-direction:column;gap:3px}
.side-nav-links a{display:block;padding:8px 12px;border-radius:10px;color:var(--muted);font-size:13px;white-space:nowrap}
.side-nav-links a:hover{background:var(--bg-hover);color:var(--text)}
.side-nav-links a.on{background:var(--bg-hover);color:var(--text);font-weight:600}
.side-nav-foot{display:flex;align-items:center;justify-content:center;gap:8px;padding-top:10px;margin-top:2px;border-top:1px solid var(--border)}
.nav-toggle{display:none;width:34px;height:34px;border-radius:10px;border:1px solid var(--border);background:var(--bg-input);color:var(--muted);cursor:pointer;font-size:15px;place-items:center;flex:none}
.side-nav-head{display:none}
.side-nav-bg{display:none}
.pill{
  font-size:12px;padding:3px 9px;border-radius:999px;border:1px solid var(--border-strong);
  color:var(--muted);white-space:nowrap
}
.topbar .pill{flex:none;padding:4px 9px}
.pill.ok{color:var(--ok);border-color:rgba(99,210,165,.35)}
.pill.off{color:var(--danger);border-color:rgba(242,104,94,.35)}
.pill.dl{display:inline-flex;align-items:center;gap:4px;color:var(--accent);border-color:rgba(169,180,255,.45)}
.pill.dl:hover{color:#fff;border-color:var(--accent);background:rgba(169,180,255,.12)}
.wrap{max-width:1080px;margin:0 auto;padding:38px 24px 70px}
.hero{padding:26px 0 30px}
.hero h1{font-size:clamp(28px,4vw,44px);margin:0 0 10px;letter-spacing:-.02em}
.hero p{color:var(--muted);margin:0;max-width:640px;font-size:15px}
.announce{margin:4px 0 6px;padding:18px 20px;border:1px solid rgba(169,180,255,.38);border-radius:14px;background:linear-gradient(145deg,rgba(169,180,255,.13),rgba(22,22,25,.92));box-shadow:0 0 30px rgba(169,180,255,.08)}
.announce .k{font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:11px;letter-spacing:.28em;color:var(--accent)}
.announce h2{margin:6px 0 8px;font-size:19px}
.announce p{margin:6px 0;color:#d7d7dd;font-size:14px;max-width:760px}
.announce b{color:var(--accent)}
.announce-actions{display:flex;gap:10px;flex-wrap:wrap;margin-top:14px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(250px,1fr));gap:16px;margin-top:26px}
.card{
  display:block;background:linear-gradient(180deg,var(--bg-elev),#131316);
  border:1px solid var(--border);border-radius:var(--radius);padding:22px;
  transition:transform .18s ease,border-color .18s ease,box-shadow .18s ease;
}
.card:hover{transform:translateY(-3px);border-color:var(--border-strong);box-shadow:var(--shadow);color:var(--text)}
.card .icon{font-size:22px;margin-bottom:12px}
.card .icon .dl-icon{width:42px;height:42px;display:block}
.card h3{margin:0 0 6px;font-size:16px}
.card p{margin:0;color:var(--muted);font-size:13px}
.card .foot{margin-top:14px;font-size:12px;color:var(--muted);display:flex;align-items:center;gap:8px}
.card.disabled{opacity:.5;pointer-events:none}
.dot{width:7px;height:7px;border-radius:50%;background:var(--ok);display:inline-block}
.dot.off{background:var(--danger)}
.tags{display:flex;flex-wrap:wrap;gap:6px;margin-top:8px}
.tag{padding:3px 9px;border:1px solid var(--border);border-radius:999px;font-size:11px;color:var(--muted)}
.panel{background:var(--bg-elev);border:1px solid var(--border);border-radius:var(--radius);padding:24px}
.panel h2{margin:0 0 6px;font-size:18px}
.muted{color:var(--muted)}
.small{font-size:12.5px}
.btn{
  display:inline-flex;align-items:center;justify-content:center;gap:6px;
  background:linear-gradient(145deg,var(--accent),var(--accent-deep));color:#141420;
  border:0;border-radius:10px;padding:10px 18px;font-size:13.5px;font-weight:700;cursor:pointer;
}
.btn:hover{filter:brightness(1.06)}
.btn.ghost{background:var(--bg-input);color:var(--text);border:1px solid var(--border-strong);font-weight:600}
.btn.danger{background:transparent;color:var(--danger);border:1px solid rgba(242,104,94,.4)}
input,textarea,select{
  width:100%;background:var(--bg-input);border:1px solid var(--border);border-radius:10px;
  color:var(--text);padding:11px 13px;font-size:14px;font-family:inherit;outline:none;
}
input:focus,textarea:focus,select:focus{border-color:var(--accent-deep)}
label.field{display:block;margin:14px 0 0;font-size:12.5px;color:var(--muted)}
label.field > input,label.field > textarea,label.field > select{margin-top:6px}
textarea{min-height:160px;resize:vertical;line-height:1.6}
.row{display:flex;gap:14px;flex-wrap:wrap}
.row > *{flex:1;min-width:220px}
.switch{display:flex;align-items:center;gap:10px;margin:12px 0;font-size:14px}
.switch input{width:auto}
.notice{padding:10px 14px;border-radius:10px;font-size:13px;margin-bottom:16px;display:none}
.notice.ok{display:block;background:rgba(99,210,165,.12);color:var(--ok);border:1px solid rgba(99,210,165,.3)}
.notice.err{display:block;background:rgba(242,104,94,.12);color:var(--danger);border:1px solid rgba(242,104,94,.3)}
.login-wrap{min-height:100vh;display:grid;place-items:center;padding:24px}
.login-card{width:100%;max-width:380px;background:var(--bg-elev);border:1px solid var(--border);border-radius:16px;padding:30px;box-shadow:var(--shadow)}
.login-card h1{margin:0 0 4px;font-size:20px}
.login-card .sub{color:var(--muted);font-size:13px;margin-bottom:20px}
.article{font-size:15px}
.article h1,.article h2,.article h3{margin:26px 0 10px;letter-spacing:-.01em}
.article h1{font-size:28px}
.article h2{font-size:21px}
.article h3{font-size:17px}
.article p{color:#d7d7dd;margin:10px 0}
.article ul,.article ol{color:#d7d7dd;padding-left:22px}
.article li{margin:5px 0}
.article code{background:var(--bg-input);border:1px solid var(--border);border-radius:6px;padding:1px 6px;font-size:12.5px}
.article pre{background:#101013;border:1px solid var(--border);border-radius:10px;padding:16px;overflow:auto}
.article pre code{border:0;background:none;padding:0}
.article blockquote{border-left:3px solid var(--accent-deep);margin:14px 0;padding:4px 14px;color:var(--muted)}
.article a{border-bottom:1px solid rgba(169,180,255,.35)}
.article img{max-width:100%;height:auto;border-radius:10px;margin:12px 0}
.article del{text-decoration:line-through;opacity:.72}
.tabs{display:flex;gap:6px;flex-wrap:wrap;margin-bottom:20px;border-bottom:1px solid var(--border);padding-bottom:12px}
.tabs button{background:none;border:1px solid transparent;color:var(--muted);padding:8px 14px;border-radius:9px;cursor:pointer;font-size:13px}
.tabs button.on{background:var(--bg-hover);color:var(--text);border-color:var(--border)}
.tabpane{display:none}
.tabpane.on{display:block}
.admin-grid{display:grid;grid-template-columns:1fr 1fr;gap:18px}
@media(max-width:820px){.admin-grid{grid-template-columns:1fr}.wrap{padding:26px 16px 60px}}
.kv{display:flex;justify-content:space-between;gap:14px;padding:9px 0;border-bottom:1px dashed var(--border);font-size:13px}
.kv:last-child{border-bottom:0}
.kv span:first-child{color:var(--muted)}
footer.site{margin-top:46px;padding-top:18px;border-top:1px solid var(--border);color:var(--muted);font-size:12.5px;display:flex;justify-content:space-between;gap:12px;flex-wrap:wrap}
.chat-shell{max-width:none;margin:0;padding:14px 18px 18px}
.room{display:flex;flex-direction:column;height:calc(100vh - 96px);height:calc(100dvh - 96px);min-height:320px;background:var(--bg-elev);border:1px solid var(--border);border-radius:var(--radius);overflow:hidden}
.room-head{display:flex;align-items:center;gap:10px;padding:14px 18px;border-bottom:1px solid var(--border)}
.room-head .t{font-weight:700}
.room-head .s{color:var(--muted);font-size:12px}
.msgs{flex:1;overflow-y:auto;padding:18px;display:flex;flex-direction:column;gap:14px}
.msg{display:flex;gap:10px;max-width:86%}
.msg.me{align-self:flex-end;flex-direction:row-reverse}
.avatar{width:34px;height:34px;border-radius:10px;display:grid;place-items:center;font-weight:700;font-size:13px;flex:none;background:var(--bg-input);color:var(--accent);border:1px solid var(--border)}
.msg.ai .avatar{background:rgba(99,210,165,.14);color:var(--ok);border-color:rgba(99,210,165,.3)}
.msg.admin .avatar{background:linear-gradient(145deg,var(--accent),var(--accent-deep));color:#141420;border:0}
.msg-body{min-width:0}
.msg .meta{font-size:11.5px;color:var(--muted);margin-bottom:4px;display:flex;gap:8px;align-items:center}
.msg.me .meta{justify-content:flex-end}
.badge{font-size:10.5px;padding:1px 7px;border-radius:999px;border:1px solid var(--border-strong);color:var(--muted)}
.badge.admin{color:var(--accent);border-color:rgba(169,180,255,.4)}
.badge.ai{color:var(--ok);border-color:rgba(99,210,165,.35)}
.badge.sponsor{color:#ffd479;border-color:rgba(255,212,121,.5);background:rgba(255,212,121,.08)}
.badge.fed{color:#9fc7ff;border-color:rgba(120,170,255,.45);background:rgba(120,170,255,.08)}
.quota-bar{height:8px;border-radius:99px;background:var(--bg-input);border:1px solid var(--border);overflow:hidden;margin-top:10px}
.quota-bar i{display:block;height:100%;background:linear-gradient(90deg,var(--accent),#c79bff)}
.sponsor-form{display:flex;gap:6px;align-items:center;flex-wrap:wrap;margin-top:6px}
.sponsor-form select,.sponsor-form input{background:var(--bg-input);color:var(--text);border:1px solid var(--border);border-radius:8px;padding:5px 7px;font-size:12px}
.bubble{background:var(--bg-input);border:1px solid var(--border);border-radius:12px;padding:9px 13px;font-size:14px;white-space:pre-wrap;word-break:break-word}
.msg.me .bubble{background:rgba(169,180,255,.12);border-color:rgba(169,180,255,.25)}
.bubble img{max-width:260px;max-height:260px;border-radius:8px;display:block;margin-top:4px;cursor:zoom-in}
.file-card{display:flex;align-items:center;gap:10px;margin-top:6px;padding:9px 12px;border:1px solid var(--border);border-radius:9px;background:var(--bg);color:var(--text);font-size:13px}
.file-card:hover{border-color:var(--border-strong);color:var(--text)}
.del{background:none;border:0;color:var(--muted);cursor:pointer;font-size:11px;padding:0 0 0 4px}
.del:hover{color:var(--danger)}
.composer{position:relative;border-top:1px solid var(--border);padding:12px 14px;display:flex;gap:10px;align-items:flex-end}
.mention-pop{display:none;position:absolute;left:12px;right:12px;bottom:100%;margin-bottom:6px;padding:4px;max-height:220px;overflow:auto;background:var(--bg-elev);border:1px solid var(--border-strong);border-radius:10px;box-shadow:var(--shadow);z-index:15}
.mention-pop.on{display:block}
.mention-item{display:flex;align-items:center;gap:8px;width:100%;background:none;border:0;color:var(--text);padding:8px 10px;border-radius:8px;font-size:13px;cursor:pointer;text-align:left}
.mention-item:hover,.mention-item.on{background:var(--bg-hover)}
.mention-item img,.mention-av{width:22px;height:22px;border-radius:50%;object-fit:cover;display:grid;place-items:center;background:var(--bg-input);color:var(--accent);font-size:11px;flex:none}
.composer textarea{min-height:44px;max-height:120px;resize:none;padding:11px 13px}
.tools{display:flex;gap:6px}
.tool{width:40px;height:40px;flex:none;border-radius:10px;background:var(--bg-input);border:1px solid var(--border);color:var(--muted);cursor:pointer;font-size:16px}
.tool:hover{color:var(--text);border-color:var(--border-strong)}
.emoji-bar{display:none;flex-wrap:wrap;gap:4px;padding:8px 14px;border-top:1px solid var(--border)}
.emoji-bar.on{display:flex}
.emoji-bar button{background:none;border:0;font-size:20px;cursor:pointer;padding:3px;border-radius:6px}
.emoji-bar button:hover{background:var(--bg-hover)}
.modal-bg{position:fixed;inset:0;background:rgba(0,0,0,.6);display:none;place-items:center;z-index:50;padding:20px}
.modal-bg.on{display:grid}
.modal{width:100%;max-width:360px;max-height:calc(100vh - 40px);max-height:calc(100dvh - 40px);overflow-y:auto;overscroll-behavior:contain;background:var(--bg-elev);border:1px solid var(--border);border-radius:14px;padding:24px;box-shadow:var(--shadow)}
.typing{color:var(--muted);font-size:12px;padding:0 18px 8px;display:none}
.typing.on{display:block}
/* 科幻感 */
body::before{content:"";position:fixed;inset:0;pointer-events:none;z-index:0;
  background-image:linear-gradient(rgba(169,180,255,.04) 1px,transparent 1px),linear-gradient(90deg,rgba(169,180,255,.04) 1px,transparent 1px);
  background-size:64px 64px;-webkit-mask-image:radial-gradient(900px 560px at 75% 0%,#000,transparent 78%);mask-image:radial-gradient(900px 560px at 75% 0%,#000,transparent 78%)}
.topbar{position:sticky;z-index:25}
.wrap{position:relative;z-index:1}
.brand .mark{box-shadow:0 0 18px rgba(169,180,255,.5)}
.card:hover{box-shadow:0 18px 50px rgba(0,0,0,.45),0 0 0 1px rgba(169,180,255,.16),0 0 36px rgba(169,180,255,.10)}
.music-sec{margin:34px 0 8px}
.sec-head{display:flex;align-items:flex-end;gap:14px;margin-bottom:14px}
.sec-kicker{font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:11px;letter-spacing:.32em;color:var(--accent)}
.sec-head h2{margin:6px 0 0;font-size:24px;letter-spacing:-.01em}
.sec-line{flex:1;height:1px;background:linear-gradient(90deg,rgba(169,180,255,.45),transparent)}
.player{display:flex;gap:22px;background:linear-gradient(145deg,rgba(22,22,25,.96),rgba(15,15,18,.96));
  border:1px solid var(--border);border-radius:16px;padding:22px;position:relative;overflow:hidden}
.player::after{content:"";position:absolute;inset:0;pointer-events:none;
  background:linear-gradient(120deg,transparent 30%,rgba(169,180,255,.06) 50%,transparent 70%)}
.disc{width:150px;height:150px;flex:none;border-radius:50%;position:relative;display:grid;place-items:center;
  background:radial-gradient(circle at 50% 50%,#1b1b22 0 18%,#101014 19% 32%,#17171d 33% 47%,#0d0d10 48% 100%);
  border:1px solid var(--border-strong);box-shadow:inset 0 0 40px rgba(169,180,255,.12)}
.disc::after{content:"";position:absolute;inset:12%;border-radius:50%;border:1px dashed rgba(169,180,255,.2)}
.disc-core{width:52px;height:52px;border-radius:50%;display:grid;place-items:center;font-weight:800;font-size:20px;
  background:linear-gradient(145deg,var(--accent),var(--accent-deep));color:#141420;box-shadow:0 0 24px rgba(169,180,255,.5)}
.disc.spin{animation:spin 8s linear infinite}
@keyframes spin{to{transform:rotate(360deg)}}
.player-main{flex:1;min-width:0}
.now{display:flex;align-items:center;gap:10px;font-size:17px;font-weight:700;margin-bottom:10px}
.controls{display:flex;align-items:center;gap:10px}
.play{width:42px;height:42px;flex:none;border-radius:50%;border:0;cursor:pointer;font-size:15px;
  background:linear-gradient(145deg,var(--accent),var(--accent-deep));color:#141420}
.time{font-size:11.5px;color:var(--muted);font-family:ui-monospace,monospace;min-width:34px;text-align:center}
input[type=range]{-webkit-appearance:none;appearance:none;height:4px;border-radius:999px;background:var(--border-strong);outline:none;padding:0}
input[type=range]::-webkit-slider-thumb{-webkit-appearance:none;width:12px;height:12px;border-radius:50%;background:var(--accent);box-shadow:0 0 10px rgba(169,180,255,.7)}
#seek{flex:1}
.vol{width:90px;flex:none}
#spectrum{width:100%;height:90px;margin-top:14px;display:block}
.tracklist{margin-top:8px;display:flex;flex-direction:column;gap:2px;max-height:150px;overflow:auto}
.track{display:flex;align-items:center;gap:10px;background:none;border:0;border-radius:8px;padding:7px 9px;color:var(--muted);font-size:13px;cursor:pointer;text-align:left;width:100%}
.track:hover{background:var(--bg-hover);color:var(--text)}
.track.on{background:rgba(169,180,255,.10);color:var(--text)}
.track .idx{font-family:ui-monospace,monospace;font-size:11px;color:var(--muted);width:20px}
.track .tn{flex:1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.track .tm{font-size:11px;color:var(--muted)}
@media(max-width:720px){.player{flex-direction:column}.disc{width:110px;height:110px;align-self:center}}
"""
CSS += r"""
.uchip{display:flex;align-items:center;gap:8px;padding:5px 10px 5px 5px;border-radius:999px;background:var(--bg-input);border:1px solid var(--border);color:var(--text);font-size:13px;flex:none;white-space:nowrap}
.uchip:hover{border-color:var(--border-strong);color:var(--text)}
.uav{width:26px;height:26px;border-radius:50%;display:grid;place-items:center;overflow:hidden;background:linear-gradient(145deg,var(--accent),var(--accent-deep));color:#141420;font-weight:700;font-size:12px}
.uav img{width:100%;height:100%;object-fit:cover}
.btn.sm{padding:7px 14px;font-size:12.5px;border-radius:9px}
.auth-actions{display:flex;gap:8px;align-items:center}
.chapter{margin-top:40px}
.chapter .sec-head{margin-bottom:16px}
.chapter-body{background:linear-gradient(180deg,var(--bg-elev),#131316);border:1px solid var(--border);border-radius:var(--radius);padding:28px 30px}
.chapter-body.article h1:first-child,.chapter-body.article h2:first-child{margin-top:0}
.hero-actions{display:flex;gap:10px;margin-top:22px;flex-wrap:wrap}
.modal.wide{max-width:520px}
.modal h2{margin:0 0 4px;font-size:19px}
.modal .sub{color:var(--muted);font-size:12.5px;margin:0 0 16px}
.modal .close{float:right;background:none;border:0;color:var(--muted);font-size:20px;cursor:pointer;line-height:1}
.rules-box{max-height:min(190px,26vh);overflow:auto;background:var(--bg);border:1px solid var(--border);border-radius:10px;padding:12px 14px;font-size:12.5px;color:#cfcfd6;margin:6px 0 10px}
.rules-box h1,.rules-box h2,.rules-box h3{font-size:14px;margin:8px 0 6px}
.rules-box ul,.rules-box ol{padding-left:18px;margin:6px 0}
.checkline{display:flex;align-items:flex-start;gap:8px;font-size:12.5px;color:var(--muted);margin:8px 0 0}
.checkline input{width:auto;margin-top:2px}
.split{display:grid;grid-template-columns:180px 1fr;gap:24px;align-items:start}
.avatar-pick{width:120px;height:120px;border-radius:50%;overflow:hidden;display:grid;place-items:center;background:var(--bg-input);border:1px solid var(--border);font-size:38px;color:var(--accent);cursor:pointer}
.avatar-pick img{width:100%;height:100%;object-fit:cover}
.contest-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(240px,1fr));gap:16px;margin-top:20px}
.entry{background:var(--bg-elev);border:1px solid var(--border);border-radius:14px;overflow:hidden;display:flex;flex-direction:column}
.entry .ph{aspect-ratio:4/3;background:#0b0b0d;overflow:hidden}
.entry .ph img{width:100%;height:100%;object-fit:cover;display:block;transition:transform .4s ease}
.entry:hover .ph img{transform:scale(1.04)}
.entry .info{padding:13px 15px 15px;display:flex;flex-direction:column;gap:8px}
.entry .ti{font-weight:700;font-size:14.5px;line-height:1.4}
.entry .au{font-size:12px;color:var(--muted)}
.entry .bar{display:flex;align-items:center;gap:10px;margin-top:2px}
.vote-btn{flex:1;padding:7px 10px;border-radius:9px;border:1px solid rgba(169,180,255,.35);background:rgba(169,180,255,.1);color:var(--accent);font-size:12.5px;cursor:pointer;font-weight:600}
.vote-btn:hover{background:rgba(169,180,255,.18)}
.vote-btn.on{background:linear-gradient(145deg,var(--accent),var(--accent-deep));color:#141420;border:0}
.vote-btn:disabled{opacity:.5;cursor:not-allowed}
.vcount{font-family:ui-monospace,monospace;font-size:12px;color:var(--muted);min-width:52px;text-align:right}
.rank{position:absolute;margin:10px;background:rgba(14,14,16,.8);border:1px solid var(--border-strong);border-radius:8px;padding:2px 8px;font-size:11px;color:var(--accent)}
.entry .ph{position:relative}
.winner{display:flex;gap:16px;align-items:center;background:linear-gradient(145deg,rgba(99,210,165,.12),rgba(22,22,25,.9));border:1px solid rgba(99,210,165,.35);border-radius:14px;padding:18px;margin-top:18px}
.winner img{width:110px;height:82px;object-fit:cover;border-radius:10px}
.countdown{font-family:ui-monospace,monospace;font-size:12.5px;color:var(--accent)}
.upload-panel{display:flex;gap:12px;flex-wrap:wrap;align-items:center;background:var(--bg-elev);border:1px dashed var(--border-strong);border-radius:12px;padding:14px;margin-top:18px}
.upload-panel input[type=file]{max-width:260px}
.upload-panel input[type=text]{max-width:240px}
.admin-list{margin-top:12px;display:flex;flex-direction:column;gap:8px}
.admin-row{display:flex;align-items:center;gap:12px;background:var(--bg);border:1px solid var(--border);border-radius:10px;padding:9px 12px;font-size:13px}
.admin-row img{width:42px;height:42px;object-fit:cover;border-radius:8px}
.admin-row .grow{flex:1;min-width:0}
.admin-row .sub{color:var(--muted);font-size:11.5px}
.danger-link{background:none;border:0;color:var(--danger);font-size:12px;cursor:pointer}
.msg .avatar img,.avatar img{width:100%;height:100%;object-fit:cover;border-radius:10px}
a.avatar{text-decoration:none}
.author{display:flex;align-items:center;gap:6px}
.author .uav{width:20px;height:20px;font-size:10px;border-radius:6px}
.author a{color:var(--muted);display:flex;align-items:center;gap:6px}
.author a:hover{color:var(--text)}
.profile-head{display:flex;gap:22px;align-items:center;flex-wrap:wrap}
.profile-head .uav{width:96px;height:96px;font-size:34px;border-radius:22px}
.profile-name{font-size:28px;font-weight:700;letter-spacing:-.02em;display:flex;align-items:center;gap:10px}
.profile-sig{color:var(--muted);margin-top:8px;max-width:640px;white-space:pre-wrap}
.profile-meta{display:flex;gap:18px;margin-top:14px;flex-wrap:wrap}
.profile-meta .kv{border:0;padding:0;gap:6px;flex-direction:column;align-items:flex-start}
.profile-meta .kv b{font-size:18px}
.works-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(200px,1fr));gap:14px;margin-top:18px}
.work{border:1px solid var(--border);border-radius:12px;overflow:hidden;background:var(--bg-elev)}
.work img{width:100%;aspect-ratio:4/3;object-fit:cover;display:block}
.work .cap{padding:10px 12px;font-size:13px;display:flex;justify-content:space-between;gap:8px}
.work .cap span{color:var(--muted);font-size:12px}
.contest-toolbar{display:flex;align-items:center;justify-content:space-between;gap:12px;margin-top:20px;flex-wrap:wrap}
.layout-toggle{display:flex;gap:4px;background:var(--bg-input);border:1px solid var(--border);border-radius:9px;padding:3px}
.layout-toggle button{background:none;border:0;color:var(--muted);font-size:12px;padding:5px 11px;border-radius:7px;cursor:pointer}
.layout-toggle button.on{background:var(--bg-hover);color:var(--text)}
.contest-host{color:var(--muted);font-size:12.5px;margin-top:10px}
.contest-host b{color:var(--accent);font-weight:600}
.contest-grid.list{grid-template-columns:1fr;gap:28px}
.contest-grid.list .entry .ph{aspect-ratio:16/9;max-height:74vh}
.contest-grid.list .entry .info{padding:16px 20px}
.contest-grid.list .entry .ti{font-size:19px}
.contest-grid.list .entry .ph img{width:100%;height:100%;object-fit:cover}
/* ---------- 移动端 ---------- */
@media(max-width:720px){
  body{overflow-x:hidden}
  .topbar{flex-wrap:nowrap;gap:4px;padding:8px;height:auto}
  .topbar > *{flex:none}
  .brand{font-size:12px;letter-spacing:.04em;min-width:0}
  .brand .wordmark{font-size:15px}
  .brand .mark{width:26px;height:26px;font-size:13px;border-radius:8px}
  .brand > span:last-child{max-width:32vw;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
  .nav{order:0;flex:1 1 auto;width:auto;min-width:0;margin-left:0;flex-wrap:nowrap;overflow-x:auto;gap:0;scrollbar-width:none}
  .nav a{white-space:nowrap;padding:5px 7px;font-size:12px}
  .topbar .spacer{display:none}
  .topbar a.pill[href="/admin"]{display:none}
  .auth-actions{margin-left:0;gap:4px}
  .theme-toggle,.bell{width:28px;height:28px;border-radius:8px;font-size:12px}
  .uchip{font-size:12px;padding:2px;gap:0}
  .uchip > span:last-child{display:none}
  .uchip .uav{width:24px;height:24px}
  .topbar .pill{font-size:10.5px;padding:3px 6px}
  .nav-toggle{display:grid;width:28px;height:28px;border-radius:8px;font-size:13px}
  .layout-shell{display:block;padding:0}
  .side-nav{position:fixed;left:0;top:0;bottom:0;width:min(240px,78vw);max-height:none;z-index:60;border-radius:0;border:0;border-right:1px solid var(--border);padding:calc(14px + env(safe-area-inset-top)) 12px 18px;transform:translateX(-105%);visibility:hidden;transition:transform .25s var(--ease),visibility .25s var(--ease);box-shadow:var(--shadow);overflow-y:auto}
  .side-nav.open{transform:none;visibility:visible}
  .side-nav-head{display:flex;align-items:center;justify-content:space-between;padding:0 4px 8px;color:var(--muted);font-size:12px;letter-spacing:.12em}
  .side-nav-close{background:none;border:0;color:var(--muted);font-size:22px;line-height:1;cursor:pointer;padding:2px 6px}
  .side-nav-links{gap:4px;overflow:visible}
  .side-nav-links a{padding:10px 12px;font-size:14px}
  .side-nav-bg.on{display:block;position:fixed;inset:0;z-index:55;background:rgba(0,0,0,.45);backdrop-filter:blur(2px)}
  .topbar .pill.dl{padding:4px 6px}
  .topbar .pill.dl .dl-label{display:none}
  .wrap{padding:20px 14px 50px}
  .hero{padding:16px 0 22px}
  .hero h1{font-size:26px}
  .hero p{font-size:14px}
  .sec-head h2{font-size:20px}
  .sec-kicker{letter-spacing:.2em}
  .chapter-body{padding:18px 16px}
  .article{font-size:14.5px}
  .admin-grid{grid-template-columns:1fr}
  .split{grid-template-columns:1fr;gap:16px}
  .avatar-pick{margin:0 auto}
  .chat-shell{padding:8px 8px 10px}
  .room{height:calc(100vh - 120px);height:calc(100dvh - 120px);min-height:320px}
  .room-head{flex-wrap:wrap;padding:10px 12px;gap:6px}
  .room-head .s{order:4;width:100%;font-size:11.5px}
  .msgs{padding:12px;gap:10px}
  .msg{max-width:94%}
  .bubble img{max-width:100%;max-height:220px}
  .composer{padding:8px 10px;gap:6px}
  .tool{width:36px;height:36px;font-size:15px}
  .composer .btn{padding:9px 12px;font-size:12.5px}
  .composer textarea,input,select,textarea{font-size:16px}
  .player{padding:16px}
  .controls{flex-wrap:wrap;gap:8px}
  .vol{width:100%}
  .profile-head{gap:14px}
  .profile-head .uav{width:72px;height:72px;font-size:26px;border-radius:18px}
  .profile-name{font-size:22px}
  .contest-toolbar{margin-top:14px}
  .upload-panel{padding:12px}
  .upload-panel input[type=file],.upload-panel input[type=text]{max-width:100%}
  .upload-panel .btn{width:100%}
  .winner{padding:14px;gap:12px}
  .winner img{width:84px;height:64px}
}
@media(max-width:560px){
  .contest-grid{grid-template-columns:1fr;gap:14px}
  .contest-grid.list .entry .ph{max-height:56vh}
}
/* ---------- 动效 / 开关 / 统一弹窗 ---------- */
html{scroll-behavior:smooth}
body{transition:opacity .18s ease}
body.page-leaving{opacity:.5;pointer-events:none}
.wrap,.chat-shell{animation:pageIn .45s var(--ease) both}
@keyframes pageIn{from{opacity:0;transform:translateY(12px)}to{opacity:1;transform:none}}
.card,.entry,.work,.panel,.btn,.pill,.tool,.play,.vote-btn,.mention-item,.track{transition:transform .22s var(--ease),box-shadow .22s var(--ease),border-color .22s var(--ease),background .22s var(--ease),color .22s var(--ease),opacity .22s var(--ease)}
.btn:active,.tool:active,.vote-btn:active,.play:active,.mention-item:active{transform:scale(.96)}
input,textarea,select{transition:border-color .2s var(--ease),box-shadow .2s var(--ease),background .2s var(--ease)}
input:focus,textarea:focus,select:focus{box-shadow:0 0 0 3px rgba(125,140,240,.14)}
.modal-bg{display:grid;opacity:0;visibility:hidden;pointer-events:none;backdrop-filter:blur(6px);transition:opacity .22s var(--ease),visibility .22s var(--ease)}
.modal-bg.on{opacity:1;visibility:visible;pointer-events:auto}
.modal{transform:translateY(14px) scale(.97);opacity:0;transition:transform .3s var(--ease),opacity .3s var(--ease)}
.modal-bg.on .modal{transform:none;opacity:1}
.toast-stack{position:fixed;top:18px;right:18px;z-index:90;display:flex;flex-direction:column;gap:10px;max-width:min(380px,calc(100vw - 36px));pointer-events:none}
.toast{pointer-events:auto;background:rgba(22,22,25,.97);border:1px solid var(--border-strong);border-left:3px solid var(--accent);border-radius:12px;padding:11px 14px;font-size:13px;color:var(--text);box-shadow:var(--shadow);transform:translateX(24px);opacity:0;animation:toastIn .32s var(--ease) forwards;cursor:pointer;word-break:break-word}
.toast.ok{border-left-color:var(--ok)}
.toast.err{border-left-color:var(--danger)}
.toast.out{animation:toastOut .24s var(--ease) forwards}
@keyframes toastIn{to{transform:none;opacity:1}}
@keyframes toastOut{to{transform:translateX(24px);opacity:0}}
.switch{display:flex;align-items:center;gap:12px;margin:12px 0;font-size:14px;cursor:pointer;user-select:none}
.switch input[type=checkbox],.checkline input[type=checkbox]{-webkit-appearance:none;appearance:none;position:relative;width:42px;height:24px;flex:none;margin:0;border-radius:999px;background:var(--bg-input);border:1px solid var(--border-strong);cursor:pointer;transition:background .24s var(--ease),border-color .24s var(--ease)}
.switch input[type=checkbox]{order:2;margin-left:auto}
.switch input[type=checkbox]::after,.checkline input[type=checkbox]::after{content:"";position:absolute;top:2px;left:2px;width:18px;height:18px;border-radius:50%;background:#8e8e98;transition:transform .24s var(--ease),background .24s var(--ease)}
.switch input[type=checkbox]:checked,.checkline input[type=checkbox]:checked{background:linear-gradient(145deg,var(--accent),var(--accent-deep));border-color:transparent}
.switch input[type=checkbox]:checked::after,.checkline input[type=checkbox]:checked::after{transform:translateX(18px);background:#141420}
.checkline{display:flex;align-items:center;gap:10px}
.checkline input[type=checkbox]{order:2;margin-left:auto;width:38px;height:22px}
.checkline input[type=checkbox]::after{width:16px;height:16px}
.checkline input[type=checkbox]:checked::after{transform:translateX(16px)}
.linklike{background:none;border:0;color:var(--accent);cursor:pointer;font:inherit;padding:0}
.linklike:hover{color:#c3caff}
.notice-modal{max-height:calc(100vh - 40px);overflow:auto}
.notice-modal h2{margin:6px 0 10px}
.notice-modal p{color:#d7d7dd;font-size:14px;max-width:640px}
.notice-modal b{color:var(--accent)}
.ui-modal-card{max-width:420px}
.ui-modal-actions{display:flex;justify-content:flex-end;gap:10px;margin-top:20px;flex-wrap:wrap}
@keyframes cardIn{from{opacity:0;transform:translateY(10px) scale(.99)}to{opacity:1;transform:none}}
.login-card{animation:cardIn .5s var(--ease) both}
@keyframes fadeIn{from{opacity:0;transform:translateY(4px)}to{opacity:1;transform:none}}
.tabpane.on{animation:fadeIn .25s var(--ease)}
.grid > *,.contest-grid > .entry,.works-grid > .work{animation:cardIn .45s var(--ease) both}
.grid > *:nth-child(2),.contest-grid > .entry:nth-child(2),.works-grid > .work:nth-child(2){animation-delay:.05s}
.grid > *:nth-child(3),.contest-grid > .entry:nth-child(3),.works-grid > .work:nth-child(3){animation-delay:.1s}
.grid > *:nth-child(4),.contest-grid > .entry:nth-child(4),.works-grid > .work:nth-child(4){animation-delay:.15s}
.grid > *:nth-child(5),.contest-grid > .entry:nth-child(5),.works-grid > .work:nth-child(5){animation-delay:.2s}
.grid > *:nth-child(6),.contest-grid > .entry:nth-child(6),.works-grid > .work:nth-child(6){animation-delay:.25s}
.entry:hover,.work:hover{transform:translateY(-3px);box-shadow:var(--shadow);border-color:var(--border-strong)}
.msg{animation:msgIn .26s var(--ease) both}
@keyframes msgIn{from{opacity:0;transform:translateY(6px)}to{opacity:1;transform:none}}
@media(prefers-reduced-motion:reduce){*,*::before,*::after{animation-duration:.01ms!important;animation-iteration-count:1!important;transition-duration:.01ms!important;scroll-behavior:auto!important}}
"""
CSS += r"""
/* ---------- 社交动态 ---------- */
.social-wrap{max-width:720px;margin:0 auto;padding:26px 18px 80px}
.social-hero{display:flex;align-items:flex-end;gap:14px;margin-bottom:18px;flex-wrap:wrap}
.social-hero h1{margin:4px 0 0;font-size:26px;letter-spacing:-.02em}
.social-hero p{margin:6px 0 0;color:var(--muted);font-size:13.5px}
.post{background:linear-gradient(180deg,var(--bg-elev),#131316);border:1px solid var(--border);border-radius:14px;padding:18px 20px;margin-bottom:16px}
.post.followed{border-color:rgba(169,180,255,.36);box-shadow:0 0 0 1px rgba(169,180,255,.08)}
.post-head{display:flex;align-items:center;gap:10px;margin-bottom:10px}
.post-head .who{font-weight:700;font-size:14px;display:flex;align-items:center;gap:7px;flex-wrap:wrap}
.who-name:hover,.comment .cname:hover{text-decoration:underline;color:#c3caff}
.post-head a.uav,.comment a.uav{text-decoration:none}
.post-head a.uav:hover{box-shadow:0 0 0 2px rgba(169,180,255,.35)}
.post-head .time{color:var(--muted);font-size:11.5px;margin-left:auto;white-space:nowrap}
.post-head .uav{width:34px;height:34px;font-size:14px;border-radius:11px;flex:none}
.post-body{font-size:14.5px;color:#dcdce3;margin:2px 0 4px;word-break:break-word}
.post-body p{margin:8px 0}
.post-body img{max-width:100%;border-radius:10px;margin:6px 0}
.post-body a{border-bottom:1px solid rgba(169,180,255,.35)}
.media-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(140px,1fr));gap:8px;margin-top:10px}
.media-grid a{display:block;border:1px solid var(--border);border-radius:10px;overflow:hidden;background:#0b0b0d}
.media-grid img{width:100%;height:150px;object-fit:cover;display:block;transition:transform .3s var(--ease)}
.media-grid a:hover img{transform:scale(1.04)}
.file-chips{display:flex;flex-direction:column;gap:6px;margin-top:10px}
.post-bar{display:flex;align-items:center;gap:8px;margin-top:12px;padding-top:10px;border-top:1px solid var(--border);flex-wrap:wrap}
.act-btn{display:inline-flex;align-items:center;gap:6px;background:var(--bg-input);border:1px solid var(--border);color:var(--muted);border-radius:9px;padding:6px 12px;font-size:12.5px;cursor:pointer;font-family:inherit}
.act-btn:hover{color:var(--text);border-color:var(--border-strong)}
.act-btn.on{color:var(--accent);border-color:rgba(169,180,255,.4);background:rgba(169,180,255,.1)}
.act-btn.follow{margin-left:auto}
.follow-btn{background:rgba(169,180,255,.12);border:1px solid rgba(169,180,255,.35);color:var(--accent);border-radius:999px;padding:4px 12px;font-size:12px;cursor:pointer;font-family:inherit}
.follow-btn.on{background:transparent;color:var(--muted);border-color:var(--border-strong)}
.comments{margin-top:12px;border-top:1px solid var(--border);padding-top:10px}
.comment{display:flex;gap:9px;padding:7px 0;font-size:13px;color:#d5d5dc}
.comment .uav{width:24px;height:24px;font-size:10px;border-radius:8px;flex:none}
.comment .cname{font-weight:600;color:var(--text);margin-right:6px}
.comment .ctime{color:var(--muted);font-size:11px;margin-left:6px}
.comment .cdel{background:none;border:0;color:var(--muted);font-size:11px;cursor:pointer;margin-left:6px}
.comment .cdel:hover{color:var(--danger)}
.comment .cmain{min-width:0;flex:1}
.comment .creply-btn{background:none;border:0;color:var(--muted);font-size:11px;cursor:pointer;margin-left:6px;padding:0}
.comment .creply-btn:hover{color:var(--accent)}
.comment .creply-to{color:var(--accent);font-size:12px;margin-right:4px}
.comment-replies{margin-top:4px;margin-left:0;padding-left:10px;border-left:2px solid var(--border)}
.comment.reply{padding:5px 0}
.comment.reply .uav{width:20px;height:20px;font-size:9px;border-radius:6px}
.comment-replies .comment-replies{margin-left:0}
.reply-box{margin-top:6px}
.reply-box .comment-form{margin-top:0}
.comment-form{display:flex;gap:8px;margin-top:8px}
.comment-form input{flex:1;padding:8px 11px;font-size:13px}
.comment-form button{padding:8px 14px;font-size:12.5px}
.composer-md{background:var(--bg-elev);border:1px solid var(--border);border-radius:14px;padding:16px;margin-bottom:20px}
.composer-md textarea{min-height:110px;border:0;background:var(--bg-input);border-radius:10px}
.composer-md .hint{color:var(--muted);font-size:11.5px;margin-top:8px;line-height:1.7}
.composer-md .hint code{background:var(--bg-input);border:1px solid var(--border);border-radius:5px;padding:0 4px;font-size:11px}
.composer-tools{display:flex;gap:8px;align-items:center;margin-top:10px;flex-wrap:wrap}
.composer-tools .btn{margin-left:auto}
.chip-pick{display:inline-flex;align-items:center;gap:6px;background:var(--bg-input);border:1px solid var(--border);color:var(--muted);border-radius:9px;padding:7px 12px;font-size:12.5px;cursor:pointer}
.chip-pick:hover{color:var(--text);border-color:var(--border-strong)}
.attach-list{display:flex;gap:8px;flex-wrap:wrap;margin-top:10px}
.attach{display:flex;align-items:center;gap:7px;background:var(--bg-input);border:1px solid var(--border);border-radius:9px;padding:5px 9px;font-size:12px;color:var(--muted);max-width:240px}
.attach img{width:34px;height:34px;object-fit:cover;border-radius:6px}
.attach .rm{background:none;border:0;color:var(--muted);cursor:pointer;font-size:14px}
.attach .rm:hover{color:var(--danger)}
/* 登录后的首页：动态主栏 + 独立信息栏 */
.home-social-wrap{max-width:1680px;margin:0 auto;padding:26px 32px 80px}
.home-social-grid{display:grid;grid-template-columns:minmax(0,1fr) 360px;gap:24px;align-items:start}
.home-social-main{min-width:0}
.home-rail{display:flex;flex-direction:column;gap:14px;position:sticky;top:82px;max-height:calc(100vh - 100px);overflow-y:auto;overscroll-behavior:contain;padding-right:4px;scrollbar-width:thin;scrollbar-color:var(--border-strong) transparent}
.home-rail::-webkit-scrollbar{width:6px}
.home-rail::-webkit-scrollbar-thumb{background:var(--border-strong);border-radius:99px}
.rail-notices .rail-list{max-height:250px;overflow-y:auto;overscroll-behavior:contain;padding-right:4px;scrollbar-width:thin;scrollbar-color:var(--border-strong) transparent}
.rail-notices .rail-list::-webkit-scrollbar{width:5px}
.rail-notices .rail-list::-webkit-scrollbar-thumb{background:var(--border-strong);border-radius:99px}
.rail-card{min-width:0;background:linear-gradient(180deg,var(--bg-elev),#131316);border:1px solid var(--border);border-radius:14px;padding:16px 17px}
.rail-card-head{display:flex;align-items:center;justify-content:space-between;gap:10px;margin-bottom:12px}
.rail-card h2{font-size:14px;margin:0;letter-spacing:.01em}
.rail-label{font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:10px;letter-spacing:.16em;color:var(--muted)}
.rail-big{font-size:34px;font-weight:750;line-height:1.1;letter-spacing:-.04em;color:var(--text)}
.rail-live{display:inline-flex;align-items:center;gap:7px;color:var(--ok);font-size:11.5px}
.rail-topic{margin-top:11px}
.rail-topic-line{display:flex;justify-content:space-between;gap:12px;font-size:12.5px}
.rail-topic-line span:last-child{color:var(--muted);font-variant-numeric:tabular-nums}
.rail-topic-track{height:4px;margin-top:6px;background:var(--bg-input);border-radius:99px;overflow:hidden}
.rail-topic-track i{display:block;height:100%;border-radius:inherit;background:linear-gradient(90deg,var(--accent-deep),var(--accent))}
.rail-server-name{font-weight:650;font-size:13.5px;margin-bottom:5px;overflow-wrap:anywhere}
.rail-server-meta,.rail-item-meta{color:var(--muted);font-size:11.5px}
.rail-address{margin-top:10px;padding:7px 9px;background:var(--bg-input);border-radius:8px;font:11px ui-monospace,SFMono-Regular,Menlo,monospace;overflow-wrap:anywhere;color:var(--text)}
.rail-list{display:flex;flex-direction:column;gap:4px}
.rail-item{display:block;color:var(--text);padding:8px 0;border-bottom:1px solid var(--border)}
.rail-item:last-child{border-bottom:0;padding-bottom:0}
.rail-item:first-child{padding-top:0}
a.rail-item:hover{color:var(--accent)}
.rail-item-title{font-size:12.5px;line-height:1.55;overflow-wrap:anywhere}
.rail-item.unread .rail-item-title::before{content:"";display:inline-block;width:5px;height:5px;border-radius:50%;background:var(--accent);margin:0 6px 2px 0}
.rail-blog-title{display:block;font-size:14px;font-weight:650;line-height:1.55;color:var(--text);margin-bottom:7px;overflow-wrap:anywhere}
.rail-blog-title:hover{color:var(--accent)}
.rail-empty{color:var(--muted);font-size:12.5px;margin:0}
.rail-more{font-size:11.5px;white-space:nowrap}
@media(max-width:1100px){
  .home-social-grid{grid-template-columns:1fr}
  .home-rail{position:static;max-height:none;overflow:visible;padding-right:0;display:grid;grid-template-columns:repeat(2,minmax(0,1fr))}
}
@media(max-width:680px){
  .home-social-wrap{padding:18px 12px 70px}
  .home-rail{grid-template-columns:1fr}
}
/* ---------- 活动列表 ---------- */
.activity-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(280px,1fr));gap:18px;margin-top:22px}
.activity-card{display:flex;flex-direction:column;gap:8px;background:linear-gradient(180deg,var(--bg-elev),#131316);border:1px solid var(--border);border-radius:14px;padding:22px;transition:transform .2s var(--ease),border-color .2s var(--ease),box-shadow .2s var(--ease)}
.activity-card:hover{transform:translateY(-3px);border-color:var(--border-strong);box-shadow:var(--shadow);color:var(--text)}
.activity-card .k{font-family:ui-monospace,monospace;font-size:10.5px;letter-spacing:.26em;color:var(--accent)}
.activity-card h3{margin:2px 0 0;font-size:18px}
.activity-card p{margin:0;color:var(--muted);font-size:13px}
.activity-card .meta{display:flex;gap:6px;flex-wrap:wrap;margin-top:auto;padding-top:12px}
.activity-card.disabled{opacity:.55}
.activity-card.off{padding:0;border:0;background:none}
/* ---------- 手机版 ---------- */
body.mobile{background:var(--bg);padding-bottom:0}
.m-topbar{position:sticky;top:0;z-index:20;display:flex;align-items:center;gap:10px;padding:calc(10px + env(safe-area-inset-top)) 16px 10px;background:rgba(14,14,16,.9);backdrop-filter:blur(14px);border-bottom:1px solid var(--border)}
.m-topbar .brand{font-size:12px}
.m-topbar .spacer{flex:1}
.m-wrap{padding:16px 14px calc(84px + env(safe-area-inset-bottom));max-width:640px;margin:0 auto}
.m-nav{position:fixed;left:0;right:0;bottom:0;z-index:30;display:flex;background:rgba(18,18,21,.96);border-top:1px solid var(--border);backdrop-filter:blur(16px);padding-bottom:env(safe-area-inset-bottom)}
.m-nav a{flex:1;display:flex;flex-direction:column;align-items:center;gap:3px;padding:9px 0 7px;color:var(--muted);font-size:10.5px;text-decoration:none}
.m-nav a .ic{font-size:18px;line-height:1}
.m-nav a.on{color:var(--accent)}
.m-nav a:active{background:var(--bg-hover)}
@media(max-width:720px){
  .social-wrap{padding:16px 12px 70px}
  .post{padding:14px 14px;border-radius:12px;margin-bottom:12px}
  .media-grid{grid-template-columns:repeat(auto-fill,minmax(110px,1fr))}
  .media-grid img{height:110px}
  .social-hero h1{font-size:22px}
  .activity-grid{grid-template-columns:1fr;gap:12px}
}
"""

CSS += r"""
/* ---------- 博客 ---------- */
.blog-hero{display:flex;align-items:flex-end;justify-content:space-between;gap:16px;padding:26px 0 18px;flex-wrap:wrap}
.blog-hero h1{font-size:clamp(28px,4vw,44px);margin:0 0 8px;letter-spacing:-.02em}
.blog-hero p{color:var(--muted);margin:0}
.blog-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(260px,1fr));gap:18px;margin-top:18px}
.blog-card{display:flex;flex-direction:column;background:var(--bg-elev);border:1px solid var(--border);border-radius:14px;overflow:hidden;color:var(--text);transition:transform .18s var(--ease),border-color .18s,box-shadow .18s}
.blog-card:hover{transform:translateY(-3px);border-color:var(--border-strong);box-shadow:var(--shadow);color:var(--text)}
.blog-cover{aspect-ratio:16/9;overflow:hidden;background:var(--bg-input);flex:none}
.blog-cover img{width:100%;height:100%;object-fit:cover;display:block;transition:transform .4s ease}
.blog-card:hover .blog-cover img{transform:scale(1.04)}
.blog-cover-empty{display:grid;place-items:center;font-size:44px;font-weight:800;color:var(--accent);background:linear-gradient(145deg,rgba(169,180,255,.18),var(--bg-input))}
.blog-card-body{padding:16px 18px 18px;display:flex;flex-direction:column;gap:8px;min-width:0}
.blog-card-body h3{margin:0;font-size:17px;line-height:1.45}
.blog-card-body p{margin:0;color:var(--muted);font-size:13px;line-height:1.6;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.blog-card-meta{display:flex;justify-content:space-between;gap:10px;font-size:11.5px;color:var(--muted);margin-top:auto}
.blog-card-stats{display:flex;gap:12px;font-size:11.5px;color:var(--muted)}
.blog-tabs{display:flex;gap:8px;margin-top:10px}
.blog-tabs a{padding:5px 12px;border-radius:999px;border:1px solid var(--border);font-size:12px;color:var(--muted)}
.blog-tabs a.on{background:var(--bg-hover);color:var(--text);border-color:var(--border-strong)}
.blog-actions{display:flex;gap:10px;flex-wrap:wrap;margin:16px 0 4px}
.blog-comments{max-width:860px;margin:0 auto}
.blog-comment{border-top:1px solid var(--border);padding:14px 0}
.blog-comment-head{display:flex;align-items:center;gap:10px;margin-bottom:6px;font-size:13px}
.blog-comment-head .linklike{font-size:12px}
.blog-comment-head .linklike[data-cdel]{margin-left:auto}
.blog-comment-head .linklike[data-bcreply]{margin-left:auto}
.blog-comment-head .linklike[data-bcreply] + .linklike[data-cdel]{margin-left:0}
.blog-comment-body{font-size:13.5px;margin-top:2px}
.blog-comment-form{margin-top:16px}
.blog-replies{margin:8px 0 0 18px;padding-left:14px;border-left:2px solid var(--border)}
.blog-comment.reply{padding:10px 0;border-top:1px dashed var(--border)}
.blog-comment.reply:first-child{border-top:0}
.blog-reply-box{margin-top:8px}
.blog-reply-box textarea{width:100%;border-radius:10px;border:1px solid var(--border);background:var(--bg-input);color:var(--text);padding:8px 10px;font-family:inherit;font-size:13px;resize:vertical;min-height:64px}
.blog-comment-form textarea{width:100%;border-radius:10px;border:1px solid var(--border);background:var(--bg-input);color:var(--text);padding:10px 12px;font-family:inherit;font-size:13.5px;resize:vertical}
.blog-detail{max-width:860px;margin:0 auto}
.blog-detail-cover{aspect-ratio:2.2/1;overflow:hidden;border-radius:16px;border:1px solid var(--border);margin-top:10px}
.blog-detail-cover img{width:100%;height:100%;object-fit:cover;display:block}
.blog-detail-head{margin:24px 0 8px}
.blog-detail-head h1{font-size:clamp(26px,4vw,38px);margin:8px 0 12px;letter-spacing:-.02em;line-height:1.25}
.blog-detail-meta{display:flex;align-items:center;gap:14px;flex-wrap:wrap}
.blog-body{margin-top:18px}
.blog-editor{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:18px;align-items:start}
.blog-preview-panel{position:sticky;top:76px;max-height:calc(100vh - 100px);overflow:auto}
.blog-preview-panel #blogPreview{margin-top:6px}
@media(max-width:900px){.blog-editor{grid-template-columns:1fr}.blog-preview-panel{position:static;max-height:none}}
.blog-cover-pick{display:flex;align-items:center;justify-content:center;gap:10px;min-height:140px;border:1px dashed var(--border-strong);border-radius:12px;margin-top:14px;color:var(--muted);font-size:13px;overflow:hidden;cursor:pointer}
.blog-cover-pick img{width:100%;max-height:280px;object-fit:cover;display:block}
.blog-cover-pick button{position:absolute;margin:10px;align-self:flex-start;background:rgba(0,0,0,.55);color:#fff;border:0;border-radius:8px;padding:4px 9px;font-size:11px;cursor:pointer}
.profile-social{display:flex;flex-direction:column;gap:12px}
.profile-social .post{margin-bottom:0}
/* ---------- 主题切换 ---------- */
.theme-toggle{width:34px;height:34px;border-radius:10px;border:1px solid var(--border);background:var(--bg-input);color:var(--muted);cursor:pointer;font-size:15px;display:grid;place-items:center;flex:none}
.theme-toggle:hover{color:var(--text);border-color:var(--border-strong)}
.bell{position:relative;width:34px;height:34px;border-radius:10px;border:1px solid var(--border);background:var(--bg-input);color:var(--muted);display:grid;place-items:center;flex:none;text-decoration:none}
.bell:hover{color:var(--text);border-color:var(--border-strong)}
.bell-badge{position:absolute;top:-5px;right:-5px;min-width:16px;height:16px;padding:0 4px;border-radius:9px;background:var(--danger);color:#fff;font-size:10px;font-weight:700;display:grid;place-items:center;line-height:1;box-shadow:0 0 0 2px var(--bg)}
/* ---------- 亮色主题 ---------- */
[data-theme="light"]{
  --bg:#f4f5f8;--bg-elev:#ffffff;--bg-sidebar:#f0f1f5;--bg-input:#eef0f5;
  --bg-hover:#e8eaf0;--border:#dfe2ea;--border-strong:#c9ceda;
  --text:#1c1e24;--muted:#646a76;--accent:#5566e8;--accent-deep:#3f4fd0;
  --danger:#cf4b42;--ok:#14936c;--shadow:0 18px 50px rgba(24,30,52,.12);
}
[data-theme="light"] body{background:radial-gradient(1200px 700px at 80% -10%,rgba(85,102,232,.10),transparent 60%),var(--bg)}
[data-theme="light"] body::before{background-image:linear-gradient(rgba(85,102,232,.05) 1px,transparent 1px),linear-gradient(90deg,rgba(85,102,232,.05) 1px,transparent 1px)}
[data-theme="light"] .topbar{background:rgba(244,245,248,.86)}
[data-theme="light"] .side-nav{background:#fff}
[data-theme="light"] .m-topbar,[data-theme="light"] .m-nav{background:rgba(248,249,251,.96)}
[data-theme="light"] .card{background:linear-gradient(180deg,#fff,#fafbfd)}
[data-theme="light"] .chapter-body{background:linear-gradient(180deg,#fff,#fafbfd)}
[data-theme="light"] .player{background:linear-gradient(145deg,#fff,#f6f7fb)}
[data-theme="light"] .disc{background:radial-gradient(circle at 50% 50%,#eef0f6 0 18%,#f7f8fb 19% 32%,#e9ecf3 33% 47%,#fbfcfe 48% 100%)}
[data-theme="light"] .article p,[data-theme="light"] .article ul,[data-theme="light"] .article ol,[data-theme="light"] .article li{color:#33363f}
[data-theme="light"] .announce p{color:#33363f}
[data-theme="light"] .announce{background:linear-gradient(145deg,rgba(85,102,232,.10),rgba(255,255,255,.95))}
[data-theme="light"] .rules-box{color:#33363f;background:var(--bg)}
[data-theme="light"] .article pre{background:#f2f3f7}
[data-theme="light"] .article code{background:#eef0f5}
[data-theme="light"] .modal-bg{background:rgba(28,30,38,.38)}
[data-theme="light"] .entry .ph{background:#eef0f5}
[data-theme="light"] .msg .avatar,[data-theme="light"] .avatar{background:var(--bg-input)}
[data-theme="light"] .bubble{background:#f2f3f7}
[data-theme="light"] .msg.me .bubble{background:rgba(85,102,232,.10)}
[data-theme="light"] .blog-cover-empty{background:linear-gradient(145deg,rgba(85,102,232,.12),#eef0f5)}
[data-theme="light"] .post,[data-theme="light"] .activity-card,[data-theme="light"] .rail-card{background:linear-gradient(180deg,#fff,#fafbfd)}
[data-theme="light"] .post-body,[data-theme="light"] .comment,[data-theme="light"] .notice-modal p{color:#33363f}
[data-theme="light"] .media-grid a{background:#eef0f5}
[data-theme="light"] .blog-cover-pick button{background:rgba(28,30,38,.55)}
[data-theme="light"] .brand .mark{color:#fff}
[data-theme="light"] .btn{color:#fff}
[data-theme="light"] .btn.ghost{color:var(--text)}
[data-theme="light"] .btn.danger{color:var(--danger);background:transparent}
[data-theme="light"] .entry .ti,[data-theme="light"] .card h3{color:var(--text)}
"""

CSS += r"""
/* ---------- Aize 运维 ---------- */
.ops-checks{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px}
.ops-check{display:flex;align-items:center;gap:8px;background:var(--bg);border:1px solid var(--border);border-radius:10px;padding:9px 12px;font-size:13px}
.ops-check b{margin-left:auto;font-size:12px;color:var(--muted)}
.ops-check.ok b{color:var(--ok)}
.ops-check.bad b{color:var(--danger)}
.ops-meta{display:flex;gap:16px;flex-wrap:wrap;margin-top:12px;color:var(--muted);font-size:12.5px}
.ops-list{display:flex;flex-direction:column;gap:8px}
.ops-row{display:flex;align-items:center;gap:10px;background:var(--bg);border:1px solid var(--border);border-radius:10px;padding:10px 12px;font-size:13px;flex-wrap:wrap}
.ops-row .grow{flex:1;min-width:200px}
.ops-row .sub{color:var(--muted);font-size:11.5px;margin-top:3px}
.ops-log{display:flex;gap:10px;border-bottom:1px dashed var(--border);padding:7px 0;font-size:12.5px;color:var(--muted)}
.ops-log span{font-family:ui-monospace,monospace;font-size:11px;color:var(--accent);flex:none;min-width:64px}
.ops-log.bad{color:var(--danger)}
.ops-output{background:var(--bg);border:1px solid var(--border);border-radius:10px;padding:12px;margin-top:12px;font-size:12px;color:var(--muted);white-space:pre-wrap;max-height:320px;overflow:auto}
/* ---------- 第三方登录 ---------- */
.oauth-sep{display:flex;align-items:center;gap:10px;margin:18px 0 12px;color:var(--muted);font-size:11.5px}
.oauth-sep::before,.oauth-sep::after{content:"";flex:1;height:1px;background:var(--border)}
.oauth-row{display:flex;flex-direction:column;gap:8px}
.oauth-btn{display:flex;align-items:center;justify-content:center;gap:8px;width:100%}
.oauth-ico{display:grid;place-items:center;width:20px;height:20px;border-radius:50%;background:var(--accent);color:#141420;font-size:11px;font-weight:800}
/* ---------- 收件箱 / 分段切换 ---------- */
.seg{display:flex;gap:6px;background:var(--bg-input);border:1px solid var(--border);border-radius:10px;padding:4px;margin:14px 0 6px}
.seg button{flex:1;border:0;background:transparent;color:var(--muted);font-size:12.5px;padding:7px 10px;border-radius:8px;cursor:pointer}
.seg button.on{background:var(--bg-elev);color:var(--text);font-weight:700;box-shadow:0 1px 4px rgba(0,0,0,.18)}
.sms-qr{display:inline-block;background:#fff;padding:6px;border-radius:10px;margin:8px 0}
.sms-qr img{display:block;width:150px;height:150px;background:#fff}
.inbox-list{display:flex;flex-direction:column;gap:8px}
.inbox-row{display:flex;align-items:center;gap:12px;background:var(--bg);border:1px solid var(--border);border-radius:10px;padding:12px 14px;font-size:13.5px}
.inbox-row.unread{border-color:rgba(169,180,255,.45);background:rgba(169,180,255,.06)}
.inbox-row .grow{flex:1;min-width:160px}
.inbox-row a{color:var(--text);text-decoration:none}
.inbox-row a:hover{color:var(--accent)}
.inbox-row .sub{color:var(--muted);font-size:11.5px;margin-top:3px}
.inbox-ico{width:34px;height:34px;border-radius:10px;display:grid;place-items:center;background:var(--bg-input);color:var(--muted);font-size:15px;flex:none}
.inbox-ico.like{color:#ff7b8a}
.inbox-ico.comment{color:var(--accent)}
.inbox-ico.follow{color:var(--ok)}
[data-theme="light"] .inbox-row.unread{background:rgba(85,102,232,.06);border-color:rgba(85,102,232,.35)}
[data-theme="light"] .seg button.on{box-shadow:0 1px 4px rgba(24,30,52,.12)}
/* ---------- 私信 ---------- */
.dm-list{display:flex;flex-direction:column;gap:8px}
.dm-row{display:flex;align-items:center;gap:12px;background:var(--bg-elev);border:1px solid var(--border);border-radius:12px;padding:12px 14px;color:var(--text);text-decoration:none}
.dm-row:hover{border-color:var(--border-strong)}
.dm-row .grow{flex:1;min-width:0}
.dm-ava{flex:none}
.dm-name{font-size:14px;font-weight:600;display:flex;align-items:center;gap:6px}
.dm-badge{min-width:16px;height:16px;padding:0 4px;border-radius:8px;background:var(--danger);color:#fff;font-size:10px;font-weight:700;display:inline-grid;place-items:center}
.dm-row .sub{color:var(--muted);font-size:12px;margin-top:3px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.dm-row .dm-time{color:var(--muted);font-size:11px;flex:none}
.dm-head{display:flex;align-items:center;gap:14px;padding:18px 0 10px}
.dm-back{color:var(--muted);text-decoration:none;font-size:13px}
.dm-peer{display:flex;align-items:center;gap:8px;color:var(--text);text-decoration:none;font-weight:600}
.dm-thread{display:flex;flex-direction:column;gap:10px;min-height:320px;max-height:60vh;overflow:auto;padding:16px;background:var(--bg-elev);border:1px solid var(--border);border-radius:14px}
.dm-msg{display:flex;flex-direction:column;align-items:flex-start;max-width:78%}
.dm-msg.me{align-self:flex-end;align-items:flex-end}
.dm-bubble{background:var(--bg-input);color:var(--text);padding:9px 13px;border-radius:12px;font-size:13.5px;line-height:1.55;white-space:pre-wrap;word-break:break-word}
.dm-msg.me .dm-bubble{background:linear-gradient(145deg,rgba(169,180,255,.28),rgba(125,140,240,.20));border:1px solid rgba(169,180,255,.28)}
.dm-time{color:var(--muted);font-size:10.5px;margin-top:3px}
.dm-form{display:flex;gap:10px;margin-top:12px}
.dm-form input{flex:1;background:var(--bg-input);border:1px solid var(--border);border-radius:10px;padding:11px 14px;color:var(--text);font-size:14px;font-family:inherit}
.dm-form input:focus{outline:none;border-color:var(--accent)}
[data-theme="light"] .dm-msg.me .dm-bubble{background:rgba(85,102,232,.12);border-color:rgba(85,102,232,.28)}
"""

CSS += r"""
/* ---------- 设置中心（左侧子菜单 + 右侧卡片，参考用户提供的界面布局） ---------- */
.settings-layout{display:grid;grid-template-columns:230px minmax(0,1fr);gap:20px;align-items:start;margin-top:6px}
.settings-side{background:var(--bg-elev);border:1px solid var(--border);border-radius:16px;padding:10px;position:sticky;top:84px;display:flex;flex-direction:column;gap:4px}
.settings-side button{display:flex;align-items:center;gap:9px;width:100%;text-align:left;background:none;border:1px solid transparent;color:var(--muted);padding:10px 12px;border-radius:10px;font-size:13.5px;cursor:pointer;font-family:inherit}
.settings-side button:hover{background:var(--bg-hover);color:var(--text)}
.settings-side button.on{background:linear-gradient(145deg,rgba(169,180,255,.18),rgba(169,180,255,.05));border-color:rgba(169,180,255,.35);color:var(--text)}
.settings-side .ss-ico{width:22px;text-align:center;font-size:15px;opacity:.9}
.settings-main{min-width:0;display:flex;flex-direction:column;gap:16px}
.settings-pane{display:none;flex-direction:column;gap:16px}
.settings-pane.on{display:flex}
.settings-banner{position:relative;border-radius:18px;overflow:hidden;border:1px solid var(--border);background:linear-gradient(120deg,rgba(169,180,255,.25),rgba(125,140,240,.08)),var(--bg-elev);min-height:150px}
.settings-banner img{width:100%;height:170px;object-fit:cover;display:block}
.settings-banner .sb-av{position:absolute;left:22px;bottom:-28px}
.settings-banner .sb-actions{position:absolute;right:14px;top:12px;display:flex;gap:8px}
.settings-banner .sb-empty{height:150px;display:flex;align-items:center;justify-content:center;color:var(--muted);font-size:12.5px}
.settings-sec{background:var(--bg-elev);border:1px solid var(--border);border-radius:16px;padding:18px}
.settings-sec h3{margin:0 0 4px;font-size:15px}
.settings-sec .sub{margin:0 0 12px;color:var(--muted);font-size:12px}
.form-grid2{display:grid;grid-template-columns:1fr 1fr;gap:12px}
.layout-list{display:flex;flex-direction:column;gap:8px;margin-top:10px}
.layout-row{display:flex;align-items:center;gap:10px;padding:9px 11px;border:1px solid var(--border);border-radius:10px;background:var(--bg)}
.layout-row .lay-name{flex:1;font-size:13px}
.layout-row .lay-btns{display:flex;gap:4px}
.icon-btn{width:30px;height:30px;border-radius:8px;border:1px solid var(--border);background:var(--bg-input);color:var(--muted);cursor:pointer;font-family:inherit}
.icon-btn:hover{color:var(--text);border-color:var(--border-strong)}
.token-create-row{display:flex;gap:8px;flex-wrap:wrap}
.token-created{margin-top:10px;padding:10px 12px;border:1px dashed rgba(99,210,165,.5);border-radius:10px;background:rgba(99,210,165,.08);word-break:break-all;font-family:ui-monospace,Menlo,monospace;font-size:12px}
.token-row{display:flex;align-items:center;gap:10px;padding:10px 0;border-bottom:1px dashed var(--border);font-size:13px}
.token-row:last-child{border-bottom:0}
.pick-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:6px;max-height:220px;overflow:auto;padding:8px;border:1px solid var(--border);border-radius:10px;background:var(--bg)}
.pick-grid label{display:flex;align-items:center;gap:6px;font-size:12.5px;color:var(--text);cursor:pointer}
.pick-grid input{width:auto}
.chip-list{display:flex;flex-wrap:wrap;gap:6px;margin:8px 0}
.chip-list .chip{display:inline-flex;align-items:center;gap:6px;padding:3px 9px;border-radius:999px;border:1px solid var(--border-strong);font-size:12px;color:var(--muted)}
.chip-list .chip button{background:none;border:0;color:var(--danger);cursor:pointer;font-size:12px;padding:0}
.group-card{border:1px solid var(--border);border-radius:12px;padding:12px;background:var(--bg);margin-top:10px}
.mcp-code{background:#0b0b0e;border:1px solid var(--border);border-radius:10px;padding:12px;font-family:ui-monospace,Menlo,monospace;font-size:12px;white-space:pre-wrap;word-break:break-all;color:#c9d0e8;margin-top:8px}
[data-theme="light"] .mcp-code{background:#eef0f5;color:#33363f}
@media(max-width:900px){.settings-layout{grid-template-columns:1fr}.settings-side{position:static;flex-direction:row;overflow-x:auto}.settings-side button{white-space:nowrap}.form-grid2{grid-template-columns:1fr}}
.scope-box{margin-top:10px}
.scope-box summary{cursor:pointer;font-size:12.5px;color:var(--muted)}
.scope-box .scope-inner{margin-top:8px;padding:10px;border:1px solid var(--border);border-radius:10px;background:var(--bg)}
.scope-row{display:flex;gap:8px;align-items:center;flex-wrap:wrap;font-size:12.5px;margin-bottom:6px}
.profile-banner{position:relative;border-radius:18px;overflow:hidden;border:1px solid var(--border);margin-top:18px;background:linear-gradient(120deg,rgba(169,180,255,.22),rgba(125,140,240,.06)),var(--bg-elev)}
.profile-banner img{width:100%;height:180px;object-fit:cover;display:block}
.mu-load{position:fixed;inset:0;z-index:9999;display:grid;place-items:center;background:rgba(8,8,12,.66);backdrop-filter:blur(4px);opacity:1;transition:opacity .25s ease}
.mu-load.hide{opacity:0;pointer-events:none}
.mu-load-box{display:flex;flex-direction:column;align-items:center;gap:10px;padding:18px 22px;border-radius:18px;background:var(--bg-elev);border:1px solid var(--border);box-shadow:var(--shadow);max-width:86vw}
.mu-load-imgs{display:flex;gap:12px;align-items:center;justify-content:center;flex-wrap:wrap}
.mu-load-imgs img{height:72px;max-width:120px;object-fit:contain;border-radius:10px}
.mu-load-txt{font-size:12.5px;color:var(--muted);letter-spacing:.08em}
.asset-text-wrap{position:relative;min-height:1.5em}
.asset-load{max-width:120px;max-height:120px;border-radius:10px;object-fit:contain}
.asset-load.top-left{position:absolute;left:6px;top:6px}
.asset-load.top-right{position:absolute;right:6px;top:6px}
.asset-load.bottom-left{position:absolute;left:6px;bottom:6px}
.asset-load.bottom-right{position:absolute;right:6px;bottom:6px}
.asset-load.inline-left{margin:4px 8px 4px 0}
.asset-load.inline-right{margin:4px 0 4px 8px}
.inbox-row{position:relative}
"""

CSS += r"""
/* ---------- 自定义站标与背景 ---------- */
body.has-site-bg{background:linear-gradient(rgba(10,11,16,.62),rgba(10,11,16,.78)),var(--site-bg-image) center/cover fixed no-repeat}
[data-theme="light"] body.has-site-bg{background:linear-gradient(rgba(244,245,248,.72),rgba(244,245,248,.82)),var(--site-bg-image) center/cover fixed no-repeat}
@media(max-width:720px){body.has-site-bg{background-attachment:scroll}}
.brand-admin-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px;margin-top:14px}
.brand-box{background:var(--bg);border:1px solid var(--border);border-radius:12px;padding:16px;display:flex;flex-direction:column;gap:10px}
.brand-logo-preview{height:128px;display:grid;place-items:center;background:var(--bg-input);border:1px dashed var(--border-strong);border-radius:10px;overflow:hidden}
.brand-logo-preview .mark{width:64px;height:64px;border-radius:16px;display:grid;place-items:center;font-size:28px;font-weight:800;background:linear-gradient(145deg,var(--accent),var(--accent-deep));color:#141420;overflow:hidden}
.brand-logo-preview img{max-width:120px;max-height:104px;object-fit:contain;display:block;border-radius:12px}
.brand-bg-preview{height:150px;border:1px dashed var(--border-strong);border-radius:10px;background:var(--bg-input) center/cover no-repeat;display:grid;place-items:center;color:var(--muted);font-size:12.5px}
.brand-file-input{position:absolute;width:1px;height:1px;padding:0;margin:-1px;overflow:hidden;clip:rect(0,0,0,0);white-space:nowrap;border:0;opacity:0}
@media(max-width:720px){.brand-admin-grid{grid-template-columns:1fr}}
"""

UI_MODALS = r"""
<div class="toast-stack" id="toastStack" aria-live="polite"></div>
<div class="modal-bg ui-modal-bg" id="uiModal"><div class="modal ui-modal-card" role="dialog" aria-modal="true">
  <button class="close" type="button" id="uiModalClose">&times;</button>
  <h2 id="uiModalTitle">提示</h2>
  <p class="sub" id="uiModalText"></p>
  <div class="ui-modal-actions">
    <button class="btn ghost" type="button" id="uiModalCancel">取消</button>
    <button class="btn" type="button" id="uiModalOk">确定</button>
  </div>
</div></div>
"""

UI_JS = r"""<script>
(function(){
  var stack=document.getElementById('toastStack');
  var modal=document.getElementById('uiModal');
  var titleEl=document.getElementById('uiModalTitle');
  var textEl=document.getElementById('uiModalText');
  var okBtn=document.getElementById('uiModalOk');
  var cancelBtn=document.getElementById('uiModalCancel');
  var closeBtn=document.getElementById('uiModalClose');
  var queue=[], showing=false;
  function pump(){
    if(showing||!queue.length||!modal)return;
    showing=true;
    var job=queue.shift(), opts=job.opts||{};
    titleEl.textContent=opts.title||'提示';
    textEl.textContent=opts.text||'';
    cancelBtn.style.display=opts.cancel?'':'none';
    okBtn.textContent=opts.okText||'确定';
    okBtn.className='btn'+(opts.danger?' danger':'');
    modal.classList.add('on');
    function done(v){
      modal.classList.remove('on');
      okBtn.onclick=null; cancelBtn.onclick=null; closeBtn.onclick=null; modal.onclick=null;
      showing=false; job.resolve(v);
      setTimeout(pump,220);
    }
    okBtn.onclick=function(){done(true)};
    cancelBtn.onclick=function(){done(false)};
    closeBtn.onclick=function(){done(!opts.cancel)};
    modal.onclick=function(e){if(e.target===modal)done(!opts.cancel)};
  }
  function ask(opts){
    return new Promise(function(resolve){ queue.push({opts:opts,resolve:resolve}); pump(); });
  }
  window.PortalUI={
    alert:function(msg,opts){opts=opts||{};return ask({title:opts.title||'提示',text:String(msg==null?'':msg),cancel:false,danger:opts.type==='err',okText:opts.okText||'知道了'});},
    confirm:function(msg,opts){opts=opts||{};return ask({title:opts.title||'确认',text:String(msg==null?'':msg),cancel:true,danger:!!opts.danger,okText:opts.okText||'确定'});},
    toast:function(msg,type,ms){
      if(!stack)return;
      var el=document.createElement('div'); el.className='toast '+(type||'info'); el.textContent=String(msg==null?'':msg);
      stack.appendChild(el);
      var timer=setTimeout(close, ms||3400);
      function close(){ clearTimeout(timer); el.classList.add('out'); setTimeout(function(){ if(el.parentNode)el.parentNode.removeChild(el); },260); }
      el.addEventListener('click',close);
    }
  };
  document.addEventListener('click',function(e){
    var el=e.target.closest('[data-confirm]');
    if(!el||el.tagName==='FORM')return;
    e.preventDefault(); e.stopPropagation();
    PortalUI.confirm(el.getAttribute('data-confirm'),{danger:el.hasAttribute('data-danger')}).then(function(ok){
      if(!ok)return;
      if(el.tagName==='A'){ location.href=el.href; return; }
      if(el.form){ el.form.requestSubmit(el); }
      else if(el.tagName==='BUTTON'&&el.onclick){ el.onclick(); }
    });
  },true);
  document.addEventListener('submit',function(e){
    var f=e.target;
    if(!f||!f.matches('form[data-confirm]')||f.dataset.confirmed)return;
    e.preventDefault();
    PortalUI.confirm(f.getAttribute('data-confirm'),{danger:f.hasAttribute('data-danger')}).then(function(ok){
      if(!ok)return;
      f.dataset.confirmed='1';
      try{ if(f.requestSubmit)f.requestSubmit(e.submitter||undefined); else f.submit(); }
      finally{ setTimeout(function(){ delete f.dataset.confirmed; },1200); }
    });
  });
  document.addEventListener('submit',function(e){
    var f=e.target;
    if(!f)return;
    if(f.matches('form[data-confirm]')&&f.dataset.confirmed!=='1')return;
    var btn=e.submitter;
    if(btn&&!btn.disabled){
      btn.dataset.label=btn.textContent;
      btn.textContent='处理中…';
      btn.disabled=true;
      setTimeout(function(){ if(btn.isConnected){ btn.disabled=false; btn.textContent=btn.dataset.label||btn.textContent; } },10000);
    }
  });
  function pageNotice(){
    var n=document.getElementById('pageNotice');
    if(n&&n.dataset.msg){ PortalUI.toast(n.dataset.msg, n.dataset.type||'info', 4600); }
  }
  if(document.readyState==='loading') document.addEventListener('DOMContentLoaded',pageNotice); else pageNotice();
  document.addEventListener('keydown',function(e){
    if(e.key!=='Escape'||!modal||!modal.classList.contains('on'))return;
    e.preventDefault(); e.stopPropagation();
    (cancelBtn.style.display==='none'?okBtn:cancelBtn).click();
  },true);
  var themeBtn=document.getElementById('themeToggle');
  function applyTheme(t){
    document.documentElement.setAttribute('data-theme',t);
    try{ localStorage.setItem('mu_theme',t); }catch(e){}
    if(themeBtn) themeBtn.textContent = t==='light' ? '☀' : '☾';
  }
  if(themeBtn){
    var cur=document.documentElement.getAttribute('data-theme')||'dark';
    themeBtn.textContent = cur==='light' ? '☀' : '☾';
    themeBtn.addEventListener('click',function(){
      var now=document.documentElement.getAttribute('data-theme')==='light'?'dark':'light';
      applyTheme(now);
    });
  }
  window.addEventListener('beforeunload',function(){ document.body.classList.add('page-leaving'); });
})();
</script>"""

AUTH_MODALS = r"""
<div class="modal-bg" id="loginModal"><div class="modal">
  <button class="close" type="button" data-close>&times;</button>
  <h2>登录</h2><p class="sub">使用邮箱、手机号或用户名称登录</p>
  <label class="field">账号<input id="li-id" autocomplete="username" placeholder="邮箱 / 手机号 / 用户名称"></label>
  <label class="field">密码<input id="li-pw" type="password" autocomplete="current-password"></label>
  <div style="margin-top:20px"><button class="btn" type="button" id="li-go" style="width:100%">登录</button></div>
  __OAUTH_BUTTONS__
</div></div>
<div class="modal-bg" id="regModal"><div class="modal wide">
  <button class="close" type="button" data-close>&times;</button>
  <h2>注册</h2><p class="sub">用邮箱或手机号注册；验证通过后即可登录</p>
  <div class="seg" id="regTabs">
    <button type="button" class="on" data-reg="email">邮箱注册</button>
    <button type="button" data-reg="phone">手机号注册</button>
  </div>
  <div id="regEmail">
    <label class="field">用户名称<input id="rg-name" maxlength="16" placeholder="显示名称"></label>
    <label class="field">邮箱<input id="rg-mail" type="email" placeholder="you@example.com"></label>
    <label class="field">密码<input id="rg-pw" type="password" placeholder="至少 6 位"></label>
    <label class="field" style="margin-top:16px">用户协议</label>
    <div class="rules-box" id="termsBox">加载中…</div>
    <label class="checkline"><input type="checkbox" id="rg-agree"> 我已阅读并同意用户协议与隐私政策</label>
    <div style="margin-top:18px"><button class="btn" type="button" id="rg-go" style="width:100%">提交注册</button></div>
    <p class="small muted" style="margin:12px 0 0" id="rg-hint">未配置邮件服务时，注册申请会转交管理员审核。</p>
  </div>
  <div id="regPhone" hidden>
    <label class="field">用户名称<input id="rp-name" maxlength="16" placeholder="显示名称"></label>
    <label class="field">手机号<input id="rp-phone" inputmode="tel" placeholder="13800138000"></label>
    <label class="field">密码<input id="rp-pw" type="password" placeholder="至少 6 位"></label>
    <label class="checkline" style="margin-top:14px"><input type="checkbox" id="rp-agree"> 我已阅读并同意用户协议与隐私政策</label>
    <div style="margin-top:16px;display:flex;gap:10px;flex-wrap:wrap">
      <button class="btn ghost" type="button" id="rp-send">获取验证码</button>
      <button class="btn" type="button" id="rp-go" disabled>完成注册</button>
    </div>
    <p class="small muted" id="rp-hint" style="margin:12px 0 0">点击「获取验证码」，然后按提示向服务器号码发送短信。</p>
  </div>
  __OAUTH_BUTTONS__
</div></div>
"""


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
            f'<a class="btn ghost oauth-btn" href="/oauth/{key}/start">'
            f'<b class="oauth-ico">{label[:1]}</b><span>{login_label}</span></a>')
    if not buttons:
        return ""
    return ('<div class="oauth-sep"><span>或使用第三方账号</span></div>'
            '<div class="oauth-row">' + "".join(buttons) + "</div>")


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
            rows.append(f'<div class="kv"><span>{label}</span><b>'
                        f'{L.tx(f"已绑定 · {_oname}", "profile.linked", name=_oname)}</b></div>')
        else:
            rows.append(f'<div class="kv"><span>{label}</span>'
                        f'<a class="linklike" href="/oauth/{key}/start">去绑定</a></div>')
    if not rows:
        return ""
    return ('<div class="panel" style="margin-top:18px"><h2>第三方账号</h2>'
            + "".join(rows)
            + '<p class="small muted" style="margin-top:10px">绑定后可以用对应平台一键登录本服务器；'
              '第三方账号首次登录会自动创建关联账号。</p></div>')

AUTH_JS = r"""<script>
(function(){
  function $(s){return document.querySelector(s);}
  function open(id){ var m=$(id); if(m){ m.classList.add('on'); if(id==='#regModal') loadTerms(); } }
  function closeAll(){ document.querySelectorAll('.modal-bg').forEach(function(m){ if(m.id!=='uiModal') m.classList.remove('on'); }); }
  document.querySelectorAll('[data-modal]').forEach(function(b){ b.onclick=function(){ open('#'+b.dataset.modal+'Modal'); }; });
  document.querySelectorAll('[data-close]').forEach(function(b){ b.onclick=closeAll; });
  document.querySelectorAll('.modal-bg').forEach(function(bg){ if(bg.id==='uiModal')return; bg.onclick=function(e){ if(e.target===bg) closeAll(); }; });
  var loadedTerms=false;
  function loadTerms(){
    if(loadedTerms) return; loadedTerms=true;
    fetch('/terms-api',{cache:'no-store'}).then(function(r){return r.json();}).then(function(d){
      var box=$('#termsBox'); if(box) box.innerHTML=d.html||'暂无用户协议';
    }).catch(function(){ var box=$('#termsBox'); if(box) box.textContent='用户协议加载失败'; });
  }
  async function post(url, data){
    var r=await fetch(url,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)});
    var d={}; try{ d=await r.json(); }catch(e){}
    return {ok:r.ok, data:d};
  }
  var li=$('#li-go');
  if(li) li.onclick=async function(){
    var r=await post('/login',{identifier:$('#li-id').value.trim(),password:$('#li-pw').value});
    if(r.ok){ location.reload(); } else { PortalUI.toast((r.data&&r.data.error)||'登录失败','err'); }
  };
  var rg=$('#rg-go');
  if(rg) rg.onclick=async function(){
    if(!$('#rg-agree').checked){ PortalUI.toast('请先阅读并同意用户协议','err'); return; }
    rg.disabled=true; rg.textContent='提交中…';
    var r=await post('/register',{
      username:$('#rg-name').value.trim(), email:$('#rg-mail').value.trim(),
      password:$('#rg-pw').value, agree:true});
    rg.disabled=false; rg.textContent='提交注册';
    if(r.ok){
      if(r.data && r.data.pending){
        PortalUI.alert(r.data.message||'注册申请已提交',{title:'注册已提交'}).then(function(){ closeAll(); });
      } else { location.reload(); }
    } else { PortalUI.toast((r.data&&r.data.error)||'注册失败','err'); }
  };
  document.querySelectorAll('[data-reg]').forEach(function(b){
    b.onclick=function(){
      document.querySelectorAll('[data-reg]').forEach(function(x){ x.classList.remove('on'); });
      b.classList.add('on');
      var phone=b.dataset.reg==='phone';
      var e=$('#regEmail'), p=$('#regPhone');
      if(e) e.hidden=phone;
      if(p) p.hidden=!phone;
      if(phone) loadTerms();
    };
  });
  var smsTimer=null, smsId=0;
  var rpSend=$('#rp-send');
  if(rpSend) rpSend.onclick=async function(){
    var phone=$('#rp-phone').value.trim();
    if(!phone){ PortalUI.toast('请先填写手机号','err'); return; }
    rpSend.disabled=true;
    var r=await post('/sms-api/start',{phone:phone});
    if(!r.ok){ rpSend.disabled=false; PortalUI.toast((r.data&&r.data.error)||'获取验证码失败','err'); return; }
    smsId=r.data.id;
    var qrUrl='/sms-qr?number='+encodeURIComponent(r.data.number)+'&code='+encodeURIComponent(r.data.code);
    $('#rp-hint').innerHTML='<span class="sms-qr"><img alt="扫码发送验证短信" src="'+qrUrl+'"></span>'
      +'扫码自动填好短信，或手动向 <b>'+r.data.number+'</b> 发送短信：<b>'+r.data.code+'</b>（15 分钟内有效），发送后稍等自动验证。';
    smsTimer=setInterval(async function(){
      var s=await fetch('/sms-api/status?id='+smsId,{cache:'no-store'}).then(function(x){return x.json();}).catch(function(){return {};});
      if(s && s.status==='verified'){
        clearInterval(smsTimer); smsTimer=null;
        $('#rp-hint').textContent='手机号已验证，可以完成注册了。';
        $('#rp-go').disabled=false;
      }
    },3000);
  };
  var rpGo=$('#rp-go');
  if(rpGo) rpGo.onclick=async function(){
    if(!$('#rp-agree').checked){ PortalUI.toast('请先阅读并同意用户协议','err'); return; }
    rpGo.disabled=true; rpGo.textContent='提交中…';
    var r=await post('/register',{
      via:'phone', username:$('#rp-name').value.trim(),
      phone:$('#rp-phone').value.trim(), password:$('#rp-pw').value, agree:true});
    rpGo.disabled=false; rpGo.textContent='完成注册';
    if(r.ok){ location.reload(); }
    else { PortalUI.toast((r.data&&r.data.error)||'注册失败','err'); }
  };
  document.addEventListener('keydown',function(e){ if(e.key==='Escape') closeAll(); });
  if(location.hash==='#register') open('#regModal');
  if(location.hash==='#login') open('#loginModal');
})();
</script>"""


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
        return f'<span class="uav" style="width:{size}px;height:{size}px"><img src="/avatar/{escape(name)}" alt=""></span>'
    initial = escape((user or {}).get("username", "?")[:1].upper() or "?")
    return f'<span class="uav" style="width:{size}px;height:{size}px">{initial}</span>'


def _brand_url(cfg, key):
    name = str((cfg or {}).get(key) or "")
    if not name or not C.brand_path(name):
        return ""
    return "/brand/" + quote(name)


def layout(title: str, body: str, cfg: dict, user: dict = None, active: str = "") -> str:
    site = escape(cfg.get("site_title", "个人空间"))
    logo_url = _brand_url(cfg, "site_logo")
    bg_url = _brand_url(cfg, "site_background")
    mark_html = (f'<span class="mark has-logo"><img src="{escape(logo_url)}" alt=""></span>'
                 if logo_url else '<span class="mark">M</span>')
    fav_html = f'<link rel="icon" href="{escape(logo_url)}">' if logo_url else ''
    body_attrs = (f' class="has-site-bg" style="--site-bg-image:url(\'{escape(bg_url)}\')"'
                  if bg_url else '')

    def nav(href, label, key):
        cls = ' class="on"' if active == key else ""
        return f'<a href="{href}"{cls}>{label}</a>'

    theme_btn = ('<button class="theme-toggle" type="button" id="themeToggle" '
                 f'title="{L.tx("切换亮色/暗色", "nav.theme")}">☾</button>')
    lang_toggle = (f'<a class="theme-toggle lang-toggle" href="/lang/{"zh" if L.is_en() else "en"}" '
                   f'title="{L.tx("切换到英文", "nav.lang")}">{"中" if L.is_en() else "EN"}</a>')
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
        badge = (f'<span class="bell-badge">{msg_unread if msg_unread < 100 else "99+"}</span>'
                 if msg_unread else "")
        bell = (f'<a class="bell" href="/inbox" title="{L.tx("消息通知（含私信）", "nav.inbox")}" '
                f'aria-label="{L.tx("消息通知", "nav.inbox")}">'
                '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" '
                'stroke="currentColor" stroke-width="1.8" stroke-linecap="round" '
                'stroke-linejoin="round"><path d="M18 8a6 6 0 0 0-12 0c0 7-3 9-3 9h18s-3-2-3-9"/>'
                '<path d="M13.7 21a2 2 0 0 1-3.4 0"/></svg>'
                f'{badge}</a>')
        right = (
            theme_btn + lang_toggle + bell
            + f'<a class="uchip" href="/settings" title="{L.tx("个人中心", "nav.settings")}">'
              f'{_avatar(user)}<span>{escape(user.get("username",""))}</span></a>'
            + f'<a class="pill" href="/logout">{L.tx("退出", "nav.logout")}</a>'
        )
    else:
        right = (
            '<div class="auth-actions">'
            + theme_btn + lang_toggle +
            f'<button class="pill" type="button" data-modal="login">{L.tx("登录", "nav.login")}</button>'
            f'<button class="btn sm" type="button" data-modal="reg">{L.tx("注册", "nav.register")}</button></div>'
        )
    # 下载中心：站内页面汇总 Android / Windows 客户端
    right += (
        '<a class="pill dl" href="/download" '
        f'title="{L.tx("下载最新版客户端", "nav.app_title")}">'
        '<svg viewBox="0 0 24 24" width="13" height="13" fill="none" stroke="currentColor" '
        'stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M12 4v11"/><path d="m7 10 5 5 5-5"/><path d="M5 20h14"/></svg>'
        f'<span class="dl-label">{L.tx("下载中心", "nav.app")}</span></a>'
    )
    return f"""<!doctype html>
<html lang="{'en' if L.is_en() else 'zh-CN'}"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{escape(title)} · {site}</title><link rel="stylesheet" href="/portal.css">{fav_html}
<script>(function(){{try{{var t=localStorage.getItem('mu_theme');if(!t){{t=window.matchMedia&&window.matchMedia('(prefers-color-scheme: light)').matches?'light':'dark';}}document.documentElement.setAttribute('data-theme',t);}}catch(e){{}}}})();</script>
<script>window.MU_LANG={'"en"' if L.is_en() else '"zh"'};</script>
</head><body{body_attrs}>
<div class="topbar">
  <button class="nav-toggle" type="button" id="navToggle" aria-label="{L.tx("打开导航", "nav.main")}">☰</button>
  <a class="brand" href="/"><span class="wordmark">{site}</span></a>
  <div class="spacer"></div>
  {right}
</div>
<div class="side-nav-bg" id="sideNavBg"></div>
<div class="layout-shell">
<aside class="side-nav" id="sideNav" aria-label="{L.tx("主导航", "nav.main")}">
  <div class="side-nav-head"><span>{L.tx("导航", "nav.main")}</span><button class="side-nav-close" type="button" id="navClose" aria-label="{L.tx("关闭", "nav.close")}">×</button></div>
  <div class="side-nav-links">{nav_items}</div>
</aside>
{body}
</div>
<script>
(function(){{
  var sb=document.getElementById('sideNav'),bg=document.getElementById('sideNavBg'),
      tg=document.getElementById('navToggle'),cl=document.getElementById('navClose');
  if(!sb||!tg) return;
  function open(){{ sb.classList.add('open'); if(bg) bg.classList.add('on'); }}
  function close(){{ sb.classList.remove('open'); if(bg) bg.classList.remove('on'); }}
  tg.addEventListener('click',open);
  if(cl) cl.addEventListener('click',close);
  if(bg) bg.addEventListener('click',close);
  document.addEventListener('keydown',function(e){{ if(e.key==='Escape') close(); }});
  sb.querySelectorAll('a').forEach(function(a){{ a.addEventListener('click',close); }});
}})();
</script>
{UI_MODALS}
{UI_JS}
{AUTH_MODALS.replace("__OAUTH_BUTTONS__", _oauth_buttons(cfg))}
{AUTH_JS}
{LOADING_UI.replace("__MU_ASSETS__", json.dumps(_asset_names()))}
</body></html>"""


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
        return f"""<div class="card disabled"><div class="icon">{icon}</div>
        <h3>{title}</h3><p>{desc}</p>
        <div class="foot"><span class="dot off"></span>未上线</div></div>"""
    access = "公开" if public else "需登录"
    return f"""<a class="card" href="{href}"><div class="icon">{icon}</div>
    <h3>{title}</h3><p>{desc}</p>
    <div class="foot"><span class="dot"></span>{escape(online_hint)} · {access}</div></a>"""


MUSIC_JS = r"""<script>
(function(){
  var audio=document.getElementById('audio'); if(!audio) return;
  var tracks=[], cur=0, ac=null, analyser=null, dataArr=null;
  function $(id){ return document.getElementById(id); }
  function fmt(s){ if(!isFinite(s)||s<0) return '0:00'; s=Math.floor(s);
    return Math.floor(s/60)+':'+('0'+(s%60)).slice(-2); }
  fetch('/music-api/list',{cache:'no-store'}).then(function(r){return r.json();})
    .then(function(d){ tracks=d.tracks||[]; render(); }).catch(function(){ render(); });
  function render(){
    var list=$('trackList'); list.innerHTML='';
    if(!tracks.length){ $('nowTitle').textContent='尚未上传音乐'; $('nowTag').textContent='EMPTY'; return; }
    tracks.forEach(function(t,i){
      var b=document.createElement('button'); b.className='track'; b.type='button';
      var idx=document.createElement('span'); idx.className='idx'; idx.textContent=('0'+(i+1)).slice(-2);
      var tn=document.createElement('span'); tn.className='tn'; tn.textContent=t.name.replace(/\.[^.]+$/,'');
      var tm=document.createElement('span'); tm.className='tm'; tm.textContent=(t.size/1048576).toFixed(1)+' MB';
      b.appendChild(idx); b.appendChild(tn); b.appendChild(tm);
      b.onclick=function(){ load(i,true); };
      list.appendChild(b);
    });
    load(0,false);
  }
  function load(i,autoplay){
    if(!tracks[i]) return; cur=i;
    audio.src=tracks[i].url;
    $('nowTitle').textContent=tracks[i].name.replace(/\.[^.]+$/,'');
    $('nowTag').textContent=(i===0?'NEW':'');
    document.querySelectorAll('.track').forEach(function(r,k){ r.classList.toggle('on',k===i); });
    if(autoplay) play();
  }
  function ensure(){
    if(ac) return;
    var Ctx=window.AudioContext||window.webkitAudioContext; if(!Ctx) return;
    ac=new Ctx(); var src=ac.createMediaElementSource(audio);
    analyser=ac.createAnalyser(); analyser.fftSize=256;
    dataArr=new Uint8Array(analyser.frequencyBinCount);
    src.connect(analyser); analyser.connect(ac.destination); draw();
  }
  function draw(){
    var cv=$('spectrum'); if(!cv) return;
    var g2=cv.getContext('2d'); var w=cv.clientWidth; var h=90;
    if(cv.width!==w){ cv.width=w; cv.height=h; }
    requestAnimationFrame(draw);
    if(!analyser){ g2.clearRect(0,0,w,h); return; }
    analyser.getByteFrequencyData(dataArr);
    g2.clearRect(0,0,w,h);
    var bars=64, step=Math.floor(dataArr.length/bars), bw=w/bars;
    for(var i=0;i<bars;i++){
      var v=dataArr[i*step]/255, bh=Math.max(2,v*h*0.92);
      var g=g2.createLinearGradient(0,h-bh,0,h);
      g.addColorStop(0,'rgba(169,180,255,.95)'); g.addColorStop(1,'rgba(125,140,240,.22)');
      g2.fillStyle=g; g2.fillRect(i*bw+1,h-bh,bw-2,bh);
    }
  }
  function play(){ ensure(); if(ac&&ac.state==='suspended') ac.resume();
    audio.play().catch(function(){}); }
  audio.addEventListener('play',function(){ $('btnPlay').textContent='❚❚'; $('disc').classList.add('spin'); });
  audio.addEventListener('pause',function(){ $('btnPlay').textContent='▶'; $('disc').classList.remove('spin'); });
  audio.addEventListener('timeupdate',function(){
    if(audio.duration){ $('seek').value=String(Math.floor(audio.currentTime/audio.duration*1000)); $('cur').textContent=fmt(audio.currentTime); }
  });
  audio.addEventListener('loadedmetadata',function(){ $('dur').textContent=fmt(audio.duration); });
  audio.addEventListener('ended',function(){ if(tracks.length>1) load((cur+1)%tracks.length,true); });
  $('btnPlay').onclick=function(){ if(audio.paused) play(); else audio.pause(); };
  $('seek').oninput=function(){ if(audio.duration) audio.currentTime=audio.duration*this.value/1000; };
  $('vol').oninput=function(){ audio.volume=this.value/100; };
  audio.volume=0.8; draw();
})();
</script>"""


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
        cards.append(f"""<a class="card" href="/activity/{a['id']}"><div class="icon">{"🚉" if kind == "photo" else "◆"}</div>
    <h3>{escape(a.get('title', '活动'))}</h3><p>{desc}</p>
    <div class="foot"><span class="dot"></span>{L.tx("活动", "home.event")} · {escape(activities_state_text(a))}</div></a>""")
    if activities:
        cards.append(f"""<a class="card" href="/activities"><div class="icon">≡</div>
    <h3>{L.tx("全部活动", "home.all_events")}</h3><p>{L.tx("查看全部进行中与已结束的活动。", "home.all_events_desc")}</p>
    <div class="foot"><span class="dot"></span>{L.tx("活动中心", "home.events_center")}</div></a>""")
    hero_primary = activities[0] if activities else None
    hero_btn = (f'<a class="btn" href="/activity/{hero_primary["id"]}">'
                f'{L.tx("参加{title}", "home.join", title=escape(hero_primary.get("title", "活动")))}</a>'
                if hero_primary else
                f'<a class="btn" href="/social">{L.tx("去动态看看", "home.look")}</a>')
    body = f"""<main class="wrap">
  <section class="hero">
    <h1>{L.tx(f"你好，我是 {owner}", "home.hi", name=owner)}</h1>
    <p>{tagline}</p>
    <div class="hero-actions">
      {hero_btn}
      <a class="btn ghost" href="/social">{L.tx("进入社交动态", "home.enter_social")}</a>
      <a class="btn ghost" href="/chat-room">{L.tx("进入聊天室", "home.enter_chat")}</a>
    </div>
  </section>

  <section class="chapter" id="about">
    <div class="sec-head"><div><span class="sec-kicker">CHAPTER 01</span><h2>{L.tx("关于我", "home.about")}</h2></div><span class="sec-line"></span></div>
    <article class="chapter-body article">{intro_html}</article>
  </section>

  <section class="chapter" id="humanaize">
    <div class="sec-head"><div><span class="sec-kicker">CHAPTER 02</span><h2>{L.tx("关于 Humanaize", "home.about_ai")}</h2></div><span class="sec-line"></span></div>
    <article class="chapter-body article">{humanaize_html}</article>
  </section>

  <section class="music-sec">
    <div class="sec-head"><div><span class="sec-kicker">LATEST RELEASE</span><h2>{L.tx("聆听最新单曲", "home.listen")}</h2></div><span class="sec-line"></span></div>
    <div class="player">
      <div class="disc" id="disc"><div class="disc-core">A</div></div>
      <div class="player-main">
        <div class="now"><span id="nowTitle">加载中…</span><span class="pill" id="nowTag">NEW</span></div>
        <div class="controls">
          <button class="play" type="button" id="btnPlay">▶</button>
          <span class="time" id="cur">0:00</span>
          <input type="range" id="seek" min="0" max="1000" value="0">
          <span class="time" id="dur">0:00</span>
          <input type="range" id="vol" min="0" max="100" value="80" class="vol">
        </div>
        <canvas id="spectrum" height="90"></canvas>
        <div class="tracklist" id="trackList"></div>
      </div>
    </div>
    <audio id="audio" preload="metadata"></audio>
  </section>

  <div class="grid">{''.join(cards)}</div>
  <footer class="site">
    <span>私人服务器 · 本地模型 · 数据留在自己手中</span>
    <span><button class="linklike" type="button" data-modal="serverNotice">{L.tx("服务器公告", "footer.notice")}</button> · <a href="/activities">{L.tx("活动中心", "footer.events")}</a> · <a href="/m">{L.tx("手机版", "footer.mobile")}</a></span>
  </footer>
</main>
<div class="modal-bg" id="serverNoticeModal"><div class="modal wide notice-modal">
  <button class="close" type="button" data-close>&times;</button>
  <div class="sec-kicker">{L.tx("SERVER NOTICE", "notice.kicker")}</div>
  <h2>{L.tx("关于服务器运行时间与电费", "notice.title")}</h2>
  <p>{L.tx("朋友您好：由于我们的经济实力不足以支持服务器 24 小时运行的电费，真的非常抱歉，希望您能够理解。", "notice.p1")}</p>
  <p>{L.tx("从即日起，工作日服务器仅在 08:00–12:00、14:00–18:00 在线，其余时间休眠省电；周末（周六、周日）连续 48 小时运行。给您带来的不便，敬请谅解。", "notice.p2")}</p>
  <p>{L.tx("如果你愿意支持服务器的电费，欢迎赞助我们；哪怕一点点，也会非常感谢。", "notice.p3")}</p>
  <p>MultipleUni 现已推出 <b>Android 手机版</b> 与 <b>Windows 电脑版</b> 客户端，欢迎前往 <a href="/download">下载中心</a> 下载安装。</p>
  <div class="announce-actions">
    <button class="btn" type="button" data-modal="donate" id="noticeDonate">{L.tx("Donate · 赞助服务器", "notice.donate")}</button>
    <button class="btn ghost" type="button" data-close>{L.tx("我知道了", "notice.ok")}</button>
  </div>
  <p class="small muted" style="margin-top:10px">{L.tx("此公告只自动显示一次；之后可以在页脚「服务器公告」重新查看。", "notice.note")}</p>
</div></div>
<div class="modal-bg" id="donateModal"><div class="modal">
  <button class="close" type="button" data-close>&times;</button>
  <h2>支持服务器</h2><p class="sub">感谢你愿意帮我们分担电费。</p>
  <div class="panel" style="margin-top:14px;background:var(--bg-input)">
    <div class="kv"><span>Buy me a coffee</span><b>￥5.00 / 月</b></div>
    <div class="small muted">聊天室专属头衔「咖啡赞助者」</div>
  </div>
  <div class="panel" style="margin-top:10px;background:var(--bg-input)">
    <div class="kv"><span>Buy me a Deepseek Api</span><b>￥10.00 / 月</b></div>
    <div class="small muted">聊天室头衔「星夜赞助者」+ 云盘扩容到 2GB（默认 1GB）</div>
  </div>
  <p class="small muted" style="margin-top:12px">赞助时请在订单备注里填写你的门户用户名；已配置爱发电 API 时会自动发放，也可以联系管理员手动发放。</p>
  <div style="display:flex;gap:10px;margin-top:16px;flex-wrap:wrap">
    <a class="btn" href="https://afdian.com/a/a113nwu" target="_blank" rel="noopener">爱发电赞助</a>
    <a class="btn ghost" href="/chat-room">去聊天室</a>
  </div>
</div></div>
<script>
(function(){{
  var nm=document.getElementById('serverNoticeModal');
  if(!nm)return;
  var key='portal_notice_v1';
  function seen(){{ try{{localStorage.setItem(key,'1')}}catch(e){{}} }}
  nm.querySelectorAll('[data-close]').forEach(function(b){{ b.addEventListener('click',seen); }});
  nm.addEventListener('click',function(e){{ if(e.target===nm)seen(); }});
  var d=document.getElementById('noticeDonate');
  if(d)d.addEventListener('click',function(){{ seen(); nm.classList.remove('on'); }});
  try{{ if(!localStorage.getItem(key)) setTimeout(function(){{ nm.classList.add('on'); }},650); }}catch(e){{}}
}})();
</script>""" + MUSIC_JS
    return layout("首页", body, cfg, user, "home")


SETTINGS_JS = r"""<script>
(function(){
  function post(url, data){
    return fetch(url,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data||{})})
      .then(function(r){ return r.json().then(function(d){ return {ok:r.ok, d:d}; }).catch(function(){ return {ok:r.ok, d:{}}; }); });
  }
  var tabs=document.querySelectorAll('.settings-side button[data-stab]');
  tabs.forEach(function(b){
    b.onclick=function(){
      tabs.forEach(function(x){ x.classList.toggle('on', x===b); });
      document.querySelectorAll('.settings-pane').forEach(function(p){
        p.classList.toggle('on', p.id==='pane-'+b.dataset.stab);
      });
    };
  });
  var avPick=document.getElementById('avPick'), avFile=document.getElementById('avFile');
  if(avPick) avPick.onclick=function(){ if(avFile) avFile.click(); };
  if(avFile) avFile.onchange=function(){
    var f=avFile.files[0]; if(!f) return;
    var r=new FileReader(); r.onload=function(){ if(avPick) avPick.innerHTML='<img src="'+r.result+'" alt="">'; }; r.readAsDataURL(f);
    fetch('/settings/avatar',{method:'POST',headers:{'Content-Type':f.type||'image/png','X-Filename':encodeURIComponent(f.name)},body:f})
      .then(function(x){ if(x.ok) location.reload(); else PortalUI.alert('上传失败',{type:'err'}); });
  };
  var bPick=document.getElementById('bannerPick'), bFile=document.getElementById('bannerFile');
  if(bPick) bPick.onclick=function(){ if(bFile) bFile.click(); };
  if(bFile) bFile.onchange=function(){
    var f=bFile.files[0]; if(!f) return;
    bPick.disabled=true; bPick.textContent='上传中…';
    fetch('/settings/banner',{method:'POST',headers:{'Content-Type':f.type||'image/png','X-Filename':encodeURIComponent(f.name)},body:f})
      .then(function(x){ return x.json().catch(function(){ return {}; }).then(function(d){ return {ok:x.ok,d:d}; }); })
      .then(function(r){
        if(!r.ok){ bPick.disabled=false; bPick.textContent='更换横幅'; PortalUI.alert((r.d&&r.d.error)||'横幅上传失败',{type:'err'}); return; }
        location.reload();
      }).catch(function(){ bPick.disabled=false; bPick.textContent='更换横幅'; PortalUI.alert('横幅上传失败',{type:'err'}); });
  };
  var pwSave=document.getElementById('pwSave');
  if(pwSave) pwSave.onclick=async function(){
    var oldPw=document.getElementById('pwOld').value;
    var newPw=document.getElementById('pwNew').value;
    var cfm=document.getElementById('pwCfm').value;
    if(!oldPw||!newPw){ PortalUI.toast('请填写完整','err'); return; }
    if(newPw!==cfm){ PortalUI.toast('两次输入的新密码不一致','err'); return; }
    pwSave.disabled=true;
    var r=await post('/settings/password',{old_password:oldPw,new_password:newPw,confirm_password:cfm});
    pwSave.disabled=false;
    if(r.ok){
      document.getElementById('pwOld').value='';
      document.getElementById('pwNew').value='';
      document.getElementById('pwCfm').value='';
      PortalUI.toast('密码已更新','ok');
    } else PortalUI.toast((r.d&&r.d.error)||'修改失败','err');
  };
  function collectLayout(listId){
    var out=[];
    var list=document.getElementById(listId); if(!list) return out;
    list.querySelectorAll('.layout-row').forEach(function(row){
      var chk=row.querySelector('.lay-chk');
      if(chk && chk.checked) out.push(row.dataset.id);
    });
    return out;
  }
  document.querySelectorAll('.layout-list').forEach(function(list){
    list.addEventListener('click', function(e){
      var btn=e.target.closest ? e.target.closest('button[data-move]') : null;
      if(!btn) return;
      var row=btn.closest('.layout-row'); if(!row) return;
      if(btn.dataset.move==='up' && row.previousElementSibling){ list.insertBefore(row, row.previousElementSibling); }
      if(btn.dataset.move==='down' && row.nextElementSibling){ list.insertBefore(row.nextElementSibling, row); }
    });
  });
  var laySave=document.getElementById('layoutSave');
  if(laySave) laySave.onclick=async function(){
    var publishEl=document.getElementById('publishDefault');
    var payload={layout:{nav:collectLayout('layoutNavList'), rail:collectLayout('layoutRailList')}, publish_default: !!(publishEl && publishEl.checked)};
    laySave.disabled=true;
    var r=await post('/settings/layout', payload);
    laySave.disabled=false;
    if(r.ok) PortalUI.toast('布局已保存','ok'); else PortalUI.toast((r.d&&r.d.error)||'保存失败','err');
  };
  var layReset=document.getElementById('layoutReset');
  if(layReset) layReset.onclick=function(){
    var navDef=['home','social','blog','mc','activities','chat','federation','ops','cloud'];
    var railDef=['online','topics','server','notices','blog'];
    function apply(listId, order){
      var list=document.getElementById(listId); if(!list) return;
      var rows={}; list.querySelectorAll('.layout-row').forEach(function(r){ rows[r.dataset.id]=r; });
      order.forEach(function(id){ if(rows[id]){ var r=rows[id]; r.querySelector('.lay-chk').checked=true; list.appendChild(r); } });
    }
    apply('layoutNavList', navDef); apply('layoutRailList', railDef);
    PortalUI.toast('已恢复默认顺序，记得点击保存','info');
  };
  var tokCreate=document.getElementById('tokenCreate');
  if(tokCreate) tokCreate.onclick=async function(){
    var nameEl=document.getElementById('tokenName');
    var name=(nameEl.value||'').trim() || 'API Token';
    tokCreate.disabled=true;
    var r=await post('/settings/tokens/create',{name:name});
    tokCreate.disabled=false;
    if(!r.ok){ PortalUI.toast((r.d&&r.d.error)||'创建失败','err'); return; }
    var box=document.getElementById('tokenCreated');
    if(box){ box.hidden=false; box.textContent=r.d.token; }
    if(nameEl) nameEl.value='';
    var list=document.getElementById('tokenList');
    if(list){
      var row=document.createElement('div'); row.className='token-row';
      row.innerHTML='<div style="flex:1"><b></b><div class="small muted">刚刚创建 · 只在上面显示一次</div></div>';
      row.querySelector('b').textContent=r.d.item.name;
      list.insertBefore(row, list.firstChild);
    }
    PortalUI.toast('Token 已创建，请及时复制保存','ok');
  };
  var tokenList=document.getElementById('tokenList');
  if(tokenList) tokenList.addEventListener('click', async function(e){
    var btn=e.target.closest ? e.target.closest('button[data-revoke]') : null;
    if(!btn) return;
    if(!(await PortalUI.confirm('吊销这个 Token？使用它的工具将无法继续访问。',{danger:true}))) return;
    var r=await post('/settings/tokens/revoke',{id:btn.dataset.revoke});
    if(r.ok){ var row=btn.closest('.token-row'); if(row) row.remove(); PortalUI.toast('已吊销','ok'); }
    else PortalUI.toast('操作失败','err');
  });
  var tokCopy=document.getElementById('tokenCopy');
  if(tokCopy) tokCopy.onclick=function(){
    var box=document.getElementById('tokenCreated');
    if(!box || !box.textContent) return;
    if(navigator.clipboard) navigator.clipboard.writeText(box.textContent).then(function(){ PortalUI.toast('已复制 Token','ok'); });
  };
  var blockSave=document.getElementById('blockSave');
  if(blockSave) blockSave.onclick=async function(){
    var ids=[];
    document.querySelectorAll('input[name=blockUser]:checked').forEach(function(x){ ids.push(parseInt(x.value,10)); });
    blockSave.disabled=true;
    var r=await post('/settings/blocked',{blocked:ids});
    blockSave.disabled=false;
    if(r.ok) PortalUI.toast('屏蔽列表已保存','ok'); else PortalUI.toast((r.d&&r.d.error)||'保存失败','err');
  };
  var groupsWrap=document.getElementById('groupsWrap');
  var groupAdd=document.getElementById('groupAdd');
  if(groupAdd) groupAdd.onclick=function(){
    var inp=document.getElementById('newGroupName');
    var name=(inp.value||'').trim(); if(!name){ PortalUI.toast('请输入分组名称','err'); return; }
    var tpl=document.getElementById('groupTemplate');
    var card=tpl.content.firstElementChild.cloneNode(true);
    card.dataset.group=name;
    card.querySelector('.group-name').textContent=name;
    if(groupsWrap) groupsWrap.appendChild(card);
    inp.value='';
  };
  if(groupsWrap) groupsWrap.addEventListener('click', function(e){
    var btn=e.target.closest ? e.target.closest('button[data-del-group]') : null;
    if(!btn) return;
    var card=btn.closest('.group-card'); if(card) card.remove();
  });
  var groupsSave=document.getElementById('groupsSave');
  if(groupsSave) groupsSave.onclick=async function(){
    var out={};
    document.querySelectorAll('#groupsWrap .group-card').forEach(function(card){
      var ids=[];
      card.querySelectorAll('input[type=checkbox]:checked').forEach(function(x){ ids.push(parseInt(x.value,10)); });
      out[card.dataset.group]=ids;
    });
    groupsSave.disabled=true;
    var r=await post('/settings/groups',{groups:out});
    groupsSave.disabled=false;
    if(r.ok) PortalUI.toast('分组已保存','ok'); else PortalUI.toast((r.d&&r.d.error)||'保存失败','err');
  };
  var smsSend=document.getElementById('smsSend');
  if(smsSend) smsSend.onclick=async function(){
    var phone=document.getElementById('smsPhone').value.trim();
    if(!phone){ PortalUI.toast('请先填写手机号','err'); return; }
    smsSend.disabled=true;
    var r=await fetch('/sms-api/start',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({phone:phone})});
    var d={}; try{ d=await r.json(); }catch(e){}
    if(!r.ok){ smsSend.disabled=false; PortalUI.toast(d.error||'获取验证码失败','err'); return; }
    var hint=document.getElementById('smsHint');
    var qr='/sms-qr?number='+encodeURIComponent(d.number)+'&code='+encodeURIComponent(d.code);
    hint.innerHTML='<span class="sms-qr"><img alt="扫码发送验证短信" src="'+qr+'"></span>'
      +'扫码自动填好短信，或手动向 <b>'+d.number+'</b> 发送短信：<b>'+d.code+'</b>';
    var timer=setInterval(async function(){
      var s=await fetch('/sms-api/status?id='+d.id,{cache:'no-store'}).then(function(x){return x.json();}).catch(function(){return {};});
      if(s && s.status==='verified'){ clearInterval(timer); location.reload(); }
    },3000);
  };
})();
</script>"""


def settings_page(cfg: dict, user: dict, notice: str = "", error: str = "",
                  sponsor=None, used: int = 0, quota: int = 0) -> str:
    import users as _U
    uid = user.get("id")
    notice_msg = notice or error
    note = (f'<div id="pageNotice" data-type="{"ok" if notice else "err"}" '
            f'data-msg="{escape(notice_msg)}" hidden></div>' if notice_msg else "")
    admin_extra = '<a class="btn ghost" href="/admin">进入管理界面</a>' if user.get("is_admin") else ""
    ops_link = '<a class="btn ghost" href="/ops">Aize 运维</a>'
    sp = sponsor or _sponsor_brief(user)
    sp_title = sp.get("title") or ("管理员" if user.get("is_admin") else "普通成员")
    if sp.get("permanent"):
        sp_until = "永久"
    elif sp.get("until"):
        try:
            sp_until = time.strftime("%Y-%m-%d", time.localtime(int(sp["until"])))
        except Exception:
            sp_until = "—"
    else:
        sp_until = "—"
    quota_txt = _fmt_size(quota) if quota else L.tx("不限", "settings.unlimited")
    pct = min(100, int(used * 100 / quota)) if quota else 0
    quota_panel = f"""<div class="panel" style="margin-top:18px">
    <h2>赞助与云盘</h2>
    <div class="kv"><span>当前身份</span><b>{escape(sp_title)}</b></div>
    <div class="kv"><span>有效期</span><b>{sp_until}</b></div>
    <div class="kv"><span>云盘空间</span><b>{_fmt_size(used)} / {quota_txt}</b></div>
    {f'<div class="quota-bar"><i style="width:{pct}%"></i></div>' if quota else ''}
    <p class="small muted" style="margin-top:14px">你上传的头像、横幅、动态/博客附件、聊天文件与投稿作品都会保存在自己的云盘空间里，并计入云盘用量。</p>
    <p class="small muted">赞助 ￥5/月：聊天室头衔「咖啡赞助者」；赞助 ￥10/月：头衔「星夜赞助者」并把云盘扩容到 2GB。</p>
    <div style="display:flex;gap:10px;flex-wrap:wrap;margin-top:6px">
      <a class="btn" href="https://afdian.com/a/a113nwu" target="_blank" rel="noopener">去爱发电赞助</a>
      <a class="btn ghost" href="/chat-room">去聊天室</a>
    </div>
  </div>"""
    phone_val = escape(user.get("phone") or "")
    phone_panel = ""
    if user.get("phone_verified"):
        phone_panel = (f'<div class="panel" style="margin-top:18px"><h2>手机号</h2>'
                       f'<div class="kv"><span>已验证</span><b>{phone_val}</b></div></div>')
    elif (cfg.get("sms") or {}).get("enabled", True):
        phone_panel = f"""<div class="panel" style="margin-top:18px"><h2>手机号验证</h2>
    <p class="small muted">向服务器号码发送含验证码的短信即可完成验证；验证后可以用手机号登录。</p>
    <label class="field">手机号<input id="smsPhone" inputmode="tel" value="{phone_val}" placeholder="13800138000"></label>
    <div style="margin-top:12px"><button class="btn ghost" type="button" id="smsSend">获取验证码</button></div>
    <p class="small muted" id="smsHint" style="margin-top:10px"></p></div>"""

    groups = _U.get_groups(uid)
    blocked = _U.get_blocked(uid)
    tokens = _U.list_tokens(uid)
    user_layout = _U.get_layout(uid, cfg.get("layout_defaults"))
    _, all_users = _relation_options(user, cfg)
    is_admin = bool(user.get("is_admin"))
    banner_url = _user_banner_url(user)
    if banner_url:
        banner_inner = (f'<img src="{escape(banner_url)}" alt="">'
                        '<div class="sb-actions"><button class="btn sm" type="button" id="bannerPick">更换横幅</button></div>')
    else:
        banner_inner = ('<div class="sb-empty">添加一张个人横幅，将展示在个人主页与设置页顶部</div>'
                        '<div class="sb-actions"><button class="btn sm" type="button" id="bannerPick">添加横幅</button></div>')
    banner_html = (f'<div class="settings-banner" id="bannerBox">{banner_inner}'
                   f'<div class="sb-av" id="avPick" title="点击更换头像">{_avatar(user, 86)}</div>'
                   '<input type="file" id="bannerFile" accept="image/*" hidden>'
                   '<input type="file" id="avFile" accept="image/*" hidden></div>')

    nav_labels = [("home", "首页"), ("social", "动态"), ("blog", "博客"), ("mc", "MC 服务器"),
                  ("activities", "活动"), ("chat", "聊天室"), ("federation", "联邦"),
                  ("ops", "运维 / 反馈"), ("cloud", "云盘")]
    rail_labels = [("online", "当前在线用户"), ("topics", "主要话题热度"),
                   ("server", "服务器信息"), ("notices", "通知"), ("blog", "当前最火博客")]

    def layout_rows(labels, selected):
        label_map = dict(labels)
        sel = list(selected or [])
        ordered = [(i, label_map[i]) for i in sel if i in label_map]
        ordered += [(i, n) for i, n in labels if i not in sel]
        html = ""
        for lid, lname in ordered:
            chk = " checked" if lid in sel else ""
            html += (f'<div class="layout-row" data-id="{lid}">'
                     f'<input type="checkbox" class="lay-chk"{chk}>'
                     f'<span class="lay-name">{lname}</span>'
                     '<span class="lay-btns"><button class="icon-btn" type="button" data-move="up">↑</button>'
                     '<button class="icon-btn" type="button" data-move="down">↓</button></span></div>')
        return html

    def users_grid(name, selected_ids):
        sel = {int(x) for x in (selected_ids or []) if str(x).isdigit()}
        html = ""
        for u in all_users:
            chk = " checked" if int(u["id"]) in sel else ""
            html += (f'<label><input type="checkbox" name="{name}" value="{u["id"]}"{chk}> '
                     f'{escape(u["username"])}</label>')
        return html or '<p class="small muted">暂无其他用户。</p>'

    groups_html = ""
    for gname, members in groups.items():
        groups_html += f"""<div class="group-card" data-group="{escape(gname)}">
  <div class="scope-row"><b class="group-name">{escape(gname)}</b>
    <button class="btn ghost sm" type="button" data-del-group="1" style="margin-left:auto">删除分组</button></div>
  <div class="pick-grid">{users_grid("grp_member", members)}</div>
</div>"""

    token_rows = ""
    for t in tokens:
        created = time.strftime("%Y-%m-%d", time.localtime(t["created"])) if t["created"] else "—"
        used_txt = (time.strftime("%Y-%m-%d %H:%M", time.localtime(t["last_used"]))
                    if t["last_used"] else "从未使用")
        token_rows += (f'<div class="token-row"><div style="flex:1"><b>{escape(t["name"])}</b>'
                       f'<div class="small muted">创建 {created} · 最近使用 {used_txt}</div></div>'
                       f'<button class="btn ghost sm" type="button" data-revoke="{escape(t["id"])}">吊销</button></div>')
    if not token_rows:
        token_rows = '<p class="small muted">还没有 Token。</p>'
    base = str((cfg.get("federation") or {}).get("public_url") or "").rstrip("/")
    mcp_url = (base + "/mcp") if base else "/mcp"
    docs_url = (base + "/api/docs") if base else "/api/docs"

    body = f"""<main class="wrap">
  <section class="hero" style="padding-bottom:14px"><div class="sec-kicker">SETTINGS</div>
    <h1>设置</h1><p>账号、个性化布局、AI / MCP 接入与屏蔽管理都集中在这里。</p></section>
  {note if (notice or error) else ""}
  <div class="settings-layout">
    <aside class="settings-side">
      <button type="button" class="on" data-stab="account"><span class="ss-ico">◉</span>账号设置</button>
      <button type="button" data-stab="personal"><span class="ss-ico">✦</span>个性化</button>
      <button type="button" data-stab="ai"><span class="ss-ico">⚡</span>AI 与 MCP</button>
      <button type="button" data-stab="privacy"><span class="ss-ico">⛨</span>隐私与屏蔽</button>
    </aside>
    <div class="settings-main">
      <section class="settings-pane on" id="pane-account">
        {banner_html}
        <div style="height:28px"></div>
        <div class="settings-sec">
          <h3>个人资料</h3><p class="sub">点击上方头像可更换头像，点击「添加/更换横幅」设置个人主页横幅。</p>
          <form method="post" action="/settings">
            <div class="form-grid2">
              <label class="field">用户名称<input name="username" maxlength="16" value="{escape(user.get('username',''))}" required></label>
              <label class="field">位置<input name="location" maxlength="60" value="{escape(user.get('location',''))}" placeholder="例如：广东 · 深圳"></label>
              <label class="field">生日<input name="birthday" type="date" value="{escape(user.get('birthday',''))}"></label>
              <label class="field">我的爱好<input name="hobbies" maxlength="160" value="{escape(user.get('hobbies',''))}" placeholder="例如：铁路摄影、独立音乐、开源编程"></label>
            </div>
            <label class="field">个人简介<textarea name="signature" maxlength="120" style="min-height:96px">{escape(user.get('signature',''))}</textarea></label>
            <p class="small muted" style="margin-top:6px">Aize 会参考大家的爱好，选择更合适的内容分享；留空时她会从你的动态与博客里自己学。</p>
            <div class="kv" style="margin-top:14px"><span>账号</span><span>{escape(user.get('email') or user.get('phone') or '管理员')}</span></div>
            <div style="margin-top:18px;display:flex;gap:10px;flex-wrap:wrap">
              <button class="btn" type="submit">保存资料</button>{admin_extra}{ops_link}
            </div>
          </form>
        </div>
        <div class="settings-sec">
          <h3>修改密码</h3><p class="sub">建议定期更换密码，至少 6 位。</p>
          <div class="form-grid2">
            <label class="field">当前密码<input id="pwOld" type="password" autocomplete="current-password"></label>
            <label class="field">新密码<input id="pwNew" type="password" autocomplete="new-password"></label>
            <label class="field">确认新密码<input id="pwCfm" type="password" autocomplete="new-password"></label>
          </div>
          <div style="margin-top:14px"><button class="btn ghost" type="button" id="pwSave">更新密码</button></div>
        </div>
        {quota_panel}
        {phone_panel}
        {_oauth_bind_rows(cfg, user)}
      </section>

      <section class="settings-pane" id="pane-personal">
        <div class="settings-sec">
          <h3>界面个性化布局</h3>
          <p class="sub">默认布局由服务器管理员分发；这里的修改只影响你自己的界面。勾选需要显示的组件，并用 ↑ ↓ 调整顺序。</p>
          <div class="small muted">左侧导航组件</div>
          <div class="layout-list" id="layoutNavList">{layout_rows(nav_labels, user_layout.get("nav"))}</div>
          <div class="small muted" style="margin-top:14px">首页右侧组件</div>
          <div class="layout-list" id="layoutRailList">{layout_rows(rail_labels, user_layout.get("rail"))}</div>
          <div style="margin-top:16px;display:flex;gap:10px;flex-wrap:wrap;align-items:center">
            <button class="btn" type="button" id="layoutSave">保存布局</button>
            <button class="btn ghost" type="button" id="layoutReset">恢复默认顺序</button>
            {f'<label class="small" style="display:flex;align-items:center;gap:6px"><input type="checkbox" id="publishDefault" style="width:auto"> 同时保存为全站默认（管理员分发）</label>' if is_admin else ''}
          </div>
        </div>
      </section>

      <section class="settings-pane" id="pane-ai">
        <div class="settings-sec">
          <h3>API Token</h3>
          <p class="sub">Token 可用于第三方 AI 工具、自动化脚本与外部前端调用本站 API，请妥善保管。</p>
          <div class="token-create-row">
            <input id="tokenName" maxlength="40" placeholder="Token 名称，例如：我的 MCP 客户端" style="max-width:300px">
            <button class="btn" type="button" id="tokenCreate">创建 Token</button>
          </div>
          <div class="token-created" id="tokenCreated" hidden></div>
          <div style="margin-top:6px"><button class="btn ghost sm" type="button" id="tokenCopy">复制刚创建的 Token</button></div>
          <div class="small muted" style="margin-top:14px">已创建的 Token</div>
          <div id="tokenList">{token_rows}</div>
          <p class="small muted" style="margin-top:10px">使用方式：在请求头加入 <code>Authorization: Bearer &lt;Token&gt;</code>；外部前端 API 说明见 <a href="{escape(docs_url)}">{escape(docs_url)}</a>。</p>
        </div>
        <div class="settings-sec">
          <h3>接入 MCP 服务</h3>
          <p class="sub">本站提供 HTTP MCP（Model Context Protocol）端点，使用上面的 Token 认证即可让支持 MCP 的 AI 客户端读取社区内容或发布动态。</p>
          <div class="kv"><span>MCP 端点</span><code>{escape(mcp_url)}</code></div>
          <div class="kv"><span>认证方式</span><code>Authorization: Bearer &lt;Token&gt;</code></div>
          <div class="kv"><span>可用工具</span><span>home_sidebar · social_feed · create_post · list_blogs · get_blog · list_activities</span></div>
          <div class="mcp-code">POST {escape(mcp_url)}
Content-Type: application/json
Authorization: Bearer &lt;你的 Token&gt;

{{"jsonrpc":"2.0","id":1,"method":"tools/list"}}</div>
        </div>
      </section>

      <section class="settings-pane" id="pane-privacy">
        <div class="settings-sec">
          <h3>全局屏蔽用户</h3>
          <p class="sub">屏蔽后，你们彼此看不到对方的动态与博客（管理员除外）；在博客编辑页中还可以为单篇文章设置「本篇屏蔽」。</p>
          <div class="pick-grid">{users_grid("blockUser", blocked)}</div>
          <div style="margin-top:12px"><button class="btn" type="button" id="blockSave">保存屏蔽列表</button></div>
        </div>
        <div class="settings-sec">
          <h3>用户分组</h3>
          <p class="sub">把用户放入分组，发布动态或博客时可以选择「仅指定分组可见」。分组只属于你自己。</p>
          <div id="groupsWrap">{groups_html}</div>
          <div class="scope-row" style="margin-top:12px">
            <input id="newGroupName" maxlength="40" placeholder="新分组名称" style="max-width:220px">
            <button class="btn ghost sm" type="button" id="groupAdd">新建分组</button>
          </div>
          <div style="margin-top:12px"><button class="btn" type="button" id="groupsSave">保存分组</button></div>
          <template id="groupTemplate"><div class="group-card" data-group="">
            <div class="scope-row"><b class="group-name"></b>
              <button class="btn ghost sm" type="button" data-del-group="1" style="margin-left:auto">删除分组</button></div>
            <div class="pick-grid">{users_grid("grp_member", [])}</div>
          </div></template>
        </div>
      </section>
    </div>
  </div>
</main>{SETTINGS_JS}"""
    return layout("设置", body, cfg, user, "")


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
        cards.append(f"""<a class="work" href="{escape(w['url'])}" target="_blank">
  <img src="{escape(w['url'])}" alt="">
  <div class="cap"><b>{escape(w['title'])}</b><span>{w['count']} 票</span></div></a>""")
    if not cards:
        cards.append('<div class="panel muted">还没有上传作品。</div>')
    blog_posts = blog_posts or []
    social_posts = social_posts or []
    blog_cards = []
    for p in blog_posts:
        cover = escape(p.get("cover") or "")
        cover_html = (f'<div class="blog-cover"><img src="{cover}" alt="" loading="lazy"></div>'
                      if cover else '<div class="blog-cover blog-cover-empty">M</div>')
        blog_cards.append(f"""<a class="blog-card" href="/blog/{p.get('id')}">
  {cover_html}
  <div class="blog-card-body"><h3>{escape(p.get('title', ''))}</h3>
  <p>{escape(p.get('excerpt', ''))}</p>
  <span class="small muted">{_rel_time(p.get('created'))} · {L.tx(f"{p.get('views', 0)} 次阅读", "profile.views", n=p.get('views', 0))}</span></div></a>""")
    blog_html = ('<div class="blog-grid">' + ''.join(blog_cards) + '</div>') if blog_cards \
        else '<div class="panel muted">还没有发布博客。</div>'
    social_html = ''.join(_post_html(p, viewer) for p in social_posts) if social_posts \
        else '<div class="panel muted">还没有发布动态。</div>'
    self_link = ('<a class="btn ghost" href="/settings">编辑我的资料</a>' if viewer and viewer.get("id") == rec.get("id")
                 else "")
    follow_btn = ""
    if rec.get("id") is not None and (not viewer or viewer.get("id") != rec.get("id")):
        if viewer:
            on = " on" if is_following else ""
            follow_btn = (f'<button class="follow-btn{on}" type="button" data-follow="{rec.get("id")}" '
                          f'data-on="{1 if is_following else 0}">'
                          f'{"已关注" if is_following else "关注"}</button>'
                          f'<a class="follow-btn" href="/dm/{rec.get("id")}">私信</a>')
        else:
            follow_btn = f'<a class="follow-btn" href="/login?next=/user/{rec.get("id")}">登录后关注</a>'
    social_counts = social_counts or {}
    banner_url = _user_banner_url(rec)
    banner_html = (f'<div class="profile-banner"><img src="{escape(banner_url)}" alt=""></div>'
                   if banner_url else "")
    body = f"""<main class="wrap">
  {banner_html}
  <section class="panel" style="margin-top:20px">
    <div class="profile-head">
      {_avatar(rec, 96)}
      <div>
        <div class="profile-name">{name}<span class="pill">{role}</span></div>
        <div class="profile-sig">{sig}</div>
        <div class="profile-meta">
          <div class="kv"><span>加入时间</span><b>{joined or '—'}</b></div>
          <div class="kv"><span>动态</span><b>{social_counts.get('posts', 0)}</b></div>
          <div class="kv"><span>博客</span><b>{len(blog_posts)}</b></div>
          <div class="kv"><span>关注</span><b>{following_n}</b></div>
          <div class="kv"><span>粉丝</span><b>{followers}</b></div>
          <div class="kv"><span>获赞</span><b>{social_counts.get('likes', 0)}</b></div>
          <div class="kv"><span>上传作品</span><b>{len(works)}</b></div>
          <div class="kv"><span>获得票数</span><b>{total_votes}</b></div>
        </div>
      </div>
      <div class="spacer"></div>
      <div style="display:flex;gap:10px;flex-wrap:wrap">{follow_btn}{self_link}</div>
    </div>
  </section>
  <section class="chapter">
    <div class="sec-head"><div><span class="sec-kicker">WORKS</span><h2>TA 的作品</h2></div><span class="sec-line"></span></div>
    <div class="works-grid">{''.join(cards)}</div>
  </section>
  <section class="chapter">
    <div class="sec-head"><div><span class="sec-kicker">BLOG</span><h2>TA 的博客</h2></div><span class="sec-line"></span></div>
    {blog_html}
  </section>
  <section class="chapter">
    <div class="sec-head"><div><span class="sec-kicker">SOCIAL</span><h2>TA 的动态</h2></div><span class="sec-line"></span></div>
    <div class="profile-social">{social_html}</div>
  </section>
  <footer class="site"><span>个人主页</span><span><a href="/blog">博客</a> · <a href="/social">社交动态</a> · <a href="/activities">活动中心</a> · <a href="/chat-room">聊天室</a></span></footer>
</main>{SOCIAL_JS}"""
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
        rank = f'<span class="rank">#{i}</span>' if i <= 3 else ""
        del_btn = (f'<button class="danger-link" type="button" data-del="{e["id"]}">删除作品</button>'
                   if mine else "")
        author_av = _avatar({"avatar": e.get("avatar", ""), "username": e.get("username", "")}, 20)
        if e.get("uid") is not None:
            author = (f'<a href="/user/{e["uid"]}">{author_av}<span>{escape(e["username"])}</span></a>')
        else:
            author = f'<span class="author">{author_av}<span>{escape(e["username"])}</span></span>'
        cards.append(f"""<div class="entry">
  <div class="ph">{rank}<a href="{escape(e['url'])}" target="_blank"><img src="{escape(e['url'])}" alt=""></a></div>
  <div class="info">
    <div class="ti">{escape(e['title'])}</div>
    <div class="au"><span class="author">by {author}{' · AI' if e.get('is_ai') else ''}</span></div>
    <div class="bar"><button class="vote-btn{voted}" type="button" data-id="{e['id']}"{dis}>{btn_text}</button>
      <span class="vcount">{e['count']} 票</span></div>
    {del_btn}
  </div>
</div>""")
    if not cards:
        cards.append('<div class="panel muted">还没有人投稿，成为第一个吧。</div>')
    upload = ""
    if user and started and not ended:
        upload = """<div class="upload-panel">
  <input type="file" id="cFile" accept="image/*">
  <input type="text" id="cTitle" maxlength="60" placeholder="作品标题（选填）">
  <button class="btn" type="button" id="cGo">上传作品</button>
</div>"""
    elif not started:
        _st = escape(start_time.replace("T", " "))
        upload = (f'<div class="upload-panel muted">{L.tx(f"活动将于 {_st} 开始，届时可投稿与投票。", "activity.will_start", time=_st)}</div>')
    elif ended:
        upload = '<div class="upload-panel muted">活动已结束，感谢参与。</div>'
    else:
        upload = '<div class="upload-panel muted">登录后即可投稿；所有人（含未登录访客）都可以投票。</div>'
    winner_html = ""
    if winner_info:
        winner_html = f"""<div class="winner"><img src="{escape(winner_info['url'])}" alt="">
        <div><div class="sec-kicker">WINNER</div>
        <div style="font-size:18px;font-weight:700;margin:4px 0">{escape(winner_info['title'])}</div>
        <div class="muted small">by {escape(winner_info['username'])} · {winner_info['count']} 票</div></div></div>"""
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
                my_note = (f'<span class="pill ok">{L.tx(f"你已投票：{_et}", "contest.voted", title=_et)}</span>')
    body = f"""<main class="wrap">
  <section class="hero" style="padding-bottom:12px">
    <div class="sec-kicker">RAILWAY PHOTO CONTEST</div>
    <h1>{escape(title)}</h1>
    <p>{escape(subtitle)}</p>
    <div class="contest-host">主办方：<b>@陆行中国</b> <b>@上局铁路迷Tong</b> <b>@沈局CRH380BG—5555</b> <b>@爱喝奶茶的一列CR400BF—Z</b></div>
    <div style="display:flex;gap:10px;align-items:center;margin-top:16px;flex-wrap:wrap">
      <span class="pill {cls}">{state}</span>
      <span class="pill">{L.tx('开始', 'contest.start')}：{escape(start_time.replace('T',' ') if start_time else L.tx('立即', 'time.now'))}</span>
      <span class="pill">{L.tx('截止', 'contest.deadline')}：{escape((deadline.replace('T',' ') if deadline else L.tx('未设置', 'common.unset')))}</span>
      <span class="countdown" id="cd" data-start="{escape(start_time)}" data-deadline="{escape(deadline)}"></span>
      {my_note}
      <button class="pill" type="button" id="rulesBtn">查看规则</button>
    </div>
    {winner_html}
    {upload}
  </section>
  <div class="contest-toolbar">
    <div class="layout-toggle" id="layoutToggle">
      <button type="button" data-layout="grid" class="on">平铺多列</button>
      <button type="button" data-layout="list">单列大图</button>
    </div>
    <span class="small muted">共 {len(entries)} 件作品</span>
  </div>
  <div class="contest-grid" id="contestGrid">{''.join(cards)}</div>
  <footer class="site"><span>每人一票，可改投 · 截止后公布冠军</span><span><a href="/">返回首页</a></span></footer>
</main>
<div class="modal-bg" id="rulesModal"><div class="modal wide">
  <button class="close" type="button" data-close>&times;</button>
  <h2>活动规则</h2><div class="rules-box" style="max-height:60vh">{rules_html}</div>
</div></div>
<script>
(function(){{
  var ENDED={str(ended).lower()}, STARTED={str(started).lower()}, AID={int(aid)};
  document.querySelectorAll('.vote-btn').forEach(function(b){{
    b.onclick=async function(){{
      if(ENDED||!STARTED) return;
      var r=await fetch('/contest-api/vote',{{method:'POST',headers:{{'Content-Type':'application/json'}},body:JSON.stringify({{id:parseInt(b.dataset.id)}})}});
      if(r.ok) location.reload();
      else {{ var t=await r.text(); PortalUI.alert('投票失败：'+t.slice(0,120),{{type:'err'}}); }}
    }};
  }});
  document.querySelectorAll('[data-del]').forEach(function(b){{
    b.onclick=async function(){{
      if(!(await PortalUI.confirm('确定删除这张作品？',{{danger:true}}))) return;
      var r=await fetch('/contest-api/delete',{{method:'POST',headers:{{'Content-Type':'application/json'}},body:JSON.stringify({{id:parseInt(b.dataset.del)}})}});
      if(r.ok) location.reload(); else PortalUI.alert('删除失败',{{type:'err'}});
    }};
  }});
  var cg=document.getElementById('cGo');
  if(cg) cg.onclick=async function(){{
    var f=document.getElementById('cFile').files[0];
    if(!f){{ PortalUI.alert('请选择图片'); return; }}
    cg.disabled=true; cg.textContent='上传中…';
    var r=await fetch('/contest-api/upload?aid='+AID+'&title='+encodeURIComponent(document.getElementById('cTitle').value||''),
      {{method:'POST',headers:{{'Content-Type':f.type||'image/jpeg','X-Filename':encodeURIComponent(f.name)}},body:f}});
    if(r.ok) location.reload(); else {{ PortalUI.alert('上传失败：'+(await r.text()).slice(0,120),{{type:'err'}}); cg.disabled=false; cg.textContent='上传作品'; }}
  }};
  var rb=document.getElementById('rulesBtn');
  if(rb) rb.onclick=function(){{ document.getElementById('rulesModal').classList.add('on'); }};
  var grid=document.getElementById('contestGrid'), lt=document.getElementById('layoutToggle');
  if(grid&&lt){{
    var saved=localStorage.getItem('contest_layout')||'grid';
    function applyLayout(v){{
      grid.classList.toggle('list', v==='list');
      lt.querySelectorAll('button').forEach(function(b){{ b.classList.toggle('on', b.dataset.layout===v); }});
    }}
    applyLayout(saved);
    lt.querySelectorAll('button').forEach(function(b){{
      b.onclick=function(){{ var v=b.dataset.layout; localStorage.setItem('contest_layout',v); applyLayout(v); }};
    }});
  }}
  document.querySelectorAll('[data-close]').forEach(function(b){{ b.onclick=function(){{ document.querySelectorAll('.modal-bg').forEach(function(m){{m.classList.remove('on')}}); }}; }});
  document.querySelectorAll('.modal-bg').forEach(function(bg){{ bg.onclick=function(e){{ if(e.target===bg) bg.classList.remove('on'); }}; }});
  var cd=document.getElementById('cd');
  if(cd){{
    var start=cd.dataset.start?new Date(cd.dataset.start).getTime():0;
    var end=cd.dataset.deadline?new Date(cd.dataset.deadline).getTime():0;
    function fmt(ms){{
      var s=Math.floor(ms/1000), days=Math.floor(s/86400), h=Math.floor(s%86400/3600), m=Math.floor(s%3600/60);
      return days+'天 '+h+'时 '+m+'分';
    }}
    function tick(){{
      var now=Date.now();
      if(start&&now<start){{ cd.textContent='距开始 '+fmt(start-now); setTimeout(tick,30000); return; }}
      if(end){{
        var d=end-now;
        if(d<=0){{ cd.textContent='已截止'; return; }}
        cd.textContent='剩余 '+fmt(d); setTimeout(tick,30000); return;
      }}
      cd.textContent='';
    }} tick();
  }}
}})();
</script>"""
    if mobile:
        return mobile_layout(title, body, cfg, user, "activity")
    return layout(title, body, cfg, user, active)


CHAT_JS = r"""<script>
const ME = __ME__;
let lastId = 0;
const currentName = ME.name, isAdmin = ME.is_admin;
const $ = s => document.querySelector(s);
const msgs = $('#msgs'), input = $('#input');
/* @ 提及：成员列表来自服务器，输入 @ 弹出候选 */
const mentionPop = $('#mentionPop');
let members = [{name:'Aize'}];
const mention = {open:false, items:[], idx:0};
fetch('/chat-api/members',{cache:'no-store'}).then(r=>r.ok?r.json():null).then(d=>{
  if(!d || !Array.isArray(d.members)) return;
  const seen = new Set();
  d.members.forEach(m=>{
    const n = m && m.name ? String(m.name) : '';
    if(!n || seen.has(n.toLowerCase())) return;
    seen.add(n.toLowerCase());
    if(n.toLowerCase()==='aize'){ members[0]=m; return; }
    members.push(m);
  });
}).catch(()=>{});
function mentionQuery(){
  const pos = input.selectionStart || 0;
  const m = input.value.slice(0,pos).match(/(^|[\s\n])@([^\s@]*)$/);
  return m ? {q:m[2], start:pos-m[2].length-1} : null;
}
function closeMention(){ mention.open=false; mentionPop.classList.remove('on'); mentionPop.innerHTML=''; }
function renderMention(){
  const q = mentionQuery();
  if(!q){ closeMention(); return; }
  const ql = q.q.toLowerCase();
  const list = members.filter(m=>m.name && (!ql || String(m.name).toLowerCase().includes(ql))).slice(0,8);
  if(!list.length){ closeMention(); return; }
  mention.open = true; mention.items = list; mention.idx = 0;
  mentionPop.innerHTML = '';
  list.forEach((m,i)=>{
    const b = document.createElement('button'); b.type='button';
    b.className = 'mention-item' + (i===0 ? ' on' : '');
    if(m.avatar){ const im=document.createElement('img'); im.src='/avatar/'+m.avatar; im.alt=''; b.appendChild(im); }
    else { const s=document.createElement('span'); s.className='mention-av'; s.textContent=String(m.name||'?').slice(0,1).toUpperCase(); b.appendChild(s); }
    const t = document.createElement('span'); t.textContent='@'+m.name; b.appendChild(t);
    b.onmousedown = ev=>{ ev.preventDefault(); pickMention(m); };
    mentionPop.appendChild(b);
  });
  mentionPop.classList.add('on');
}
function moveMention(d){
  if(!mention.open || !mention.items.length) return;
  mention.idx = (mention.idx + d + mention.items.length) % mention.items.length;
  mentionPop.querySelectorAll('.mention-item').forEach((el,i)=>el.classList.toggle('on', i===mention.idx));
  const cur = mentionPop.querySelectorAll('.mention-item')[mention.idx];
  if(cur) cur.scrollIntoView({block:'nearest'});
}
function pickMention(m){
  if(!mention.open || !m) return;
  const pos = input.selectionStart || input.value.length;
  const q = input.value.slice(0,pos).match(/(^|[\s\n])@([^\s@]*)$/);
  if(!q){ closeMention(); return; }
  const start = pos - q[2].length - 1;
  const insert = '@' + m.name + ' ';
  input.value = input.value.slice(0,start) + insert + input.value.slice(pos);
  const caret = start + insert.length;
  input.focus(); input.setSelectionRange(caret,caret);
  input.style.height='auto'; input.style.height=Math.min(input.scrollHeight,120)+'px';
  closeMention();
}
function fmtTime(ts){
  const d = new Date(ts*1000), p = n => String(n).padStart(2,'0');
  const today = new Date();
  const same = d.toDateString() === today.toDateString();
  return (same ? '' : (d.getMonth()+1)+'/'+d.getDate()+' ') + p(d.getHours())+':'+p(d.getMinutes());
}
function badge(m){
  var h='';
  if(m.role==='admin') h+='<span class="badge admin">管理员</span>';
  else if(m.role==='ai'){
    if(m.admin) h+='<span class="badge admin">管理员</span>';
    h+='<span class="badge ai">AI</span>';
  }
  if(m.title) h+='<span class="badge sponsor">'+escapeHtml(m.title)+'</span>';
  if(m.remote) h+='<span class="badge fed">联邦 · '+escapeHtml(m.origin_name||'远端')+'</span>';
  return h;
}
function nearBottom(){ return msgs.scrollHeight - msgs.scrollTop - msgs.clientHeight < 90; }
function escapeHtml(s){ const d=document.createElement('div'); d.textContent=s||''; return d.innerHTML; }
function addMsg(m){
  if(document.getElementById('m'+m.id)) return;
  const mine = m.name === currentName && m.role !== 'ai';
  const div = document.createElement('div');
  div.className = 'msg ' + m.role + (mine ? ' me' : '');
  div.id = 'm'+m.id;
  const initial = (m.name||'?').slice(0,1).toUpperCase();
  const body = document.createElement('div'); body.className='msg-body';
  const meta = document.createElement('div'); meta.className='meta';
  meta.innerHTML = '<span>'+badge(m)+' '+escapeHtml(m.name)+'</span><span>'+fmtTime(m.ts)+'</span>';
  if(isAdmin){
    const b=document.createElement('button'); b.className='del'; b.textContent='删除';
    b.onclick=async()=>{ if(!(await PortalUI.confirm('删除这条消息？',{danger:true})))return;
      await fetch('/chat-api/delete',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({id:m.id})});
      div.remove(); };
    meta.appendChild(b);
  }
  body.appendChild(meta);
  const bubble = document.createElement('div'); bubble.className='bubble';
  if(m.text){ const t=document.createElement('div'); t.textContent=m.text; bubble.appendChild(t); }
  if(m.file){
    if(m.type==='image'){
      const a=document.createElement('a'); a.href=m.file.url; a.target='_blank';
      const img=document.createElement('img'); img.src=m.file.url; img.alt=m.file.name; a.appendChild(img); bubble.appendChild(a);
    } else {
      const a=document.createElement('a'); a.className='file-card'; a.href=m.file.url; a.download=m.file.name;
      a.textContent='📎 '+m.file.name+' · '+Math.round((m.file.size||0)/1024)+' KB'; bubble.appendChild(a);
    }
  }
  body.appendChild(bubble); div.appendChild(body);
  const av=document.createElement(m.uid!==null && m.uid!==undefined ? 'a' : 'div');
  av.className='avatar';
  if(m.uid!==null && m.uid!==undefined) av.href='/user/'+m.uid;
  if(m.avatar){ const ai=document.createElement('img'); ai.src='/avatar/'+m.avatar; ai.alt=m.name; av.appendChild(ai); }
  else av.textContent=initial;
  div.insertBefore(av, body);
  const stick = nearBottom();
  msgs.appendChild(div);
  if(stick) msgs.scrollTop = msgs.scrollHeight;
}
let aiWaitFrom = null;
function waitAI(){ aiWaitFrom = lastId; $('#typing').classList.add('on'); }
async function poll(){
  try {
    const r = await fetch('/chat-api/messages?since='+lastId, {cache:'no-store'});
    if(!r.ok) return;
    const data = await r.json();
    let gotAI = false;
    (data.messages||[]).forEach(m=>{ addMsg(m); if(m.id>lastId) lastId=m.id; if(m.role==='ai') gotAI=true; });
    if(gotAI && aiWaitFrom!==null){ $('#typing').classList.remove('on'); aiWaitFrom=null; }
  } catch(e) {}
}
async function sendText(){
  const text = input.value.trim(); if(!text) return;
  closeMention();
  input.value=''; input.style.height='auto';
  if(/aize|艾泽|爱泽|@ai/i.test(text)) waitAI();
  await fetch('/chat-api/send', {method:'POST',headers:{'Content-Type':'application/json'},
    body: JSON.stringify({text:text})});
  poll();
}
async function upload(files){
  for(const f of files){
    const isImg = f.type.startsWith('image/');
    try{
      const r = await fetch('/chat-api/upload', {method:'POST',
        headers:{'Content-Type':f.type||'application/octet-stream','X-Filename':encodeURIComponent(f.name)},
        body:f});
      if(!r.ok){ PortalUI.alert('上传失败：'+(await r.text()).slice(0,120),{type:'err'}); continue; }
      const meta = await r.json();
      await fetch('/chat-api/send', {method:'POST',headers:{'Content-Type':'application/json'},
        body: JSON.stringify({text:'', type: isImg?'image':'file', file:meta})});
    }catch(e){ PortalUI.alert('上传失败',{type:'err'}); }
  }
  poll();
}
$('#btnSend').onclick = sendText;
const ba = document.getElementById('btnAize');
if(ba) ba.onclick = async ()=>{
  waitAI();
  const r = await fetch('/chat-api/ai', {method:'POST'});
  let d = {}; try{ d = await r.json(); }catch(e){}
  if(!r.ok || d.ok === false){ $('#typing').classList.remove('on'); aiWaitFrom = null; }
};
input.addEventListener('keydown', e=>{
  if(mention.open){
    if(e.key==='ArrowDown'){ e.preventDefault(); moveMention(1); return; }
    if(e.key==='ArrowUp'){ e.preventDefault(); moveMention(-1); return; }
    if(e.key==='Enter' || e.key==='Tab'){ e.preventDefault(); pickMention(mention.items[mention.idx]); return; }
    if(e.key==='Escape'){ e.preventDefault(); closeMention(); return; }
  }
  if(e.key==='Enter' && !e.shiftKey){ e.preventDefault(); sendText(); }
});
input.addEventListener('input', ()=>{ input.style.height='auto'; input.style.height=Math.min(input.scrollHeight,120)+'px'; renderMention(); });
document.addEventListener('click', e=>{ if(mention.open && !mentionPop.contains(e.target) && e.target!==input) closeMention(); });
$('#btnEmoji').onclick = ()=> $('#emojiBar').classList.toggle('on');
$('#emojiBar').onclick = e=>{ if(e.target.dataset.e){ input.value += e.target.dataset.e; input.focus(); } };
$('#btnImg').onclick = ()=> $('#imgInput').click();
$('#btnFile').onclick = ()=> $('#fileInput').click();
$('#imgInput').onchange = e=>{ upload(e.target.files); e.target.value=''; };
$('#fileInput').onchange = e=>{ upload(e.target.files); e.target.value=''; };
$('#who').textContent = '你是 ' + currentName + (isAdmin ? '（管理员）' : '（成员）');
poll(); setInterval(poll, 2000);
msgs.scrollTop = msgs.scrollHeight;
</script>"""


def chatroom_page(cfg: dict, user: dict) -> str:
    me = {"name": user.get("username", "成员"), "is_admin": bool(user.get("is_admin"))}
    me_json = json.dumps(me, ensure_ascii=False).replace("</", "<\\/")
    emojis = ["😀", "😁", "😂", "🤣", "😊", "😍", "😘", "😎", "🤔", "😴",
              "😭", "😡", "🥺", "👍", "👎", "👏", "🙏", "💪", "🎉", "❤️",
              "💔", "🔥", "✨", "🌸", "🍀", "☕", "🐱", "🐶", "🌙", "⭐"]
    emoji_html = "".join(f"<button type='button' data-e='{e}'>{e}</button>" for e in emojis)
    body = f"""<main class="chat-shell">
  <div class="room">
    <div class="room-head"><span class="t">{L.tx("# 大厅 · 本机 + 联邦", "chat.room")}</span><span class="s" id="who"></span>
      <div class="spacer"></div><button class="pill" type="button" id="btnAize">{L.tx("让 Aize 发言", "chat.aize")}</button>
      <a class="pill" href="/settings">{L.tx("个人设置", "nav.settings")}</a></div>
    <div class="msgs" id="msgs"></div>
    <div class="typing" id="typing">{L.tx("Aize 正在输入…", "chat.typing")}</div>
    <div class="emoji-bar" id="emojiBar">{emoji_html}</div>
    <div class="composer">
      <div class="mention-pop" id="mentionPop"></div>
      <button class="tool" type="button" id="btnEmoji" title="{L.tx("表情", "chat.emoji")}">🙂</button>
      <button class="tool" type="button" id="btnImg" title="{L.tx("图片", "chat.image")}">🖼</button>
      <button class="tool" type="button" id="btnFile" title="{L.tx("文件", "chat.file")}">📎</button>
      <textarea id="input" placeholder="{L.tx("输入消息，@Aize 让 AI 回你…", "chat.placeholder")}" rows="1"></textarea>
      <button class="btn" type="button" id="btnSend">{L.tx("发送", "chat.send")}</button>
    </div>
    <input type="file" id="imgInput" accept="image/*" multiple hidden>
    <input type="file" id="fileInput" multiple hidden>
  </div>
</main>""" + CHAT_JS.replace("__ME__", me_json)
    return layout(L.tx("群聊", "chat.title"), body, cfg, user, "chat")


FEDERATION_JS = r"""<script>
(function(){
  var me = __ME__;
  function $(id){ return document.getElementById(id); }
  function api(path, opts){
    opts = opts || {};
    opts.headers = Object.assign({'Accept':'application/json'}, opts.headers || {});
    return fetch(path, opts).then(function(r){
      return r.json().catch(function(){ return {}; }).then(function(d){
        if(!r.ok) throw new Error(d.error || ('HTTP '+r.status));
        return d;
      });
    });
  }
  function post(path, data){
    return api(path, {method:'POST', headers:{'Content-Type':'application/json'},
      body:JSON.stringify(data || {})});
  }
  function renderStatus(st){
    var node = st.node || {};
    var relay = st.relay || null;
    $('fedNode').textContent = '节点 ' + (node.name||'') + ' · ' + (node.id||'') +
      ' · 已连接 ' + (st.peer_count||0) + ' 个服务器' +
      (st.auto_connect === false ? ' · 自动互联已关闭' : ' · 自动互联已开启') +
      (relay ? ' · 最快转发 ' + relay.name + (relay.latency_ms ? '（'+relay.latency_ms+'ms）' : '') : '');
    $('btnFedUp').style.display = st.share_storage === false ? 'none' : '';
    var list = $('peerList'); list.innerHTML = '';
    var peers = st.peers || [];
    if(!peers.length){
      var empty = document.createElement('p');
      empty.className = 'small muted';
      empty.textContent = '还没有其他服务器。生成邀请码发给朋友，或粘贴对方的邀请码加入。';
      list.appendChild(empty);
      return;
    }
    peers.forEach(function(p){
      var row = document.createElement('div');
      row.className = 'admin-row';
      row.style.cssText = 'display:flex;gap:10px;align-items:center;padding:10px 0;border-bottom:1px solid #2a2a2f';
      var dot = document.createElement('span');
      dot.style.cssText = 'width:8px;height:8px;border-radius:50%;background:'+(p.online?'#65d98b':'#6f6f78');
      var grow = document.createElement('div');
      grow.style.cssText = 'flex:1;min-width:0';
      var b = document.createElement('b'); b.textContent = p.name || p.id;
      var sub = document.createElement('div'); sub.className = 'sub small muted';
      sub.textContent = (p.url||'') + ' · ' + (p.online ? '在线' : '离线') +
        (p.latency_ms ? ' · ' + p.latency_ms + 'ms' : '');
      grow.appendChild(b); grow.appendChild(sub);
      row.appendChild(dot); row.appendChild(grow);
      if(me.is_admin){
        var del = document.createElement('button');
        del.className = 'danger-link'; del.type = 'button'; del.textContent = '移除';
        del.onclick = function(){
          if(!confirm('移除节点 ' + (p.name||p.id) + '？')) return;
          post('/federation-api/peer-delete', {id:p.id}).then(loadStatus).catch(alert);
        };
        row.appendChild(del);
      }
      list.appendChild(row);
    });
  }
  function loadStatus(){
    return api('/federation-api/status').then(renderStatus).catch(function(e){
      $('fedNode').textContent = '联邦状态不可用：' + e.message;
    });
  }
  function fmtSize(n){
    n = Number(n) || 0;
    if(n >= 1073741824) return (n/1073741824).toFixed(1) + ' GB';
    if(n >= 1048576) return (n/1048576).toFixed(1) + ' MB';
    if(n >= 1024) return (n/1024).toFixed(1) + ' KB';
    return n + ' B';
  }
  function renderShared(d){
    var t = d.total || {};
    var nodes = d.nodes || [];
    if(!nodes.length){
      $('storageStats').textContent = '本节点未开启共享存储，或没有可用节点。';
      $('nodeStorage').innerHTML = '';
      return;
    }
    $('storageStats').textContent = '共 ' + nodes.length + ' 个节点 · 共享文件 ' +
      (t.shared_files||0) + ' 个（' + fmtSize(t.shared_bytes) + '） · 总容量 ' +
      fmtSize(t.disk_total) + ' · 剩余 ' + fmtSize(t.disk_free);
    var wrap = $('nodeStorage'); wrap.innerHTML = '';
    nodes.forEach(function(n){
      var node = n.node || {};
      var stats = n.stats || {};
      var box = document.createElement('div');
      box.style.cssText = 'margin-top:14px;border-top:1px solid #2a2a2f;padding-top:10px';
      var h = document.createElement('b');
      h.textContent = (node.name||node.id||'节点') + (n.local ? '（本机）' : '');
      var sub = document.createElement('div');
      sub.className = 'small muted';
      sub.textContent = (node.url||'') + ' · 共享 ' + (n.files||[]).length + ' 个文件（' +
        fmtSize(stats.shared_bytes) + '） · 剩余 ' + fmtSize(stats.disk_free);
      box.appendChild(h); box.appendChild(sub);
      var files = n.files || [];
      if(!files.length){
        var empty = document.createElement('div');
        empty.className = 'small muted';
        empty.style.marginTop = '6px';
        empty.textContent = '暂无共享文件';
        box.appendChild(empty);
      } else {
        var list = document.createElement('div');
        list.style.marginTop = '8px';
        files.forEach(function(f){
          var row = document.createElement('div');
          row.style.cssText = 'display:flex;gap:10px;align-items:center;padding:6px 0;border-bottom:1px solid #232328';
          var nm = document.createElement('div');
          nm.style.cssText = 'flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap';
          nm.textContent = f.name;
          var sz = document.createElement('span');
          sz.className = 'small muted';
          sz.textContent = fmtSize(f.size);
          var a = document.createElement('a');
          a.className = 'btn ghost sm';
          a.textContent = '下载';
          a.href = '/fed-storage/' + encodeURIComponent(node.id) + '/' + encodeURIComponent(f.name);
          row.appendChild(nm); row.appendChild(sz); row.appendChild(a);
          list.appendChild(row);
        });
        box.appendChild(list);
      }
      wrap.appendChild(box);
    });
  }
  function loadShared(){
    return api('/federation-api/shared').then(renderShared).catch(function(e){
      $('storageStats').textContent = '共享存储不可用：' + e.message;
      $('nodeStorage').innerHTML = '';
    });
  }
  var upInput = $('fedUp');
  $('btnFedUp').onclick = function(){ upInput.click(); };
  upInput.onchange = function(){
    var file = upInput.files && upInput.files[0];
    if(!file) return;
    $('fedUpTip').textContent = '正在上传 ' + file.name + '…';
    fetch('/federation-api/shared-upload', {
      method: 'POST',
      headers: {'X-Filename': encodeURIComponent(file.name),
                'Content-Type': 'application/octet-stream'},
      body: file
    }).then(function(r){
      return r.json().catch(function(){ return {}; }).then(function(d){
        if(!r.ok) throw new Error(d.error || ('HTTP ' + r.status));
        return d;
      });
    }).then(function(){
      $('fedUpTip').textContent = '已上传到共享目录';
      upInput.value = '';
      loadShared();
    }).catch(function(e){
      $('fedUpTip').textContent = '上传失败：' + e.message;
    });
  };
  $('btnSync').onclick = function(){
    post('/federation-api/sync', {}).then(function(d){
      loadStatus();
      if(d.added) alert('同步到 ' + d.added + ' 条新消息');
    }).catch(function(e){ alert(e.message); });
  };
  if(me.is_admin){
    $('btnInvite').onclick = function(){
      post('/federation-api/invite', {}).then(function(d){
        var box = $('inviteBox');
        box.style.display = 'block';
        box.innerHTML = '';
        var tip = document.createElement('div');
        tip.className = 'small muted';
        tip.textContent = '邀请码（7 天内有效，仅可使用一次）：';
        var ta = document.createElement('textarea');
        ta.readOnly = true; ta.value = d.token; ta.rows = 3;
        ta.style.cssText = 'width:100%;margin-top:8px;background:#141416;color:#ececef;border:1px solid #35353b;border-radius:10px;padding:10px';
        var copy = document.createElement('button');
        copy.className = 'btn sm'; copy.type = 'button'; copy.textContent = '复制邀请码';
        copy.style.marginTop = '8px';
        copy.onclick = function(){
          ta.select();
          try { document.execCommand('copy'); } catch(e) {}
          if(navigator.clipboard) navigator.clipboard.writeText(ta.value).catch(function(){});
          copy.textContent = '已复制';
        };
        box.appendChild(tip); box.appendChild(ta); box.appendChild(copy);
      }).catch(function(e){ alert(e.message); });
    };
    $('btnJoin').onclick = function(){
      var token = prompt('粘贴对方服务器的邀请码：');
      if(!token) return;
      post('/federation-api/join', {token:token.trim()}).then(function(d){
        alert('已加入 ' + ((d.peer && d.peer.name) || '对方节点') + '，联邦消息会出现在聊天室。');
        loadStatus();
      }).catch(function(e){ alert(e.message); });
    };
  } else {
    $('btnInvite').style.display = 'none';
    $('btnJoin').style.display = 'none';
  }
  loadStatus();
  loadShared();
  setInterval(loadStatus, 10000);
  setInterval(loadShared, 60000);
})();
</script>"""


def federation_page(cfg: dict, user: dict, base_url: str = "") -> str:
    me = {"name": user.get("username", "成员"), "is_admin": bool(user.get("is_admin"))}
    me_json = json.dumps(me, ensure_ascii=False).replace("</", "<\\/")
    body = f"""<main class="wrap">
  <section class="hero">
    <h1>联邦节点</h1>
    <p>每台 MultipleUni 服务器各自保管网盘和聊天记录；联邦消息已经并入聊天室。</p>
    <div id="fedNode" class="small muted">正在读取节点信息…</div>
  </section>

  <div class="panel" style="margin-top:18px">
    <div style="display:flex;gap:10px;flex-wrap:wrap;align-items:center">
      <button class="btn" type="button" id="btnInvite">生成邀请码</button>
      <button class="btn ghost" type="button" id="btnJoin">用邀请码加入</button>
      <button class="btn ghost" type="button" id="btnSync">同步消息</button>
      <a class="btn ghost" href="/chat-room">进入聊天室</a>
      <span class="small muted">邀请入网需要管理员账号</span>
    </div>
    <div id="inviteBox" style="display:none;margin-top:14px"></div>
  </div>

  <div class="panel" style="margin-top:16px">
    <h2 style="margin-top:0">已连接节点</h2>
    <p class="small muted" style="margin-top:0">发送消息时会按实测延迟选择最快节点作为主转发节点，失败会自动换下一台。</p>
    <div id="peerList"></div>
  </div>

  <div class="panel" style="margin-top:16px">
    <h2 style="margin-top:0">共享存储</h2>
    <p class="small muted" style="margin-top:0">开启共享后，联邦内的节点可以互相浏览并下载各自的共享目录，容量按节点汇总。</p>
    <div id="storageStats" class="small muted">正在读取存储信息…</div>
    <div style="display:flex;gap:10px;flex-wrap:wrap;align-items:center;margin-top:12px">
      <input type="file" id="fedUp" style="display:none">
      <button class="btn sm" type="button" id="btnFedUp">上传到共享目录</button>
      <span class="small muted" id="fedUpTip"></span>
    </div>
    <div id="nodeStorage"></div>
  </div>
</main>""" + FEDERATION_JS.replace("__ME__", me_json)
    return layout("联邦", body, cfg, user, "federation")


def login_page(cfg: dict, error: str = "", next_url: str = "/") -> str:
    err = (f'<div id="pageNotice" data-type="err" data-msg="{escape(error)}" hidden></div>'
           if error else "")
    body = f"""<div class="login-wrap"><form class="login-card" method="post" action="/login">
  <h1>{L.tx("登录", "login.title")}</h1><div class="sub">{L.tx("聊天室、云盘、博客与活动需要登录后使用", "login.sub")}</div>
  {err}
  <input type="hidden" name="next" value="{escape(next_url)}">
  <label class="field">{L.tx("账号", "login.account")}<input name="identifier" autocomplete="username" placeholder="{L.tx("邮箱 / 手机号 / 用户名称", "login.account_ph")}" required></label>
  <label class="field">{L.tx("密码", "login.password")}<input name="password" type="password" autocomplete="current-password" required></label>
  <div style="margin-top:22px"><button class="btn" type="submit" style="width:100%">{L.tx("登录", "login.btn")}</button></div>
  {_oauth_buttons(cfg)}
  <p class="small muted" style="margin:16px 0 0"><a href="/">{L.tx("返回首页", "login.back")}</a> · {L.tx("还没有账号？回首页点「注册」。", "login.no_account")}</p>
</form></div>"""
    logo_url = _brand_url(cfg, "site_logo")
    bg_url = _brand_url(cfg, "site_background")
    fav_html = f'<link rel="icon" href="{escape(logo_url)}">' if logo_url else ''
    body_attrs = (f' class="has-site-bg" style="--site-bg-image:url(\'{escape(bg_url)}\')"'
                  if bg_url else '')
    return f"""<!doctype html><html lang="{'en' if L.is_en() else 'zh-CN'}"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{L.tx("登录", "login.title")} · {escape(cfg.get('site_title',''))}</title>
<link rel="stylesheet" href="/portal.css">{fav_html}<script>window.MU_LANG={'"en"' if L.is_en() else '"zh"'};</script></head><body{body_attrs}>{body}{UI_MODALS}{UI_JS}</body></html>"""


def verify_result_page(ok: bool, message: str, next_url: str = "/", cookie: str = "") -> str:
    site = "MultipleUni"
    icon = "✓" if ok else "!"
    color = "var(--ok)" if ok else "var(--danger)"
    jump = (f'<p class="small muted">正在进入 <a href="{escape(next_url)}">{escape(next_url)}</a>…</p>'
            f'<script>setTimeout(function(){{location.href={json.dumps(next_url)}}},1200)</script>'
            if ok else '<p class="small muted"><a href="/">返回首页</a></p>')
    return f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>邮箱验证 · {site}</title>
<link rel="stylesheet" href="/portal.css"></head><body>
<div class="login-wrap"><div class="login-card" style="text-align:center">
  <div style="font-size:40px;color:{color};line-height:1">{icon}</div>
  <h1 style="margin-top:10px">邮箱验证</h1>
  <p class="sub">{escape(message)}</p>{jump}
</div></div></body></html>"""


def oauth_result_page(ok: bool, message: str, next_url: str = "/") -> str:
    icon = "✓" if ok else "!"
    color = "var(--ok)" if ok else "var(--danger)"
    jump = (f'<p class="small muted">正在进入 <a href="{escape(next_url)}">{escape(next_url)}</a>…</p>'
            f'<script>setTimeout(function(){{location.href={json.dumps(next_url)}}},1200)</script>'
            if ok else '<p class="small muted"><a href="/">返回首页</a></p>')
    return f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>第三方登录</title>
<link rel="stylesheet" href="/portal.css"></head><body>
<div class="login-wrap"><div class="login-card" style="text-align:center">
  <div style="font-size:40px;color:{color};line-height:1">{icon}</div>
  <h1 style="margin-top:10px">第三方登录</h1>
  <p class="sub">{escape(message)}</p>{jump}
</div></div></body></html>"""


def register_pending_page(cfg: dict, message: str) -> str:
    logo_url = _brand_url(cfg, "site_logo")
    bg_url = _brand_url(cfg, "site_background")
    fav_html = f'<link rel="icon" href="{escape(logo_url)}">' if logo_url else ''
    body_attrs = (f' class="has-site-bg" style="--site-bg-image:url(\'{escape(bg_url)}\')"'
                  if bg_url else '')
    return f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>注册已提交 · {escape(cfg.get('site_title',''))}</title>
<link rel="stylesheet" href="/portal.css">{fav_html}</head><body{body_attrs}>
<div class="login-wrap"><div class="login-card" style="text-align:center">
  <div style="font-size:40px;color:var(--accent);line-height:1">✉</div>
  <h1 style="margin-top:10px">注册已提交</h1>
  <p class="sub">{escape(message)}</p>
  <p class="small muted">完成后可以 <a href="/login">去登录</a>，或 <a href="/">返回首页</a>。</p>
</div></div></body></html>"""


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
               blog_list=None, sms_pending=None) -> str:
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
    notice_html = (f'<div id="pageNotice" data-type="{"ok" if notice else "err"}" '
                   f'data-msg="{escape(notice_msg)}" hidden></div>' if notice_msg else "")

    def chk(name, label, checked):
        return (f'<label class="switch"><input type="checkbox" name="{name}" '
                f'{"checked" if checked else ""}> {label}</label>')

    module_rows = ""
    for key, label, desc in [
        ("social", "社交动态", "Markdown 帖子、点赞评论、关注"),
        ("blog", "博客", "Markdown 长文、封面上传、文章详情"),
        ("chat", "聊天室", "群聊（需登录）"),
        ("cloud", "云盘", "FileBrowser 文件管理"),
        ("intro", "个人介绍", "首页第一章内容"),
    ]:
        m = mods.get(key, {})
        module_rows += f"""<div class="panel" style="margin-top:14px">
  <strong>{label}</strong><span class="small muted"> · {desc}</span>
  {chk(f'{key}_enabled', '上线此功能', m.get('enabled', True))}
  {chk(f'{key}_public', '公开访问（关闭则需登录）', m.get('public', False))}
</div>"""

    fed = cfg.get("federation") or {}
    module_rows += f"""<div class="panel" style="margin-top:14px">
  <strong>联邦互联</strong><span class="small muted"> · 新节点自动互联、跨节点共享存储</span>
  {chk('fed_auto_connect', '自动与新节点互联（关闭后只能用邀请码手动加入）', fed.get('auto_connect', True))}
  {chk('fed_share_storage', '共享存储空间（允许相邻节点浏览与下载共享目录）', fed.get('share_storage', True))}
  <label class="field" style="margin-top:10px">本节点公开地址（用于自动互联，例如 https://your.domain）
    <input name="fed_public_url" value="{escape(fed.get('public_url') or '')}"></label>
</div>"""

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
                '<form method="post" action="/admin/user-delete" '
                'data-confirm="删除该用户及其作品？" data-danger>'
                f'<input type="hidden" name="csrf" value="{csrf}">'
                f'<input type="hidden" name="uid" value="{u.get("id")}">'
                '<button class="danger-link">删除</button></form>'
            )
        role_form = ""
        if u.get("id") and u.get("id") != 0 and not u.get("system"):
            is_adm = bool(u.get("is_admin"))
            role_form = (
                '<form method="post" action="/admin/user-role" '
                + ('data-confirm="取消该用户的管理员权限？"' if is_adm else '')
                + f'><input type="hidden" name="csrf" value="{csrf}">'
                f'<input type="hidden" name="uid" value="{u.get("id")}">'
                f'<input type="hidden" name="admin" value="{0 if is_adm else 1}">'
                f'<button class="pill">{"取消管理员" if is_adm else "设为管理员"}</button></form>'
            )
        sponsor_form = ""
        if u.get("id") and not u.get("system"):
            tier_now = sp.get("tier") or 0
            opts = "".join(
                f'<option value="{v}"{" selected" if tier_now == v else ""}>{label}</option>'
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
            sponsor_form = f"""<form class="sponsor-form" method="post" action="/admin/user-sponsor">
        <input type="hidden" name="csrf" value="{csrf}">
        <input type="hidden" name="uid" value="{u.get("id")}">
        <select name="tier">{opts}</select>
        <input name="days" type="number" min="0" value="30" title="天数，0=永久" style="width:62px">
        <input name="title" maxlength="16" placeholder="头衔（可空）" style="width:110px">
        <button class="pill">发放</button></form>
        <div class="sub">赞助到期：{until_txt}</div>"""
        user_rows += f"""<div class="admin-row" style="flex-wrap:wrap"><div class="grow"><b>{who}</b>
        <div class="sub">{sub} · {role} · #{u.get('id')}</div></div>
        {role_form}{del_form}{sponsor_form}
        </div>"""

    entry_rows = ""
    for e in entries_list:
        entry_rows += f"""<div class="admin-row"><img src="{escape(e['url'])}" alt="">
        <div class="grow"><b>{escape(e['title'])}</b>
        <div class="sub">{escape(e['username'])} · {e['count']} 票</div></div>
        <form method="post" action="/admin/contest-delete"><input type="hidden" name="csrf" value="{escape(cfg.get('_csrf',''))}"><input type="hidden" name="id" value="{e['id']}"><button class="danger-link">删除</button></form></div>"""
    if not entry_rows:
        entry_rows = '<p class="small muted">暂无投稿。</p>'

    activity_rows = ""
    for a in activities_list:
        state = L.localize_text(activities_state_text(a))
        _home_v = L.tx("开", "common.on") if a.get('show_home') else L.tx("关", "common.off")
        _live_v = L.tx("是", "common.yes") if a.get('enabled', True) else L.tx("否", "common.no")
        activity_rows += f"""<div class="admin-row" style="flex-wrap:wrap">
        <div class="grow"><b>{escape(a.get('title',''))}</b>
        <div class="sub">{escape(a.get('kind','photo'))} · {escape(state)} · {L.tx("主页入口：", "admin.home_entry")}{_home_v} · {L.tx("上线：", "admin.live")}{_live_v}</div></div>
        <a class="pill" href="/admin?tab=activities&aid={a.get('id')}">编辑</a>
        <form method="post" action="/admin/activity-delete" data-confirm="删除该活动及其投稿？" data-danger>
          <input type="hidden" name="csrf" value="{escape(cfg.get('_csrf',''))}">
          <input type="hidden" name="aid" value="{a.get('id')}">
          <button class="danger-link">删除</button></form></div>"""
    if not activity_rows:
        activity_rows = '<p class="small muted">暂无活动。</p>'

    social_rows = ""
    for p in social_list:
        social_rows += f"""<div class="admin-row"><div class="grow">
        <b>{escape(p.get('username') or '成员')}</b>
        <div class="sub">{escape((p.get('md') or '').replace(chr(10), ' ')[:60]) or '（仅附件）'} · {p.get('likes',0)} 赞 · {p.get('comments',0)} 评论</div></div>
        <form method="post" action="/admin/social-delete" data-confirm="删除这条动态？" data-danger>
          <input type="hidden" name="csrf" value="{escape(cfg.get('_csrf',''))}">
          <input type="hidden" name="id" value="{p.get('id')}">
          <button class="danger-link">删除</button></form></div>"""
    if not social_rows:
        social_rows = '<p class="small muted">暂无动态。</p>'

    blog_rows = ""
    for p in blog_list:
        blog_rows += f"""<div class="admin-row"><div class="grow">
        <b>{escape(p.get('title') or '无标题')}</b>
        <div class="sub">{escape(p.get('username') or '成员')} · {_rel_time(p.get('created'))}</div></div>
        <a class="pill" href="/blog/{p.get('id')}" target="_blank">查看</a>
        <form method="post" action="/admin/blog-delete" data-confirm="删除这篇文章？" data-danger>
          <input type="hidden" name="csrf" value="{csrf}">
          <input type="hidden" name="id" value="{p.get('id')}">
          <button class="danger-link">删除</button></form></div>"""
    if not blog_rows:
        blog_rows = '<p class="small muted">暂无博客文章。</p>'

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
        pending_rows += f"""<div class="admin-row" style="flex-wrap:wrap">
        <div class="grow"><b>{who}</b>
        <div class="sub">{mail} · {via} · {when}</div></div>
        <form method="post" action="/admin/pending-approve">
          <input type="hidden" name="csrf" value="{csrf}">
          <input type="hidden" name="token" value="{escape(p.get('token',''))}">
          <button class="pill">通过</button></form>
        <form method="post" action="/admin/pending-reject" data-confirm="拒绝该注册申请？" data-danger>
          <input type="hidden" name="csrf" value="{csrf}">
          <input type="hidden" name="token" value="{escape(p.get('token',''))}">
          <button class="danger-link">拒绝</button></form></div>"""
    if not pending_rows:
        pending_rows = '<p class="small muted">暂无待审核注册。</p>'
    smtp = cfg.get("smtp") or {}
    smtp_ready = bool(str(smtp.get("host") or "").strip() and str(smtp.get("from") or "").strip())
    sms = cfg.get("sms") or {}
    sms_rows = ""
    for p in sms_pending:
        when = _rel_time(p.get("created"))
        sms_rows += f"""<div class="admin-row"><div class="grow"><b>{escape(p.get('phone',''))}</b>
        <div class="sub">验证码 {escape(p.get('code',''))} · {when}</div></div>
        <form method="post" action="/admin/sms-confirm">
          <input type="hidden" name="csrf" value="{csrf}">
          <input type="hidden" name="id" value="{p.get('id')}">
          <button class="pill">已收到</button></form>
        <form method="post" action="/admin/sms-reject">
          <input type="hidden" name="csrf" value="{csrf}">
          <input type="hidden" name="id" value="{p.get('id')}">
          <button class="danger-link">忽略</button></form></div>"""
    if not sms_rows:
        sms_rows = '<p class="small muted">暂无待确认的短信验证。</p>'
    sms_form = f"""<div class="panel" style="margin-top:14px">
      <h2>手机号短信验证</h2>
      <p class="small muted">用户向你配置的号码发送「验证码」短信。用短信转发 App（如 SMS Forwarder、Tasker、MacroDroid）把收到的短信转发到
        <code>{L.tx("本站地址", "admin.site_url")}/sms-api/inbound</code>，请求头带 <code>X-Sms-Token</code>，JSON 体为
        <code>{{"from":"{L.tx("发送者号码", "admin.sender_number")}","text":"{L.tx("短信内容", "admin.sms_body")}"}}</code>。</p>
      <form method="post" action="/admin/sms">
        <input type="hidden" name="csrf" value="{csrf}">
        <label class="switch"><input type="checkbox" name="sms_enabled" {"checked" if sms.get("enabled", True) else ""}> 开启手机号验证</label>
        <div class="row">
          <label class="field">接收短信的号码<input name="sms_number" value="{escape(sms.get('receive_number',''))}" placeholder="例如 +8613800138000"></label>
          <label class="field">验证码有效期（分钟）<input type="number" min="2" name="sms_ttl" value="{max(2, int((sms.get('ttl') or 900) // 60))}"></label>
        </div>
        <label class="field">转发接口 Token<input name="sms_token" value="{escape(sms.get('token',''))}" placeholder="留空自动生成"></label>
        <div style="margin-top:14px"><button class="btn" type="submit">保存短信设置</button></div>
      </form>
      <h2 style="margin-top:22px">待确认短信</h2>
      <div class="admin-list">{sms_rows}</div>
    </div>"""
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
            warn = '<p class="small" style="color:var(--danger);margin:4px 0 0">配置不完整：登录入口不会显示，请补全 Client ID 与 Client Secret。</p>'
        secret_placeholder = "留空保持不变（已保存）" if has_secret else "必填"
        extra = ""
        if generic:
            extra = f"""
        <div class="row">
          <label class="field">授权地址<input name="oauth_generic_authorize_url" value="{escape(conf.get('authorize_url',''))}" placeholder="https://example.com/oauth/authorize"></label>
          <label class="field">令牌地址<input name="oauth_generic_token_url" value="{escape(conf.get('token_url',''))}" placeholder="https://example.com/oauth/token"></label>
        </div>
        <label class="field">用户信息地址<input name="oauth_generic_userinfo_url" value="{escape(conf.get('userinfo_url',''))}" placeholder="https://example.com/api/user"></label>
        <div class="row">
          <label class="field">用户 ID 字段<input name="oauth_generic_id_field" value="{escape(conf.get('id_field','id'))}" placeholder="id"></label>
          <label class="field">昵称字段<input name="oauth_generic_name_field" value="{escape(conf.get('name_field','name'))}" placeholder="name"></label>
          <label class="field">头像字段<input name="oauth_generic_avatar_field" value="{escape(conf.get('avatar_field','avatar'))}" placeholder="avatar"></label>
        </div>"""
        return f"""<div class="panel" style="margin-top:14px">
      <h2>{title}</h2>
      <p class="small muted">{hint}</p>
      <p class="small muted" style="margin:2px 0 6px">Secret：{'已保存' if has_secret else '未保存'} · 登录入口：{'可用' if ready else '不可用'}</p>
      <p class="small muted" style="margin:0 0 6px">回调地址（复制到平台后台，必须完全一致）：<code>{escape(cfg.get('_base_url',''))}/oauth/{name}/callback</code></p>
      {warn}
      <label class="switch"><input type="checkbox" name="oauth_{name}_enabled" {"checked" if conf.get("enabled") else ""}> {L.tx(f"启用 {L.localize_text(title)}", "admin.enable_named", name=L.localize_text(title))}</label>
      <div class="row">
        <label class="field">Client ID / AppID<input name="oauth_{name}_client_id" value="{escape(conf.get('client_id',''))}"></label>
        <label class="field">Client Secret<input name="oauth_{name}_client_secret" type="password" placeholder="{secret_placeholder}"></label>
      </div>
      <div class="row">
        <label class="field">显示名称<input name="oauth_{name}_label" value="{escape(conf.get('label',''))}" placeholder="{title}"></label>
        <label class="field">Scope<input name="oauth_{name}_scope" value="{escape(conf.get('scope',''))}"></label>
      </div>{extra}
    </div>"""

    oauth_form = f"""<form class="panel" method="post" action="/admin/oauth" style="margin-top:14px">
      <h2>第三方登录</h2>
      <input type="hidden" name="csrf" value="{escape(cfg.get('_csrf',''))}">
      <input type="hidden" name="tab" value="register">
      <label class="switch"><input type="checkbox" name="oauth_enabled" {"checked" if oauth_cfg.get("enabled", True) else ""}> 开启第三方登录</label>
      <p class="small muted">回调地址填到第三方平台后台：<code>{escape(cfg.get('_base_url',''))}/oauth/&lt;provider&gt;/callback</code>。QQ 需申请 QQ互联网站应用；微信需开放平台“网站应用”。</p>
      {_oauth_form("github", "GitHub 登录", "GitHub → Settings → Developer settings → OAuth Apps；回调填下方地址。")}
      {_oauth_form("qq", "QQ 登录", "QQ互联应用：授权回调域填本站域名。")}
      {_oauth_form("wechat", "微信登录", "微信开放平台网站应用：授权回调域填本站域名。")}
      {_oauth_form("generic", "通用 OAuth", "任意标准 OAuth 2.0 提供方，按你的服务填写地址与字段名。", generic=True)}
      <div style="margin-top:16px"><button class="btn" type="submit">保存第三方登录</button></div>
    </form>"""

    logo_url = _brand_url(cfg, "site_logo")
    bg_url = _brand_url(cfg, "site_background")
    brand_logo_preview = (f'<img src="{escape(logo_url)}" alt="当前站标">' if logo_url
                          else '<span class="mark">M</span>')
    brand_remove_logo = (f"""<form method="post" action="/admin/brand-clear" data-confirm="移除当前站标？">
      <input type="hidden" name="csrf" value="{csrf}">
      <input type="hidden" name="tab" value="brand">
      <input type="hidden" name="kind" value="logo">
      <button class="btn ghost sm">移除站标</button></form>""" if logo_url else "")
    brand_remove_bg = (f"""<form method="post" action="/admin/brand-clear" data-confirm="移除当前背景图？">
      <input type="hidden" name="csrf" value="{csrf}">
      <input type="hidden" name="tab" value="brand">
      <input type="hidden" name="kind" value="background">
      <button class="btn ghost sm">移除背景图</button></form>""" if bg_url else "")
    brand_bg_style = (f' style="background-image:url(\'{escape(bg_url)}\')"' if bg_url else "")

    is_edit = bool(edit_item.get("id"))
    kind_opts = "".join(
        f'<option value="{k}"{" selected" if edit_item.get("kind", "photo") == k else ""}>{label}</option>'
        for k, label in (("photo", "摄影比赛（投稿+投票）"), ("article", "图文活动（Markdown 页面）")))
    activity_form = f"""<form class="panel" method="post" action="/admin/activity-save">
      <h2>{'编辑活动' if is_edit else '新建活动'}</h2>
      <input type="hidden" name="csrf" value="{escape(cfg.get('_csrf',''))}">
      <input type="hidden" name="tab" value="activities">
      <input type="hidden" name="aid" value="{edit_item.get('id', 0)}">
      <div class="row">
        <label class="field">活动名称<input name="title" maxlength="40" required value="{escape(edit_item.get('title',''))}"></label>
        <label class="field">类型<select name="kind">{kind_opts}</select></label>
      </div>
      <label class="field">一句话介绍<input name="subtitle" maxlength="200" value="{escape(edit_item.get('subtitle',''))}"></label>
      <div class="row">
        <label class="field">开始时间（留空=立即）<input type="datetime-local" name="start" value="{escape(edit_item.get('start',''))}"></label>
        <label class="field">截止时间<input type="datetime-local" name="deadline" value="{escape(edit_item.get('deadline',''))}"></label>
      </div>
      <label class="switch"><input type="checkbox" name="enabled" {"checked" if edit_item.get("enabled", True) else ""}> 上线此活动</label>
      <label class="switch"><input type="checkbox" name="show_home" {"checked" if edit_item.get("show_home", True) else ""}> 在首页显示入口</label>
      <label class="switch"><input type="checkbox" name="ended" {"checked" if edit_item.get("ended") else ""}> 标记为已结束</label>
      <label class="field">活动介绍（Markdown，图文活动展示）<textarea name="desc" style="min-height:150px">{escape(edit_item.get('desc',''))}</textarea></label>
      <label class="field">活动规则（Markdown）<textarea name="rules" style="min-height:150px">{escape(edit_item.get('rules',''))}</textarea></label>
      <div style="margin-top:16px;display:flex;gap:10px;flex-wrap:wrap">
        <button class="btn" type="submit">保存活动</button>
        {'<a class="btn ghost" href="/admin?tab=activities">新建活动</a>' if is_edit else ''}
        {'<a class="btn ghost" href="/activity/' + str(edit_item.get('id')) + '" target="_blank">查看前台</a>' if is_edit else ''}
      </div>
    </form>"""

    body = f"""<main class="wrap">
  <section class="hero" style="padding-bottom:16px"><h1>管理员</h1>
  <p>{L.tx(f"已登录：{user.get('username','')} · 修改立即生效", "admin.signed_in", name=escape(user.get('username','')))}</p></section>
  {notice_html}
  <div class="tabs">
    <button class="{'on' if tab=='modules' else ''}" data-tab="modules">功能与权限</button>
    <button class="{'on' if tab=='brand' else ''}" data-tab="brand">品牌外观</button>
    <button class="{'on' if tab=='content' else ''}" data-tab="content">首页内容</button>
    <button class="{'on' if tab=='activities' else ''}" data-tab="activities">活动</button>
    <button class="{'on' if tab=='social' else ''}" data-tab="social">动态管理</button>
    <button class="{'on' if tab=='register' else ''}" data-tab="register">注册与邮件</button>
    <button class="{'on' if tab=='account' else ''}" data-tab="account">账号安全</button>
    <button class="{'on' if tab=='users' else ''}" data-tab="users">用户</button>
    <button class="{'on' if tab=='sponsor' else ''}" data-tab="sponsor">赞助</button>
    <button class="{'on' if tab=='aize' else ''}" data-tab="aize">Aize</button>
  </div>

  <section class="tabpane {'on' if tab=='modules' else ''}" id="pane-modules">
    <form method="post" action="/admin/save">
      <input type="hidden" name="csrf" value="{escape(cfg.get('_csrf',''))}">
      <input type="hidden" name="tab" value="modules">
      <div class="row">
        <label class="field">站点标题<input name="site_title" value="{escape(cfg.get('site_title',''))}"></label>
        <label class="field">显示名称<input name="owner_name" value="{escape(cfg.get('owner_name',''))}"></label>
      </div>
      <label class="field">一句话介绍<input name="tagline" value="{escape(cfg.get('tagline',''))}"></label>
      {module_rows}
      <div style="margin-top:20px"><button class="btn" type="submit">保存功能设置</button></div>
    </form>
    <div class="panel" style="margin-top:16px">
      <h2>发送系统通知</h2>
      <p class="small muted">通知会发送给所有用户。支持 <code>$[assetsload 文件名 left|right]</code>（图片放在 /Assets 目录）：放在文本顶部会吸附左上/右上角，放在文本末尾会吸附左下/右下角；也可以直接写 &lt;img ...&gt; HTML 标签。</p>
      <form method="post" action="/admin/broadcast">
        <input type="hidden" name="csrf" value="{escape(cfg.get('_csrf',''))}">
        <label class="field">通知内容<textarea name="text" style="min-height:90px" placeholder="$[assetsload loading-1.gif left]
新功能上线通知…"></textarea></label>
        <label class="field">跳转链接（可选）<input name="link" placeholder="/download"></label>
        <div style="margin-top:12px"><button class="btn" type="submit">发送给所有用户</button></div>
      </form>
    </div>
  </section>

  <section class="tabpane {'on' if tab=='brand' else ''}" id="pane-brand">
    <div class="panel">
      <h2>自定义站标与背景</h2>
      <p class="small muted">站标显示在顶部品牌区与浏览器标签图标；背景图铺满全站，会自动叠加半透明遮罩保证内容清晰。支持 PNG / JPG / WebP / GIF / BMP / AVIF，站标不超过 4MB，背景图不超过 20MB。</p>
      <div class="brand-admin-grid">
        <div class="brand-box">
          <strong>站标</strong>
          <div class="brand-logo-preview" id="brandLogoPreview">{brand_logo_preview}</div>
          <input type="file" id="brandLogoFile" class="brand-file-input" accept="image/png,image/jpeg,image/webp,image/gif,image/bmp,image/avif">
          <div style="display:flex;gap:8px;flex-wrap:wrap">
            <label class="btn ghost sm" for="brandLogoFile" id="brandLogoPick">{'更换站标' if logo_url else '上传站标'}</label>
            {brand_remove_logo}
          </div>
        </div>
        <div class="brand-box">
          <strong>背景图</strong>
          <div class="brand-bg-preview" id="brandBgPreview"{brand_bg_style}>{'' if bg_url else '尚未设置背景图'}</div>
          <input type="file" id="brandBgFile" class="brand-file-input" accept="image/png,image/jpeg,image/webp,image/gif,image/bmp,image/avif">
          <div style="display:flex;gap:8px;flex-wrap:wrap">
            <label class="btn ghost sm" for="brandBgFile" id="brandBgPick">{'更换背景图' if bg_url else '上传背景图'}</label>
            {brand_remove_bg}
          </div>
        </div>
      </div>
      <p class="small muted" style="margin-top:14px">上传后立即全站生效；建议站标使用正方形图片，背景图使用横向高清图片。</p>
    </div>
  </section>

  <section class="tabpane {'on' if tab=='content' else ''}" id="pane-content">
    <form method="post" action="/admin/content">
      <input type="hidden" name="csrf" value="{escape(cfg.get('_csrf',''))}">
      <input type="hidden" name="tab" value="content">
      <label class="field">第一章 · 关于我（Markdown）<textarea name="intro" style="min-height:240px">{escape(cfg.get('_intro',''))}</textarea></label>
      <label class="field">第二章 · 关于 Humanaize（Markdown）<textarea name="humanaize" style="min-height:240px">{escape(cfg.get('_humanaize',''))}</textarea></label>
      <label class="field">用户协议（Markdown，注册弹窗展示）<textarea name="terms" style="min-height:220px">{escape(cfg.get('_terms') or C.load_terms())}</textarea></label>
      <div style="margin-top:16px"><button class="btn" type="submit">保存首页内容</button></div>
    </form>
  </section>

  <section class="tabpane {'on' if tab=='activities' else ''}" id="pane-activities">
    {activity_form}
    <div class="panel" style="margin-top:16px"><h2>全部活动</h2>
      <div class="admin-list">{activity_rows}</div></div>
    <div class="panel" style="margin-top:16px"><h2>摄影比赛投稿</h2>
      <div class="admin-list">{entry_rows}</div></div>
  </section>

  <section class="tabpane {'on' if tab=='social' else ''}" id="pane-social">
    <div class="panel"><h2>动态管理</h2>
      <p class="small muted">删除违规动态；普通用户只能删除自己的动态，管理员可删除全部。</p>
      <div class="admin-list">{social_rows}</div></div>
    <div class="panel" style="margin-top:14px"><h2>博客管理</h2>
      <p class="small muted">管理员可以删除任意文章；用户只能删除自己的文章。</p>
      <div class="admin-list">{blog_rows}</div></div>
  </section>

  <section class="tabpane {'on' if tab=='register' else ''}" id="pane-register">
    <form class="panel" method="post" action="/admin/smtp">
      <h2>邮箱验证与 SMTP</h2>
      <input type="hidden" name="csrf" value="{escape(cfg.get('_csrf',''))}">
      <input type="hidden" name="tab" value="register">
      <div class="kv"><span>邮件服务</span><b>{'已配置，注册会发送验证邮件' if smtp_ready else '未配置，注册转为管理员审核'}</b></div>
      <label class="switch"><input type="checkbox" name="email_verification" {"checked" if cfg.get("email_verification", True) else ""}> 开启邮箱验证注册</label>
      <div class="row">
        <label class="field">SMTP 主机<input name="smtp_host" value="{escape(smtp.get('host',''))}" placeholder="smtp.example.com"></label>
        <label class="field">端口<input name="smtp_port" type="number" value="{escape(str(smtp.get('port',465)))}"></label>
      </div>
      <div class="row">
        <label class="field">发件邮箱<input name="smtp_from" value="{escape(smtp.get('from',''))}" placeholder="noreply@example.com"></label>
        <label class="field">SMTP 用户名<input name="smtp_user" value="{escape(smtp.get('user',''))}"></label>
      </div>
      <label class="field">SMTP 密码<input name="smtp_password" type="password" placeholder="已配置时留空保持不变"></label>
      <label class="switch"><input type="checkbox" name="clear_smtp_password" value="1"> 清除已保存的 SMTP 密码</label>
      <label class="switch"><input type="checkbox" name="smtp_ssl" {"checked" if smtp.get("ssl", True) else ""}> 使用 SSL（常见 465 端口）</label>
      <label class="switch"><input type="checkbox" name="smtp_starttls" {"checked" if smtp.get("starttls") else ""}> 使用 STARTTLS（常见 587 端口）</label>
      <p class="small muted">未配置 SMTP 时，所有注册都会进入下方待审核列表；管理员通过后即可登录。配置 SMTP 后会直接给注册邮箱发送 24 小时有效的验证链接。</p>
      <div style="margin-top:16px"><button class="btn" type="submit">保存邮件设置</button></div>
    </form>
    {sms_form}
    {oauth_form}
    <div class="panel" style="margin-top:14px"><h2>待审核注册</h2>
      <p class="small muted">邮箱验证未完成或未配置 SMTP 的申请会出现在这里。</p>
      <div class="admin-list">{pending_rows}</div></div>
  </section>

  <section class="tabpane {'on' if tab=='account' else ''}" id="pane-account">
    <form class="panel" method="post" action="/admin/password">
      <h2>修改管理员密码</h2>
      <input type="hidden" name="csrf" value="{escape(cfg.get('_csrf',''))}">
      <input type="hidden" name="tab" value="account">
      <label class="field">目前密码<input name="current" type="password" required></label>
      <label class="field">新密码<input name="new" type="password" required minlength="6"></label>
      <div style="margin-top:18px"><button class="btn" type="submit">更新密码</button></div>
    </form>
  </section>

  <section class="tabpane {'on' if tab=='users' else ''}" id="pane-users">
    <div class="panel"><h2>已注册用户</h2><div class="admin-list">{user_rows or '<p class="small muted">暂无用户。</p>'}</div></div>
  </section>

  <section class="tabpane {'on' if tab=='sponsor' else ''}" id="pane-sponsor">
    <form class="panel" method="post" action="/admin/sponsor-config">
      <h2>爱发电自动发放</h2>
      <input type="hidden" name="csrf" value="{escape(cfg.get('_csrf',''))}">
      <input type="hidden" name="tab" value="sponsor">
      <div class="kv"><span>当前状态</span><b>{'已配置，自动轮询中' if (cfg.get('afdian_user_id') and cfg.get('afdian_token')) else '未配置（仅手动发放生效）'}</b></div>
      <label class="field">爱发电 user_id<input name="afdian_user_id" value="{escape(cfg.get('afdian_user_id',''))}" placeholder="在爱发电后台开发者页面获取"></label>
      <label class="field">API Token<input name="afdian_token" type="password" placeholder="已配置时留空保持不变"></label>
      <label class="switch"><input type="checkbox" name="clear_token" value="1"> 清除已保存的 Token</label>
      <p class="small muted">赞助者下单时在订单备注里填写本门户用户名，系统每 10 分钟查询一次已支付订单，按金额发放 30 天权益（≥￥10 为星夜赞助者）。</p>
      <div style="margin-top:16px"><button class="btn" type="submit">保存爱发电配置</button></div>
    </form>
    <div class="panel" style="margin-top:14px">
      <h2>手动发放</h2>
      <p class="small muted">到「用户」页，在目标用户下方选择套餐与天数后点「发放」；天数填 0 表示永久。手动发放会立即生效，并覆盖自动发放的到期时间。</p>
      <div class="kv"><span>￥5 / 月</span><b>聊天室头衔「咖啡赞助者」</b></div>
      <div class="kv"><span>￥10 / 月</span><b>头衔「星夜赞助者」+ 云盘 2GB</b></div>
    </div>
  </section>

  <section class="tabpane {'on' if tab=='aize' else ''}" id="pane-aize">
    <form class="panel" method="post" action="/admin/aize-save">
      <h2>Aize 自主社交</h2>
      <input type="hidden" name="csrf" value="{escape(cfg.get('_csrf',''))}">
      <input type="hidden" name="tab" value="aize">
      <div class="kv"><span>账号身份</span><b>管理员 · 系统 AI 成员</b></div>
      <label class="switch"><input type="checkbox" name="aize_social_enabled" {"checked" if cfg.get("aize_social_enabled") else ""}> 允许 Aize 自主冲浪、发动态、评论点赞</label>
      <div class="row">
        <label class="field">逛站间隔（分钟）<input type="number" min="5" name="aize_social_min" value="{max(5, int((cfg.get('aize_social_interval') or 3600) // 60))}"></label>
        <label class="field">主动聊天间隔（分钟）<input type="number" min="5" name="aize_chat_min" value="{max(5, int((cfg.get('aize_chat_interval') or 1800) // 60))}"></label>
      </div>
      <label class="switch"><input type="checkbox" name="aize_chat_enabled" {"checked" if cfg.get("aize_chat_enabled") else ""}> 允许 Aize 主动去聊天室说话</label>
      <div class="row">
        <label class="switch"><input type="checkbox" name="aize_ops_enabled" {"checked" if cfg.get("aize_ops_enabled", True) else ""}> 允许 Aize 在后台运维、回应需求</label>
        <label class="field">巡检间隔（分钟）<input type="number" min="2" name="aize_ops_min" value="{max(2, int((cfg.get('aize_ops_interval') or 900) // 60))}"></label>
      </div>
      <label class="field">冲浪信息源（RSS/Atom，每行一个）<textarea name="aize_feeds" style="min-height:120px">{escape(chr(10).join(cfg.get('aize_feeds') or []))}</textarea></label>
      <p class="small muted">间隔只决定 Aize 多久去网站看一眼，不等于到点必发。她会先匹配大家最近爱看什么、之前哪类动态反响更好，再判断这次是否值得分享；没有合适的就不发。她也会给别人的动态点赞、评论，并偶尔去聊天室插话。Aize 拥有管理员权限，可删除违规动态与消息。运维巡检发现异常会到聊天室汇报，敏感操作需管理员审批。</p>
      <div style="margin-top:16px"><button class="btn" type="submit">保存 Aize 设置</button></div>
    </form>
    <div class="panel" style="margin-top:14px">
      <h2>立即执行</h2>
      <div style="display:flex;gap:10px;flex-wrap:wrap;margin-top:6px">
        <form method="post" action="/admin/aize-run"><input type="hidden" name="csrf" value="{escape(cfg.get('_csrf',''))}"><input type="hidden" name="kind" value="post"><button class="btn ghost">冲浪并分享</button></form>
        <form method="post" action="/admin/aize-run"><input type="hidden" name="csrf" value="{escape(cfg.get('_csrf',''))}"><input type="hidden" name="kind" value="comment"><button class="btn ghost">去评论一条</button></form>
        <form method="post" action="/admin/aize-run"><input type="hidden" name="csrf" value="{escape(cfg.get('_csrf',''))}"><input type="hidden" name="kind" value="like"><button class="btn ghost">去点赞</button></form>
        <form method="post" action="/admin/aize-run"><input type="hidden" name="csrf" value="{escape(cfg.get('_csrf',''))}"><input type="hidden" name="kind" value="chat"><button class="btn ghost">去聊天室说话</button></form>
      </div>
      <p class="small muted" style="margin-top:10px">手动执行在后台进行，可能需要几十秒；稍后刷新动态或聊天室查看。</p>
    </div>
  </section>
</main>
<script>
document.querySelectorAll('.tabs button').forEach(function(b){{
  b.onclick=function(){{
    document.querySelectorAll('.tabs button').forEach(function(x){{x.classList.remove('on')}});
    document.querySelectorAll('.tabpane').forEach(function(x){{x.classList.remove('on')}});
    b.classList.add('on');
    var p=document.getElementById('pane-'+b.dataset.tab); if(p)p.classList.add('on');
  }};
}});
(function(){{
  var csrf="{csrf}";
  function bindBrand(inputId,btnId,kind){{
    var input=document.getElementById(inputId), btn=document.getElementById(btnId);
    if(!input) return;
    input.onchange=function(){{
      var f=input.files[0]; if(!f) return;
      var old=btn.textContent; btn.disabled=true; btn.textContent='上传中…';
      fetch('/admin/brand-upload?kind='+kind+'&csrf='+encodeURIComponent(csrf),{{
        method:'POST',
        headers:{{'Content-Type':f.type||'application/octet-stream','X-Filename':encodeURIComponent(f.name),'X-CSRF':csrf}},
        body:f
      }}).then(function(r){{
        return r.json().catch(function(){{return {{}};}}).then(function(d){{return {{ok:r.ok,d:d}};}});
      }}).then(function(x){{
        if(x.ok){{ PortalUI.toast(kind==='logo'?'站标已更新':'背景图已更新','ok'); setTimeout(function(){{location.reload();}},350); }}
        else {{ btn.disabled=false; btn.textContent=old; PortalUI.toast((x.d&&x.d.error)||'上传失败','err'); }}
      }}).catch(function(){{ btn.disabled=false; btn.textContent=old; PortalUI.toast('上传失败','err'); }});
    }};
  }}
  bindBrand('brandLogoFile','brandLogoPick','logo');
  bindBrand('brandBgFile','brandBgPick','background');
}})();
</script>"""
    return layout("管理员", body, cfg, user, "")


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
            f'<a href="{escape(m.get("url", ""))}" target="_blank">'
            f'<img src="{escape(m.get("url", ""))}" alt="{escape(m.get("name", ""))}" loading="lazy"></a>'
            for m in imgs)
        html += f'<div class="media-grid">{cells}</div>'
    if files:
        chips = "".join(
            f'<a class="file-card" href="{escape(m.get("url", ""))}" download="{escape(m.get("name", ""))}">'
            f'📎 {escape(m.get("name", "file"))} · {_fmt_size(m.get("size"))}</a>'
            for m in files)
        html += f'<div class="file-chips">{chips}</div>'
    return html


def _post_html(post, viewer, mobile=False):
    who = escape(post.get("username", "成员"))
    uid = post.get("uid")

    def _av(avatar, name, user_id):
        inner = (f'<img src="/avatar/{escape(avatar)}" alt="">' if avatar
                 else escape((name or "?")[:1].upper()))
        if user_id is not None:
            return f'<a class="uav" href="/user/{user_id}">{inner}</a>'
        return f'<span class="uav">{inner}</span>'

    av = _av(post.get("avatar", ""), post.get("username", ""), uid)
    name = (f'<a class="who-name" href="/user/{uid}">{who}</a>' if uid is not None else f'<span>{who}</span>')
    if post.get("is_ai"):
        name += '<span class="badge ai">AI</span><span class="badge admin">管理员</span>'
    elif post.get("is_admin"):
        name += '<span class="badge admin">管理员</span>'
    follow_btn = ""
    if viewer and uid is not None and uid != viewer.get("id"):
        on = " on" if post.get("followed") else ""
        follow_btn = (f'<button class="follow-btn{on}" type="button" data-follow="{uid}" '
                      f'data-on="{1 if post.get("followed") else 0}">'
                      f'{"已关注" if post.get("followed") else "关注"}</button>')
    like_cls = " on" if post.get("liked") else ""
    del_btn = ""
    if viewer and (post.get("mine") or viewer.get("is_admin")):
        del_btn = f'<button class="act-btn" type="button" data-delpost="{post["id"]}">删除</button>'
    all_comments = post.get("comments", [])
    replies_map = {}
    for c in all_comments:
        if c.get("parent_id"):
            replies_map.setdefault(c.get("parent_id"), []).append(c)

    def _comment_html(c, reply=False, extra=""):
        cav = _av(c.get("avatar", ""), c.get("username", ""), c.get("uid"))
        cdel = ""
        if viewer and (c.get("mine") or viewer.get("is_admin")):
            cdel = f'<button class="cdel" type="button" data-delc="{post["id"]}:{c["id"]}">删除</button>'
        cname = (f'<a class="cname" href="/user/{c["uid"]}">{escape(c.get("username", ""))}</a>'
                 if c.get("uid") is not None else f'<span class="cname">{escape(c.get("username", ""))}</span>')
        to_name = c.get("reply_to_username")
        to_html = f'<span class="creply-to">回复 @{escape(to_name)}</span>' if to_name else ""
        rbtn = ""
        rbox = ""
        if viewer:
            rbtn = f'<button class="creply-btn" type="button" data-replybtn="{c["id"]}">回复</button>'
            rbox = (f'<div class="reply-box" hidden>'
                    f'<form class="comment-form reply-form" data-comment="{post["id"]}" data-parent="{c["id"]}">'
                    f'<input name="md" maxlength="2000" placeholder="回复 @{escape(c.get("username", ""))}…（支持 Markdown）" autocomplete="off">'
                    f'<button class="btn" type="submit">回复</button></form></div>')
        return (f'<div class="comment{" reply" if reply else ""}">{cav}<div class="cmain">'
                f'<div class="cwrap">{cname}{to_html}'
                f'<span class="cbody">{C.render_markdown(c.get("md", ""))}</span>'
                f'<span class="ctime">{_rel_time(c.get("created"))}</span>{rbtn}{cdel}</div>'
                f'{rbox}{extra}</div></div>')

    comments = ""
    all_comment_ids = {c.get("id") for c in all_comments}
    root_comments = [c for c in all_comments if not c.get("parent_id")]
    for root in root_comments:
        sub = replies_map.get(root.get("id")) or []
        sub_html = ""
        if sub:
            sub_html = '<div class="comment-replies">' + "".join(
                _comment_html(c, reply=True) for c in sub) + '</div>'
        comments += _comment_html(root, extra=sub_html)
    # 兜底：仅当父评论已经不存在时，才把该回复当作普通评论展示
    for c in all_comments:
        if c.get("parent_id") and c.get("parent_id") not in all_comment_ids:
            comments += _comment_html(c)
    comment_form = ""
    if viewer:
        comment_form = f"""<form class="comment-form" data-comment="{post['id']}">
      <input name="md" maxlength="2000" placeholder="写评论…（支持 Markdown）" autocomplete="off">
      <button class="btn" type="submit">发送</button></form>"""
    else:
        comment_form = '<div class="small muted" style="margin-top:8px"><a href="/login?next=/social">登录</a> 后可以点赞和评论。</div>'
    body_cls = "post-body article" if post.get("md") else "post-body"
    cls = "post" + (" followed" if post.get("followed") and not post.get("mine") else "")
    return f"""<article class="{cls}">
  <div class="post-head">{av}<div><div class="who">{name}</div>
    <div class="time">{_rel_time(post.get("created"))}</div></div>{follow_btn}</div>
  {f'<div class="{body_cls}">{C.render_markdown(post.get("md", ""))}</div>' if post.get("md") else ''}
  {_media_html(post.get("media"))}
  <div class="post-bar">
    <button class="act-btn{like_cls}" type="button" data-like="{post['id']}">
      <span class="heart">{"♥" if post.get("liked") else "♡"}</span>
      <span class="lc">{post.get("like_count", 0)}</span> 赞</button>
    <span class="act-btn" style="cursor:default">{L.tx(f"💬 {post.get('comment_count', 0)} 评论", "post.comments", n=post.get('comment_count', 0))}</span>
    {del_btn}
  </div>
  {f'<div class="comments">{comments}</div>' if comments else ''}
  {comment_form}
</article>"""


SOCIAL_JS = r"""<script>
(function(){
  var picked=[];
  function $(s,r){return (r||document).querySelector(s);}
  function esc(s){var d=document.createElement('div');d.textContent=s||'';return d.innerHTML;}
  var mdEl=document.getElementById('socialMd');
  var attach=document.getElementById('attachList');
  function renderAttach(){
    if(!attach) return;
    attach.innerHTML='';
    picked.forEach(function(m,i){
      var el=document.createElement('span'); el.className='attach';
      if(m.kind==='image'){ var im=document.createElement('img'); im.src=m.url; el.appendChild(im); }
      var t=document.createElement('span'); t.textContent=m.name; el.appendChild(t);
      var rm=document.createElement('button'); rm.type='button'; rm.className='rm'; rm.textContent='×';
      rm.onclick=function(){ picked.splice(i,1); renderAttach(); };
      el.appendChild(rm); attach.appendChild(el);
    });
  }
  function pickFiles(files){
    Array.prototype.forEach.call(files||[], function(f){
      var fd=new FormData();
      fetch('/social-api/upload',{method:'POST',
        headers:{'Content-Type':f.type||'application/octet-stream','X-Filename':encodeURIComponent(f.name)},
        body:f}).then(function(r){
          if(!r.ok) throw new Error('upload');
          return r.json();
        }).then(function(m){ picked.push(m); renderAttach(); })
        .catch(function(){ PortalUI.toast('上传失败：'+f.name,'err'); });
    });
  }
  var fi=document.getElementById('socialImg'), ff=document.getElementById('socialFile');
  if(fi){ fi.onchange=function(){ pickFiles(fi.files); fi.value=''; }; }
  if(ff){ ff.onchange=function(){ pickFiles(ff.files); ff.value=''; }; }
  function readSocialScope(){
    var box=document.getElementById('socialScope'); if(!box) return {mode:'public',groups:[],users:[]};
    var modeEl=box.querySelector('input[name=socialScopeMode]:checked');
    var mode=modeEl?modeEl.value:'public';
    var groups=[], users=[];
    box.querySelectorAll('input[name=socialScopeGroup]:checked').forEach(function(x){ groups.push(x.value); });
    box.querySelectorAll('input[name=socialScopeUser]:checked').forEach(function(x){ users.push(parseInt(x.value,10)); });
    if(mode!=='public' && !groups.length && !users.length) mode='public';
    var lab=document.getElementById('socialScopeLabel');
    if(lab) lab.textContent = mode==='public' ? '所有人' : ('指定范围（'+groups.length+' 组 / '+users.length+' 人）');
    return {mode:mode,groups:groups,users:users};
  }
  var socialScopeBox=document.getElementById('socialScope');
  if(socialScopeBox) socialScopeBox.addEventListener('change', readSocialScope);
  var go=document.getElementById('socialGo');
  if(go) go.onclick=async function(){
    var md=mdEl?mdEl.value.trim():'';
    if(!md && !picked.length){ PortalUI.toast('写点什么或附上文件','err'); return; }
    go.disabled=true; go.textContent='发布中…';
    var r=await fetch('/social-api/post',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({md:md,media:picked,visibility:readSocialScope()})});
    if(r.ok){ location.reload(); return; }
    go.disabled=false; go.textContent='发布';
    PortalUI.toast('发布失败','err');
  };
  function bind(){
    document.querySelectorAll('[data-like]').forEach(function(b){
      b.onclick=async function(){
        var r=await fetch('/social-api/like',{method:'POST',headers:{'Content-Type':'application/json'},
          body:JSON.stringify({id:parseInt(b.dataset.like)})});
        if(!r.ok){ PortalUI.toast('请先登录','err'); return; }
        var d=await r.json();
        b.classList.toggle('on', !!d.liked);
        var h=b.querySelector('.heart'); if(h) h.textContent=d.liked?'♥':'♡';
        var c=b.querySelector('.lc'); if(c) c.textContent=d.count;
      };
    });
    document.querySelectorAll('[data-follow]').forEach(function(b){
      b.onclick=async function(){
        var on=b.dataset.on==='1';
        var r=await fetch('/social-api/follow',{method:'POST',headers:{'Content-Type':'application/json'},
          body:JSON.stringify({uid:parseInt(b.dataset.follow), follow:!on})});
        if(!r.ok){ PortalUI.toast('请先登录','err'); return; }
        b.dataset.on=on?'0':'1'; b.classList.toggle('on',!on);
        b.textContent=on?'关注':'已关注';
      };
    });
    document.querySelectorAll('[data-delpost]').forEach(function(b){
      b.onclick=async function(){
        if(!(await PortalUI.confirm('删除这条动态？',{danger:true}))) return;
        var r=await fetch('/social-api/delete',{method:'POST',headers:{'Content-Type':'application/json'},
          body:JSON.stringify({id:parseInt(b.dataset.delpost)})});
        if(r.ok){ var p=b.closest('.post'); if(p) p.remove(); }
        else PortalUI.toast('删除失败','err');
      };
    });
    document.querySelectorAll('[data-delc]').forEach(function(b){
      b.onclick=async function(){
        var v=b.dataset.delc.split(':');
        var r=await fetch('/social-api/comment-delete',{method:'POST',headers:{'Content-Type':'application/json'},
          body:JSON.stringify({id:parseInt(v[0]),cid:parseInt(v[1])})});
        if(r.ok){ location.reload(); } else PortalUI.toast('删除失败','err');
      };
    });
    document.querySelectorAll('form[data-comment]').forEach(function(f){
      f.onsubmit=async function(e){
        e.preventDefault();
        var inp=f.querySelector('input[name=md]');
        var md=(inp.value||'').trim(); if(!md) return;
        inp.value='';
        var payload={id:parseInt(f.dataset.comment),md:md};
        if(f.dataset.parent) payload.reply_to=parseInt(f.dataset.parent);
        var r=await fetch('/social-api/comment',{method:'POST',headers:{'Content-Type':'application/json'},
          body:JSON.stringify(payload)});
        if(r.ok){ location.reload(); return; }
        var d={}; try{ d=await r.json(); }catch(e){}
        inp.value=md;
        PortalUI.toast((d&&d.error)||'评论失败','err');
      };
    });
    document.querySelectorAll('[data-replybtn]').forEach(function(b){
      b.onclick=function(){
        var main=b.closest('.cmain'); if(!main) return;
        var box=main.querySelector('.reply-box'); if(!box) return;
        var show=box.hasAttribute('hidden');
        document.querySelectorAll('.reply-box').forEach(function(x){ x.setAttribute('hidden',''); });
        if(show){ box.removeAttribute('hidden'); var inp=box.querySelector('input'); if(inp) inp.focus(); }
      };
    });
  }
  bind();
})();
</script>"""


def _social_composer(user, cfg=None):
    if not user:
        return """<div class="composer-md"><div class="kv"><span>登录后即可发布动态、点赞与评论</span>
        <a class="btn sm" href="/login?next=/social">去登录</a></div></div>"""
    scope_html = _scope_picker_html(user, cfg, "social")
    return f"""<div class="composer-md">
  <textarea id="socialMd" maxlength="20000" placeholder="说点什么…"></textarea>
  <div class="attach-list" id="attachList"></div>
  {scope_html}
  <div class="composer-tools">
    <button class="chip-pick" type="button" onclick="document.getElementById('socialImg').click()">🖼 图片</button>
    <button class="chip-pick" type="button" onclick="document.getElementById('socialFile').click()">📎 文件</button>
    <input type="file" id="socialImg" accept="image/*" multiple hidden>
    <input type="file" id="socialFile" multiple hidden>
    <button class="btn" type="button" id="socialGo">发布</button>
  </div>
</div>"""


def _social_feed_html(user, feed, cfg=None):
    posts = "".join(_post_html(p, user) for p in feed)
    if not posts:
        posts = '<div class="panel muted">还没有动态，来发布第一条吧。</div>'
    return _social_composer(user, cfg) + posts


def home_rail(data, layout=None) -> str:
    topics = data.get("topics") or []
    top_score = max([float(t.get("score") or 0) for t in topics] or [0])
    topic_html = ""
    for topic in topics:
        score = float(topic.get("score") or 0)
        pct = max(5, round(score / top_score * 100)) if top_score else 5
        topic_html += f"""<div class="rail-topic">
      <div class="rail-topic-line"><span>{escape(str(topic.get('tag') or ''))}</span><span>{score:g}</span></div>
      <div class="rail-topic-track"><i style="width:{pct}%"></i></div></div>"""
    if not topic_html:
        topic_html = f'<p class="rail-empty">{L.tx("暂无话题热度", "home.no_topics")}</p>'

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
        notice_html += f"""<a class="rail-item{unread}" href="{escape(link)}">
      <div class="rail-item-title">{assets_text_html(str(item.get('text') or ''))}</div>
      <div class="rail-item-meta">{escape(str(item.get('actor') or ''))} · {_rel_time(item.get('created'))}</div></a>"""
    if not notice_html:
        notice_html = f'<p class="rail-empty">{L.tx("暂无通知", "home.no_notifications")}</p>'

    blog = data.get("blog") or None
    if blog:
        views = int(blog.get("views") or 0)
        blog_html = f"""<a class="rail-blog-title" href="/blog/{int(blog.get('id') or 0)}">{escape(str(blog.get('title') or ''))}</a>
    <div class="rail-item-meta">{escape(str(blog.get('username') or ''))} · {L.tx(f"{views} 阅读", "blog.views", n=views)} · {int(blog.get('like_count') or 0)} 赞</div>"""
    else:
        blog_html = f'<p class="rail-empty">{L.tx("暂无博客", "home.no_blog")}</p>'

    sections = {
        "online": f"""<section class="rail-card">
    <div class="rail-card-head"><h2>{L.tx("当前在线用户", "home.online_now")}</h2><span class="rail-label">LIVE</span></div>
    <div class="rail-big">{int(data.get('online') or 0)}</div>
    <div class="rail-live"><span class="dot"></span>{L.tx("最近 5 分钟活跃", "home.active_hint")}</div>
  </section>""",
        "topics": f"""<section class="rail-card">
    <div class="rail-card-head"><h2>{L.tx("主要话题热度", "home.hot_topics")}</h2><span class="rail-label">TOPICS</span></div>
    {topic_html}
  </section>""",
        "server": f"""<section class="rail-card">
    <div class="rail-card-head"><h2>{L.tx("服务器信息", "home.server_info")}</h2><a class="rail-more" href="/MC-Server">{L.tx("查看", "home.view")}</a></div>
    <div class="rail-server-name"><span class="dot{'' if server_online else ' off'}"></span> {escape(str(server.get('motd') or 'Minecraft'))}</div>
    <div class="rail-server-meta">{server_state} · {escape(str(server.get('version') or '1.20.1'))} · {int(server.get('players_online') or 0)} / {int(server.get('players_max') or 0)} · {int(server.get('mods') or 0)} {L.tx("模组", "mc.mods")}</div>
    {f'<div class="rail-address">{escape(server_address)}</div>' if server_address else ''}
  </section>""",
        "notices": f"""<section class="rail-card rail-notices">
    <div class="rail-card-head"><h2>{L.tx("通知", "home.notifications")}</h2><a class="rail-more" href="/inbox">{L.tx("全部", "home.view_all")}</a></div>
    <div class="rail-list">{notice_html}</div>
  </section>""",
        "blog": f"""<section class="rail-card">
    <div class="rail-card-head"><h2>{L.tx("当前最火博客", "home.hot_blog")}</h2><span class="rail-label">FEATURED</span></div>
    {blog_html}
  </section>""",
    }
    order = [x for x in (layout or ["online", "topics", "server", "notices", "blog"]) if x in sections]
    return '<aside class="home-rail" id="homeRail">' + "".join(sections[x] for x in order) + '</aside>'


HOME_RAIL_JS = r"""<script>
(function(){
  var rail=document.getElementById('homeRail');
  if(!rail) return;
  setInterval(function(){
    var oldList=rail.querySelector('.rail-notices .rail-list');
    var scrollTop=oldList?oldList.scrollTop:0;
    fetch('/home-api/sidebar',{cache:'no-store'}).then(function(r){
      if(!r.ok) throw new Error('refresh');
      return r.json();
    }).then(function(d){
      if(!d.html) return;
      var box=document.createElement('div');
      box.innerHTML=d.html;
      var next=box.firstElementChild;
      if(next){
        rail.replaceWith(next); rail=next;
        var newList=rail.querySelector('.rail-notices .rail-list');
        if(newList) newList.scrollTop=scrollTop;
      }
    }).catch(function(){});
  },60000);
})();
</script>"""


def social_page(cfg: dict, user: dict, feed, following_count=0, home=False, rail=None) -> str:
    if home:
        body = f"""<main class="home-social-wrap">
  <section class="social-hero">
    <div><div class="sec-kicker">YOUR TIMELINE</div><h1>{L.tx("社交动态", "card.social")}</h1>
    <p>{L.tx("关注更新、社区讨论与最新分享，都汇集在这里。", "home.feed_sub")}</p></div>
    {f'<span class="pill ok">{L.tx(f"已关注 {following_count} 人", "social.following_n", n=following_count)}</span>' if following_count else ''}
  </section>
  <div class="home-social-grid">
    <div class="home-social-main">{_social_feed_html(user, feed, cfg)}</div>
    {home_rail(rail or {}, _user_layout(user, cfg).get("rail"))}
  </div>
</main>{SOCIAL_JS}{HOME_RAIL_JS}"""
        return layout(L.tx("首页", "nav.home"), body, cfg, user, "home")
    body = f"""<main class="social-wrap">
  <section class="social-hero">
    <div><div class="sec-kicker">SOCIAL FEED</div><h1>社交动态</h1>
    <p>Markdown 帖子 · 图片文件 · 点赞评论；你关注的人会排在前面。</p></div>
    {f'<span class="pill ok">{L.tx(f"已关注 {following_count} 人", "social.following_n", n=following_count)}</span>' if following_count else ''}
  </section>
  {_social_feed_html(user, feed, cfg)}
</main>{SOCIAL_JS}"""
    return layout("社交动态", body, cfg, user, "social")


BLOG_JS = r"""<script>
(function(){
  function $(s,r){return (r||document).querySelector(s);}
  var init=window.BLOG_INIT||{};
  var cover=init.cover||null, picked=init.media||[];
  var coverInput=document.getElementById('blogCoverFile');
  var attachInput=document.getElementById('blogAttachFile');
  var coverBox=document.getElementById('blogCoverBox');
  var attachBox=document.getElementById('blogAttachList');
  function renderCover(){
    if(!coverBox) return;
    coverBox.innerHTML = cover
      ? '<img src="'+cover.url+'" alt=""><button type="button" id="blogCoverRm">移除封面</button>'
      : '<span>点击上传封面（可选，默认取正文第一张图）</span>';
    var rm=document.getElementById('blogCoverRm');
    if(rm) rm.onclick=function(){ cover=null; renderCover(); };
  }
  function renderAttach(){
    if(!attachBox) return;
    attachBox.innerHTML='';
    picked.forEach(function(m,i){
      var el=document.createElement('span'); el.className='attach';
      if(m.kind==='image'){ var im=document.createElement('img'); im.src=m.url; el.appendChild(im); }
      var t=document.createElement('span'); t.textContent=m.name; el.appendChild(t);
      var rm=document.createElement('button'); rm.type='button'; rm.className='rm'; rm.textContent='×';
      rm.onclick=function(){ picked.splice(i,1); renderAttach(); };
      el.appendChild(rm); attachBox.appendChild(el);
    });
  }
  function upload(file){
    return fetch('/blog-api/upload',{method:'POST',
      headers:{'Content-Type':file.type||'application/octet-stream','X-Filename':encodeURIComponent(file.name)},
      body:file}).then(function(r){
        if(!r.ok) throw new Error('upload');
        return r.json();
      });
  }
  if(coverInput) coverInput.onchange=function(){
    var f=coverInput.files[0]; if(!f) return;
    upload(f).then(function(m){ cover=m; renderCover(); }).catch(function(){ PortalUI.toast('封面上传失败','err'); });
    coverInput.value='';
  };
  if(attachInput) attachInput.onchange=function(){
    Array.prototype.forEach.call(attachInput.files||[], function(f){
      upload(f).then(function(m){ picked.push(m); renderAttach(); })
        .catch(function(){ PortalUI.toast('上传失败：'+f.name,'err'); });
    });
    attachInput.value='';
  };
  function readBlogScope(){
    var box=document.getElementById('blogScope'); if(!box) return {mode:'public',groups:[],users:[]};
    var modeEl=box.querySelector('input[name=blogScopeMode]:checked');
    var mode=modeEl?modeEl.value:'public';
    var groups=[], users=[];
    box.querySelectorAll('input[name=blogScopeGroup]:checked').forEach(function(x){ groups.push(x.value); });
    box.querySelectorAll('input[name=blogScopeUser]:checked').forEach(function(x){ users.push(parseInt(x.value,10)); });
    if(mode!=='public' && !groups.length && !users.length) mode='public';
    var lab=document.getElementById('blogScopeLabel');
    if(lab) lab.textContent = mode==='public' ? '所有人' : ('指定范围（'+groups.length+' 组 / '+users.length+' 人）');
    return {mode:mode,groups:groups,users:users};
  }
  function readBlogBlocked(){
    var box=document.getElementById('blogBlocked');
    var ids=[]; if(box) box.querySelectorAll('input[name=blogBlockedUser]:checked').forEach(function(x){ ids.push(parseInt(x.value,10)); });
    var lab=document.getElementById('blogBlockedLabel');
    if(lab) lab.textContent = ids.length ? ('已屏蔽 '+ids.length+' 人') : '未屏蔽';
    return ids;
  }
  var blogScopeBox=document.getElementById('blogScope');
  if(blogScopeBox) blogScopeBox.addEventListener('change', readBlogScope);
  var blogBlockedBox=document.getElementById('blogBlocked');
  if(blogBlockedBox) blogBlockedBox.addEventListener('change', readBlogBlocked);
  var go=document.getElementById('blogGo');
  if(go) go.onclick=async function(){
    var title=$('#blogTitle').value.trim();
    var md=$('#blogMd').value.trim();
    if(!title){ PortalUI.toast('请填写标题','err'); return; }
    if(!md && !picked.length){ PortalUI.toast('正文不能为空','err'); return; }
    var label=go.dataset.label||go.textContent;
    go.disabled=true; go.textContent='保存中…';
    var payload={title:title,md:md,cover:cover?cover.url:'',media:picked,
      visibility:readBlogScope(), blocked:readBlogBlocked()};
    if(init.id) payload.id=parseInt(init.id,10);
    var r=await fetch('/blog-api/save',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify(payload)});
    if(r.ok){ var d=await r.json(); location.href='/blog/'+d.id; return; }
    go.disabled=false; go.textContent=label;
    var err={}; try{ err=await r.json(); }catch(e){}
    PortalUI.toast(err.error||'保存失败','err');
  };
  var del=document.getElementById('blogDelete');
  if(del) del.onclick=async function(){
    if(!(await PortalUI.confirm('删除这篇文章？',{danger:true}))) return;
    var r=await fetch('/blog-api/delete',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({id:parseInt(del.dataset.id)})});
    if(r.ok){ location.href='/blog'; } else PortalUI.toast('删除失败','err');
  };
  var share=document.getElementById('blogShare');
  if(share) share.onclick=async function(){
    var url=location.href;
    if(navigator.share){
      try{ await navigator.share({title:document.title,url:url}); return; }catch(e){}
    }
    try{ await navigator.clipboard.writeText(url); PortalUI.toast('链接已复制','ok'); }
    catch(e){ PortalUI.alert(url,{title:'复制链接'}); }
  };
  var sharePost=document.getElementById('blogSharePost');
  if(sharePost) sharePost.onclick=async function(){
    sharePost.disabled=true;
    var r=await fetch('/blog-api/share',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({id:parseInt(sharePost.dataset.id)})});
    sharePost.disabled=false;
    var d={}; try{ d=await r.json(); }catch(e){}
    if(r.ok) PortalUI.toast('已分享到动态','ok');
    else PortalUI.toast(d.error||'分享失败','err');
  };
  var pv=document.getElementById('blogPreview'), mdEl=document.getElementById('blogMd');
  if(pv&&mdEl){
    var timer=null;
    var renderPreview=function(){
      var md=mdEl.value;
      fetch('/blog-api/preview',{method:'POST',headers:{'Content-Type':'application/json'},
        body:JSON.stringify({md:md})}).then(function(r){ return r.json(); }).then(function(d){
        if(d && typeof d.html==='string'){
          pv.innerHTML=d.html || '<p class="muted small">输入正文后这里会实时显示渲染效果。</p>';
        }
      }).catch(function(){});
    };
    var pvTitle=document.getElementById('blogPreviewTitle');
    var titleEl=document.getElementById('blogTitle');
    if(pvTitle&&titleEl) titleEl.addEventListener('input',function(){
      pvTitle.textContent=titleEl.value.trim()||'标题预览';
    });
    mdEl.addEventListener('input',function(){ clearTimeout(timer); timer=setTimeout(renderPreview,350); });
    renderPreview();
  }
  renderCover(); renderAttach();
})();
</script>"""


BLOG_DETAIL_JS = r"""<script>
(function(){
  function loginGate(){
    location.href='/login?next='+encodeURIComponent(location.pathname);
  }
  var like=document.getElementById('blogLike');
  if(like) like.onclick=async function(){
    var r=await fetch('/blog-api/like',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({id:parseInt(like.dataset.id)})});
    if(r.status===401){ loginGate(); return; }
    var d={}; try{ d=await r.json(); }catch(e){}
    if(!r.ok){ PortalUI.toast(d.error||'操作失败','err'); return; }
    like.classList.toggle('on', !!d.liked);
    var h=like.querySelector('.heart'); if(h) h.textContent=d.liked?'♥':'♡';
    var c=document.getElementById('blogLikeCount'); if(c) c.textContent=d.count;
  };
  var fav=document.getElementById('blogFav');
  if(fav) fav.onclick=async function(){
    var r=await fetch('/blog-api/favorite',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({id:parseInt(fav.dataset.id)})});
    if(r.status===401){ loginGate(); return; }
    var d={}; try{ d=await r.json(); }catch(e){}
    if(!r.ok){ PortalUI.toast(d.error||'操作失败','err'); return; }
    fav.classList.toggle('on', !!d.favorited);
    var s=fav.querySelector('.star'); if(s) s.textContent=d.favorited?'★':'☆';
    var c=document.getElementById('blogFavCount'); if(c) c.textContent=d.count;
    PortalUI.toast(d.favorited?'已加入收藏':'已取消收藏','ok');
  };
  var send=document.getElementById('blogCommentSend');
  var input=document.getElementById('blogCommentInput');
  if(send&&input){
    var submit=async function(){
      var md=(input.value||'').trim();
      if(!md){ PortalUI.toast('评论不能为空','err'); return; }
      send.disabled=true; send.textContent='发送中…';
      var r=await fetch('/blog-api/comment',{method:'POST',headers:{'Content-Type':'application/json'},
        body:JSON.stringify({id:parseInt(send.dataset.id),md:md})});
      var d={}; try{ d=await r.json(); }catch(e){}
      send.disabled=false; send.textContent='发表评论';
      if(r.status===401){ loginGate(); return; }
      if(!r.ok){ PortalUI.toast(d.error||'评论失败','err'); return; }
      input.value='';
      location.reload();
    };
    send.onclick=submit;
    input.addEventListener('keydown',function(e){
      if((e.ctrlKey||e.metaKey)&&e.key==='Enter') submit();
    });
  }
  document.querySelectorAll('[data-bcreply]').forEach(function(b){
    b.onclick=function(){
      var root=b.closest('.blog-comment'); if(!root) return;
      var box=root.querySelector('.blog-reply-box'); if(!box) return;
      var show=box.hasAttribute('hidden');
      root.querySelectorAll('.blog-reply-box').forEach(function(x){ x.setAttribute('hidden',''); });
      if(show){ box.removeAttribute('hidden'); var ta=box.querySelector('textarea'); if(ta) ta.focus(); }
    };
  });
  document.querySelectorAll('[data-brsend]').forEach(function(btn){
    btn.onclick=async function(){
      var box=btn.closest('.blog-reply-box'); if(!box) return;
      var ta=box.querySelector('textarea');
      var md=(ta.value||'').trim();
      if(!md){ PortalUI.toast('评论不能为空','err'); return; }
      btn.disabled=true;
      var r=await fetch('/blog-api/comment',{method:'POST',headers:{'Content-Type':'application/json'},
        body:JSON.stringify({id:parseInt(btn.dataset.pid), md:md, reply_to:parseInt(btn.dataset.brsend)})});
      var d={}; try{ d=await r.json(); }catch(e){}
      btn.disabled=false;
      if(r.status===401){ loginGate(); return; }
      if(!r.ok){ PortalUI.toast(d.error||'回复失败','err'); return; }
      location.reload();
    };
  });
  document.querySelectorAll('[data-cdel]').forEach(function(b){
    b.onclick=async function(){
      if(!(await PortalUI.confirm('删除这条评论？',{danger:true}))) return;
      var r=await fetch('/blog-api/comment-delete',{method:'POST',headers:{'Content-Type':'application/json'},
        body:JSON.stringify({id:parseInt(b.dataset.pid),cid:parseInt(b.dataset.cdel)})});
      var d={}; try{ d=await r.json(); }catch(e){}
      if(r.ok){ var row=b.closest('.blog-comment'); if(row) row.remove(); PortalUI.toast('已删除','ok'); }
      else PortalUI.toast(d.error||'删除失败','err');
    };
  });
})();
</script>"""


def _blog_cards(posts):
    cards = []
    for p in posts:
        cover = escape(p.get("cover") or "")
        cover_html = (f'<div class="blog-cover"><img src="{cover}" alt="" loading="lazy"></div>'
                      if cover else '<div class="blog-cover blog-cover-empty">M</div>')
        cards.append(f"""<a class="blog-card" href="/blog/{p.get('id')}">
  {cover_html}
  <div class="blog-card-body">
    <h3>{escape(p.get('title', ''))}</h3>
    <p>{escape(p.get('excerpt', ''))}</p>
    <div class="blog-card-meta"><span>{escape(p.get('username', '成员'))}</span>
    <span>{_rel_time(p.get('created'))} · {p.get('views', 0)} 次阅读</span></div>
    <div class="blog-card-stats">
      <span>♥ {p.get('like_count', 0)}</span>
      <span>💬 {p.get('comment_count', 0)}</span>
      <span>★ {p.get('favorite_count', 0)}</span>
    </div>
  </div></a>""")
    return "".join(cards)


def blog_page(cfg: dict, user: dict, posts, author_uid=None, only_fav=False) -> str:
    if only_fav:
        intro = L.tx("我收藏的文章", "blog.fav_sub")
    else:
        intro = (L.tx("TA 的博客文章", "blog.sub") if author_uid
                 else L.tx("Markdown 长文 · 封面 · 文件附件", "blog.sub"))
    editor_btn = (f'<a class="btn" href="/blog/new">{L.tx("写文章", "blog.write")}</a>' if user else
                  f'<a class="btn" href="/login?next=/blog/new">{L.tx("登录后写文章", "blog.login_write")}</a>')
    tabs = ""
    if user and not author_uid:
        tabs = (f'<div class="blog-tabs">'
                f'<a class="{"on" if not only_fav else ""}" href="/blog">{L.tx("全部", "blog.all")}</a>'
                f'<a class="{"on" if only_fav else ""}" href="/blog?fav=1">{L.tx("我的收藏", "blog.favorites")}</a></div>')
    empty = (L.tx("还没有收藏的文章。", "blog.fav_empty") if only_fav
             else L.tx("还没有文章，来写第一篇吧。", "blog.empty"))
    grid = _blog_cards(posts) if posts else f'<div class="panel muted">{empty}</div>'
    body = f"""<main class="wrap">
  <section class="blog-hero">
    <div><div class="sec-kicker">BLOG</div><h1>{L.tx("我的收藏", "blog.fav_title") if only_fav else L.tx("博客", "blog.title")}</h1><p>{intro}</p>{tabs}</div>
    <div>{editor_btn}</div>
  </section>
  <div class="blog-grid">{grid}</div>
</main>{BLOG_JS}"""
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
    body = f"""<main class="wrap">
  <section class="hero" style="padding-bottom:14px"><div class="sec-kicker">{kicker}</div>
  <h1>{heading}</h1><p>支持 Markdown、封面、图片与文件附件；右侧实时预览。</p></section>
  <div class="blog-editor">
    <div class="panel">
      <label class="field">标题<input id="blogTitle" maxlength="80" placeholder="给文章起个标题" value="{escape(post.get('title', ''))}"></label>
      <div class="blog-cover-pick" id="blogCoverBox"></div>
      <input type="file" id="blogCoverFile" accept="image/*" hidden>
      <label class="field">正文（Markdown）<textarea id="blogMd" style="min-height:420px" placeholder="开始写正文…支持 # 标题、**加粗**、~~删除线~~、[链接](https://…)、![图片](https://…)">{escape(post.get('md', ''))}</textarea></label>
      <div class="attach-list" id="blogAttachList"></div>
      {_scope_picker_html(user, cfg, "blog", post.get("visibility"))}
      {_blocked_picker_html(user, cfg, "blog", post.get("blocked"))}
      <div class="composer-tools">
        <button class="chip-pick" type="button" onclick="document.getElementById('blogCoverFile').click()">🖼 封面</button>
        <button class="chip-pick" type="button" onclick="document.getElementById('blogAttachFile').click()">📎 附件</button>
        <input type="file" id="blogAttachFile" multiple hidden>
        <button class="btn" type="button" id="blogGo" data-label="{btn_label}">{btn_label}</button>
      </div>
    </div>
    <aside class="panel blog-preview-panel">
      <div class="sec-kicker">PREVIEW</div>
      <h2 id="blogPreviewTitle" style="margin:8px 0 4px">{escape(post.get('title', '')) or '标题预览'}</h2>
      <div class="article" id="blogPreview"><p class="muted small">输入正文后这里会实时显示渲染效果。</p></div>
    </aside>
  </div>
</main><script>window.BLOG_INIT={init_json};</script>{BLOG_JS}"""
    return layout(heading, body, cfg, user, "blog")


def blog_detail_page(cfg: dict, user: dict, post: dict, author: dict = None) -> str:
    author = author or {}
    cover = escape(post.get("cover") or "")
    cover_html = (f'<div class="blog-detail-cover"><img src="{cover}" alt=""></div>'
                  if cover else "")
    media_html = _media_html(post.get("media"))
    can_del = bool(user and (user.get("id") == post.get("uid") or user.get("is_admin")))
    del_btn = (f'<button class="btn danger" type="button" id="blogDelete" data-id="{post.get("id")}">'
               f'{L.tx("删除文章", "blog.delete")}</button>'
               if can_del else "")
    edit_btn = (f'<a class="btn ghost" href="/blog/{post.get("id")}/edit">'
                f'{L.tx("编辑文章", "blog.edit")}</a>'
                if can_del else "")
    share_btns = (f'<button class="btn ghost" type="button" id="blogShare">{L.tx("分享", "blog.share")}</button>'
                  + (f'<button class="btn ghost" type="button" id="blogSharePost" '
                     f'data-id="{post.get("id")}">{L.tx("分享到动态", "blog.share_post")}</button>' if user else ""))
    author_link = (f'<a href="/user/{post.get("uid")}">{_avatar(author, 26)}<span>{escape(post.get("username", ""))}</span></a>'
                   if post.get("uid") is not None else f'<span>{escape(post.get("username", ""))}</span>')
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
            del_c = (f'<button class="linklike" type="button" data-cdel="{c.get("id")}" '
                     f'data-pid="{post.get("id")}">{L.tx("删除", "blog.delete")}</button>')
        to_name = c.get("reply_to_username")
        to_html = f' <span class="small muted">回复 @{escape(to_name)}</span>' if to_name else ""
        reply_btn = (f'<button class="linklike" type="button" data-bcreply="{c.get("id")}">回复</button>'
                     if user else "")
        reply_box = ""
        if user:
            reply_box = (f'<div class="blog-reply-box" hidden>'
                         f'<textarea placeholder="回复 @{escape(c.get("username") or "成员")}…支持 Markdown"></textarea>'
                         f'<div style="display:flex;justify-content:flex-end;margin-top:6px">'
                         f'<button class="btn sm" type="button" data-brsend="{c.get("id")}" data-pid="{post.get("id")}">回复</button>'
                         f'</div></div>')
        return f"""<div class="blog-comment{' reply' if reply else ''}" data-cid="{c.get('id')}">
  <div class="blog-comment-head"><b>{escape(c.get('username') or '成员')}</b>{to_html}
    <span class="small muted">{_rel_time(c.get('created'))}</span>{reply_btn}{del_c}</div>
  <div class="article blog-comment-body">{C.render_markdown(c.get('md', ''))}</div>
  {reply_box}{extra}
</div>"""

    comment_rows = ""
    all_comment_ids = {c.get("id") for c in comments}
    for root in [c for c in comments if not c.get("parent_id")]:
        sub = replies_map.get(root.get("id")) or []
        sub_html = ""
        if sub:
            sub_html = ('<div class="blog-replies">' +
                        "".join(_blog_comment_html(c, reply=True) for c in sub) + '</div>')
        comment_rows += _blog_comment_html(root, extra=sub_html)
    # 兜底：仅当父评论已经不存在时，才把该回复当作普通评论展示
    for c in comments:
        if c.get("parent_id") and c.get("parent_id") not in all_comment_ids:
            comment_rows += _blog_comment_html(c, reply=True)
    if not comment_rows:
        comment_rows = (f'<p class="small muted">'
                        f'{L.tx("还没有评论，来说两句吧。", "blog.comment_empty")}</p>')
    if user:
        comment_form = f"""<div class="panel blog-comment-form">
  <textarea id="blogCommentInput" placeholder="{L.tx("写下你的评论…支持 Markdown", "blog.comment_ph")}" style="min-height:96px"></textarea>
  <div style="display:flex;justify-content:flex-end;margin-top:10px">
    <button class="btn" type="button" id="blogCommentSend" data-id="{post.get('id')}">{L.tx("发表评论", "blog.comment_send")}</button>
  </div>
</div>"""
    else:
        comment_form = ('<div class="panel muted">'
                        f'<a href="/login?next=/blog/{post.get("id")}">{L.tx("登录", "nav.login")}</a> '
                        f'{L.tx("后可以评论、点赞和收藏。", "blog.login_hint")}</div>')

    body = f"""<main class="wrap">
  <article class="blog-detail">
    {cover_html}
    <div class="blog-detail-head">
      <div class="sec-kicker">BLOG · {_rel_time(post.get('created'))}</div>
      <h1>{escape(post.get('title', ''))}</h1>
      <div class="blog-detail-meta"><span class="author">{author_link}</span>
        <span class="small muted">{L.tx(f"{post.get('views', 0)} 次阅读", "blog.views", n=post.get('views', 0))}</span>{edit_btn}{del_btn}{share_btns}</div>
    </div>
    <div class="blog-actions">
      <button class="act-btn{' on' if liked else ''}" type="button" id="blogLike" data-id="{post.get('id')}">
        <span class="heart">{'♥' if liked else '♡'}</span><span id="blogLikeCount">{like_count}</span> {L.tx("赞", "blog.like")}</button>
      <button class="act-btn{' on' if favorited else ''}" type="button" id="blogFav" data-id="{post.get('id')}">
        <span class="star">{'★' if favorited else '☆'}</span><span id="blogFavCount">{fav_count}</span> {L.tx("收藏", "blog.fav")}</button>
      <a class="act-btn" href="#comments">💬 <span id="blogCommentCount">{len(comments)}</span> {L.tx("评论", "blog.comment")}</a>
    </div>
    <div class="chapter-body article blog-body">{C.render_markdown(post.get('md', ''))}</div>
    {media_html}
    <div style="margin-top:24px;display:flex;gap:10px;flex-wrap:wrap">
      <a class="btn ghost" href="/blog">{L.tx("返回博客", "blog.back")}</a>
      {f'<a class="btn ghost" href="/user/{post.get("uid")}">{L.tx("查看作者主页", "blog.author_home")}</a>' if post.get('uid') is not None else ''}
    </div>
  </article>

  <section id="comments" class="blog-comments">
    <h2 style="margin:24px 0 12px">{L.tx("评论", "blog.comments")}</h2>
    {comment_rows}
    {comment_form}
  </section>
</main>{BLOG_JS}{SOCIAL_JS}{BLOG_DETAIL_JS}"""
    return layout(post.get("title", "文章"), body, cfg, user, "blog")


MC_JS = r"""<script>
(function(){
  var EN = window.MU_LANG === 'en';
  document.querySelectorAll('[data-copyaddr]').forEach(function(btn){
    btn.onclick=function(){
      var text=btn.dataset.copyaddr||'';
      if(navigator.clipboard){
        navigator.clipboard.writeText(text).then(function(){
          PortalUI.toast((EN?'Copied: ':'已复制：')+text,'ok'); })
          .catch(function(){ PortalUI.alert(text,{title:EN?'Copy address':'复制地址'}); });
      } else PortalUI.alert(text,{title:EN?'Copy address':'复制地址'});
    };
  });
  function refresh(){
    fetch('/MC-Server-api/status',{headers:{'Accept':'application/json'}}).then(function(r){return r.json();})
      .then(function(d){
        var dot=document.getElementById('mcDot');
        if(dot){ dot.className='dot'+(d.online?'':' off'); }
        var s=document.getElementById('mcState');
        if(s) s.textContent=d.online?(EN?'Online':'在线'):(EN?'Offline':'离线');
        var p=document.getElementById('mcPlayers');
        if(p) p.textContent='('+d.players_online+' / '+d.players_max+')';
      }).catch(function(){});
  }
  setInterval(refresh, 20000);
})();
</script>"""


def minecraft_page(cfg: dict, user: dict, st: dict) -> str:
    online = bool(st.get("online"))
    addr = str(st.get("address") or "25565")
    lan_addr = str(st.get("lan") or f"127.0.0.1:{addr}")
    ext_addr = str(st.get("public") or "")

    favicon = st.get("favicon") or ""
    favicon_html = (f'<img src="{escape(favicon)}" alt="" '
                    'style="width:64px;height:64px;border-radius:12px;image-rendering:pixelated">'
                    if favicon else
                    '<div style="width:64px;height:64px;border-radius:12px;background:var(--bg-input);'
                    'display:flex;align-items:center;justify-content:center;font-size:26px">⛏</div>')

    sample = st.get("sample") or []
    players_html = ("".join(
        f'<span class="tag">{escape(p.get("name", ""))}</span>' for p in sample)
        if sample else '<span class="small muted">当前没有玩家在线</span>')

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
    mods_html = "".join(f'<span class="tag">{escape(m)}</span>' for m in mods[:60])

    def addr_box(label, value, hint=""):
        return f"""<div style="margin-top:10px">
      <div class="small muted">{escape(label)}</div>
      <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin-top:4px">
        <code style="font-family:ui-monospace,Menlo,monospace;font-size:13px;background:var(--bg-input);
          padding:6px 10px;border-radius:8px">{escape(value)}</code>
        <button class="btn ghost sm" type="button" data-copyaddr="{escape(value)}">{L.tx("复制", "mc.copy")}</button>
      </div>
      {f'<div class="small muted" style="margin-top:4px">{escape(hint)}</div>' if hint else ''}
    </div>"""

    ext_html = (addr_box(L.tx("外网地址（需服务器侧 TCP 隧道已开启）", "mc.ext"), ext_addr)
                if ext_addr else
                f'<div class="small muted" style="margin-top:10px">'
                f'{L.tx("外网地址尚未配置，当前只能在同一局域网内直连。", "mc.ext_missing")}</div>')

    players_empty = L.tx("当前没有玩家在线", "mc.nobody")
    players_html = ("".join(
        f'<span class="tag">{escape(p.get("name", ""))}</span>' for p in sample)
        if sample else f'<span class="small muted">{players_empty}</span>')

    body = f"""<main class="wrap">
  <div class="panel" style="display:flex;gap:18px;align-items:center;flex-wrap:wrap">
    {favicon_html}
    <div style="flex:1;min-width:220px">
      <div class="sec-kicker">MINECRAFT · FORGE 1.20.1</div>
      <h1 style="margin:6px 0 4px">{escape(st.get("motd") or L.tx("Minecraft 服务器", "mc.motd_fallback"))}</h1>
      <div class="small muted">{L.tx("服务器状态", "mc.status")} <span id="mcDot" class="dot{"" if online else " off"}"></span>
        <b id="mcState">{L.tx("在线", "mc.online") if online else L.tx("离线", "mc.offline")}</b>
        <span id="mcPlayers">({st.get('players_online', 0)} / {st.get('players_max', 0)})</span>
        · {L.tx("版本", "mc.status")} {escape(st.get('version') or L.tx('未知', 'mc.unknown'))} · {L.tx("模组", "mc.mods")} {st.get('mods', 0)}</div>
    </div>
    <a class="btn" href="https://codeload.github.com/A113NWu/MultipleUni/zip/refs/heads/minecraft-modpack" target="_blank" rel="noopener">{L.tx("下载客户端整合包", "mc.download")}</a>
  </div>

  <div class="panel" style="margin-top:16px">
    <h2 style="margin-top:0">{L.tx("加入地址", "mc.join")}</h2>
    <p class="small muted" style="margin-top:0">{L.tx("Minecraft 客户端只认「主机:端口」，不能直接用网页地址进服。下面的地址复制后填到游戏里的「多人游戏 → 添加服务器」即可。", "mc.join_note")}</p>
    {addr_box(L.tx("局域网直连（同一 WiFi 下可用）", "mc.lan"), lan_addr)}
    {ext_html}
  </div>

  <div class="panel" style="margin-top:16px">
    <h2 style="margin-top:0">{L.tx("怎么加入", "mc.steps")}</h2>
    <ol class="small" style="line-height:1.9;margin:0;padding-left:18px">
      <li>{L.tx("安装 Forge 1.20.1 并导入与本服相同的模组（见下方列表，缺模组会被拒绝进入）", "mc.step1")}</li>
      <li>{L.tx("启动游戏 → 多人游戏 → 添加服务器", "mc.step2")}</li>
      <li>{L.tx("服务器地址填上面复制到的「主机:端口」，然后双击进入", "mc.step3")}</li>
    </ol>
  </div>

  <div class="panel" style="margin-top:16px">
    <h2 style="margin-top:0">{L.tx("在线玩家", "mc.players")}</h2>
    {players_html}
  </div>

  <div class="panel" style="margin-top:16px">
    <h2 style="margin-top:0">{L.tx("模组列表", "mc.mods")}（{st.get('mods', 0)}）</h2>
    <p class="small muted" style="margin-top:0">{L.tx("这是 Forge 1.20.1 整合服，客户端需要安装同样的模组才能进入。", "mc.mods_note")}</p>
    <div class="tags">{mods_html}</div>
  </div>
</main>{MC_JS}"""
    return layout("MC 服务器", body, cfg, user, "mc")


OPS_JS = r"""<script>(function(){
  var form=document.getElementById('opsRequestForm');
  if(form) form.onsubmit=async function(e){
    e.preventDefault();
    var ta=document.getElementById('opsRequestText');
    var text=(ta.value||'').trim(); if(!text) return;
    var btn=form.querySelector('button[type=submit]');
    btn.disabled=true; btn.textContent='提交中…';
    var r=await fetch('/ops-api/request',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({text:text})});
    var d={}; try{ d=await r.json(); }catch(e2){}
    btn.disabled=false; btn.textContent='提交需求';
    if(r.ok){ ta.value=''; PortalUI.alert(d.reply||'已提交',{title:'Aize 已回应'}).then(function(){location.reload();}); }
    else PortalUI.toast(d.error||'提交失败','err');
  };
  function act(id, kind){
    return fetch('/ops-api/'+kind,{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({id:id})}).then(function(r){return r.json().then(function(d){return {ok:r.ok,d:d};});});
  }
  document.querySelectorAll('[data-approve]').forEach(function(b){
    b.onclick=async function(){
      if(!(await PortalUI.confirm('通过并执行这个敏感操作？'))) return;
      var r=await act(parseInt(b.dataset.approve),'approve');
      if(r.ok){ PortalUI.toast('已执行','ok'); location.reload(); }
      else PortalUI.toast((r.d&&r.d.error)||'执行失败','err');
    };
  });
  document.querySelectorAll('[data-reject]').forEach(function(b){
    b.onclick=async function(){
      var r=await act(parseInt(b.dataset.reject),'reject');
      if(r.ok){ location.reload(); } else PortalUI.toast('操作失败','err');
    };
  });
  function execOps(body){
    return fetch('/ops-api/exec',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify(body)}).then(function(r){return r.json().then(function(d){return {ok:r.ok,d:d};});});
  }
  function showExec(r){
    var out=document.getElementById('opsOutput');
    if(!r.ok){ PortalUI.toast((r.d&&r.d.error)||'执行失败','err'); return; }
    if(r.d.status==='pending'){ PortalUI.alert(r.d.message||'已提交审批',{title:'需要审批'}); return; }
    if(out){ out.hidden=false; out.textContent=(r.d.output||'').slice(0,4000); }
  }
  document.querySelectorAll('[data-ops-action]').forEach(function(b){
    b.onclick=async function(){
      b.disabled=true;
      try{ showExec(await execOps({action:b.dataset.opsAction})); }
      finally{ b.disabled=false; }
    };
  });
  var ef=document.getElementById('opsExecForm');
  if(ef) ef.onsubmit=async function(e){
    e.preventDefault();
    var cmd=document.getElementById('opsCmd').value.trim(); if(!cmd) return;
    showExec(await execOps({command:cmd}));
  };
})();
</script>"""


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
        f'<div class="ops-check {"ok" if v else "bad"}"><span class="dot{"" if v else " off"}"></span>'
        f'{escape(name)}<b>{good(v)}</b></div>' for name, v in checks)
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
        approval_rows += f"""<div class="ops-row">
        <div class="grow"><b>#{a.get('id')} {escape(label)}</b>
        <div class="sub">{escape(a.get('requester',''))} · {escape(a.get('reason',''))} · {_rel_time(a.get('created'))}</div></div>
        <button class="btn sm" type="button" data-approve="{a.get('id')}">通过并执行</button>
        <button class="btn ghost sm" type="button" data-reject="{a.get('id')}">拒绝</button></div>"""
    if not approval_rows:
        approval_rows = '<p class="small muted">没有待审批的敏感操作。</p>'
    request_rows = ""
    for r in (state.get("requests") or [])[:20]:
        request_rows += f"""<div class="ops-row"><div class="grow">
        <b>{escape(r.get('name',''))}</b><div class="sub">{escape(r.get('text',''))}</div>
        <div class="sub">Aize：{escape(r.get('reply') or '处理中')} · {_rel_time(r.get('created'))}</div></div></div>"""
    if not request_rows:
        request_rows = '<p class="small muted">还没有人提交需求。</p>'
    log_rows = ""
    for item in (state.get("log") or [])[:20]:
        cls = "bad" if item.get("kind") == "err" else ""
        log_rows += f'<div class="ops-log {cls}"><span>{_rel_time(item.get("ts"))}</span>{escape(item.get("text",""))}</div>'
    if not log_rows:
        log_rows = '<p class="small muted">暂无运维日志。</p>'
    admin_block = ""
    if user.get("is_admin"):
        admin_block = f"""<section class="chapter"><div class="sec-head">
      <div><span class="sec-kicker">APPROVALS</span><h2>敏感操作审批</h2></div><span class="sec-line"></span></div>
      <div class="panel ops-list">{approval_rows}</div>
      <div class="panel" style="margin-top:14px"><h2>管理员控制台</h2>
        <p class="small muted">只读命令直接执行；重启、写操作等敏感命令会进入上方审批队列。</p>
        <div class="composer-tools" style="margin:10px 0">
          <button class="chip-pick" type="button" data-ops-action="health">健康检查</button>
          <button class="chip-pick" type="button" data-ops-action="disk">磁盘</button>
          <button class="chip-pick" type="button" data-ops-action="memory">内存</button>
          <button class="chip-pick" type="button" data-ops-action="wake">唤醒服务</button>
          <button class="chip-pick" type="button" data-ops-action="cleanup_logs">清理日志</button>
          <button class="chip-pick" type="button" data-ops-action="sync_federation">同步联邦</button>
          <button class="chip-pick" type="button" data-ops-action="restart_portal">重启门户</button>
          <button class="chip-pick" type="button" data-ops-action="restart_humanaize">重启 Humanaize</button>
          <button class="chip-pick" type="button" data-ops-action="restart_llama">重启 llama</button>
        </div>
        <form id="opsExecForm">
          <div class="row"><label class="field" style="flex:1">执行命令
            <input id="opsCmd" placeholder="例如：df -h /home/allenwu/homeserver"></label></div>
          <button class="btn ghost" type="submit" style="margin-top:8px">执行 / 提交审批</button>
        </form>
        <pre class="ops-output" id="opsOutput" hidden></pre>
      </div></section>"""
    body = f"""<main class="wrap">
  <section class="hero" style="padding-bottom:14px"><div class="sec-kicker">AI OPERATIONS</div>
  <h1>Aize 运维</h1><p>Aize 会在后台巡检服务器、回应大家的需求；涉及重启等敏感操作时，会先交给管理员审批。</p></section>
  <div class="panel">
    <div class="ops-checks">{check_html}</div>
    <div class="ops-meta"><span>{disk_html}</span><span>{mem_html}</span>
      <span>{L.tx(f"待审批 {health.get('pending_approvals', 0)} · 待处理需求 {health.get('open_requests', 0)}", "ops.pending", a=health.get('pending_approvals', 0), b=health.get('open_requests', 0))}</span></div>
  </div>
  <section class="chapter"><div class="sec-head"><div><span class="sec-kicker">REQUEST</span>
    <h2>向 Aize 提需求</h2></div><span class="sec-line"></span></div>
    <form class="panel" id="opsRequestForm">
      <label class="field">说说你需要什么帮助<textarea id="opsRequestText" style="min-height:100px" placeholder="例如：服务器好像打不开了 / 帮我看看磁盘 / 清理一下日志 / 重启门户"></textarea></label>
      <div style="margin-top:12px"><button class="btn" type="submit">提交需求</button></div>
      <p class="small muted">Aize 会先做安全检查；重启等敏感操作会进入上方审批队列。</p>
    </form>
  </section>
  {admin_block}
  <section class="chapter"><div class="sec-head"><div><span class="sec-kicker">REQUESTS</span><h2>最近需求</h2></div><span class="sec-line"></span></div>
    <div class="panel ops-list">{request_rows}</div></section>
  <section class="chapter"><div class="sec-head"><div><span class="sec-kicker">LOG</span><h2>运维日志</h2></div><span class="sec-line"></span></div>
    <div class="panel ops-list">{log_rows}</div></section>
</main>{OPS_JS}"""
    return layout("Aize 运维", body, cfg, user, "ops")


INBOX_JS = r"""<script>
(function(){
  function post(url, data){
    return fetch(url,{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify(data||{})}).then(function(r){return r.json().then(function(d){return {ok:r.ok,d:d};});});
  }
  var all=document.getElementById('inboxReadAll');
  if(all) all.onclick=async function(){
    var r=await post('/notify-api/read',{});
    if(r.ok) location.reload(); else PortalUI.toast('操作失败','err');
  };
  document.querySelectorAll('[data-nread]').forEach(function(b){
    b.onclick=async function(){
      var r=await post('/notify-api/read',{id:parseInt(b.dataset.nread)});
      if(r.ok) location.reload();
    };
  });
  document.querySelectorAll('[data-ndel]').forEach(function(b){
    b.onclick=async function(){
      var r=await post('/notify-api/delete',{id:parseInt(b.dataset.ndel)});
      if(r.ok) location.reload(); else PortalUI.toast('删除失败','err');
    };
  });
})();
</script>"""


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
        rows += f"""<a class="dm-row" href="/dm/{t.get('peer')}">
      <div class="dm-ava">{_avatar(peer or {"username": name}, 40)}</div>
      <div class="grow"><div class="dm-name">{name}{f'<span class="dm-badge">{unread}</span>' if unread else ''}</div>
      <div class="sub">{last}</div></div>
      <div class="dm-time">{_rel_time(t.get('last_time'))}</div></a>"""
    return rows


def inbox_page(cfg: dict, user: dict, items, threads=None) -> str:
    icons = {"like": "♥", "comment": "💬", "follow": "＋", "system": "•", "sms": "✆"}
    rows = []
    for it in items:
        kind = it.get("kind") or "system"
        link = it.get("link") or "/"
        unread = not it.get("read")
        rows.append(f"""<div class="inbox-row{' unread' if unread else ''}">
      <div class="inbox-ico {escape(kind)}">{icons.get(kind, '•')}</div>
      <div class="grow"><a href="{escape(link)}">{assets_text_html(str(it.get('text') or ''))}</a>
      <div class="sub">{escape(it.get('actor') or '')} · {_rel_time(it.get('created'))}</div></div>
      {f'<button class="pill" type="button" data-nread="{it.get("id")}">已读</button>' if unread else ''}
      <button class="danger-link" type="button" data-ndel="{it.get('id')}">删除</button>
    </div>""")
    if not rows:
        rows.append('<div class="panel muted">还没有通知。收到点赞、评论或关注时会出现在这里。</div>')
    dm_rows = _dm_thread_rows(threads)
    if not dm_rows:
        dm_rows = '<div class="panel muted">还没有会话。输入用户名称或从 TA 的主页开始私信。</div>'
    body = f"""<main class="wrap">
  <section class="blog-hero">
    <div><div class="sec-kicker">INBOX</div><h1>消息通知</h1>
    <p>通知和私信都汇集在这里。</p></div>
    <div><button class="btn ghost" type="button" id="inboxReadAll">全部标记已读</button></div>
  </section>
  <section class="chapter">
    <div class="sec-head"><div><span class="sec-kicker">NOTIFICATIONS</span><h2>通知</h2></div><span class="sec-line"></span></div>
    <div class="panel inbox-list">{''.join(rows)}</div>
  </section>
  <section class="chapter">
    <div class="sec-head"><div><span class="sec-kicker">DIRECT MESSAGE</span><h2>私信</h2></div><span class="sec-line"></span></div>
    <form class="panel" method="get" action="/dm" style="margin-bottom:14px">
      <div class="row" style="align-items:flex-end;gap:10px">
        <label class="field" style="flex:1">发起私信<input name="to" placeholder="输入用户名称"></label>
        <button class="btn ghost" type="submit">开始聊天</button>
      </div>
    </form>
    <div class="dm-list">{dm_rows}</div>
  </section>
</main>{INBOX_JS}"""
    return layout("消息通知", body, cfg, user, "inbox")


def feedback_page(cfg: dict, user: dict, requests) -> str:
    rows = ""
    for r in requests[:30]:
        rows += f"""<div class="ops-row"><div class="grow">
        <b>{escape(r.get('text',''))}</b>
        <div class="sub">Aize：{escape(r.get('reply') or '处理中')} · {_rel_time(r.get('created'))}</div>
        </div></div>"""
    if not rows:
        rows = '<p class="small muted">还没有提交过反馈。</p>'
    body = f"""<main class="wrap">
  <section class="hero" style="padding-bottom:14px"><div class="sec-kicker">FEEDBACK</div>
  <h1>反馈</h1><p>遇到问题或有建议？告诉 Aize，她会先处理，必要时转交管理员。</p></section>
  <form class="panel" id="opsRequestForm">
    <label class="field">你想反馈什么<textarea id="opsRequestText" style="min-height:110px" placeholder="例如：聊天室发不出消息 / 网盘打不开 / 希望能加个夜间模式"></textarea></label>
    <div style="margin-top:12px"><button class="btn" type="submit">提交反馈</button></div>
    <p class="small muted">重启、清理等敏感操作会先交给管理员审批，你可以在下方看到回复。</p>
  </form>
  <section class="chapter"><div class="sec-head"><div><span class="sec-kicker">HISTORY</span>
    <h2>我的反馈</h2></div><span class="sec-line"></span></div>
    <div class="panel ops-list">{rows}</div></section>
</main>{OPS_JS}"""
    return layout("反馈", body, cfg, user, "feedback")


DM_JS = r"""<script>
(function(){
  var box=document.getElementById('dmMsgs');
  if(!box) return;
  var peer=box.dataset.peer, me=box.dataset.me;
  var last=parseInt(box.dataset.last||'0',10)||0;
  function append(m){
    var row=document.createElement('div');
    row.className='dm-msg'+(String(m.from)===String(me)?' me':'');
    var bubble=document.createElement('div');
    bubble.className='dm-bubble';
    bubble.textContent=m.text;
    var time=document.createElement('div');
    time.className='dm-time';
    time.textContent=new Date((m.created||0)*1000).toLocaleTimeString();
    row.appendChild(bubble); row.appendChild(time); box.appendChild(row);
    last=Math.max(last,parseInt(m.id||0,10)||0);
  }
  function poll(){
    fetch('/dm-api/thread?id='+encodeURIComponent(peer)+'&after='+last,{cache:'no-store'})
      .then(function(r){return r.json();})
      .then(function(d){
        (d.messages||[]).forEach(append);
        box.scrollTop=box.scrollHeight;
      }).catch(function(){});
  }
  box.scrollTop=box.scrollHeight;
  setInterval(poll,4000);
  var form=document.getElementById('dmForm');
  if(form) form.onsubmit=async function(e){
    e.preventDefault();
    var input=document.getElementById('dmInput');
    var text=(input.value||'').trim();
    if(!text) return;
    input.value='';
    var r=await fetch('/dm-api/send',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({to:parseInt(peer,10),text:text})});
    if(r.ok){ poll(); }
    else { PortalUI.toast('发送失败','err'); }
  };
})();
</script>"""


def dm_page(cfg: dict, user: dict, threads) -> str:
    rows = _dm_thread_rows(threads)
    if not rows:
        rows = '<div class="panel muted">还没有会话。输入用户名称或从 TA 的主页开始私信。</div>'
    body = f"""<main class="wrap">
  <section class="blog-hero"><div><div class="sec-kicker">DIRECT MESSAGE</div><h1>私信</h1>
  <p>一对一会话，只有你和对方能看到。</p></div></section>
  <form class="panel" method="get" action="/dm" style="margin-bottom:14px">
    <div class="row" style="align-items:flex-end;gap:10px">
      <label class="field" style="flex:1">发起私信<input name="to" placeholder="输入用户名称"></label>
      <button class="btn ghost" type="submit">开始聊天</button>
    </div>
  </form>
  <div class="dm-list">{rows}</div>
</main>"""
    return layout("私信", body, cfg, user, "dm")


def dm_thread_page(cfg: dict, user: dict, peer: dict, messages) -> str:
    msgs_html = []
    for m in messages:
        mine = str(m.get("from")) == str(user.get("id"))
        msgs_html.append(
            f'<div class="dm-msg{" me" if mine else ""}">'
            f'<div class="dm-bubble">{escape(m.get("text", ""))}</div>'
            f'<div class="dm-time">{_rel_time(m.get("created"))}</div></div>')
    last_id = int(messages[-1]["id"]) if messages else 0
    title = escape(peer.get("username") or "私信")
    body = f"""<main class="wrap">
  <section class="dm-head"><a class="dm-back" href="/dm">← 私信</a>
    <a class="dm-peer" href="/user/{peer.get('id')}">{_avatar(peer, 30)}<span>{title}</span></a></section>
  <div class="dm-thread" id="dmMsgs" data-peer="{peer.get('id')}" data-me="{user.get('id')}" data-last="{last_id}">
    {''.join(msgs_html) if msgs_html else '<p class="small muted">还没有消息，打个招呼吧。</p>'}
  </div>
  <form class="dm-form" id="dmForm">
    <input id="dmInput" maxlength="2000" placeholder="输入私信内容…" autocomplete="off">
    <button class="btn" type="submit">发送</button>
  </form>
</main>{DM_JS}"""
    return layout("私信 · " + (peer.get("username") or ""), body, cfg, user, "dm")


APP_RELEASE_BASE = "https://github.com/A113NWu/MultipleUni/releases/latest/download"
APP_RELEASE_PAGE = "https://github.com/A113NWu/MultipleUni/releases/latest"


def download_page(cfg: dict, user: dict) -> str:
    android_url = f"{APP_RELEASE_BASE}/MultipleUni-Android.apk"
    windows_url = f"{APP_RELEASE_BASE}/MultipleUni-Setup.exe"
    body = f"""<main class="wrap">
  <section class="hero" style="padding-bottom:16px">
    <div class="sec-kicker">DOWNLOAD CENTER</div>
    <h1>下载中心</h1>
    <p>选择你的平台下载 MultipleUni 客户端，链接会自动指向 GitHub Release 上的最新版本。</p>
  </section>
  <div class="grid">
    <div class="card dl-card">
      <div class="icon"><img class="dl-icon" src="/icons/android.svg" alt="Android"></div>
      <h3>Android 客户端</h3>
      <p>Kotlin + Jetpack Compose 原生应用：首页与社交动态、博客、MC 状态、活动、聊天室、联邦、云盘、消息通知与个人中心。</p>
      <div class="tags"><span class="tag">Android 7.0+</span><span class="tag">APK</span><span class="tag">原生</span></div>
      <div class="foot"><a class="btn" href="{android_url}" target="_blank" rel="noopener">下载 Android 版</a></div>
    </div>
    <div class="card dl-card">
      <div class="icon"><img class="dl-icon" src="/icons/windows.svg" alt="Windows"></div>
      <h3>Windows 客户端</h3>
      <p>独立桌面窗口，完整呈现网页版所有功能，支持自定义服务器地址；同一套 UI，与站点保持同步更新。</p>
      <div class="tags"><span class="tag">Windows 10/11</span><span class="tag">x64</span><span class="tag">EXE 安装包</span></div>
      <div class="foot"><a class="btn" href="{windows_url}" target="_blank" rel="noopener">下载 Windows 安装包</a></div>
    </div>
  </div>
  <section class="chapter" style="margin-top:26px">
    <div class="sec-head"><div><span class="sec-kicker">MORE</span><h2>安装说明</h2></div><span class="sec-line"></span></div>
    <div class="panel">
      <p class="small muted">Android：下载 APK 后按提示允许安装未知来源应用即可；也可以继续使用手机浏览器访问站点。</p>
      <p class="small muted">Windows：下载 .exe 安装包后双击运行，按安装向导完成安装；首次启动可填写你的服务器地址。</p>
      <p class="small muted" style="margin-top:10px"><a href="{APP_RELEASE_PAGE}" target="_blank" rel="noopener">前往 GitHub Releases 查看全部版本与更新说明</a></p>
    </div>
  </section>
</main>"""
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
        rows += (f'<div class="kv" style="align-items:flex-start;gap:16px">'
                 f'<span style="white-space:nowrap"><b>{e["method"]}</b> <code>{escape(e["path"])}</code></span>'
                 f'<span class="small muted" style="text-align:right">{escape(e["desc"])}</span></div>')
    body = f"""<main class="wrap">
  <section class="hero" style="padding-bottom:14px"><div class="sec-kicker">API · FRONTEND / BACKEND</div>
    <h1>MultipleUni API</h1>
    <p>前后端分离接口文档：所有页面数据均通过 JSON API 提供，外部前端、AI 工具或移动端可直接调用。</p></section>
  <div class="settings-sec">
    <h3>认证方式</h3>
    <div class="kv"><span>网页会话</span><span>{escape(data["auth"]["cookie"])}</span></div>
    <div class="kv"><span>API Token</span><span>{escape(data["auth"]["token"])}</span></div>
    <div class="kv"><span>跨域 CORS</span><span>{escape(", ".join(str(x) for x in data["cors"]))}</span></div>
    <div class="kv"><span>MCP 端点</span><code>{escape(data["mcp_url"])}</code></div>
    <p class="small muted" style="margin-top:10px">Token 可在 <a href="/settings">设置 → AI 与 MCP</a> 中创建；支持 <code>Authorization: Bearer</code> 请求头，也支持 JSON 文档 <a href="/api/docs.json">/api/docs.json</a>。</p>
  </div>
  <div class="settings-sec" style="margin-top:16px">
    <h3>接口列表</h3>
    <div class="kv" style="align-items:flex-start"><span><b>GET</b> <code>/api/docs.json</code></span><span class="small muted">机器可读接口清单</span></div>
    {rows}
  </div>
  <div class="settings-sec" style="margin-top:16px">
    <h3>前端扩展说明</h3>
    <p class="small muted">后端只负责 JSON API 与静态资源服务，任何独立前端（Web / 桌面 / 移动端）都可以通过上述接口登录并读写数据；<code>/Assets/</code> 目录用于加载动画与提示图片，<code>/download</code> 为客户端下载中心。</p>
    <div class="mcp-code">curl -H "Authorization: Bearer &lt;token&gt;" {escape(data["docs_url"].replace("/api/docs", "/api/sidebar"))}</div>
  </div>
</main>"""
    return layout("API 文档", body, cfg, user, "")


def activities_page(cfg: dict, user: dict, items) -> str:
    cards = []
    for a in items:
        state = activities_state_text(a)
        cls = "" if a.get("enabled", True) else " disabled"
        pill_cls = "ok" if state == "进行中" else "off"
        start = escape((a.get("start") or "").replace("T", " ") or L.tx("立即", "time.now"))
        deadline = escape((a.get("deadline") or "").replace("T", " ") or L.tx("未设置", "common.unset"))
        cards.append(f"""<a class="activity-card{cls}" href="/activity/{a['id']}">
  <span class="k">ACTIVITY · {escape(a.get('kind', 'photo').upper())}</span>
  <h3>{escape(a.get('title', '活动'))}</h3>
  <p>{escape(a.get('subtitle') or '')}</p>
  <div class="meta"><span class="pill {pill_cls}">{state}</span>
    <span class="pill">开始 {start}</span><span class="pill">截止 {deadline}</span></div>
</a>""")
    if not cards:
        cards.append('<div class="panel muted">暂时没有活动。</div>')
    body = f"""<main class="wrap">
  <section class="hero" style="padding-bottom:12px">
    <div class="sec-kicker">ACTIVITY CENTER</div>
    <h1>活动中心</h1>
    <p>摄影比赛、图文活动都在这里；也可以从首页入口直接进入。</p>
  </section>
  <div class="activity-grid">{''.join(cards)}</div>
</main>"""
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
    body = f"""<main class="wrap">
  <section class="hero" style="padding-bottom:12px">
    <div class="sec-kicker">ACTIVITY</div>
    <h1>{escape(item.get('title', '活动'))}</h1>
    <p>{escape(item.get('subtitle') or '')}</p>
    <div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:14px">
      <span class="pill {cls}">{state}</span>
      <span class="pill">{L.tx('开始', 'contest.start')} {escape((item.get('start') or '').replace('T', ' ') or L.tx('立即', 'time.now'))}</span>
      <span class="pill">{L.tx('截止', 'contest.deadline')} {escape((item.get('deadline') or '').replace('T', ' ') or L.tx('未设置', 'common.unset'))}</span>
    </div>
  </section>
  <article class="chapter-body article">{desc or '<p class="muted">活动介绍待补充。</p>'}</article>
  {f'<section class="chapter"><div class="sec-head"><div><span class="sec-kicker">RULES</span><h2>活动规则</h2></div><span class="sec-line"></span></div><article class="chapter-body article">{rules}</article></section>' if rules else ''}
</main>"""
    return mobile_layout(item.get("title", "活动"), body, cfg, user, "activity") if mobile \
        else layout(item.get("title", "活动"), body, cfg, user, "activities")


# ---------------- 手机版 ----------------

def mobile_layout(title: str, body: str, cfg: dict, user: dict = None, tab: str = "social") -> str:
    site = escape(cfg.get("site_title", "个人空间"))
    logo_url = _brand_url(cfg, "site_logo")
    bg_url = _brand_url(cfg, "site_background")
    mark_html = (f'<span class="mark has-logo"><img src="{escape(logo_url)}" alt=""></span>'
                 if logo_url else '<span class="mark">M</span>')
    fav_html = f'<link rel="icon" href="{escape(logo_url)}">' if logo_url else ''
    body_cls = "mobile has-site-bg" if bg_url else "mobile"
    body_style = f' style="--site-bg-image:url(\'{escape(bg_url)}\')"' if bg_url else ''
    av = _avatar(user, 26) if user else '<a class="pill" href="/login?next=/m">登录</a>'
    unread = (NT.unread_count(user.get("id")) + DM.unread(user.get("id"))) if user else 0
    m_badge = (f'<span class="bell-badge">{unread if unread < 100 else "99+"}</span>'
               if unread else "")
    m_bell = (f'<a class="bell" href="/inbox" title="消息通知" aria-label="消息通知">'
              '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" '
              'stroke="currentColor" stroke-width="1.8" stroke-linecap="round" '
              'stroke-linejoin="round"><path d="M18 8a6 6 0 0 0-12 0c0 7-3 9-3 9h18s-3-2-3-9"/>'
              '<path d="M13.7 21a2 2 0 0 1-3.4 0"/></svg>'
              f'{m_badge}</a>') if user else ""

    def nav(href, icon, label, key):
        on = ' class="on"' if tab == key else ""
        return f'<a href="{href}"{on}><span class="ic">{icon}</span><span>{label}</span></a>'

    return f"""<!doctype html>
<html lang="zh-CN"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<meta name="theme-color" content="#0e0e10">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">
<title>{escape(title)} · {site}</title>
<link rel="manifest" href="/manifest.webmanifest">{fav_html}
<link rel="apple-touch-icon" href="{escape(logo_url) if logo_url else '/app-icon.svg'}">
<link rel="stylesheet" href="/portal.css">
<script>(function(){{try{{var t=localStorage.getItem('mu_theme');if(!t){{t=window.matchMedia&&window.matchMedia('(prefers-color-scheme: light)').matches?'light':'dark';}}document.documentElement.setAttribute('data-theme',t);}}catch(e){{}}}})();</script>
</head><body class="{body_cls}"{body_style}>
<div class="m-topbar"><a class="brand" href="/m"><span class="wordmark">{site}</span></a>
  <div class="spacer"></div>
  <button class="theme-toggle" type="button" id="themeToggle" title="切换亮色/暗色">☾</button>
  {m_bell}
  {av}</div>
<div class="m-wrap">{body}</div>
<nav class="m-nav">
  {nav("/m", "◎", "动态", "social")}
  {nav("/m/activity", "◆", "活动", "activity")}
  {nav("/chat-room", "✳", "聊天", "chat")}
  {nav("/blog", "▤", "博客", "blog")}
  {nav("/federation", "⇄", "联邦", "federation")}
  {nav("/files", "☁", "网盘", "cloud")}
  {nav("/settings", "◔", "我的", "me")}
</nav>
{UI_MODALS}{UI_JS}{SOCIAL_JS}
</body></html>"""


def mobile_social_page(cfg: dict, user: dict, feed) -> str:
    body = f"""<section class="social-hero">
    <div><div class="sec-kicker">SOCIAL</div><h1>动态</h1></div>
  </section>
  {_social_feed_html(user, feed, cfg)}"""
    return mobile_layout("动态", body, cfg, user, "social")


def mobile_activities_page(cfg: dict, user: dict, items) -> str:
    cards = []
    for a in items:
        state = activities_state_text(a)
        pill_cls = "ok" if state == "进行中" else "off"
        cards.append(f"""<a class="activity-card" href="/m/activity/{a['id']}">
  <span class="k">ACTIVITY</span><h3>{escape(a.get('title', '活动'))}</h3>
  <p>{escape(a.get('subtitle') or '')}</p>
  <div class="meta"><span class="pill {pill_cls}">{state}</span></div></a>""")
    if not cards:
        cards.append('<div class="panel muted">暂时没有活动。</div>')
    body = f"""<section class="social-hero"><div><div class="sec-kicker">ACTIVITY</div><h1>活动</h1></div></section>
  <div class="activity-grid">{''.join(cards)}</div>"""
    return mobile_layout("活动", body, cfg, user, "activity")
