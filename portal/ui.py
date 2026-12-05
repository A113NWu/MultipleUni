# -*- coding: utf-8 -*-
"""門戶頁面模板（沿用 Humanaize 的深色視覺語言）。"""

from html import escape
import json

CSS = r"""
:root{
  --bg:#0e0e10;--bg-elev:#161619;--bg-sidebar:#17171a;--bg-input:#1d1d21;
  --bg-hover:#242429;--border:#2a2a2f;--border-strong:#35353b;
  --text:#ececef;--muted:#98989f;--accent:#a9b4ff;--accent-deep:#7d8cf0;
  --danger:#f2685e;--ok:#63d2a5;--radius:12px;
  --shadow:0 18px 50px rgba(0,0,0,.45);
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
  position:sticky;top:0;z-index:20;display:flex;align-items:center;gap:16px;
  padding:14px 28px;background:rgba(14,14,16,.82);backdrop-filter:blur(14px);
  border-bottom:1px solid var(--border);
}
.brand{display:flex;align-items:center;gap:10px;font-weight:700;letter-spacing:.14em;font-size:13px}
.brand .mark{
  width:30px;height:30px;border-radius:9px;display:grid;place-items:center;font-size:15px;
  background:linear-gradient(145deg,var(--accent),var(--accent-deep));color:#141420;font-weight:800;
}
.nav{display:flex;gap:4px;margin-left:8px;flex-wrap:wrap}
.nav a{padding:7px 12px;border-radius:9px;color:var(--muted);font-size:13px}
.nav a:hover{background:var(--bg-hover);color:var(--text)}
.nav a.on{background:var(--bg-hover);color:var(--text)}
.spacer{flex:1}
.pill{
  font-size:12px;padding:3px 9px;border-radius:999px;border:1px solid var(--border-strong);
  color:var(--muted);white-space:nowrap
}
.pill.ok{color:var(--ok);border-color:rgba(99,210,165,.35)}
.pill.off{color:var(--danger);border-color:rgba(242,104,94,.35)}
.wrap{max-width:1080px;margin:0 auto;padding:38px 24px 70px}
.hero{padding:26px 0 30px}
.hero h1{font-size:clamp(28px,4vw,44px);margin:0 0 10px;letter-spacing:-.02em}
.hero p{color:var(--muted);margin:0;max-width:640px;font-size:15px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(250px,1fr));gap:16px;margin-top:26px}
.card{
  display:block;background:linear-gradient(180deg,var(--bg-elev),#131316);
  border:1px solid var(--border);border-radius:var(--radius);padding:22px;
  transition:transform .18s ease,border-color .18s ease,box-shadow .18s ease;
}
.card:hover{transform:translateY(-3px);border-color:var(--border-strong);box-shadow:var(--shadow);color:var(--text)}
.card .icon{font-size:22px;margin-bottom:12px}
.card h3{margin:0 0 6px;font-size:16px}
.card p{margin:0;color:var(--muted);font-size:13px}
.card .foot{margin-top:14px;font-size:12px;color:var(--muted);display:flex;align-items:center;gap:8px}
.card.disabled{opacity:.5;pointer-events:none}
.dot{width:7px;height:7px;border-radius:50%;background:var(--ok);display:inline-block}
.dot.off{background:var(--danger)}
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
.tabs{display:flex;gap:6px;flex-wrap:wrap;margin-bottom:20px;border-bottom:1px solid var(--border);padding-bottom:12px}
.tabs button{background:none;border:1px solid transparent;color:var(--muted);padding:8px 14px;border-radius:9px;cursor:pointer;font-size:13px}
.tabs button.on{background:var(--bg-hover);color:var(--text);border-color:var(--border)}
.tabpane{display:none}
.tabpane.on{display:block}
.admin-grid{display:grid;grid-template-columns:1fr 1fr;gap:18px}
@media(max-width:820px){.admin-grid{grid-template-columns:1fr}.wrap{padding:26px 16px 60px}.topbar{padding:12px 16px}}
.kv{display:flex;justify-content:space-between;gap:14px;padding:9px 0;border-bottom:1px dashed var(--border);font-size:13px}
.kv:last-child{border-bottom:0}
.kv span:first-child{color:var(--muted)}
footer.site{margin-top:46px;padding-top:18px;border-top:1px solid var(--border);color:var(--muted);font-size:12.5px;display:flex;justify-content:space-between;gap:12px;flex-wrap:wrap}
.room{display:flex;flex-direction:column;height:calc(100vh - 190px);min-height:420px;background:var(--bg-elev);border:1px solid var(--border);border-radius:var(--radius);overflow:hidden}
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
.bubble{background:var(--bg-input);border:1px solid var(--border);border-radius:12px;padding:9px 13px;font-size:14px;white-space:pre-wrap;word-break:break-word}
.msg.me .bubble{background:rgba(169,180,255,.12);border-color:rgba(169,180,255,.25)}
.bubble img{max-width:260px;max-height:260px;border-radius:8px;display:block;margin-top:4px;cursor:zoom-in}
.file-card{display:flex;align-items:center;gap:10px;margin-top:6px;padding:9px 12px;border:1px solid var(--border);border-radius:9px;background:var(--bg);color:var(--text);font-size:13px}
.file-card:hover{border-color:var(--border-strong);color:var(--text)}
.del{background:none;border:0;color:var(--muted);cursor:pointer;font-size:11px;padding:0 0 0 4px}
.del:hover{color:var(--danger)}
.composer{border-top:1px solid var(--border);padding:12px 14px;display:flex;gap:10px;align-items:flex-end}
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
.modal{width:100%;max-width:360px;background:var(--bg-elev);border:1px solid var(--border);border-radius:14px;padding:24px;box-shadow:var(--shadow)}
.typing{color:var(--muted);font-size:12px;padding:0 18px 8px;display:none}
.typing.on{display:block}
/* 科幻感 */
body::before{content:"";position:fixed;inset:0;pointer-events:none;z-index:0;
  background-image:linear-gradient(rgba(169,180,255,.04) 1px,transparent 1px),linear-gradient(90deg,rgba(169,180,255,.04) 1px,transparent 1px);
  background-size:64px 64px;-webkit-mask-image:radial-gradient(900px 560px at 75% 0%,#000,transparent 78%);mask-image:radial-gradient(900px 560px at 75% 0%,#000,transparent 78%)}
.topbar,.wrap{position:relative;z-index:1}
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


def layout(title: str, body: str, cfg: dict, user: str = "", active: str = "") -> str:
    site = escape(cfg.get("site_title", "個人空間"))

    def nav(href, label, key):
        cls = ' class="on"' if active == key else ""
        return f'<a href="{href}"{cls}>{label}</a>'

    admin_link = (
        f'<a href="/logout" class="pill">登出 {escape(user)}</a>'
        if user
        else '<a href="/admin" class="pill">管理員</a>'
    )
    return f"""<!doctype html>
