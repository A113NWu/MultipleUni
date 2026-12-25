(function(){
  var sb=document.getElementById('sideNav'),bg=document.getElementById('sideNavBg'),
      tg=document.getElementById('navToggle'),cl=document.getElementById('navClose');
  if(!sb||!tg) return;
  function open(){ sb.classList.add('open'); if(bg) bg.classList.add('on'); }
  function close(){ sb.classList.remove('open'); if(bg) bg.classList.remove('on'); }
  tg.addEventListener('click',open);
  if(cl) cl.addEventListener('click',close);
  if(bg) bg.addEventListener('click',close);
  document.addEventListener('keydown',function(e){ if(e.key==='Escape') close(); });
  sb.querySelectorAll('a').forEach(function(a){ a.addEventListener('click',close); });
})();
