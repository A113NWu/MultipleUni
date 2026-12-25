
(function(){
  function post(url, data){
    return fetch(url,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data||{})})
      .then(function(r){ return r.json().then(function(d){ return {ok:r.ok, d:d}; }).catch(function(){ return {ok:r.ok, d:{}}; }); });
  }
  var menuItems=document.querySelectorAll('.st-side [data-stab]');
  menuItems.forEach(function(b){
    b.onclick=function(){
      menuItems.forEach(function(x){ x.classList.toggle('on', x===b); });
      document.querySelectorAll('.st-pane').forEach(function(p){
        p.classList.toggle('on', p.id==='pane-'+b.dataset.stab);
      });
      if(b.dataset.target){
        var t=document.getElementById(b.dataset.target);
        if(t) setTimeout(function(){ t.scrollIntoView({behavior:'smooth', block:'start'}); }, 30);
      } else {
        window.scrollTo({top:0, behavior:'smooth'});
      }
    };
  });
  var stSearch=document.getElementById('stSearch');
  if(stSearch) stSearch.addEventListener('input', function(){
    var q=(stSearch.value||'').trim().toLowerCase();
    document.querySelectorAll('.st-side .st-item, .st-side .st-group-title').forEach(function(el){
      var txt=(el.textContent||'').toLowerCase();
      el.style.display = (!q || txt.indexOf(q)>=0) ? '' : 'none';
    });
  });
  var avPick=document.getElementById('avPick'), avFile=document.getElementById('avFile'), avBtn=document.getElementById('avatarPickBtn');
  function pickAvatar(){ if(avFile) avFile.click(); }
  if(avPick) avPick.onclick=pickAvatar;
  if(avBtn) avBtn.onclick=pickAvatar;
  if(avFile) avFile.onchange=function(){
    var f=avFile.files[0]; if(!f) return;
    var r=new FileReader(); r.onload=function(){ if(avPick) avPick.innerHTML='<img src="'+r.result+'" alt="">'; }; r.readAsDataURL(f);
    fetch('/settings/avatar',{method:'POST',headers:{'Content-Type':f.type||'image/png','X-Filename':encodeURIComponent(f.name)},body:f})
      .then(function(x){ if(x.ok) location.reload(); else PortalUI.alert('上传失败',{type:'err'}); });
  };
  var jump=document.getElementById('jumpProfile');
  if(jump) jump.onclick=function(){
    var f=document.querySelector('.st-form');
    if(f) f.scrollIntoView({behavior:'smooth', block:'center'});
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
