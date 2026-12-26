/* 局部加载提示：哪里在加载就在哪里叠加 /Assets 里的加载动图，不使用全屏遮罩 */
(function(){
  try{
    var q=new URLSearchParams(location.search).get('client');
    if(q && /^(android|windows|desktop)$/i.test(q)) document.cookie='mu_client='+q.toLowerCase()+'; path=/; max-age=31536000; SameSite=Lax';
  }catch(e){}

  var assets=(window.MU_ASSETS||[]).filter(function(n){ return /\.(gif|webp|png|jpg|jpeg|svg)$/i.test(n); });
  var preferred=assets.filter(function(n){ return /load/i.test(n) && /\.gif$/i.test(n); });
  if(!preferred.length) preferred=assets.filter(function(n){ return /\.gif$/i.test(n); });
  if(!preferred.length) preferred=assets;
  var GIFS=preferred.length?preferred:['loading-1.gif'];
  var TEXTS={};
  try{ TEXTS=window.MU_LOADING_TEXTS||{}; }catch(e){ TEXTS={}; }
  var gifIdx=0;
  function nextGifInfo(){
    var n=GIFS[gifIdx % GIFS.length]; gifIdx++;
    return {name:n, url:'/Assets/'+encodeURIComponent(n), text:TEXTS[n]||''};
  }
  function nextGif(){ return nextGifInfo().url; }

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
    return function remove(){
      if(removed) return;
      removed=true;
      if(ov.parentNode) ov.parentNode.removeChild(ov);
      if(!stillCovered(el)) el.classList.remove('mu-load-host');
    };
  }

  /* 主内容区域：侧栏点击跳转时把加载标叠加在这里 */
  function mainTarget(){
    var m=document.querySelector('main');
    if(m){
      var inner=m.querySelector('#setMain');
      return inner || m;
    }
    return document.querySelector('.m-wrap') || document.querySelector('.layout-shell') || document.body;
  }

  /* 点击站内链接时：在要加载的地方叠加加载动图（侧栏链接统一显示在主页面内容区） */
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
    var inSide=!!a.closest('.side-nav, .m-nav, .set-side, .rail');
    var host=inSide ? mainTarget() : a;
    if(!host || stillCovered(host)) return;
    var rm=cover(host, inSide ? {} : {small:true});
    var timer=setTimeout(rm, 15000);
    window.addEventListener('pageshow', function once(){
      clearTimeout(timer); rm();
      window.removeEventListener('pageshow', once);
    });
  }, true);

  window.MULoad={
    cover: cover,
    gif: nextGif,
    mark: markImg,
    clear: clearImg
  };
})();
