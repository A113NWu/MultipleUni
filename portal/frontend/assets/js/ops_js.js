(function(){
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
