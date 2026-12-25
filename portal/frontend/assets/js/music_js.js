
(function(){
  var audio=document.getElementById('audio'); if(!audio) return;
  var tracks=[], cur=0, ac=null, analyser=null, dataArr=null;
  function $(id){ return document.getElementById(id); }
  function fmt(s){ if(!isFinite(s)||s<0) return '0:00'; s=Math.floor(s);
    return Math.floor(s/60)+':'+('0'+(s%60)).slice(-2); }
  fetch('/music-api/list',{cache:'no-store'}).then(function(r){return r.json();})
    .then(function(d){ tracks=d.tracks||[]; render(); }).catch(function(){ render(); });
  function render(){
    var list=$('trackList'); list.innerHTML='';
    if(!tracks.length){ $('nowTitle').textContent='尚未上传音乐'; $('nowTag').textContent='EMPTY'; return; }
    tracks.forEach(function(t,i){
      var b=document.createElement('button'); b.className='track'; b.type='button';
      var idx=document.createElement('span'); idx.className='idx'; idx.textContent=('0'+(i+1)).slice(-2);
      var tn=document.createElement('span'); tn.className='tn'; tn.textContent=t.name.replace(/\.[^.]+$/,'');
      var tm=document.createElement('span'); tm.className='tm'; tm.textContent=(t.size/1048576).toFixed(1)+' MB';
      b.appendChild(idx); b.appendChild(tn); b.appendChild(tm);
      b.onclick=function(){ load(i,true); };
      list.appendChild(b);
    });
    load(0,false);
  }
  function load(i,autoplay){
    if(!tracks[i]) return; cur=i;
    audio.src=tracks[i].url;
    $('nowTitle').textContent=tracks[i].name.replace(/\.[^.]+$/,'');
    $('nowTag').textContent=(i===0?'NEW':'');
    document.querySelectorAll('.track').forEach(function(r,k){ r.classList.toggle('on',k===i); });
    if(autoplay) play();
  }
  function ensure(){
    if(ac) return;
    var Ctx=window.AudioContext||window.webkitAudioContext; if(!Ctx) return;
    ac=new Ctx(); var src=ac.createMediaElementSource(audio);
    analyser=ac.createAnalyser(); analyser.fftSize=256;
    dataArr=new Uint8Array(analyser.frequencyBinCount);
    src.connect(analyser); analyser.connect(ac.destination); draw();
  }
  function draw(){
    var cv=$('spectrum'); if(!cv) return;
    var g2=cv.getContext('2d'); var w=cv.clientWidth; var h=90;
    if(cv.width!==w){ cv.width=w; cv.height=h; }
    requestAnimationFrame(draw);
    if(!analyser){ g2.clearRect(0,0,w,h); return; }
    analyser.getByteFrequencyData(dataArr);
    g2.clearRect(0,0,w,h);
    var bars=64, step=Math.floor(dataArr.length/bars), bw=w/bars;
    for(var i=0;i<bars;i++){
      var v=dataArr[i*step]/255, bh=Math.max(2,v*h*0.92);
      var g=g2.createLinearGradient(0,h-bh,0,h);
      g.addColorStop(0,'rgba(169,180,255,.95)'); g.addColorStop(1,'rgba(125,140,240,.22)');
      g2.fillStyle=g; g2.fillRect(i*bw+1,h-bh,bw-2,bh);
    }
  }
  function play(){ ensure(); if(ac&&ac.state==='suspended') ac.resume();
    audio.play().catch(function(){}); }
  audio.addEventListener('play',function(){ $('btnPlay').textContent='❚❚'; $('disc').classList.add('spin'); });
  audio.addEventListener('pause',function(){ $('btnPlay').textContent='▶'; $('disc').classList.remove('spin'); });
  audio.addEventListener('timeupdate',function(){
    if(audio.duration){ $('seek').value=String(Math.floor(audio.currentTime/audio.duration*1000)); $('cur').textContent=fmt(audio.currentTime); }
  });
  audio.addEventListener('loadedmetadata',function(){ $('dur').textContent=fmt(audio.duration); });
  audio.addEventListener('ended',function(){ if(tracks.length>1) load((cur+1)%tracks.length,true); });
  $('btnPlay').onclick=function(){ if(audio.paused) play(); else audio.pause(); };
  $('seek').oninput=function(){ if(audio.duration) audio.currentTime=audio.duration*this.value/1000; };
  $('vol').oninput=function(){ audio.volume=this.value/100; };
  audio.volume=0.8; draw();
})();