<html lang="zh-CN"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{escape(title)} · {site}</title><link rel="stylesheet" href="/portal.css">
</head><body>
<div class="topbar">
  <a class="brand" href="/"><span class="mark">A</span><span>{site}</span></a>
  <nav class="nav">
    {nav("/", "首頁", "home")}
    {nav("/chat", "聊天室", "chat")}
    {nav("/files", "雲盤", "cloud")}
    {nav("/intro", "個人介紹", "intro")}
  </nav>
  <div class="spacer"></div>
  {admin_link}
</div>
{body}
</body></html>"""


def _module_card(key, icon, title, desc, enabled, public, href, online_hint):
    if not enabled:
        return f"""<div class="card disabled"><div class="icon">{icon}</div>
        <h3>{title}</h3><p>{desc}</p>
        <div class="foot"><span class="dot off"></span>未上線</div></div>"""
    access = "公開" if public else "需登入"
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
    if(!tracks.length){ $('nowTitle').textContent='尚未上傳音樂'; $('nowTag').textContent='EMPTY'; return; }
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


def home_page(cfg: dict, user: str) -> str:
    mods = cfg.get("modules", {})
    owner = escape(cfg.get("owner_name", "我"))
    tagline = escape(cfg.get("tagline", ""))
    email = (cfg.get("contact_email") or "").strip()

    cards = [
        _module_card(
            "chat", "✳", "聊天室", "群組聊天：文字、圖片、文件、表情，Aize 也會參與。",
            mods.get("chat", {}).get("enabled", True),
            mods.get("chat", {}).get("public", False),
            "/chat-room", "群聊在線",
        ),
        _module_card(
            "cloud", "☁", "雲盤", "私有文件管理，上傳、預覽、分享一鍵完成。",
            mods.get("cloud", {}).get("enabled", True),
            mods.get("cloud", {}).get("public", False),
            "/files", "FileBrowser 在線",
        ),
        _module_card(
            "intro", "◈", "個人介紹", "我的經歷、技能與聯絡方式。",
            mods.get("intro", {}).get("enabled", True),
            mods.get("intro", {}).get("public", True),
            "/intro", "Markdown 頁面",
        ),
    ]
    mail_card = ""
    if mods.get("mail", {}).get("enabled", True) and email:
        mail_card = f"""<a class="card" href="mailto:{escape(email)}"><div class="icon">✉</div>
        <h3>寫信給我</h3><p>{escape(email)}</p>
        <div class="foot"><span class="dot"></span>個人郵箱</div></a>"""

    body = f"""<main class="wrap">
  <section class="hero">
    <h1>你好，我是 {owner}</h1>
    <p>{tagline}</p>
    {f'<p class="small muted" style="margin-top:10px">聯絡郵箱：<a href="mailto:{escape(email)}">{escape(email)}</a></p>' if email and mods.get("mail", {}).get("enabled", True) else ""}
  </section>
  <section class="music-sec">
    <div class="sec-head"><div><span class="sec-kicker">LATEST RELEASE</span><h2>聆聽最新單曲</h2></div><span class="sec-line"></span></div>
    <div class="player">
      <div class="disc" id="disc"><div class="disc-core">A</div></div>
      <div class="player-main">
        <div class="now"><span id="nowTitle">載入中…</span><span class="pill" id="nowTag">NEW</span></div>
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
  <div class="grid">
    {''.join(cards)}
    {mail_card}
  </div>
  <footer class="site">
    <span>私人伺服器 · 本地模型 · 數據留在自己手中</span>
    <span><a href="/admin">管理員入口</a></span>
  </footer>
