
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
