
(function(){
  var rail=document.getElementById('homeRail');
  if(!rail) return;
  setInterval(function(){
    var oldList=rail.querySelector('.rail-notices .rail-list');
    var scrollTop=oldList?oldList.scrollTop:0;
    fetch('/home-api/sidebar',{cache:'no-store'}).then(function(r){
      if(!r.ok) throw new Error('refresh');
      return r.json();
    }).then(function(d){
      if(!d.html) return;
      var box=document.createElement('div');
      box.innerHTML=d.html;
      var next=box.firstElementChild;
      if(next){
        rail.replaceWith(next); rail=next;
        var newList=rail.querySelector('.rail-notices .rail-list');
        if(newList) newList.scrollTop=scrollTop;
      }
    }).catch(function(){});
  },60000);
})();
