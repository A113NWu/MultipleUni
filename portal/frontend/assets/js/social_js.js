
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
