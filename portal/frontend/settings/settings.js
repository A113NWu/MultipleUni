(function () {
  var $ = function (s, r) { return (r || document).querySelector(s); };
  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }
  function toast(msg, type) {
    var el = $('#toast');
    if (!el) return;
    el.textContent = msg;
    el.className = 'toast show ' + (type || '');
    clearTimeout(toast._t);
    toast._t = setTimeout(function () { el.className = 'toast'; }, 2600);
  }
  function postJSON(path, data) {
    return fetch(path, {
      method: 'POST',
      credentials: 'same-origin',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data || {})
    }).then(function (r) {
      return r.json().catch(function () { return {}; }).then(function (d) {
        if (!r.ok) throw new Error(d.error || ('请求失败（' + r.status + '）'));
        return d;
      });
    });
  }
  function uploadFile(path, file) {
    return fetch(path, {
      method: 'POST',
      credentials: 'same-origin',
      headers: {
        'Content-Type': file.type || 'application/octet-stream',
        'X-Filename': encodeURIComponent(file.name || 'file')
      },
      body: file
    }).then(function (r) {
      return r.json().catch(function () { return {}; }).then(function (d) {
        if (!r.ok) throw new Error(d.error || '上传失败');
        return d;
      });
    });
  }

  var S = null;
  var current = 'profile';
  var NAV_LABELS = [['home', '首页'], ['social', '动态'], ['blog', '博客'], ['mc', 'MC 服务器'],
    ['activities', '活动'], ['chat', '聊天室'], ['federation', '联邦'], ['ops', '运维 / 反馈'], ['cloud', '云盘']];
  var RAIL_LABELS = [['online', '当前在线用户'], ['topics', '主要话题热度'], ['server', '服务器信息'],
    ['notices', '通知'], ['blog', '当前最火博客']];

  function menuDefs() {
    var groups = [
      { title: '个人', items: [
        { id: 'profile', icon: '◉', label: '个人资料' },
        { id: 'email', icon: '✉', label: '邮箱绑定' },
        { id: 'security', icon: '⛨', label: '安全与密码' },
        { id: 'sponsor', icon: '☕', label: '赞助与云盘' },
        { id: 'phone', icon: '✆', label: '手机号' },
        { id: 'oauth', icon: '⇄', label: '第三方绑定' }
      ]},
      { title: '偏好设置', items: [
        { id: 'layout', icon: '✦', label: '个性化布局' },
        { id: 'theme', icon: '☾', label: '界面主题' },
        { id: 'language', icon: '文', label: '显示语言' }
      ]},
      { title: '集成', items: [
        { id: 'ai', icon: '⚡', label: 'AI 与 MCP' }
      ]},
      { title: '隐私', items: [
        { id: 'blocked', icon: '⊘', label: '屏蔽用户' },
        { id: 'groups', icon: '▤', label: '用户分组' }
      ]}
    ];
    if (S && S.user && S.user.is_admin) {
      groups.push({ title: '管理员设置', items: [
        { id: 'admin:modules', icon: '⚙', label: '功能与权限' },
        { id: 'admin:brand', icon: '◈', label: '品牌外观' },
        { id: 'admin:content', icon: '▤', label: '首页内容' },
        { id: 'admin:activities', icon: '✦', label: '活动管理' },
        { id: 'admin:social', icon: '◎', label: '动态与博客管理' },
        { id: 'admin:register', icon: '✉', label: '注册与邮件' },
        { id: 'admin:account', icon: '⛨', label: '管理员密码' },
        { id: 'admin:users', icon: '☺', label: '用户管理' },
        { id: 'admin:sponsor', icon: '☕', label: '赞助配置' },
        { id: 'admin:aize', icon: '⚡', label: 'Aize 设置' }
      ]});
    }
    return groups;
  }

  function renderWarnings() {
    var html = '';
    if (S.user.email) {
      html += '<div class="warn amber"><b>已绑定邮箱</b>' + esc(S.user.email) + '</div>';
    } else {
      html += '<div class="warn amber"><b>尚未绑定邮箱</b>绑定邮箱后可接收互动通知邮件，请在左侧「邮箱绑定」中设置</div>';
    }
    if (!S.user.banner_url) {
      html += '<div class="warn blue"><b>还没有个人横幅</b>点击「更换横幅」上传图片，将展示在个人主页顶部</div>';
    }
    $('#warnCards').innerHTML = html;
  }

  function renderMenu() {
    var html = '';
    menuDefs().forEach(function (g) {
      html += '<div class="menu-title">' + esc(g.title) + '</div>';
      g.items.forEach(function (it) {
        if (it.href) {
          html += '<a class="menu-item" href="' + esc(it.href) + '"><span class="menu-ico">' + esc(it.icon) + '</span>' + esc(it.label) + '</a>';
        } else {
          html += '<button type="button" class="menu-item' + (it.id === current ? ' on' : '') + '" data-pane="' + esc(it.id) + '" data-label="' + esc(it.label) + '"><span class="menu-ico">' + esc(it.icon) + '</span>' + esc(it.label) + '</button>';
        }
      });
    });
    $('#setMenu').innerHTML = html;
    function syncSideCur(b) {
      var cur = $('#setSideCur');
      if (cur && b) cur.textContent = b.dataset.label || '设置菜单';
    }
    document.querySelectorAll('#setMenu [data-pane]').forEach(function (b) {
      if (b.dataset.pane === current) syncSideCur(b);
      b.onclick = function () {
        current = b.dataset.pane;
        document.querySelectorAll('#setMenu .menu-item').forEach(function (x) { x.classList.toggle('on', x === b); });
        syncSideCur(b);
        if (window.__closeSetSide) window.__closeSetSide();
        showPane();
        window.scrollTo(0, 0);
      };
    });
  }

  function field(label, inner) {
    return '<label class="field"><span>' + esc(label) + '</span>' + inner + '</label>';
  }

  function profileHTML() {
    var u = S.user;
    var banner = u.banner_url
      ? '<img id="bannerPreview" src="' + esc(u.banner_url) + '" alt="">'
      : '<img id="bannerPreview" alt="" style="display:none">';
    var avatar = u.avatar_url
      ? '<img id="avatarPreview" src="' + esc(u.avatar_url) + '" alt="">'
      : esc((u.username || '?').slice(0, 1).toUpperCase());
    return '<div class="card">' +
      '<div class="banner" id="bannerBox">' + banner +
        '<button type="button" class="pill" id="bannerPick">更换横幅</button></div>' +
      '<div class="avatar-row">' +
        '<div class="avatar" id="avPick" title="点击更换头像">' + avatar + '</div>' +
        '<div class="avatar-actions"><button type="button" class="pill" id="avatarPickBtn">更换头像</button>' +
        '<button type="button" class="pill ghost" id="editBtn">装扮</button></div>' +
      '</div>' +
      '<div id="profileForm">' +
        field('昵称', '<input class="input" id="pfName" maxlength="16" value="' + esc(u.username) + '">') +
        field('个人简介', '<textarea class="input" id="pfSig" maxlength="120">' + esc(u.signature) + '</textarea>') +
        field('位置', '<input class="input" id="pfLoc" maxlength="60" placeholder="例如：中国 广东省 深圳市" value="' + esc(u.location) + '">') +
        '<div class="two">' +
          field('生日', '<input class="input" type="date" id="pfBirthday" value="' + esc(u.birthday) + '">') +
          field('语言', '<select class="input" id="pfLang"><option value="zh"' + (S.lang === 'zh' ? ' selected' : '') + '>中文（中国大陆）</option><option value="en"' + (S.lang === 'en' ? ' selected' : '') + '>English</option></select>') +
        '</div>' +
        field('我的爱好', '<input class="input" id="pfHobbies" maxlength="160" placeholder="例如：铁路摄影、独立音乐" value="' + esc(u.hobbies) + '">') +
        '<div class="save-row"><button type="button" class="btn" id="pfSave">保存资料</button></div>' +
      '</div></div>';
  }

  function bindProfile() {
    var bannerFile = document.createElement('input');
    bannerFile.type = 'file'; bannerFile.accept = 'image/*'; bannerFile.hidden = true;
    var avFile = document.createElement('input');
    avFile.type = 'file'; avFile.accept = 'image/*'; avFile.hidden = true;
    document.body.appendChild(bannerFile); document.body.appendChild(avFile);
    function openBanner() { bannerFile.click(); }
    $('#bannerPick').onclick = function (e) { e.stopPropagation(); openBanner(); };
    $('#bannerBox').onclick = openBanner;
    bannerFile.onchange = function () {
      var f = bannerFile.files[0]; if (!f) return;
      var url = URL.createObjectURL(f);
      var img = $('#bannerPreview'); img.src = url; img.style.display = 'block';
      uploadFile('/api/settings/banner', f).then(function () {
        toast('横幅已更新', 'ok'); return load();
      }).catch(function (e) { toast(e.message || '横幅上传失败', 'err'); });
    };
    function openAv() { avFile.click(); }
    $('#avPick').onclick = openAv;
    $('#avatarPickBtn').onclick = openAv;
    avFile.onchange = function () {
      var f = avFile.files[0]; if (!f) return;
      var r = new FileReader();
      r.onload = function () { $('#avPick').innerHTML = '<img src="' + r.result + '" alt="">'; };
      r.readAsDataURL(f);
      uploadFile('/api/settings/avatar', f).then(function () {
        toast('头像已更新', 'ok'); return load();
      }).catch(function (e) { toast(e.message || '头像上传失败', 'err'); });
    };
    $('#editBtn').onclick = function () {
      var f = $('#profileForm'); if (f) f.scrollIntoView({ behavior: 'smooth', block: 'center' });
    };
    $('#pfLang').onchange = function () { location.href = '/lang/' + this.value; };
    $('#pfSave').onclick = function () {
      var payload = {
        username: $('#pfName').value.trim(),
        signature: $('#pfSig').value,
        location: $('#pfLoc').value,
        birthday: $('#pfBirthday').value,
        hobbies: $('#pfHobbies').value
      };
      postJSON('/api/settings/profile', payload).then(function () {
        toast('资料已保存', 'ok'); return load();
      }).catch(function (e) { toast(e.message || '保存失败', 'err'); });
    };
  }

  function emailHTML() {
    var u = S.user;
    var status = u.email
      ? '<div class="kv"><span>当前邮箱</span><b>' + esc(u.email) + (u.email_verified ? ' · 已验证' : '') + '</b></div>'
      : '<p class="sub">还没有绑定邮箱；绑定后可以接收互动通知邮件，也可以用于登录。</p>';
    return '<div class="card"><h3>邮箱绑定</h3>' + status +
      field('邮箱地址', '<input class="input" id="bindEmail" type="email" placeholder="you@example.com" value="' + esc(u.email || '') + '">') +
      '<div class="save-row" style="justify-content:flex-start"><button type="button" class="btn" id="bindEmailSave">' + (u.email ? '更新邮箱' : '发送验证邮件') + '</button></div>' +
      '<div id="bindEmailHint" class="sub"></div>' +
      '<p class="sub" style="margin-top:10px">提交后会向该邮箱发送验证链接，点击邮件中的链接即可完成绑定或更换（24 小时内有效）。</p></div>';
  }
  function bindEmail() {
    var btn = $('#bindEmailSave'); if (!btn) return;
    btn.onclick = function () {
      var email = ($('#bindEmail').value || '').trim();
      if (!email) { toast('请填写邮箱地址', 'err'); return; }
      btn.disabled = true;
      postJSON('/api/settings/email', { email: email }).then(function (d) {
        btn.disabled = false;
        var hint = $('#bindEmailHint');
        if (hint) hint.textContent = d.message || '';
        toast(d.message || '验证邮件已发送', 'ok');
        if (d.ok && !d.pending) { return load(); }
      }).catch(function (e) { btn.disabled = false; toast(e.message || '操作失败', 'err'); });
    };
  }

  function securityHTML() {
    return '<div class="card"><h3>安全与密码</h3><p class="sub">建议定期更换密码，至少 6 位。</p>' +
      '<div class="two">' +
      field('当前密码', '<input class="input" id="pwOld" type="password" autocomplete="current-password">') +
      field('新密码', '<input class="input" id="pwNew" type="password" autocomplete="new-password">') +
      field('确认新密码', '<input class="input" id="pwCfm" type="password" autocomplete="new-password">') +
      '</div><div class="save-row"><button type="button" class="btn" id="pwSave">更新密码</button></div></div>';
  }
  function bindSecurity() {
    $('#pwSave').onclick = function () {
      var o = $('#pwOld').value, n = $('#pwNew').value, c = $('#pwCfm').value;
      if (!o || !n) { toast('请填写完整', 'err'); return; }
      if (n !== c) { toast('两次输入的新密码不一致', 'err'); return; }
      postJSON('/api/settings/password', { old_password: o, new_password: n, confirm_password: c }).then(function () {
        $('#pwOld').value = ''; $('#pwNew').value = ''; $('#pwCfm').value = '';
        toast('密码已更新', 'ok');
      }).catch(function (e) { toast(e.message || '修改失败', 'err'); });
    };
  }

  function fmtSize(n) {
    n = Number(n || 0);
    var units = ['B', 'KB', 'MB', 'GB'], i = 0;
    while (n >= 1024 && i < units.length - 1) { n /= 1024; i++; }
    return (i <= 1 ? Math.round(n) : n.toFixed(1)) + ' ' + units[i];
  }

  function sponsorHTML() {
    var sp = S.sponsor || {};
    var q = S.quota || {};
    var until = sp.permanent ? '永久' : (sp.until ? new Date(sp.until * 1000).toLocaleDateString() : '—');
    var limit = Number(q.limit || 0), used = Number(q.used || 0);
    var pct = limit ? Math.min(100, Math.round(used * 100 / limit)) : 0;
    return '<div class="card"><h3>赞助与云盘</h3><p class="sub">你上传的头像、横幅、动态/博客附件、聊天文件与投稿作品都会保存在自己的云盘空间，并计入用量。</p>' +
      '<div class="kv"><span>当前身份</span><b>' + esc(sp.title || (S.user.is_admin ? '管理员' : '普通成员')) + '</b></div>' +
      '<div class="kv"><span>有效期</span><b>' + esc(until) + '</b></div>' +
      '<div class="kv"><span>云盘空间</span><b>' + fmtSize(used) + ' / ' + (limit ? fmtSize(limit) : '不限') + '</b></div>' +
      (limit ? '<div class="bar"><b style="width:' + pct + '%"></b></div>' : '') +
      '<p class="sub" style="margin-top:12px">赞助 ￥5/月：聊天室头衔「咖啡赞助者」；￥10/月：头衔「星夜赞助者」并把云盘扩容到 2GB。</p>' +
      '<div class="row-between"><a class="pill" href="https://afdian.com/a/a113nwu" target="_blank" rel="noopener">去爱发电赞助</a>' +
      '<a class="pill ghost" href="/files">打开我的云盘</a></div></div>';
  }

  function phoneHTML() {
    var u = S.user;
    if (u.phone_verified) {
      return '<div class="card"><h3>手机号</h3><p class="sub">手机号已验证，可用于登录。</p>' +
        '<div class="kv"><span>已验证</span><b>' + esc(u.phone) + '</b></div></div>';
    }
    if (!S.sms || !S.sms.enabled) {
      return '<div class="card"><h3>手机号</h3><p class="sub">服务器未开启手机号验证。</p></div>';
    }
    return '<div class="card"><h3>手机号验证</h3><p class="sub">向服务器号码发送含验证码的短信即可完成验证；验证后可以用手机号登录。</p>' +
      field('手机号', '<input class="input" id="smsPhone" inputmode="tel" placeholder="13800138000" value="' + esc(u.phone || '') + '">') +
      '<div class="save-row" style="justify-content:flex-start"><button type="button" class="btn" id="smsSend">获取验证码</button></div>' +
      '<div id="smsHint" class="sub qr-box"></div></div>';
  }
  function bindPhone() {
    var btn = $('#smsSend'); if (!btn) return;
    var timer = null;
    btn.onclick = function () {
      var phone = $('#smsPhone').value.trim();
      if (!phone) { toast('请先填写手机号', 'err'); return; }
      btn.disabled = true;
      postJSON('/sms-api/start', { phone: phone }).then(function (d) {
        btn.disabled = false;
        var hint = $('#smsHint');
        var qr = '/sms-qr?number=' + encodeURIComponent(d.number) + '&code=' + encodeURIComponent(d.code);
        hint.innerHTML = '扫码自动填好短信，或手动向 <b>' + esc(d.number) + '</b> 发送短信：<b>' + esc(d.code) + '</b>' +
          '<img alt="短信二维码" src="' + qr + '">';
        if (timer) clearInterval(timer);
        timer = setInterval(function () {
          fetch('/sms-api/status?id=' + d.id, { cache: 'no-store' }).then(function (r) { return r.json(); }).then(function (s) {
            if (s && s.status === 'verified') { clearInterval(timer); toast('手机号已验证', 'ok'); load(); }
          }).catch(function () {});
        }, 3000);
      }).catch(function (e) { btn.disabled = false; toast(e.message || '获取验证码失败', 'err'); });
    };
  }

  function oauthHTML() {
    var keys = Object.keys(S.oauth || {});
    var html = '<div class="card"><h3>第三方绑定</h3><p class="sub">已绑定的第三方登录方式；解绑或新增绑定请在登录页使用第三方登录。</p>';
    if (!keys.length) html += '<p class="sub">还没有绑定任何第三方账号。</p>';
    keys.forEach(function (k) {
      html += '<div class="kv"><span>' + esc(k) + '</span><b>' + esc(S.oauth[k] || '已绑定') + '</b></div>';
    });
    return html + '</div>';
  }

  function layoutRows(labels, selected) {
    var sel = selected || [];
    var map = {}; labels.forEach(function (x) { map[x[0]] = x[1]; });
    var order = [];
    sel.forEach(function (id) { if (map[id]) order.push([id, map[id]]); });
    labels.forEach(function (x) { if (order.every(function (o) { return o[0] !== x[0]; })) order.push(x); });
    return order.map(function (x) {
      return '<div class="layout-row" data-id="' + x[0] + '"><input type="checkbox" class="lay-chk"' + (sel.indexOf(x[0]) >= 0 ? ' checked' : '') + '>' +
        '<span class="lay-name">' + esc(x[1]) + '</span>' +
        '<span class="lay-btns"><button type="button" class="icon-btn" data-move="up">↑</button><button type="button" class="icon-btn" data-move="down">↓</button></span></div>';
    }).join('');
  }
  function layoutHTML() {
    var l = S.layout || {};
    return '<div class="card"><h3>个性界面布局</h3><p class="sub">默认布局由服务器管理员分发；修改只影响你自己的界面。勾选要显示的组件，用 ↑ ↓ 调整顺序。</p>' +
      '<div class="sub">左侧导航组件</div><div class="layout-list" id="layNav">' + layoutRows(NAV_LABELS, l.nav || []) + '</div>' +
      '<div class="sub" style="margin-top:14px">首页右侧组件</div><div class="layout-list" id="layRail">' + layoutRows(RAIL_LABELS, l.rail || []) + '</div>' +
      '<div class="save-row" style="justify-content:flex-start;align-items:center"><button type="button" class="btn" id="laySave">保存布局</button>' +
      '<button type="button" class="btn ghost" id="layReset">恢复默认</button>' +
      (S.user.is_admin ? '<label style="display:flex;align-items:center;gap:6px;font-size:12px"><input type="checkbox" id="layPublish" style="width:auto"> 保存为全站默认（管理员分发）</label>' : '') +
      '</div></div>';
  }
  function bindLayout() {
    document.querySelectorAll('.layout-list').forEach(function (list) {
      list.addEventListener('click', function (e) {
        var btn = e.target.closest ? e.target.closest('button[data-move]') : null;
        if (!btn) return;
        var row = btn.closest('.layout-row'); if (!row) return;
        if (btn.dataset.move === 'up' && row.previousElementSibling) list.insertBefore(row, row.previousElementSibling);
        if (btn.dataset.move === 'down' && row.nextElementSibling) list.insertBefore(row.nextElementSibling, row);
      });
    });
    function collect(id) {
      var out = [];
      document.querySelectorAll('#' + id + ' .layout-row').forEach(function (row) {
        if (row.querySelector('.lay-chk').checked) out.push(row.dataset.id);
      });
      return out;
    }
    $('#layReset').onclick = function () {
      var d = S.default_layout || {};
      $('#layNav').innerHTML = layoutRows(NAV_LABELS, d.nav || []);
      $('#layRail').innerHTML = layoutRows(RAIL_LABELS, d.rail || []);
      toast('已恢复默认顺序，记得点击保存');
    };
    $('#laySave').onclick = function () {
      var pub = $('#layPublish');
      postJSON('/api/settings/layout', {
        layout: { nav: collect('layNav'), rail: collect('layRail') },
        publish_default: !!(pub && pub.checked)
      }).then(function () { toast('布局已保存', 'ok'); return load(); })
        .catch(function (e) { toast(e.message || '保存失败', 'err'); });
    };
  }

  function themeHTML() {
    var cur = document.documentElement.getAttribute('data-theme') || 'dark';
    var fxOn = S.loading_fx !== false;
    return '<div class="card"><h3>界面主题</h3><p class="sub">选择你喜欢的明暗外观，只保存在当前浏览器。</p>' +
      '<div class="theme-choice">' +
      '<div class="theme-opt' + (cur === 'dark' ? ' on' : '') + '" data-theme-set="dark"><div class="preview dark-prev"></div>深色模式</div>' +
      '<div class="theme-opt' + (cur === 'light' ? ' on' : '') + '" data-theme-set="light"><div class="preview light-prev"></div>浅色模式</div>' +
      '</div></div>' +
      '<div class="card"><h3>加载动画</h3><p class="sub">切换页面时全屏播放 loading-2.gif 过渡动画；关闭后所有加载只显示 loading-1.gif。</p>' +
      '<label style="display:flex;align-items:center;gap:8px;font-size:12.5px;cursor:pointer">' +
      '<input type="checkbox" id="loadingFxToggle" style="width:auto;accent-color:var(--teal)"' + (fxOn ? ' checked' : '') + '>' +
      '<span>启用加载动画特效</span></label></div>';
  }
  function bindTheme() {
    document.querySelectorAll('[data-theme-set]').forEach(function (el) {
      el.onclick = function () {
        var t = el.dataset.themeSet;
        document.documentElement.setAttribute('data-theme', t);
        try { localStorage.setItem('mu_theme', t); } catch (e) {}
        document.querySelectorAll('.theme-opt').forEach(function (x) { x.classList.toggle('on', x === el); });
        toast('主题已切换', 'ok');
      };
    });
    var fxEl = document.getElementById('loadingFxToggle');
    if (fxEl) {
      fxEl.onchange = function () {
        var on = !!fxEl.checked;
        postJSON('/api/settings/loading-fx', { enabled: on }).then(function (d) {
          S.loading_fx = !!(d && d.loading_fx);
          window.MU_LOADING_FX = S.loading_fx;
          toast(S.loading_fx ? '加载动画特效已开启' : '已关闭加载动画特效，仅显示 loading-1.gif', 'ok');
        }).catch(function (e) {
          fxEl.checked = !on;
          toast(e.message || '保存失败', 'err');
        });
      };
    }
  }

  function languageHTML() {
    return '<div class="card"><h3>显示语言</h3><p class="sub">切换界面语言。</p><div class="row-between">' +
      '<a class="pill' + (S.lang === 'zh' ? '' : ' ghost') + '" href="/lang/zh">中文</a>' +
      '<a class="pill' + (S.lang === 'en' ? '' : ' ghost') + '" href="/lang/en">English</a></div></div>';
  }

  function aiHTML() {
    var base = S.base_url || location.origin;
    var rows = (S.tokens || []).map(function (t) {
      var created = t.created ? new Date(t.created * 1000).toLocaleDateString() : '—';
      var used = t.last_used ? new Date(t.last_used * 1000).toLocaleString() : '从未使用';
      return '<div class="token-row"><div style="flex:1"><b>' + esc(t.name) + '</b><div class="sub">创建 ' + esc(created) + ' · 最近使用 ' + esc(used) + '</div></div>' +
        '<button type="button" class="btn danger sm" data-revoke="' + esc(t.id) + '">吊销</button></div>';
    }).join('') || '<p class="sub">还没有 Token。</p>';
    return '<div class="card"><h3>API Token</h3><p class="sub">用于第三方 AI 工具、自动化脚本与外部前端调用本站 API，请妥善保管。</p>' +
      '<div class="token-create"><input class="input" id="tokName" maxlength="40" placeholder="Token 名称，例如：我的 MCP 客户端" style="max-width:320px">' +
      '<button type="button" class="btn" id="tokCreate">创建 Token</button></div>' +
      '<div class="token-created" id="tokBox" hidden></div>' +
      '<div style="margin-top:8px"><button type="button" class="btn ghost sm" id="tokCopy">复制刚创建的 Token</button></div>' +
      '<div class="sub" style="margin-top:14px">已创建的 Token</div><div id="tokList">' + rows + '</div></div>' +
      '<div class="card"><h3>接入 MCP 服务</h3><p class="sub">使用 Token 认证即可让支持 MCP 的 AI 客户端读取社区内容或发布动态。</p>' +
      '<div class="kv"><span>MCP 端点</span><code>' + esc(base + '/mcp') + '</code></div>' +
      '<div class="kv"><span>认证方式</span><code>Authorization: Bearer &lt;Token&gt;</code></div>' +
      '<div class="kv"><span>外部前端文档</span><a href="/api/docs">/api/docs</a></div>' +
      '<div class="kv"><span>可用工具</span><span>home_sidebar · social_feed · create_post · list_blogs · get_blog · list_activities</span></div>' +
      '<div class="code">POST ' + esc(base + '/mcp') + '\nContent-Type: application/json\nAuthorization: Bearer &lt;你的 Token&gt;\n\n{"jsonrpc":"2.0","id":1,"method":"tools/list"}</div></div>';
  }
  function bindAI() {
    $('#tokCreate').onclick = function () {
      var name = ($('#tokName').value || '').trim() || 'API Token';
      $('#tokCreate').disabled = true;
      postJSON('/api/settings/tokens/create', { name: name }).then(function (d) {
        $('#tokCreate').disabled = false;
        var box = $('#tokBox'); box.hidden = false; box.textContent = d.token;
        $('#tokName').value = '';
        toast('Token 已创建，请及时复制保存', 'ok');
        return load(true);
      }).catch(function (e) { $('#tokCreate').disabled = false; toast(e.message || '创建失败', 'err'); });
    };
    $('#tokCopy').onclick = function () {
      var box = $('#tokBox');
      if (!box || !box.textContent) return;
      if (navigator.clipboard) navigator.clipboard.writeText(box.textContent).then(function () { toast('已复制 Token', 'ok'); });
    };
    document.querySelectorAll('#tokList [data-revoke]').forEach(function (b) {
      b.onclick = function () {
        if (!confirm('吊销这个 Token？使用它的工具将无法继续访问。')) return;
        postJSON('/api/settings/tokens/revoke', { id: b.dataset.revoke }).then(function () {
          toast('已吊销', 'ok'); return load();
        }).catch(function (e) { toast(e.message || '操作失败', 'err'); });
      };
    });
  }

  function pickGrid(name, selected) {
    var sel = (selected || []).map(String);
    return (S.users || []).map(function (u) {
      var chk = sel.indexOf(String(u.id)) >= 0 ? ' checked' : '';
      return '<label><input type="checkbox" name="' + name + '" value="' + u.id + '"' + chk + '> ' + esc(u.username) + '</label>';
    }).join('') || '<p class="sub">暂无其他用户</p>';
  }

  function blockedHTML() {
    return '<div class="card"><h3>全局屏蔽用户</h3><p class="sub">屏蔽后，你们彼此看不到对方的动态与博客（管理员除外）；在博客编辑页还可单独设置「本篇屏蔽」。</p>' +
      '<div class="pick-grid">' + pickGrid('blockUser', S.blocked || []) + '</div>' +
      '<div class="save-row" style="justify-content:flex-start"><button type="button" class="btn" id="blockSave">保存屏蔽列表</button></div></div>';
  }
  function bindBlocked() {
    $('#blockSave').onclick = function () {
      var ids = [];
      document.querySelectorAll('input[name=blockUser]:checked').forEach(function (x) { ids.push(parseInt(x.value, 10)); });
      postJSON('/api/settings/blocked', { blocked: ids }).then(function () { toast('屏蔽列表已保存', 'ok'); return load(); })
        .catch(function (e) { toast(e.message || '保存失败', 'err'); });
    };
  }

  function groupsHTML() {
    var gs = S.groups || {};
    var cards = Object.keys(gs).map(function (name) {
      return '<div class="group-card" data-group="' + esc(name) + '">' +
        '<div class="row-between"><b class="group-name">' + esc(name) + '</b>' +
        '<button type="button" class="btn danger sm" data-del-group="1" style="margin-left:auto">删除分组</button></div>' +
        '<div class="pick-grid">' + pickGrid('grp_member', gs[name] || []) + '</div></div>';
    }).join('');
    return '<div class="card"><h3>用户分组</h3><p class="sub">把用户放入分组，发布动态或博客时可以选择「仅指定分组可见」。分组只属于你自己。</p>' +
      '<div id="groupsWrap">' + cards + '</div>' +
      '<div class="row-between" style="margin-top:12px"><input class="input" id="newGroupName" maxlength="40" placeholder="新分组名称" style="max-width:220px">' +
      '<button type="button" class="btn ghost sm" id="groupAdd">新建分组</button></div>' +
      '<div class="save-row" style="justify-content:flex-start"><button type="button" class="btn" id="groupsSave">保存分组</button></div></div>';
  }
  function bindGroups() {
    $('#groupAdd').onclick = function () {
      var inp = $('#newGroupName'), name = (inp.value || '').trim();
      if (!name) { toast('请输入分组名称', 'err'); return; }
      var card = document.createElement('div');
      card.className = 'group-card'; card.dataset.group = name;
      card.innerHTML = '<div class="row-between"><b class="group-name">' + esc(name) + '</b>' +
        '<button type="button" class="btn danger sm" data-del-group="1" style="margin-left:auto">删除分组</button></div>' +
        '<div class="pick-grid">' + pickGrid('grp_member', []) + '</div>';
      $('#groupsWrap').appendChild(card);
      inp.value = '';
    };
    $('#groupsWrap').addEventListener('click', function (e) {
      var btn = e.target.closest ? e.target.closest('[data-del-group]') : null;
      if (!btn) return;
      var card = btn.closest('.group-card'); if (card) card.remove();
    });
    $('#groupsSave').onclick = function () {
      var out = {};
      document.querySelectorAll('#groupsWrap .group-card').forEach(function (card) {
        var ids = [];
        card.querySelectorAll('input[type=checkbox]:checked').forEach(function (x) { ids.push(parseInt(x.value, 10)); });
        out[card.dataset.group] = ids;
      });
      postJSON('/api/settings/groups', { groups: out }).then(function () { toast('分组已保存', 'ok'); return load(); })
        .catch(function (e) { toast(e.message || '保存失败', 'err'); });
    };
  }

  var PANES = {
    profile: { html: profileHTML, bind: bindProfile },
    email: { html: emailHTML, bind: bindEmail },
    security: { html: securityHTML, bind: bindSecurity },
    sponsor: { html: sponsorHTML, bind: function () {} },
    phone: { html: phoneHTML, bind: bindPhone },
    oauth: { html: oauthHTML, bind: function () {} },
    layout: { html: layoutHTML, bind: bindLayout },
    theme: { html: themeHTML, bind: bindTheme },
    language: { html: languageHTML, bind: function () {} },
    ai: { html: aiHTML, bind: bindAI },
    blocked: { html: blockedHTML, bind: bindBlocked },
    groups: { html: groupsHTML, bind: bindGroups }
  };

  try {
    var qp = (new URLSearchParams(location.search).get('pane') || '').trim();
    if (qp && (PANES[qp] || qp.indexOf('admin:') === 0)) current = qp;
  } catch (e) {}

  function adminPane(tab) {
    return {
      html: function () {
        return '<iframe class="admin-frame" id="adminFrame" title="管理员设置" src="/admin?tab=' +
          encodeURIComponent(tab) + '&embed=1"></iframe>';
      },
      bind: function () {}
    };
  }
  function paneFor(name) {
    if (name && name.indexOf('admin:') === 0) return adminPane(name.slice(6));
    return PANES[name] || PANES.profile;
  }

  function showPane() {
    var pane = paneFor(current) || PANES.profile;
    var main = $('#setMain');
    main.innerHTML = '<div class="pane on" id="pane-' + String(current).replace(/:/g, '-') + '">' + pane.html() + '</div>';
    if (pane.bind) pane.bind();
  }

  function renderRail() {
    var now = new Date();
    var y = now.getFullYear(), m = now.getMonth() + 1, d = now.getDate();
    var dayFrac = (now.getHours() * 3600 + now.getMinutes() * 60 + now.getSeconds()) / 86400;
    var monthDays = new Date(y, m, 0).getDate();
    var start = new Date(y, 0, 1), end = new Date(y + 1, 0, 1);
    var doy = Math.floor((now - start) / 86400000);
    var yearDays = Math.round((end - start) / 86400000);
    var dayPct = (dayFrac * 100).toFixed(1);
    var monthPct = (((d - 1) + dayFrac) / monthDays * 100).toFixed(1);
    var yearPct = (((doy) + dayFrac) / yearDays * 100).toFixed(1);
    var week = '星期' + '日一二三四五六'[now.getDay()];
    function prog(label, pct) {
      return '<div class="prog"><span>' + label + '</span><i><b style="width:' + pct + '%"></b></i><em>' + pct + '%</em></div>';
    }
    $('#calCard').innerHTML = '<div class="cal-top">' + y + '年' + m + '月</div>' +
      '<div class="cal-day">' + d + '<small>日</small></div><div class="cal-week">' + week + '</div>' +
      prog('今天', dayPct) + prog('本月', monthPct) + prog('今年', yearPct);
    var nt = (S.notifications || []).map(function (n) {
      var initial = (n.actor || '系').slice(0, 1);
      var t = n.created ? new Date(n.created * 1000).toLocaleString() : '';
      return '<div class="nt"><span class="nt-av">' + esc(initial) + '</span><div><b>' + esc((n.text || '').slice(0, 40)) + '</b>' + esc(t) + '</div></div>';
    }).join('') || '<p class="sub">暂无通知</p>';
    $('#noticeCard').innerHTML = '<div class="rail-title">通知</div>' + nt;
    var tr = trendChart(S.trend_series || []);
    $('#trendCard').innerHTML = '<div class="rail-title"># 趋势</div>' + tr;
  }

  function trendChart(series) {
    var pts = series || [];
    if (!pts.length) return '<p class="sub">暂无趋势数据</p>';
    var W = 200, H = 100, padL = 8, padR = 8, padT = 10, padB = 18;
    var max = 0;
    pts.forEach(function (p) { var n = Number(p.count) || 0; if (n > max) max = n; });
    if (max <= 0) max = 1;
    var stepX = pts.length > 1 ? (W - padL - padR) / (pts.length - 1) : 0;
    var coords = pts.map(function (p, i) {
      var v = Number(p.count) || 0;
      return {
        x: pts.length > 1 ? padL + stepX * i : W / 2,
        y: padT + (H - padT - padB) * (1 - v / max),
        label: p.label || '',
        count: v
      };
    });
    var line = coords.map(function (c) { return c.x.toFixed(1) + ',' + c.y.toFixed(1); }).join(' ');
    var baseY = H - padB;
    var area = line + ' ' + (W - padR) + ',' + baseY + ' ' + padL + ',' + baseY;
    var dots = coords.map(function (c) {
      return '<circle class="tc-dot" cx="' + c.x.toFixed(1) + '" cy="' + c.y.toFixed(1) + '" r="2.3"></circle>';
    }).join('');
    var labels = coords.map(function (c, i) {
      if (pts.length > 4 && i % 2 === 1 && i !== coords.length - 1) return '';
      return '<text class="tc-label" x="' + c.x.toFixed(1) + '" y="' + (H - 5) + '" text-anchor="middle">' + esc(c.label) + '</text>';
    }).join('');
    var grid = '';
    for (var g = 0; g < 3; g++) {
      var gy = padT + (H - padT - padB) * g / 2;
      grid += '<line class="tc-grid" x1="' + padL + '" y1="' + gy.toFixed(1) + '" x2="' + (W - padR) + '" y2="' + gy.toFixed(1) + '"></line>';
    }
    return '<svg class="trend-chart" viewBox="0 0 ' + W + ' ' + H + '" preserveAspectRatio="xMidYMid meet">' +
      '<defs><linearGradient id="tcFill" x1="0" y1="0" x2="0" y2="1">' +
      '<stop offset="0%" stop-color="#3ec8b5" stop-opacity=".34"/>' +
      '<stop offset="100%" stop-color="#3ec8b5" stop-opacity="0"/></linearGradient></defs>' +
      grid +
      '<polygon points="' + area + '" fill="url(#tcFill)"></polygon>' +
      '<polyline class="tc-line" points="' + line + '"></polyline>' + dots + labels + '</svg>' +
      '<div class="trend-note">近 7 天动态 / 评论 / 博客互动 · 峰值 ' + max + '</div>';
  }

  function renderShell() {
    var u = S.user;
    $('#meName').textContent = u.username || '成员';
    $('#uChip').href = '/settings';
    var av = $('#meAv');
    if (u.avatar_url) av.innerHTML = '<img src="' + esc(u.avatar_url) + '" alt="">';
    else av.textContent = (u.username || '?').slice(0, 1).toUpperCase();
    var badge = $('#bellBadge');
    if (S.unread_notify > 0) {
      badge.hidden = false;
      badge.textContent = S.unread_notify > 99 ? '99+' : S.unread_notify;
    } else { badge.hidden = true; }
    var lang = $('#langToggle');
    if (lang) {
      var isEn = S.lang === 'en';
      lang.href = isEn ? '/lang/zh' : '/lang/en';
      lang.textContent = isEn ? '中' : 'EN';
      lang.title = isEn ? '切换到中文' : '切换到英文';
    }
    var ops = $('#navOps'), opsLabel = $('#navOpsLabel');
    if (ops && opsLabel && !u.is_admin) {
      ops.href = '/feedback';
      opsLabel.textContent = '反馈';
    }
    document.title = '设置 · MultipleUni';
  }

  function load(keepPane) {
    var mainEl = $('#setMain');
    var unload = null;
    if (window.MULoad && mainEl && window.MULoad.cover) {
      if (!mainEl.offsetHeight) mainEl.style.minHeight = '240px';
      unload = window.MULoad.cover(mainEl, { text: '正在加载设置…' });
    }
    function release() {
      if (unload) { unload(); unload = null; }
      if (mainEl) mainEl.style.minHeight = '';
    }
    return fetch('/api/settings', { credentials: 'same-origin', cache: 'no-store' }).then(function (r) {
      if (r.status === 401) { location.href = '/login?next=/settings'; throw new Error('登录已失效'); }
      if (!r.ok) throw new Error('加载失败');
      return r.json();
    }).then(function (d) {
      S = d;
      if (!keepPane) {
        // 保留当前选择的子页面
      }
      renderShell();
      renderWarnings();
      renderMenu();
      renderRail();
      showPane();
      release();
    }).catch(function (e) {
      $('#setMain').innerHTML = '<div class="card"><h3>加载失败</h3><p class="sub">' + esc(e.message || '请刷新重试') + '</p></div>';
      release();
    });
  }

  // 侧栏随屏幕大小折叠：窄屏全站导航抽屉 + 设置子菜单折叠
  (function () {
    var sb = $('#sideNav'), bg = $('#sideNavBg'), tg = $('#navToggle'), cl = $('#navClose');
    function openNav() { if (!sb) return; sb.classList.add('open'); if (bg) bg.classList.add('on'); }
    function closeNav() { if (!sb) return; sb.classList.remove('open'); if (bg) bg.classList.remove('on'); }
    if (tg) tg.addEventListener('click', openNav);
    if (cl) cl.addEventListener('click', closeNav);
    if (bg) bg.addEventListener('click', closeNav);
    if (sb) sb.querySelectorAll('a').forEach(function (a) { a.addEventListener('click', closeNav); });
    var setSide = $('#setSide'), setTg = $('#setSideToggle');
    function closeSetSide() {
      if (!setSide) return;
      setSide.classList.remove('open');
      if (setTg) setTg.setAttribute('aria-expanded', 'false');
    }
    window.__closeSetSide = closeSetSide;
    if (setTg) setTg.addEventListener('click', function () {
      var isOpen = setSide.classList.toggle('open');
      setTg.setAttribute('aria-expanded', isOpen ? 'true' : 'false');
    });
    document.addEventListener('keydown', function (e) {
      if (e.key !== 'Escape') return;
      closeNav();
      closeSetSide();
    });
  })();

  $('#stSearch').addEventListener('input', function () {
    var q = (this.value || '').trim().toLowerCase();
    document.querySelectorAll('#setMenu .menu-item, #setMenu .menu-title').forEach(function (el) {
      el.style.display = (!q || (el.textContent || '').toLowerCase().indexOf(q) >= 0) ? '' : 'none';
    });
  });
  var themeBtn = $('#themeToggle');
  if (themeBtn) themeBtn.onclick = function () {
    var cur = document.documentElement.getAttribute('data-theme') || 'dark';
    var next = cur === 'dark' ? 'light' : 'dark';
    document.documentElement.setAttribute('data-theme', next);
    try { localStorage.setItem('mu_theme', next); } catch (e) {}
    if (current === 'theme' && S) showPane();
  };
  load();
})();
