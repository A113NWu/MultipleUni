/* 加载体验：
 * - 所有加载图标统一使用 loading-1.gif（循环播放）
 * - 站内跳转：点击后旧页面显示 loading-1.gif 全屏模糊遮罩；新页面加载完成后全屏播放一遍
 *   loading-2.gif 再展示页面；加载总时长 >= 5 秒则播完整一轮，否则总播放时长为加载总时长的 1/3
 * - 图片等媒体加载仍在自身位置显示 loading-1.gif 占位
 */
(function(){
  try{
    var q=new URLSearchParams(location.search).get('client');
    if(q && /^(android|windows|desktop)$/i.test(q)) document.cookie='mu_client='+q.toLowerCase()+'; path=/; max-age=31536000; SameSite=Lax';
  }catch(e){}

  var LOAD_GIF='loading-1.gif';
  var INTRO_GIF='loading-2.gif';
  var NAV_KEY='mu_nav_start';
  var TEXTS={};
  try{ TEXTS=window.MU_LOADING_TEXTS||{}; }catch(e){ TEXTS={}; }
  var META=window.MU_LOADING_META||{};
  var INTRO_FULL_MS=Number(META.loading2_ms)||2200;
  var FILE_URLS=(META && META.urls) || {};
  function assetUrl(n){
    if(FILE_URLS[n]) return FILE_URLS[n];
    return '/Assets/'+encodeURIComponent(n);
  }
  /* 提前把过渡动画加载进缓存，跳转时无需再等下载 */
  try{ var _pre=new Image(); _pre.src=assetUrl(INTRO_GIF); }catch(e){}
  function gifText(n){ return TEXTS[n]||''; }
  function nextGifInfo(){
    return {name:LOAD_GIF, url:assetUrl(LOAD_GIF), text:gifText(LOAD_GIF)};
  }
  function nextGif(){ return assetUrl(LOAD_GIF); }

  /* ---------- 图片加载占位：在图片自身位置显示加载动图 ---------- */
  function isSkipped(img){ return img.hasAttribute('data-mu-skip'); }
  function markImg(img){
    if(!img || img.tagName!=='IMG' || isSkipped(img)) return;
    if(img.dataset.muMark==='1') return;
    if(img.complete && img.naturalWidth>0) return;
    if(!img.getAttribute('src') && !img.getAttribute('srcset')) return;
    img.dataset.muMark='1';
    img.classList.add('mu-img-loading');
    img.style.setProperty('--mu-load-gif','url("'+nextGif()+'")');
  }
  function clearImg(img){
    if(!img || img.tagName!=='IMG') return;
    if(img.dataset.muMark!=='1') return;
    delete img.dataset.muMark;
    img.classList.remove('mu-img-loading');
    img.style.removeProperty('--mu-load-gif');
  }
  document.addEventListener('load', function(e){
    if(e.target && e.target.tagName==='IMG') clearImg(e.target);
  }, true);
  document.addEventListener('error', function(e){
    if(e.target && e.target.tagName==='IMG') clearImg(e.target);
  }, true);
  function scan(root){
    if(!root || root.nodeType!==1) return;
    if(root.tagName==='IMG'){ markImg(root); return; }
    var list=root.querySelectorAll('img[src]:not([data-mu-skip])');
    for(var i=0;i<list.length;i++) markImg(list[i]);
  }
  if(document.readyState==='loading'){
    document.addEventListener('DOMContentLoaded', function(){ scan(document.documentElement); });
  } else {
    scan(document.documentElement);
  }
  if(window.MutationObserver){
    var mo=new MutationObserver(function(muts){
      for(var i=0;i<muts.length;i++){
        var m=muts[i];
        if(m.type==='attributes'){
          if(m.target && m.target.tagName==='IMG'){ clearImg(m.target); markImg(m.target); }
          continue;
        }
        if(m.addedNodes){
          for(var j=0;j<m.addedNodes.length;j++) scan(m.addedNodes[j]);
        }
      }
    });
    mo.observe(document.documentElement,{childList:true,subtree:true,attributes:true,attributeFilter:['src']});
  }

  /* ---------- 局部叠加层（容器 / 链接 / 按钮） ---------- */
  var activeCovers=[];
  function stillCovered(el){
    for(var i=0;i<el.children.length;i++){
      var c=el.children[i];
      if(c.classList && c.classList.contains('mu-local-load')) return true;
    }
    return false;
  }
  function cover(el, opts){
    if(!el || el.nodeType!==1 || !el.classList) return function(){};
    opts=opts||{};
    el.classList.add('mu-load-host');
    var ov=document.createElement('div');
    ov.className='mu-local-load'+(opts.small?' sm':'')+(opts.xs?' xs':'');
    var info=nextGifInfo();
    var im=document.createElement('img');
    im.src=info.url;
    im.alt='';
    im.setAttribute('data-mu-skip','1');
    im.className='mu-local-load-gif';
    ov.appendChild(im);
    var caption=info.text||opts.text||'';
    if(caption && !opts.small && !opts.xs){
      var t=document.createElement('div');
      t.className='mu-local-load-txt';
      t.textContent=caption;
      ov.appendChild(t);
    }
    el.appendChild(ov);
    var removed=false;
    function remove(){
      if(removed) return;
      removed=true;
      var i=activeCovers.indexOf(remove);
      if(i>=0) activeCovers.splice(i,1);
      if(ov.parentNode) ov.parentNode.removeChild(ov);
      if(!stillCovered(el)) el.classList.remove('mu-load-host');
    }
    activeCovers.push(remove);
    return remove;
  }

  /* 主内容区域：设置页等局部加载用 */
  function mainTarget(){
    var m=document.querySelector('main');
    if(m){
      var inner=m.querySelector('#setMain');
      return inner || m;
    }
    return document.querySelector('.m-wrap') || document.querySelector('.layout-shell');
  }

  function fxEnabled(){ return window.MU_LOADING_FX !== false; }
  function isTabNavLink(a){
    try{ return !!(a && a.closest && a.closest('.side-nav-links, .m-nav')); }catch(e){ return false; }
  }

  /* 页面跳转 / 提交时的整页模糊遮罩 + 居中加载动图（按屏幕大小自适应居中）
   * fx=true 仅用于切换导航标签页，且用户开启了加载动画特效 */
  var pageRemove=null;
  function coverPage(fx){
    if(pageRemove) return pageRemove;
    var useFx=(fx===true);
    try{ sessionStorage.setItem(NAV_KEY, JSON.stringify({t:Date.now(), fx:useFx})); }catch(e){}
    var info=nextGifInfo();
    var ov=document.createElement('div');
    ov.className='mu-page-load';
    var box=document.createElement('div');
    box.className='mu-page-load-box';
    var im=document.createElement('img');
    im.src=info.url;
    im.alt='';
    im.setAttribute('data-mu-skip','1');
    box.appendChild(im);
    if(info.text){
      var t=document.createElement('div');
      t.className='mu-page-load-txt';
      t.textContent=info.text;
      box.appendChild(t);
    }
    ov.appendChild(box);
    document.body.appendChild(ov);
    var removed=false;
    var timer=setTimeout(function(){ if(pageRemove) pageRemove(); }, 20000);
    function remove(){
      if(removed) return;
      removed=true;
      clearTimeout(timer);
      if(ov.parentNode) ov.parentNode.removeChild(ov);
      if(pageRemove===remove) pageRemove=null;
    }
    pageRemove=remove;
    return remove;
  }

  document.addEventListener('click', function(e){
    if(e.defaultPrevented || e.button!==0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    var t=e.target;
    if(!t || !t.closest) return;
    var a=t.closest('a[href]');
    if(!a || a.target==='_blank' || a.hasAttribute('download') || a.hasAttribute('data-confirm') || a.dataset.noload!==undefined) return;
    var href=a.getAttribute('href')||'';
    if(!href || href.charAt(0)==='#' || /^(javascript:|mailto:|tel:)/i.test(href)) return;
    var url;
    try{ url=new URL(a.href, location.href); }catch(_){ return; }
    if(url.origin!==location.origin) return;
    coverPage(fxEnabled() && isTabNavLink(a));
  }, true);

  window.addEventListener('pageshow', function(){
    try{ sessionStorage.removeItem(NAV_KEY); }catch(e){}
    var list=activeCovers.slice();
    for(var i=0;i<list.length;i++){ try{ list[i](); }catch(_){} }
    if(pageRemove) pageRemove();
  });

  /* ---------- 跳转后的全屏过渡：加载中显示 loading-1.gif，加载完成后播放一遍 loading-2.gif ---------- */
  function readNavStart(){
    var raw=null;
    try{ raw=sessionStorage.getItem(NAV_KEY); if(raw) sessionStorage.removeItem(NAV_KEY); }catch(e){}
    if(!raw) return 0;
    var obj=null;
    try{ obj=JSON.parse(raw); }catch(e){ obj={t:parseInt(raw,10), fx:false}; }
    if(!obj || !obj.t) return 0;
    if(Date.now()-obj.t>120000) return 0;
    // 只有切换导航标签页且开启特效时才播放 loading-2 过渡，其他加载只显示 loading-1.gif
    if(!obj.fx) return 0;
    if(!fxEnabled()) return 0;
    return obj.t;
  }
  function runIntro(start){
    if(!start) return;
    var ov=document.createElement('div');
    ov.className='mu-page-load mu-nav-intro';
    var box=document.createElement('div');
    box.className='mu-page-load-box';
    var im=document.createElement('img');
    im.alt='';
    im.setAttribute('data-mu-skip','1');
    var txt=document.createElement('div');
    txt.className='mu-page-load-txt';
    box.appendChild(im);
    box.appendChild(txt);
    ov.appendChild(box);
    var rootEl=document.documentElement;
    // 过渡期间先隐藏新页面内容，等 loading-2.gif 播放结束再展示
    rootEl.classList.add('mu-nav-intro-hide');
    rootEl.appendChild(ov);
    var finished=false;
    function showGif(name){
      im.src=assetUrl(name);
      var label=gifText(name);
      txt.textContent=label;
      txt.style.display=label?'':'none';
    }
    showGif(LOAD_GIF);
    if(im.fetchPriority!==undefined){ try{ im.fetchPriority='high'; }catch(e){} }
    function finish(){
      if(finished) return;
      finished=true;
      var elapsed=Math.max(0, Date.now()-start);
      // 加载用时 >= 5s：完整播放一轮 loading-2.gif；否则总播放时长为加载总时长的 1/3
      var playMs=elapsed>=5000 ? INTRO_FULL_MS : Math.max(120, elapsed/3);
      var started=false;
      function startTimer(){
        if(started) return;
        started=true;
        setTimeout(function(){
          rootEl.classList.remove('mu-nav-intro-hide');
          ov.classList.add('out');
          setTimeout(function(){ if(ov.parentNode) ov.parentNode.removeChild(ov); }, 200);
        }, playMs);
      }
      im.addEventListener('load', startTimer);
      im.addEventListener('error', startTimer);
      // 加载完成后切换为 loading-2.gif：桌面端全屏铺满播放，手机端居中显示
      ov.classList.add('intro2');
      showGif(INTRO_GIF);
      if(im.complete && im.naturalWidth>0) startTimer();
      // 图片迟迟未就绪也不让遮罩一直停留
      setTimeout(startTimer, 4000);
    }
    if(document.readyState==='complete') finish();
    else window.addEventListener('load', finish);
    setTimeout(finish, 20000);
  }
  runIntro(readNavStart());

  window.MULoad={
    cover: cover,
    coverMain: coverPage,
    coverPage: coverPage,
    mainTarget: mainTarget,
    gif: nextGif,
    mark: markImg,
    clear: clearImg
  };
})();
