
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