</main>""" + MUSIC_JS
    return layout("首頁", body, cfg, user, "home")


def intro_page(cfg: dict, user: str, html_content: str) -> str:
    body = f"""<main class="wrap">
  <section class="hero"><h1>關於 {escape(cfg.get('owner_name', '我'))}</h1>
  <p>以下內容由管理員維護的 Markdown 文件即時渲染。</p></section>
  <article class="panel article">{html_content}</article>
  <footer class="site"><span>最後更新以管理員頁面為準</span><span><a href="/">返回首頁</a></span></footer>
</main>"""
    return layout("個人介紹", body, cfg, user, "intro")


def chatroom_page(cfg: dict, user: str) -> str:
    owner = cfg.get("owner_name", "A113N")
    me = {"name": owner, "role": "admin", "is_admin": True} if user == "admin" \
        else {"name": "", "role": "member", "is_admin": False}
    me_json = json.dumps(me, ensure_ascii=False).replace("</", "<\\/")
    emojis = ["😀", "😁", "😂", "🤣", "😊", "😍", "😘", "😎", "🤔", "😴",
              "😭", "😡", "🥺", "👍", "👎", "👏", "🙏", "💪", "🎉", "❤️",
              "💔", "🔥", "✨", "🌸", "🍀", "☕", "🐱", "🐶", "🌙", "⭐"]
    emoji_html = "".join(f"<button type='button' data-e='{e}'>{e}</button>" for e in emojis)
    body = f"""<main class="wrap" style="padding-top:20px">
  <section class="hero" style="padding:4px 0 16px"><h1>群聊</h1>
  <p>管理員與成員都在這裡；輸入 @Aize 或提到 Aize 可讓 AI 加入對話。</p></section>
  <div class="room">
    <div class="room-head"><span class="t"># 大廳</span><span class="s" id="who"></span>
      <div class="spacer"></div><a class="pill" href="/chat" target="_blank">Humanaize 面板</a></div>
    <div class="msgs" id="msgs"></div>
    <div class="typing" id="typing">Aize 正在輸入…</div>
    <div class="emoji-bar" id="emojiBar">{emoji_html}</div>
    <div class="composer">
      <button class="tool" type="button" id="btnEmoji" title="表情">🙂</button>
      <button class="tool" type="button" id="btnImg" title="圖片">🖼</button>
      <button class="tool" type="button" id="btnFile" title="文件">📎</button>
      <textarea id="input" placeholder="輸入訊息，@Aize 讓 AI 回你…" rows="1"></textarea>
      <button class="btn" type="button" id="btnSend">發送</button>
    </div>
    <input type="file" id="imgInput" accept="image/*" multiple hidden>
    <input type="file" id="fileInput" multiple hidden>
  </div>
