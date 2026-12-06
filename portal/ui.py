# -*- coding: utf-8 -*-
"""门户页面模板（沿用 Humanaize 的深色视觉语言）。"""

from html import escape
import json
import time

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
CSS += r"""
.uchip{display:flex;align-items:center;gap:8px;padding:5px 10px 5px 5px;border-radius:999px;background:var(--bg-input);border:1px solid var(--border);color:var(--text);font-size:13px}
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
.rules-box{max-height:190px;overflow:auto;background:var(--bg);border:1px solid var(--border);border-radius:10px;padding:12px 14px;font-size:12.5px;color:#cfcfd6;margin:6px 0 10px}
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
  .topbar{flex-wrap:wrap;gap:8px;padding:10px 14px}
  .brand{font-size:12px;letter-spacing:.04em;min-width:0}
  .brand .mark{width:26px;height:26px;font-size:13px;border-radius:8px}
  .brand > span:last-child{max-width:32vw;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
  .nav{order:3;width:100%;margin-left:0;flex-wrap:nowrap;overflow-x:auto;gap:2px;scrollbar-width:none}
  .nav::-webkit-scrollbar{display:none}
  .nav a{white-space:nowrap;padding:6px 10px;font-size:12.5px}
  .topbar .spacer{display:none}
  .topbar a.pill[href="/admin"]{display:none}
  .auth-actions{margin-left:auto}
  .uchip{font-size:12px;padding:3px 8px 3px 3px}
  .uchip .uav{width:22px;height:22px}
  .topbar .pill{font-size:11px;padding:2px 8px}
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
</div></div>
<div class="modal-bg" id="regModal"><div class="modal wide">
  <button class="close" type="button" data-close>&times;</button>
  <h2>注册</h2><p class="sub">邮箱或手机号任选其一，用于登录</p>
  <label class="field">用户名称<input id="rg-name" maxlength="16" placeholder="显示名称"></label>
  <div class="row">
    <label class="field">邮箱<input id="rg-mail" type="email" placeholder="you@example.com"></label>
    <label class="field">手机号<input id="rg-phone" placeholder="13800138000"></label>
  </div>
  <label class="field">密码<input id="rg-pw" type="password" placeholder="至少 6 位"></label>
  <label class="field" style="margin-top:16px">活动规则</label>
  <div class="rules-box" id="rulesBox">加载中…</div>
  <label class="checkline"><input type="checkbox" id="rg-agree"> 我已阅读并同意铁路摄影大赛规则</label>
  <div style="margin-top:18px"><button class="btn" type="button" id="rg-go" style="width:100%">建立账号</button></div>
</div></div>
"""

AUTH_JS = r"""<script>
(function(){
  function $(s){return document.querySelector(s);}
  function open(id){ var m=$(id); if(m){ m.classList.add('on'); if(id==='#regModal') loadRules(); } }
  function closeAll(){ document.querySelectorAll('.modal-bg').forEach(function(m){ if(m.id!=='uiModal') m.classList.remove('on'); }); }
  document.querySelectorAll('[data-modal]').forEach(function(b){ b.onclick=function(){ open('#'+b.dataset.modal+'Modal'); }; });
  document.querySelectorAll('[data-close]').forEach(function(b){ b.onclick=closeAll; });
  document.querySelectorAll('.modal-bg').forEach(function(bg){ if(bg.id==='uiModal')return; bg.onclick=function(e){ if(e.target===bg) closeAll(); }; });
  var loadedRules=false;
  function loadRules(){
    if(loadedRules) return; loadedRules=true;
    fetch('/contest-rules-api',{cache:'no-store'}).then(function(r){return r.json();}).then(function(d){
      var box=$('#rulesBox'); if(box) box.innerHTML=d.html||'暂无规则';
    }).catch(function(){ var box=$('#rulesBox'); if(box) box.textContent='规则加载失败'; });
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
    if(!$('#rg-agree').checked){ PortalUI.toast('请先阅读并同意活动规则','err'); return; }
    var r=await post('/register',{
      username:$('#rg-name').value.trim(), email:$('#rg-mail').value.trim(),
      phone:$('#rg-phone').value.trim(), password:$('#rg-pw').value, agree:true});
    if(r.ok){ location.reload(); } else { PortalUI.toast((r.data&&r.data.error)||'注册失败','err'); }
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


def layout(title: str, body: str, cfg: dict, user: dict = None, active: str = "") -> str:
    site = escape(cfg.get("site_title", "个人空间"))

    def nav(href, label, key):
        cls = ' class="on"' if active == key else ""
        return f'<a href="{href}"{cls}>{label}</a>'

    if user:
        right = (
            f'<a class="uchip" href="/settings">{_avatar(user)}<span>{escape(user.get("username",""))}</span></a>'
            + ('<a class="pill" href="/admin">管理</a>' if user.get("is_admin") else "")
            + '<a class="pill" href="/logout">退出</a>'
        )
    else:
        right = (
            '<div class="auth-actions">'
            '<button class="pill" type="button" data-modal="login">登录</button>'
            '<button class="btn sm" type="button" data-modal="reg">注册</button></div>'
        )
    return f"""<!doctype html>
