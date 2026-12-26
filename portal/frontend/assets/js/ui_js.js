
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
      if(window.MULoad && window.MULoad.coverMain && !f.hasAttribute('data-ajax') && !f.hasAttribute('data-noload')){
        f._muUncover=window.MULoad.coverMain();
      }
      setTimeout(function(){ if(btn.isConnected){ btn.disabled=false; btn.textContent=btn.dataset.label||btn.textContent; } if(f._muUncover){ f._muUncover(); f._muUncover=null; } },10000);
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
  var themeBtn=document.getElementById('themeToggle');
  function applyTheme(t){
    document.documentElement.setAttribute('data-theme',t);
    try{ localStorage.setItem('mu_theme',t); }catch(e){}
    if(themeBtn) themeBtn.textContent = t==='light' ? '☀' : '☾';
  }
  if(themeBtn){
    var cur=document.documentElement.getAttribute('data-theme')||'dark';
    themeBtn.textContent = cur==='light' ? '☀' : '☾';
    themeBtn.addEventListener('click',function(){
      var now=document.documentElement.getAttribute('data-theme')==='light'?'dark':'light';
      applyTheme(now);
    });
  }
  window.addEventListener('beforeunload',function(){ document.body.classList.add('page-leaving'); });
})();