</main>
<div class="modal-bg" id="nickModal"><div class="modal">
  <h2 style="margin:0 0 6px">取個暱稱</h2>
  <p class="small muted" style="margin:0 0 14px">以群成員身份加入聊天。</p>
  <input id="nickInput" maxlength="16" placeholder="例如：小明">
  <div style="margin-top:16px"><button class="btn" type="button" id="nickSave" style="width:100%">進入群聊</button></div>
</div></div>
<script>
const ME = {me_json};
let lastId = 0, currentName = ME.name, isAdmin = ME.is_admin;
const $ = s => document.querySelector(s);
const msgs = $('#msgs'), input = $('#input');

function fmtTime(ts){{
  const d = new Date(ts*1000), p = n => String(n).padStart(2,'0');
  const today = new Date();
  const same = d.toDateString() === today.toDateString();
  return (same ? '' : (d.getMonth()+1)+'/'+d.getDate()+' ') + p(d.getHours())+':'+p(d.getMinutes());
}}
function badge(role){{
  if(role==='admin') return '<span class="badge admin">管理員</span>';
  if(role==='ai') return '<span class="badge ai">AI</span>';
  return '';
}}
function nearBottom(){{ return msgs.scrollHeight - msgs.scrollTop - msgs.clientHeight < 90; }}
function addMsg(m){{
  if(document.getElementById('m'+m.id)) return;
  const mine = m.name === currentName && m.role !== 'ai';
  const div = document.createElement('div');
  div.className = 'msg ' + m.role + (mine ? ' me' : '');
  div.id = 'm'+m.id;
  const initial = (m.name||'?').slice(0,1).toUpperCase();
  const body = document.createElement('div'); body.className='msg-body';
  const meta = document.createElement('div'); meta.className='meta';
  meta.innerHTML = '<span>'+badge(m.role)+' '+escapeHtml(m.name)+'</span><span>'+fmtTime(m.ts)+'</span>';
  if(isAdmin){{
    const b=document.createElement('button'); b.className='del'; b.textContent='刪除';
    b.onclick=async()=>{{ if(!confirm('刪除這條訊息？'))return;
      await fetch('/chat-api/delete',{{method:'POST',headers:{{'Content-Type':'application/json'}},body:JSON.stringify({{id:m.id}})}});
      div.remove(); }};
    meta.appendChild(b);
  }}
  body.appendChild(meta);
  const bubble = document.createElement('div'); bubble.className='bubble';
  if(m.text){{ const t=document.createElement('div'); t.textContent=m.text; bubble.appendChild(t); }}
  if(m.file){{
    if(m.type==='image'){{
      const a=document.createElement('a'); a.href=m.file.url; a.target='_blank';
      const img=document.createElement('img'); img.src=m.file.url; img.alt=m.file.name; a.appendChild(img); bubble.appendChild(a);
    }} else {{
      const a=document.createElement('a'); a.className='file-card'; a.href=m.file.url; a.download=m.file.name;
      a.textContent='📎 '+m.file.name+' · '+Math.round((m.file.size||0)/1024)+' KB'; bubble.appendChild(a);
    }}
  }}
  body.appendChild(bubble); div.appendChild(body);
  const av=document.createElement('div'); av.className='avatar'; av.textContent=initial;
  div.insertBefore(av, body);
  const stick = nearBottom();
  msgs.appendChild(div);
  if(stick) msgs.scrollTop = msgs.scrollHeight;
}}
function escapeHtml(s){{ const d=document.createElement('div'); d.textContent=s||''; return d.innerHTML; }}

