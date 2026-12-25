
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