<html lang="zh-CN"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{escape(title)} · {site}</title><link rel="stylesheet" href="/portal.css">
</head><body>
<div class="topbar">
  <a class="brand" href="/"><span class="mark">A</span><span>{site}</span></a>
  <nav class="nav">
    {nav("/", "首页", "home")}
    {nav("/chat-room", "聊天室", "chat")}
    {nav("/files", "云盘", "cloud")}
    {nav("/contest", "铁路摄影大赛", "contest")}
  </nav>
  <div class="spacer"></div>
  {right}
</div>
{body}
{UI_MODALS}
{UI_JS}
{AUTH_MODALS}
{AUTH_JS}
</body></html>"""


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


def home_page(cfg: dict, user: dict, intro_html: str, humanaize_html: str) -> str:
    mods = cfg.get("modules", {})
    owner = escape(cfg.get("owner_name", "我"))
    tagline = escape(cfg.get("tagline", ""))
    cards = [
        _module_card("chat", "✳", "聊天室", "群组聊天：文字、图片、文件、表情，Aize 也会参与。",
                     mods.get("chat", {}).get("enabled", True), bool(user), "/chat-room", "群聊在线"),
        _module_card("cloud", "☁", "云盘", "私有文件管理，上传、预览、分享一键完成。",
                     mods.get("cloud", {}).get("enabled", True), bool(user), "/files", "FileBrowser 在线"),
        _module_card("contest", "🚉", "铁路摄影大赛", "上传你的铁路摄影作品，让大家投票。",
                     mods.get("contest", {}).get("enabled", True), True, "/contest", "活动进行中"),
    ]
    body = f"""<main class="wrap">
  <section class="hero">
    <h1>你好，我是 {owner}</h1>
    <p>{tagline}</p>
    <div class="hero-actions">
      <a class="btn" href="/contest">参加铁路摄影大赛</a>
      <a class="btn ghost" href="/chat-room">进入聊天室</a>
    </div>
  </section>

  <section class="chapter" id="about">
    <div class="sec-head"><div><span class="sec-kicker">CHAPTER 01</span><h2>关于我</h2></div><span class="sec-line"></span></div>
    <article class="chapter-body article">{intro_html}</article>
  </section>

  <section class="chapter" id="humanaize">
    <div class="sec-head"><div><span class="sec-kicker">CHAPTER 02</span><h2>关于 Humanaize</h2></div><span class="sec-line"></span></div>
    <article class="chapter-body article">{humanaize_html}</article>
  </section>

  <section class="music-sec">
    <div class="sec-head"><div><span class="sec-kicker">LATEST RELEASE</span><h2>聆听最新单曲</h2></div><span class="sec-line"></span></div>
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
    <span><button class="linklike" type="button" data-modal="serverNotice">服务器公告</button> · <a href="/contest">铁路摄影大赛</a></span>
  </footer>
</main>
<div class="modal-bg" id="serverNoticeModal"><div class="modal wide notice-modal">
  <button class="close" type="button" data-close>&times;</button>
  <div class="sec-kicker">SERVER NOTICE</div>
  <h2>关于服务器运行时间与电费</h2>
  <p>朋友您好：由于我们的经济实力不足以支持服务器 24 小时运行的电费，真的非常抱歉，希望您能够理解。</p>
  <p>从即日起，工作日服务器仅在 <b>08:00–12:00</b>、<b>14:00–18:00</b> 在线，其余时间休眠省电；<b>周末（周六、周日）连续 48 小时运行</b>。给您带来的不便，敬请谅解。</p>
  <p>如果你愿意支持服务器的电费，欢迎赞助我们；哪怕一点点，也会非常感谢。</p>
  <div class="announce-actions">
    <button class="btn" type="button" data-modal="donate" id="noticeDonate">Donate · 赞助服务器</button>
    <button class="btn ghost" type="button" data-close>我知道了</button>
  </div>
  <p class="small muted" style="margin-top:10px">此公告只自动显示一次；之后可以在页脚「服务器公告」重新查看。</p>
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