async function poll(){{
  try {{
    const r = await fetch('/chat-api/messages?since='+lastId, {{cache:'no-store'}});
    if(!r.ok) return;
    const data = await r.json();
    (data.messages||[]).forEach(m=>{{ addMsg(m); if(m.id>lastId) lastId=m.id; }});
    if(document.querySelector('.msg.ai')) $('#typing').classList.remove('on');
  }} catch(e) {{}}
}}
async function sendText(){{
  const text = input.value.trim(); if(!text) return;
  input.value=''; input.style.height='auto';
  if(/aize|艾泽|艾澤|愛澤|@ai/i.test(text)) $('#typing').classList.add('on');
  await fetch('/chat-api/send', {{method:'POST',headers:{{'Content-Type':'application/json'}},
    body: JSON.stringify({{text:text, name:currentName}})}});
  poll();
}}
async function upload(files, forceImage){{
  for(const f of files){{
    const isImg = f.type.startsWith('image/');
    try{{
      const r = await fetch('/chat-api/upload', {{method:'POST',
        headers:{{'Content-Type':f.type||'application/octet-stream','X-Filename':encodeURIComponent(f.name)}},
        body:f}});
      if(!r.ok){{ alert('上傳失敗：'+(await r.text()).slice(0,120)); continue; }}
      const meta = await r.json();
      await fetch('/chat-api/send', {{method:'POST',headers:{{'Content-Type':'application/json'}},
        body: JSON.stringify({{text:'', type: isImg?'image':'file', file:meta, name:currentName}})}});
    }}catch(e){{ alert('上傳失敗'); }}
  }}
  poll();
}}
$('#btnSend').onclick = sendText;
input.addEventListener('keydown', e=>{{ if(e.key==='Enter' && !e.shiftKey){{ e.preventDefault(); sendText(); }} }});
input.addEventListener('input', ()=>{{ input.style.height='auto'; input.style.height=Math.min(input.scrollHeight,120)+'px'; }});
$('#btnEmoji').onclick = ()=> $('#emojiBar').classList.toggle('on');
$('#emojiBar').onclick = e=>{{ if(e.target.dataset.e){{ input.value += e.target.dataset.e; input.focus(); }} }};
$('#btnImg').onclick = ()=> $('#imgInput').click();
$('#btnFile').onclick = ()=> $('#fileInput').click();
$('#imgInput').onchange = e=>{{ upload(e.target.files, true); e.target.value=''; }};
$('#fileInput').onchange = e=>{{ upload(e.target.files, false); e.target.value=''; }};

