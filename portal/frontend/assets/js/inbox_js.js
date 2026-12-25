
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