def settings_page(cfg: dict, user: dict, notice: str = "", error: str = "",
                  sponsor=None, used: int = 0, quota: int = 0) -> str:
    notice_msg = notice or error
    note = (f'<div id="pageNotice" data-type="{"ok" if notice else "err"}" '
            f'data-msg="{escape(notice_msg)}" hidden></div>' if notice_msg else "")
    admin_extra = '<a class="btn ghost" href="/admin">进入管理界面</a>' if user.get("is_admin") else ""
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
    quota_txt = _fmt_size(quota) if quota else "不限"
    pct = min(100, int(used * 100 / quota)) if quota else 0
    quota_panel = f"""<div class="panel" style="margin-top:18px">
    <h2>赞助与云盘</h2>
    <div class="kv"><span>当前身份</span><b>{escape(sp_title)}</b></div>
    <div class="kv"><span>有效期</span><b>{sp_until}</b></div>
    <div class="kv"><span>云盘空间</span><b>{_fmt_size(used)} / {quota_txt}</b></div>
    {f'<div class="quota-bar"><i style="width:{pct}%"></i></div>' if quota else ''}
    <p class="small muted" style="margin-top:14px">赞助 ￥5/月：聊天室头衔「咖啡赞助者」；赞助 ￥10/月：头衔「星夜赞助者」并把云盘扩容到 2GB。</p>
    <div style="display:flex;gap:10px;flex-wrap:wrap;margin-top:6px">
      <a class="btn" href="https://afdian.com/a/a113nwu" target="_blank" rel="noopener">去爱发电赞助</a>
      <a class="btn ghost" href="/chat-room">去聊天室</a>
    </div>
  </div>"""
    body = f"""<main class="wrap">
  <section class="hero" style="padding-bottom:18px"><h1>个人设置</h1>
  <p>设置显示名称、个人签名与头像。</p></section>
  {note if (notice or error) else ""}
  <div class="panel">
    <div class="split">
      <div>
        <div class="avatar-pick" id="avPick">{_avatar(user, 120)}</div>
        <input type="file" id="avFile" accept="image/*" hidden>
        <p class="small muted" style="text-align:center;margin-top:10px">点击更换头像</p>
      </div>
      <form method="post" action="/settings">
        <label class="field">用户名称<input name="username" maxlength="16" value="{escape(user.get('username',''))}" required></label>
        <label class="field">个人签名<textarea name="signature" maxlength="120" style="min-height:96px">{escape(user.get('signature',''))}</textarea></label>
        <div class="kv" style="margin-top:14px"><span>账号</span><span>{escape(user.get('email') or user.get('phone') or '管理员')}</span></div>
        <div style="margin-top:20px;display:flex;gap:10px;flex-wrap:wrap">
          <button class="btn" type="submit">保存</button>{admin_extra}
        </div>
      </form>
    </div>
  </div>
  {quota_panel}
</main>
<script>
var pick=document.getElementById('avPick'), file=document.getElementById('avFile');
if(pick) pick.onclick=function(){{ file.click(); }};
if(file) file.onchange=function(){{
  var f=file.files[0]; if(!f) return;
  var img=new Image(); img.src=URL.createObjectURL(f);
  var r=new FileReader(); r.onload=function(){{ pick.innerHTML='<img src="'+r.result+'" alt="">'; }}; r.readAsDataURL(f);
  fetch('/settings/avatar',{{method:'POST',headers:{{'Content-Type':f.type||'image/png','X-Filename':encodeURIComponent(f.name)}},body:f}})
    .then(function(x){{ if(x.ok) location.reload(); else PortalUI.alert('上传失败',{{type:'err'}}); }});
}};
</script>"""
    return layout("个人设置", body, cfg, user, "")