function boot(){{
  if(!isAdmin){{
    const n = localStorage.getItem('room_nick');
    if(!n){{ $('#nickModal').classList.add('on'); return; }}
    currentName = n;
  }}
  start();
}}
$('#nickSave').onclick = ()=>{{
  const v = $('#nickInput').value.trim(); if(!v) return;
  localStorage.setItem('room_nick', v); currentName = v;
  $('#nickModal').classList.remove('on'); start();
}};
function start(){{
  $('#who').textContent = '你是 ' + currentName + (isAdmin ? '（管理員）' : '（成員）');
  poll(); setInterval(poll, 2000);
  msgs.scrollTop = msgs.scrollHeight;
}}
boot();
</script>"""
    return layout("群聊", body, cfg, user, "chat")


def login_page(cfg: dict, error: str = "", next_url: str = "/") -> str:
    err = f'<div class="notice err">{escape(error)}</div>' if error else ""
    body = f"""<div class="login-wrap"><form class="login-card" method="post" action="/login">
  <h1>登入</h1><div class="sub">聊天室與雲盤需要登入後訪問</div>
  {err}
  <input type="hidden" name="next" value="{escape(next_url)}">
  <label class="field">帳號<input name="username" autocomplete="username" placeholder="管理員或訪客帳號" required></label>
  <label class="field">密碼<input name="password" type="password" autocomplete="current-password" required></label>
  <div style="margin-top:22px"><button class="btn" type="submit" style="width:100%">登入</button></div>
  <p class="small muted" style="margin:16px 0 0">訪客帳號：<b>guest</b>，密碼由管理員設定。</p>
</form></div>"""
    # 登入頁不套 topbar，但仍需樣式
    return f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>登入 · {escape(cfg.get('site_title',''))}</title>
<link rel="stylesheet" href="/portal.css"></head><body>{body}</body></html>"""


