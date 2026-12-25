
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