def profile_page(cfg: dict, viewer: dict, rec: dict, works) -> str:
    name = escape(rec.get("username", "用户"))
    sig = escape(rec.get("signature") or "这个人很神秘，还没有留下签名。")
    role = "管理员" if rec.get("is_admin") else "成员"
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
    self_link = ('<a class="btn ghost" href="/settings">编辑我的资料</a>' if viewer and viewer.get("id") == rec.get("id")
                 else "")
    body = f"""<main class="wrap">
  <section class="panel" style="margin-top:20px">
    <div class="profile-head">
      {_avatar(rec, 96)}
      <div>
        <div class="profile-name">{name}<span class="pill">{role}</span></div>
        <div class="profile-sig">{sig}</div>
        <div class="profile-meta">
          <div class="kv"><span>加入时间</span><b>{joined or '—'}</b></div>
          <div class="kv"><span>上传作品</span><b>{len(works)}</b></div>
          <div class="kv"><span>获得票数</span><b>{total_votes}</b></div>
        </div>
      </div>
      <div class="spacer"></div>{self_link}
    </div>
  </section>
  <section class="chapter">
    <div class="sec-head"><div><span class="sec-kicker">WORKS</span><h2>TA 的作品</h2></div><span class="sec-line"></span></div>
    <div class="works-grid">{''.join(cards)}</div>
  </section>
  <footer class="site"><span>个人主页</span><span><a href="/contest">铁路摄影大赛</a> · <a href="/chat-room">返回聊天室</a></span></footer>
</main>"""
    return layout(f"{rec.get('username', '用户')} 的主页", body, cfg, viewer, "")


def contest_page(cfg: dict, user: dict, entries, start_time: str, deadline: str,
                 started: bool, ended: bool, winner_info, rules_html: str, my_vote) -> str:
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
        upload = f'<div class="upload-panel muted">活动将于 {escape(start_time.replace("T", " "))} 开始，届时可投稿与投票。</div>'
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
                my_note = f'<span class="pill ok">你已投票：{escape(e["title"])}</span>'
    body = f"""<main class="wrap">
  <section class="hero" style="padding-bottom:12px">
    <div class="sec-kicker">RAILWAY PHOTO CONTEST</div>
    <h1>铁路摄影大赛</h1>
    <p>上传你拍下的铁路瞬间，让大家投票。截止前票数最高者获胜。</p>
    <div class="contest-host">主办方：<b>@陆行中国</b> <b>@上局铁路迷Tong</b> <b>@沈局CRH380BG—5555</b> <b>@爱喝奶茶的一列CR400BF—Z</b></div>
    <div style="display:flex;gap:10px;align-items:center;margin-top:16px;flex-wrap:wrap">
      <span class="pill {cls}">{state}</span>
      <span class="pill">开始：{escape(start_time.replace('T',' ') if start_time else '立即')}</span>
      <span class="pill">截止：{escape(deadline.replace('T',' '))}</span>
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
  var ENDED={str(ended).lower()}, STARTED={str(started).lower()};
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
    var r=await fetch('/contest-api/upload?title='+encodeURIComponent(document.getElementById('cTitle').value||''),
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
    return layout("铁路摄影大赛", body, cfg, user, "contest")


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
    <div class="room-head"><span class="t"># 大厅</span><span class="s" id="who"></span>
      <div class="spacer"></div><button class="pill" type="button" id="btnAize">让 Aize 发言</button>
      <a class="pill" href="/settings">个人设置</a></div>
    <div class="msgs" id="msgs"></div>
    <div class="typing" id="typing">Aize 正在输入…</div>
    <div class="emoji-bar" id="emojiBar">{emoji_html}</div>
    <div class="composer">
      <div class="mention-pop" id="mentionPop"></div>
      <button class="tool" type="button" id="btnEmoji" title="表情">🙂</button>
      <button class="tool" type="button" id="btnImg" title="图片">🖼</button>
      <button class="tool" type="button" id="btnFile" title="文件">📎</button>
      <textarea id="input" placeholder="输入消息，@Aize 让 AI 回你…" rows="1"></textarea>
      <button class="btn" type="button" id="btnSend">发送</button>
    </div>
    <input type="file" id="imgInput" accept="image/*" multiple hidden>
    <input type="file" id="fileInput" multiple hidden>
  </div>
</main>""" + CHAT_JS.replace("__ME__", me_json)
    return layout("群聊", body, cfg, user, "chat")


def login_page(cfg: dict, error: str = "", next_url: str = "/") -> str:
    err = (f'<div id="pageNotice" data-type="err" data-msg="{escape(error)}" hidden></div>'
           if error else "")
    body = f"""<div class="login-wrap"><form class="login-card" method="post" action="/login">
  <h1>登录</h1><div class="sub">聊天室、云盘与摄影大赛需要登录后使用</div>
  {err}
  <input type="hidden" name="next" value="{escape(next_url)}">
  <label class="field">账号<input name="identifier" autocomplete="username" placeholder="邮箱 / 手机号 / 用户名称" required></label>
  <label class="field">密码<input name="password" type="password" autocomplete="current-password" required></label>
  <div style="margin-top:22px"><button class="btn" type="submit" style="width:100%">登录</button></div>
  <p class="small muted" style="margin:16px 0 0"><a href="/">返回首页</a> · 还没有账号？回首页点「注册」。</p>
</form></div>"""
    return f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>登录 · {escape(cfg.get('site_title',''))}</title>
