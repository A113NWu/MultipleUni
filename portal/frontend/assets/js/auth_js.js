
(function(){
  function $(s){return document.querySelector(s);}
  function open(id){ var m=$(id); if(m){ m.classList.add('on'); if(id==='#regModal') loadTerms(); } }
  function closeAll(){ document.querySelectorAll('.modal-bg').forEach(function(m){ if(m.id!=='uiModal') m.classList.remove('on'); }); }
  document.querySelectorAll('[data-modal]').forEach(function(b){ b.onclick=function(){ open('#'+b.dataset.modal+'Modal'); }; });
  document.querySelectorAll('[data-close]').forEach(function(b){ b.onclick=closeAll; });
  document.querySelectorAll('.modal-bg').forEach(function(bg){ if(bg.id==='uiModal')return; bg.onclick=function(e){ if(e.target===bg) closeAll(); }; });
  var loadedTerms=false;
  function loadTerms(){
    if(loadedTerms) return; loadedTerms=true;
    fetch('/terms-api',{cache:'no-store'}).then(function(r){return r.json();}).then(function(d){
      var box=$('#termsBox'); if(box) box.innerHTML=d.html||'暂无用户协议';
    }).catch(function(){ var box=$('#termsBox'); if(box) box.textContent='用户协议加载失败'; });
  }
  async function post(url, data){
    var r=await fetch(url,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)});
    var d={}; try{ d=await r.json(); }catch(e){}
    return {ok:r.ok, data:d};
  }
  var li=$('#li-go');
  if(li) li.onclick=async function(){
    if(li.dataset.busy==='1') return;
    var id=$('#li-id').value.trim(), pw=$('#li-pw').value;
    if(!id||!pw){ PortalUI.toast('请输入账号和密码','err'); return; }
    var old=li.textContent;
    function reset(){ li.dataset.busy=''; li.disabled=false; li.textContent=old; }
    li.dataset.busy='1'; li.disabled=true; li.textContent='登录中…';
    var slow=setTimeout(function(){ if(li.dataset.busy==='1') li.textContent='网络较慢，正在登录…'; }, 4000);
    var ctrl=typeof AbortController!=='undefined'?new AbortController():null;
    var kill=ctrl?setTimeout(function(){ ctrl.abort(); }, 60000):null;
    try{
      var r=await fetch('/login',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({identifier:id,password:pw}),signal:ctrl?ctrl.signal:undefined});
      var d={}; try{ d=await r.json(); }catch(e){}
      clearTimeout(slow); if(kill) clearTimeout(kill);
      if(r.ok){ li.textContent='登录成功，正在刷新…'; location.reload(); return; }
      reset(); PortalUI.toast((d&&d.error)||'登录失败','err');
    }catch(e){
      clearTimeout(slow); if(kill) clearTimeout(kill);
      reset(); PortalUI.toast('网络较慢或连接中断，请稍后重试','err');
    }
  };
  var rg=$('#rg-go');
  if(rg) rg.onclick=async function(){
    if(!$('#rg-agree').checked){ PortalUI.toast('请先阅读并同意用户协议','err'); return; }
    rg.disabled=true; rg.textContent='提交中…';
    var r=await post('/register',{
      username:$('#rg-name').value.trim(), email:$('#rg-mail').value.trim(),
      password:$('#rg-pw').value, agree:true});
    rg.disabled=false; rg.textContent='提交注册';
    if(r.ok){
      if(r.data && r.data.pending){
        PortalUI.alert(r.data.message||'注册申请已提交',{title:'注册已提交'}).then(function(){ closeAll(); });
      } else { location.reload(); }
    } else { PortalUI.toast((r.data&&r.data.error)||'注册失败','err'); }
  };
  document.querySelectorAll('[data-reg]').forEach(function(b){
    b.onclick=function(){
      document.querySelectorAll('[data-reg]').forEach(function(x){ x.classList.remove('on'); });
      b.classList.add('on');
      var phone=b.dataset.reg==='phone';
      var e=$('#regEmail'), p=$('#regPhone');
      if(e) e.hidden=phone;
      if(p) p.hidden=!phone;
      if(phone) loadTerms();
    };
  });
  var smsTimer=null, smsId=0;
  var rpSend=$('#rp-send');
  if(rpSend) rpSend.onclick=async function(){
    var phone=$('#rp-phone').value.trim();
    if(!phone){ PortalUI.toast('请先填写手机号','err'); return; }
    rpSend.disabled=true;
    var r=await post('/sms-api/start',{phone:phone});
    if(!r.ok){ rpSend.disabled=false; PortalUI.toast((r.data&&r.data.error)||'获取验证码失败','err'); return; }
    smsId=r.data.id;
    var qrUrl='/sms-qr?number='+encodeURIComponent(r.data.number)+'&code='+encodeURIComponent(r.data.code);
    $('#rp-hint').innerHTML='<span class="sms-qr"><img alt="扫码发送验证短信" src="'+qrUrl+'"></span>'
      +'扫码自动填好短信，或手动向 <b>'+r.data.number+'</b> 发送短信：<b>'+r.data.code+'</b>（15 分钟内有效），发送后稍等自动验证。';
    smsTimer=setInterval(async function(){
      var s=await fetch('/sms-api/status?id='+smsId,{cache:'no-store'}).then(function(x){return x.json();}).catch(function(){return {};});
      if(s && s.status==='verified'){
        clearInterval(smsTimer); smsTimer=null;
        $('#rp-hint').textContent='手机号已验证，可以完成注册了。';
        $('#rp-go').disabled=false;
      }
    },3000);
  };
  var rpGo=$('#rp-go');
  if(rpGo) rpGo.onclick=async function(){
    if(!$('#rp-agree').checked){ PortalUI.toast('请先阅读并同意用户协议','err'); return; }
    rpGo.disabled=true; rpGo.textContent='提交中…';
    var r=await post('/register',{
      via:'phone', username:$('#rp-name').value.trim(),
      phone:$('#rp-phone').value.trim(), password:$('#rp-pw').value, agree:true});
    rpGo.disabled=false; rpGo.textContent='完成注册';
    if(r.ok){ location.reload(); }
    else { PortalUI.toast((r.data&&r.data.error)||'注册失败','err'); }
  };
  document.addEventListener('keydown',function(e){ if(e.key==='Escape') closeAll(); });
  if(location.hash==='#register') open('#regModal');
  if(location.hash==='#login') open('#loginModal');
})();
