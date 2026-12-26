
const ME = window.MU_ME || {};
let lastId = 0;
const currentName = ME.name, isAdmin = ME.is_admin;
const $ = s => document.querySelector(s);
const msgs = $('#msgs'), input = $('#input');
let firstPoll = true;
let firstCover = (window.MULoad && msgs) ? window.MULoad.cover(msgs, {text:'正在加载聊天记录…'}) : null;
/* @ 提及：成员列表来自服务器，输入 @ 弹出候选 */
const mentionPop = $('#mentionPop');
let members = [{name:'Aize'}];
const mention = {open:false, items:[], idx:0};
fetch('/chat-api/members',{cache:'no-store'}).then(r=>r.ok?r.json():null).then(d=>{
  if(!d || !Array.isArray(d.members)) return;
  const seen = new Set();
  d.members.forEach(m=>{
    const n = m && m.name ? String(m.name) : '';
    if(!n || seen.has(n.toLowerCase())) return;
    seen.add(n.toLowerCase());
    if(n.toLowerCase()==='aize'){ members[0]=m; return; }
    members.push(m);
  });
}).catch(()=>{});
function mentionQuery(){
  const pos = input.selectionStart || 0;
  const m = input.value.slice(0,pos).match(/(^|[\s\n])@([^\s@]*)$/);
  return m ? {q:m[2], start:pos-m[2].length-1} : null;
}
function closeMention(){ mention.open=false; mentionPop.classList.remove('on'); mentionPop.innerHTML=''; }
function renderMention(){
  const q = mentionQuery();
  if(!q){ closeMention(); return; }
  const ql = q.q.toLowerCase();
  const list = members.filter(m=>m.name && (!ql || String(m.name).toLowerCase().includes(ql))).slice(0,8);
  if(!list.length){ closeMention(); return; }
  mention.open = true; mention.items = list; mention.idx = 0;
  mentionPop.innerHTML = '';
  list.forEach((m,i)=>{
    const b = document.createElement('button'); b.type='button';
    b.className = 'mention-item' + (i===0 ? ' on' : '');
    if(m.avatar){ const im=document.createElement('img'); im.src='/avatar/'+m.avatar; im.alt=''; b.appendChild(im); }
    else { const s=document.createElement('span'); s.className='mention-av'; s.textContent=String(m.name||'?').slice(0,1).toUpperCase(); b.appendChild(s); }
    const t = document.createElement('span'); t.textContent='@'+m.name; b.appendChild(t);
    b.onmousedown = ev=>{ ev.preventDefault(); pickMention(m); };
    mentionPop.appendChild(b);
  });
  mentionPop.classList.add('on');
}
function moveMention(d){
  if(!mention.open || !mention.items.length) return;
  mention.idx = (mention.idx + d + mention.items.length) % mention.items.length;
  mentionPop.querySelectorAll('.mention-item').forEach((el,i)=>el.classList.toggle('on', i===mention.idx));
  const cur = mentionPop.querySelectorAll('.mention-item')[mention.idx];
  if(cur) cur.scrollIntoView({block:'nearest'});
}
function pickMention(m){
  if(!mention.open || !m) return;
  const pos = input.selectionStart || input.value.length;
  const q = input.value.slice(0,pos).match(/(^|[\s\n])@([^\s@]*)$/);
  if(!q){ closeMention(); return; }
  const start = pos - q[2].length - 1;
  const insert = '@' + m.name + ' ';
  input.value = input.value.slice(0,start) + insert + input.value.slice(pos);
  const caret = start + insert.length;
  input.focus(); input.setSelectionRange(caret,caret);
  input.style.height='auto'; input.style.height=Math.min(input.scrollHeight,120)+'px';
  closeMention();
}
function fmtTime(ts){
  const d = new Date(ts*1000), p = n => String(n).padStart(2,'0');
  const today = new Date();
  const same = d.toDateString() === today.toDateString();
  return (same ? '' : (d.getMonth()+1)+'/'+d.getDate()+' ') + p(d.getHours())+':'+p(d.getMinutes());
}
function badge(m){
  var h='';
  if(m.role==='admin') h+='<span class="badge admin">管理员</span>';
  else if(m.role==='ai'){
    if(m.admin) h+='<span class="badge admin">管理员</span>';
    h+='<span class="badge ai">AI</span>';
  }
  if(m.title) h+='<span class="badge sponsor">'+escapeHtml(m.title)+'</span>';
  if(m.remote) h+='<span class="badge fed">联邦 · '+escapeHtml(m.origin_name||'远端')+'</span>';
  return h;
}
function nearBottom(){ return msgs.scrollHeight - msgs.scrollTop - msgs.clientHeight < 90; }
function escapeHtml(s){ const d=document.createElement('div'); d.textContent=s||''; return d.innerHTML; }
function addMsg(m){
  if(document.getElementById('m'+m.id)) return;
  const mine = m.name === currentName && m.role !== 'ai';
  const div = document.createElement('div');
  div.className = 'msg ' + m.role + (mine ? ' me' : '');
  div.id = 'm'+m.id;
  const initial = (m.name||'?').slice(0,1).toUpperCase();
  const body = document.createElement('div'); body.className='msg-body';
  const meta = document.createElement('div'); meta.className='meta';
  meta.innerHTML = '<span>'+badge(m)+' '+escapeHtml(m.name)+'</span><span>'+fmtTime(m.ts)+'</span>';
  if(isAdmin){
    const b=document.createElement('button'); b.className='del'; b.textContent='删除';
    b.onclick=async()=>{ if(!(await PortalUI.confirm('删除这条消息？',{danger:true})))return;
      await fetch('/chat-api/delete',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({id:m.id})});
      div.remove(); };
    meta.appendChild(b);
  }
  body.appendChild(meta);
  const bubble = document.createElement('div'); bubble.className='bubble';
  if(m.text){ const t=document.createElement('div'); t.textContent=m.text; bubble.appendChild(t); }
  if(m.file){
    if(m.type==='image'){
      const a=document.createElement('a'); a.href=m.file.url; a.target='_blank';
      const img=document.createElement('img'); img.src=m.file.url; img.alt=m.file.name; a.appendChild(img); bubble.appendChild(a);
    } else {
      const a=document.createElement('a'); a.className='file-card'; a.href=m.file.url; a.download=m.file.name;
      a.textContent='📎 '+m.file.name+' · '+Math.round((m.file.size||0)/1024)+' KB'; bubble.appendChild(a);
    }
  }
  body.appendChild(bubble); div.appendChild(body);
  const av=document.createElement(m.uid!==null && m.uid!==undefined ? 'a' : 'div');
  av.className='avatar';
  if(m.uid!==null && m.uid!==undefined) av.href='/user/'+m.uid;
  if(m.avatar){ const ai=document.createElement('img'); ai.src='/avatar/'+m.avatar; ai.alt=m.name; av.appendChild(ai); }
  else av.textContent=initial;
  div.insertBefore(av, body);
  const stick = nearBottom();
  msgs.appendChild(div);
  if(stick) msgs.scrollTop = msgs.scrollHeight;
}
let aiWaitFrom = null;
function waitAI(){ aiWaitFrom = lastId; $('#typing').classList.add('on'); }
async function poll(){
  try {
    const r = await fetch('/chat-api/messages?since='+lastId, {cache:'no-store'});
    if(!r.ok) return;
    const data = await r.json();
    let gotAI = false;
    (data.messages||[]).forEach(m=>{ addMsg(m); if(m.id>lastId) lastId=m.id; if(m.role==='ai') gotAI=true; });
    if(gotAI && aiWaitFrom!==null){ $('#typing').classList.remove('on'); aiWaitFrom=null; }
  } catch(e) {
  } finally {
    if(firstPoll){ firstPoll=false; if(firstCover){ firstCover(); firstCover=null; } }
  }
}
async function sendText(){
  const text = input.value.trim(); if(!text) return;
  closeMention();
  input.value=''; input.style.height='auto';
  if(/aize|艾泽|爱泽|@ai/i.test(text)) waitAI();
  await fetch('/chat-api/send', {method:'POST',headers:{'Content-Type':'application/json'},
    body: JSON.stringify({text:text})});
  poll();
}
async function upload(files){
  for(const f of files){
    const isImg = f.type.startsWith('image/');
    try{
      const r = await fetch('/chat-api/upload', {method:'POST',
        headers:{'Content-Type':f.type||'application/octet-stream','X-Filename':encodeURIComponent(f.name)},
        body:f});
      if(!r.ok){ PortalUI.alert('上传失败：'+(await r.text()).slice(0,120),{type:'err'}); continue; }
      const meta = await r.json();
      await fetch('/chat-api/send', {method:'POST',headers:{'Content-Type':'application/json'},
        body: JSON.stringify({text:'', type: isImg?'image':'file', file:meta})});
    }catch(e){ PortalUI.alert('上传失败',{type:'err'}); }
  }
  poll();
}
$('#btnSend').onclick = sendText;
const ba = document.getElementById('btnAize');
if(ba) ba.onclick = async ()=>{
  waitAI();
  const r = await fetch('/chat-api/ai', {method:'POST'});
  let d = {}; try{ d = await r.json(); }catch(e){}
  if(!r.ok || d.ok === false){ $('#typing').classList.remove('on'); aiWaitFrom = null; }
};
input.addEventListener('keydown', e=>{
  if(mention.open){
    if(e.key==='ArrowDown'){ e.preventDefault(); moveMention(1); return; }
    if(e.key==='ArrowUp'){ e.preventDefault(); moveMention(-1); return; }
    if(e.key==='Enter' || e.key==='Tab'){ e.preventDefault(); pickMention(mention.items[mention.idx]); return; }
    if(e.key==='Escape'){ e.preventDefault(); closeMention(); return; }
  }
  if(e.key==='Enter' && !e.shiftKey){ e.preventDefault(); sendText(); }
});
input.addEventListener('input', ()=>{ input.style.height='auto'; input.style.height=Math.min(input.scrollHeight,120)+'px'; renderMention(); });
document.addEventListener('click', e=>{ if(mention.open && !mentionPop.contains(e.target) && e.target!==input) closeMention(); });
$('#btnEmoji').onclick = ()=> $('#emojiBar').classList.toggle('on');
$('#emojiBar').onclick = e=>{ if(e.target.dataset.e){ input.value += e.target.dataset.e; input.focus(); } };
$('#btnImg').onclick = ()=> $('#imgInput').click();
$('#btnFile').onclick = ()=> $('#fileInput').click();
$('#imgInput').onchange = e=>{ upload(e.target.files); e.target.value=''; };
$('#fileInput').onchange = e=>{ upload(e.target.files); e.target.value=''; };
$('#who').textContent = '你是 ' + currentName + (isAdmin ? '（管理员）' : '（成员）');
poll(); setInterval(poll, 2000);
msgs.scrollTop = msgs.scrollHeight;