<link rel="stylesheet" href="/portal.css"></head><body>{body}{UI_MODALS}{UI_JS}</body></html>"""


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
               users_list=None, entries_list=None) -> str:
    mods = cfg.get("modules", {})
    users_list = users_list or []
    entries_list = entries_list or []
    notice_msg = notice or error
    notice_html = (f'<div id="pageNotice" data-type="{"ok" if notice else "err"}" '
                   f'data-msg="{escape(notice_msg)}" hidden></div>' if notice_msg else "")

    def chk(name, label, checked):
        return (f'<label class="switch"><input type="checkbox" name="{name}" '
                f'{"checked" if checked else ""}> {label}</label>')

    module_rows = ""
    for key, label, desc in [
        ("chat", "聊天室", "群聊（需登录）"),
        ("cloud", "云盘", "FileBrowser 文件管理"),
        ("contest", "铁路摄影大赛", "摄影投稿与投票"),
        ("intro", "个人介绍", "首页第一章内容"),
    ]:
        m = mods.get(key, {})
        module_rows += f"""<div class="panel" style="margin-top:14px">
  <strong>{label}</strong><span class="small muted"> · {desc}</span>
  {chk(f'{key}_enabled', '上线此功能', m.get('enabled', True))}
  {chk(f'{key}_public', '公开访问（关闭则需登录）', m.get('public', False))}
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

    body = f"""<main class="wrap">
  <section class="hero" style="padding-bottom:16px"><h1>管理员</h1>
  <p>已登录：{escape(user.get('username',''))} · 修改立即生效</p></section>
  {notice_html}
  <div class="tabs">
    <button class="{'on' if tab=='modules' else ''}" data-tab="modules">功能与权限</button>
    <button class="{'on' if tab=='content' else ''}" data-tab="content">首页内容</button>
    <button class="{'on' if tab=='contest' else ''}" data-tab="contest">摄影大赛</button>
    <button class="{'on' if tab=='account' else ''}" data-tab="account">账号安全</button>
    <button class="{'on' if tab=='users' else ''}" data-tab="users">用户</button>
    <button class="{'on' if tab=='sponsor' else ''}" data-tab="sponsor">赞助</button>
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
  </section>

  <section class="tabpane {'on' if tab=='content' else ''}" id="pane-content">
    <form method="post" action="/admin/content">
      <input type="hidden" name="csrf" value="{escape(cfg.get('_csrf',''))}">
      <input type="hidden" name="tab" value="content">
      <label class="field">第一章 · 关于我（Markdown）<textarea name="intro" style="min-height:240px">{escape(cfg.get('_intro',''))}</textarea></label>
      <label class="field">第二章 · 关于 Humanaize（Markdown）<textarea name="humanaize" style="min-height:240px">{escape(cfg.get('_humanaize',''))}</textarea></label>
      <div style="margin-top:16px"><button class="btn" type="submit">保存首页内容</button></div>
    </form>
  </section>

  <section class="tabpane {'on' if tab=='contest' else ''}" id="pane-contest">
    <form method="post" action="/admin/contest">
      <input type="hidden" name="csrf" value="{escape(cfg.get('_csrf',''))}">
      <input type="hidden" name="tab" value="contest">
      <div class="row">
        <label class="field">开始时间（留空表示立即）<input type="datetime-local" name="start" value="{escape(cfg.get('contest_start',''))}"></label>
        <label class="field">截止时间<input type="datetime-local" name="deadline" value="{escape(cfg.get('contest_deadline',''))}"></label>
        <label class="field">状态<input value="{escape(_contest_status(cfg))}" disabled></label>
      </div>
      <label class="field">活动规则（Markdown，注册时弹出）<textarea name="rules" style="min-height:220px">{escape(cfg.get('_rules',''))}</textarea></label>
      <div style="margin-top:16px;display:flex;gap:10px;flex-wrap:wrap">
        <button class="btn" type="submit" name="action" value="save">保存设置</button>
        <button class="btn ghost" type="submit" name="action" value="end" data-confirm="确定结束活动？结束后不可再投票。" data-danger>结束活动</button>
        <button class="btn ghost" type="submit" name="action" value="reopen" data-confirm="重新开启活动？">重新开启</button>
      </div>
    </form>
    <div class="panel" style="margin-top:18px"><h2>投稿作品</h2><div class="admin-list">{entry_rows}</div></div>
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
</script>"""
    return layout("管理员", body, cfg, user, "")