def admin_page(cfg: dict, user: str, notice: str = "", error: str = "", tab: str = "modules",
               mail_status: dict = None) -> str:
    mods = cfg.get("modules", {})
    mail_status = mail_status or {}
    ok_cls = "notice ok" if notice else "notice"
    err_cls = "notice err" if error else "notice"

    def chk(name, label, checked):
        return (f'<label class="switch"><input type="checkbox" name="{name}" '
                f'{"checked" if checked else ""}> {label}</label>')

    module_rows = ""
    for key, label, desc in [
        ("chat", "聊天室", "Humanaize 對話介面"),
        ("cloud", "雲盤", "FileBrowser 文件管理"),
        ("intro", "個人介紹", "Markdown 頁面"),
        ("mail", "聯絡郵箱", "首頁顯示個人郵箱"),
    ]:
        m = mods.get(key, {})
        module_rows += f"""<div class="panel" style="margin-top:14px">
  <strong>{label}</strong><span class="small muted"> · {desc}</span>
  {chk(f'{key}_enabled', '上線此功能', m.get('enabled', True))}
  {chk(f'{key}_public', '公開訪問（關閉則需登入）', m.get('public', False))}
</div>"""

    mail_rows = ""
    for k, v in (mail_status or {}).items():
        cls = "ok" if v in (True, "ok") else ("off" if v in (False, "off") else "")
        mail_rows += f'<div class="kv"><span>{escape(k)}</span><span class="pill {cls}">{escape(str(v))}</span></div>'

    body = f"""<main class="wrap">
  <section class="hero" style="padding-bottom:16px"><h1>管理員</h1>
  <p>已登入：{escape(user)} · 修改立即生效</p></section>
  <div class="notice {notice and 'ok' or ''}" id="notice">{escape(notice)}</div>
  <div class="notice {error and 'err' or ''}" id="error">{escape(error)}</div>

  <div class="tabs">
    <button class="{'on' if tab=='modules' else ''}" data-tab="modules">功能與權限</button>
    <button class="{'on' if tab=='intro' else ''}" data-tab="intro">個人介紹</button>
    <button class="{'on' if tab=='mail' else ''}" data-tab="mail">郵箱與郵件服務</button>
    <button class="{'on' if tab=='account' else ''}" data-tab="account">帳號與安全</button>
  </div>

  <section class="tabpane {'on' if tab=='modules' else ''}" id="pane-modules">
    <form method="post" action="/admin/save">
      <input type="hidden" name="csrf" value="{escape(cfg.get('_csrf',''))}">
      <input type="hidden" name="tab" value="modules">
      <div class="row">
        <label class="field">站點標題<input name="site_title" value="{escape(cfg.get('site_title',''))}"></label>
        <label class="field">顯示名稱<input name="owner_name" value="{escape(cfg.get('owner_name',''))}"></label>
      </div>
      <label class="field">一句話介紹<input name="tagline" value="{escape(cfg.get('tagline',''))}"></label>
      {module_rows}
      <div style="margin-top:20px"><button class="btn" type="submit">保存功能設定</button></div>
    </form>
  </section>

  <section class="tabpane {'on' if tab=='intro' else ''}" id="pane-intro">
    <form method="post" action="/admin/intro">
      <input type="hidden" name="csrf" value="{escape(cfg.get('_csrf',''))}">
      <input type="hidden" name="tab" value="intro">
      <p class="small muted">可直接編輯，或選擇本地 Markdown 文件載入到編輯框（不會自動保存）。</p>
      <input type="file" id="md-file" accept=".md,.markdown,text/markdown,text/plain" style="margin-bottom:12px">
      <textarea name="content" id="md-content" style="min-height:340px">{escape(cfg.get('_intro',''))}</textarea>
      <div style="margin-top:16px"><button class="btn" type="submit">保存個人介紹</button>
      <a class="btn ghost" href="/intro" target="_blank" style="margin-left:10px">預覽</a></div>
    </form>
  </section>

  <section class="tabpane {'on' if tab=='mail' else ''}" id="pane-mail">
    <div class="admin-grid">
      <form class="panel" method="post" action="/admin/save">
        <h2>聯絡郵箱</h2><p class="small muted">顯示在首頁與個人介紹頁。</p>
        <input type="hidden" name="csrf" value="{escape(cfg.get('_csrf',''))}">
        <input type="hidden" name="tab" value="mail">
        <label class="field">郵箱地址<input name="contact_email" value="{escape(cfg.get('contact_email',''))}" placeholder="you@example.com"></label>
        <label class="field">郵件域名<input name="mail_domain" value="{escape(cfg.get('mail_domain',''))}" placeholder="example.com"></label>
        <div style="margin-top:18px"><button class="btn" type="submit">保存郵箱</button></div>
      </form>
      <div class="panel">
        <h2>郵件服務狀態</h2>
        <p class="small muted">自建郵件服務需要 root 權限、域名 MX 記錄與公網 25 端口。</p>
        {mail_rows or '<div class="kv"><span>狀態</span><span class="pill off">未安裝</span></div>'}
        <p class="small muted" style="margin-top:14px">在伺服器上以 root 執行：<br>
        <code>sudo bash /home/allenwu/homeserver/scripts/setup-mail.sh</code></p>
      </div>
    </div>
  </section>

  <section class="tabpane {'on' if tab=='account' else ''}" id="pane-account">
    <div class="admin-grid">
      <form class="panel" method="post" action="/admin/password">
        <h2>修改管理員密碼</h2>
        <input type="hidden" name="csrf" value="{escape(cfg.get('_csrf',''))}">
        <input type="hidden" name="tab" value="account">
        <label class="field">目前密碼<input name="current" type="password" required></label>
        <label class="field">新密碼<input name="new" type="password" required minlength="6"></label>
        <div style="margin-top:18px"><button class="btn" type="submit">更新密碼</button></div>
      </form>
      <form class="panel" method="post" action="/admin/guest">
        <h2>訪客密碼</h2>
        <p class="small muted">設定後，訪客可用帳號 <b>guest</b> 登入受保護的功能。留空表示關閉訪客登入。</p>
        <input type="hidden" name="csrf" value="{escape(cfg.get('_csrf',''))}">
        <input type="hidden" name="tab" value="account">
        <label class="field">新訪客密碼<input name="guest_password" type="password" placeholder="留空則停用訪客登入"></label>
        <div style="margin-top:18px"><button class="btn" type="submit">保存訪客設定</button></div>
      </form>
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
var f=document.getElementById('md-file');
if(f) f.onchange=function(){{
  var file=f.files[0]; if(!file)return;
  var r=new FileReader(); r.onload=function(){{document.getElementById('md-content').value=r.result}};
  r.readAsText(file,'utf-8');
}};
</script>"""
    return layout("管理員", body, cfg, user, "")
