
(function(){
  var me = window.MU_ME || {};
  function $(id){ return document.getElementById(id); }
  function api(path, opts){
    opts = opts || {};
    opts.headers = Object.assign({'Accept':'application/json'}, opts.headers || {});
    return fetch(path, opts).then(function(r){
      return r.json().catch(function(){ return {}; }).then(function(d){
        if(!r.ok) throw new Error(d.error || ('HTTP '+r.status));
        return d;
      });
    });
  }
  function post(path, data){
    return api(path, {method:'POST', headers:{'Content-Type':'application/json'},
      body:JSON.stringify(data || {})});
  }
  function renderStatus(st){
    var node = st.node || {};
    var relay = st.relay || null;
    $('fedNode').textContent = '节点 ' + (node.name||'') + ' · ' + (node.id||'') +
      ' · 已连接 ' + (st.peer_count||0) + ' 个服务器' +
      (st.auto_connect === false ? ' · 自动互联已关闭' : ' · 自动互联已开启') +
      (relay ? ' · 最快转发 ' + relay.name + (relay.latency_ms ? '（'+relay.latency_ms+'ms）' : '') : '');
    $('btnFedUp').style.display = st.share_storage === false ? 'none' : '';
    var list = $('peerList'); list.innerHTML = '';
    var peers = st.peers || [];
    if(!peers.length){
      var empty = document.createElement('p');
      empty.className = 'small muted';
      empty.textContent = '还没有其他服务器。生成邀请码发给朋友，或粘贴对方的邀请码加入。';
      list.appendChild(empty);
      return;
    }
    peers.forEach(function(p){
      var row = document.createElement('div');
      row.className = 'admin-row';
      row.style.cssText = 'display:flex;gap:10px;align-items:center;padding:10px 0;border-bottom:1px solid #2a2a2f';
      var dot = document.createElement('span');
      dot.style.cssText = 'width:8px;height:8px;border-radius:50%;background:'+(p.online?'#65d98b':'#6f6f78');
      var grow = document.createElement('div');
      grow.style.cssText = 'flex:1;min-width:0';
      var b = document.createElement('b'); b.textContent = p.name || p.id;
      var sub = document.createElement('div'); sub.className = 'sub small muted';
      sub.textContent = (p.url||'') + ' · ' + (p.online ? '在线' : '离线') +
        (p.latency_ms ? ' · ' + p.latency_ms + 'ms' : '');
      grow.appendChild(b); grow.appendChild(sub);
      row.appendChild(dot); row.appendChild(grow);
      if(me.is_admin){
        var del = document.createElement('button');
        del.className = 'danger-link'; del.type = 'button'; del.textContent = '移除';
        del.onclick = function(){
          if(!confirm('移除节点 ' + (p.name||p.id) + '？')) return;
          post('/federation-api/peer-delete', {id:p.id}).then(loadStatus).catch(alert);
        };
        row.appendChild(del);
      }
      list.appendChild(row);
    });
  }
  function loadStatus(){
    return api('/federation-api/status').then(renderStatus).catch(function(e){
      $('fedNode').textContent = '联邦状态不可用：' + e.message;
    });
  }
  function fmtSize(n){
    n = Number(n) || 0;
    if(n >= 1073741824) return (n/1073741824).toFixed(1) + ' GB';
    if(n >= 1048576) return (n/1048576).toFixed(1) + ' MB';
    if(n >= 1024) return (n/1024).toFixed(1) + ' KB';
    return n + ' B';
  }
  function renderShared(d){
    var t = d.total || {};
    var nodes = d.nodes || [];
    if(!nodes.length){
      $('storageStats').textContent = '本节点未开启共享存储，或没有可用节点。';
      $('nodeStorage').innerHTML = '';
      return;
    }
    $('storageStats').textContent = '共 ' + nodes.length + ' 个节点 · 共享文件 ' +
      (t.shared_files||0) + ' 个（' + fmtSize(t.shared_bytes) + '） · 总容量 ' +
      fmtSize(t.disk_total) + ' · 剩余 ' + fmtSize(t.disk_free);
    var wrap = $('nodeStorage'); wrap.innerHTML = '';
    nodes.forEach(function(n){
      var node = n.node || {};
      var stats = n.stats || {};
      var box = document.createElement('div');
      box.style.cssText = 'margin-top:14px;border-top:1px solid #2a2a2f;padding-top:10px';
      var h = document.createElement('b');
      h.textContent = (node.name||node.id||'节点') + (n.local ? '（本机）' : '');
      var sub = document.createElement('div');
      sub.className = 'small muted';
      sub.textContent = (node.url||'') + ' · 共享 ' + (n.files||[]).length + ' 个文件（' +
        fmtSize(stats.shared_bytes) + '） · 剩余 ' + fmtSize(stats.disk_free);
      box.appendChild(h); box.appendChild(sub);
      var files = n.files || [];
      if(!files.length){
        var empty = document.createElement('div');
        empty.className = 'small muted';
        empty.style.marginTop = '6px';
        empty.textContent = '暂无共享文件';
        box.appendChild(empty);
      } else {
        var list = document.createElement('div');
        list.style.marginTop = '8px';
        files.forEach(function(f){
          var row = document.createElement('div');
          row.style.cssText = 'display:flex;gap:10px;align-items:center;padding:6px 0;border-bottom:1px solid #232328';
          var nm = document.createElement('div');
          nm.style.cssText = 'flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap';
          nm.textContent = f.name;
          var sz = document.createElement('span');
          sz.className = 'small muted';
          sz.textContent = fmtSize(f.size);
          var a = document.createElement('a');
          a.className = 'btn ghost sm';
          a.textContent = '下载';
          a.href = '/fed-storage/' + encodeURIComponent(node.id) + '/' + encodeURIComponent(f.name);
          row.appendChild(nm); row.appendChild(sz); row.appendChild(a);
          list.appendChild(row);
        });
        box.appendChild(list);
      }
      wrap.appendChild(box);
    });
  }
  function loadShared(){
    return api('/federation-api/shared').then(renderShared).catch(function(e){
      $('storageStats').textContent = '共享存储不可用：' + e.message;
      $('nodeStorage').innerHTML = '';
    });
  }
  var upInput = $('fedUp');
  $('btnFedUp').onclick = function(){ upInput.click(); };
  upInput.onchange = function(){
    var file = upInput.files && upInput.files[0];
    if(!file) return;
    $('fedUpTip').textContent = '正在上传 ' + file.name + '…';
    fetch('/federation-api/shared-upload', {
      method: 'POST',
      headers: {'X-Filename': encodeURIComponent(file.name),
                'Content-Type': 'application/octet-stream'},
      body: file
    }).then(function(r){
      return r.json().catch(function(){ return {}; }).then(function(d){
        if(!r.ok) throw new Error(d.error || ('HTTP ' + r.status));
        return d;
      });
    }).then(function(){
      $('fedUpTip').textContent = '已上传到共享目录';
      upInput.value = '';
      loadShared();
    }).catch(function(e){
      $('fedUpTip').textContent = '上传失败：' + e.message;
    });
  };
  $('btnSync').onclick = function(){
    post('/federation-api/sync', {}).then(function(d){
      loadStatus();
      if(d.added) alert('同步到 ' + d.added + ' 条新消息');
    }).catch(function(e){ alert(e.message); });
  };
  if(me.is_admin){
    $('btnInvite').onclick = function(){
      post('/federation-api/invite', {}).then(function(d){
        var box = $('inviteBox');
        box.style.display = 'block';
        box.innerHTML = '';
        var tip = document.createElement('div');
        tip.className = 'small muted';
        tip.textContent = '邀请码（7 天内有效，仅可使用一次）：';
        var ta = document.createElement('textarea');
        ta.readOnly = true; ta.value = d.token; ta.rows = 3;
        ta.style.cssText = 'width:100%;margin-top:8px;background:#141416;color:#ececef;border:1px solid #35353b;border-radius:10px;padding:10px';
        var copy = document.createElement('button');
        copy.className = 'btn sm'; copy.type = 'button'; copy.textContent = '复制邀请码';
        copy.style.marginTop = '8px';
        copy.onclick = function(){
          ta.select();
          try { document.execCommand('copy'); } catch(e) {}
          if(navigator.clipboard) navigator.clipboard.writeText(ta.value).catch(function(){});
          copy.textContent = '已复制';
        };
        box.appendChild(tip); box.appendChild(ta); box.appendChild(copy);
      }).catch(function(e){ alert(e.message); });
    };
    $('btnJoin').onclick = function(){
      var token = prompt('粘贴对方服务器的邀请码：');
      if(!token) return;
      post('/federation-api/join', {token:token.trim()}).then(function(d){
        alert('已加入 ' + ((d.peer && d.peer.name) || '对方节点') + '，联邦消息会出现在聊天室。');
        loadStatus();
      }).catch(function(e){ alert(e.message); });
    };
  } else {
    $('btnInvite').style.display = 'none';
    $('btnJoin').style.display = 'none';
  }
  loadStatus();
  loadShared();
  setInterval(loadStatus, 10000);
  setInterval(loadShared, 60000);
})();
