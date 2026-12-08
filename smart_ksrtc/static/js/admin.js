/* Admin dashboard (plain JavaScript). */
const $ = id => document.getElementById(id);
let D = null, TAB = localStorage.getItem('admtab') || 'stats', EDIT = {};
const TABS = {stats:'Summary', buses:'Buses', routes:'Routes & stops', fares:'Fares', students:'Student passes', seniors:'Senior passes', history:'Booking history', logs:'Verification logs', account:'Account'};
const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
function flash(m, ok){ $('msg').innerHTML = m ? `<div class="msg ${ok?'ok':'err'}">${esc(m)}</div>` : ''; }
async function api(url, method, body){
  const r = await fetch(url, {method, headers:{'Content-Type':'application/json'}, body: body?JSON.stringify(body):undefined});
  if (r.status === 401) { location.href = '/admin/login'; return {}; }
  const j = await r.json();
  if (!j.ok) flash(j.message ? j.message.en : 'Error'); else flash(j.note || 'Saved', true);
  return j;
}
async function load(){ D = await (await fetch('/api/admin/data')).json(); render(); }
function tabs(){ $('tabs').innerHTML = Object.entries(TABS).map(([k,v])=>`<button class="${k===TAB?'on':''}" onclick="TAB='${k}';localStorage.setItem('admtab',TAB);flash('');render()">${v}</button>`).join(''); }
const opts = (list, val, label) => list.map(x=>`<option value="${x.id}" ${x.id==val?'selected':''}>${esc(label(x))}</option>`).join('');
const table = (heads, rows) => `<div class="scroll"><table><tr>${heads.map(h=>`<th>${h}</th>`).join('')}</tr>${rows.map(r=>`<tr>${r.map(c=>`<td>${c}</td>`).join('')}</tr>`).join('')}</table></div>`;
const val = id => $(id).value;

function render(){
  tabs(); const v = $('view');
  if (TAB==='stats'){ const s=D.stats; const c=(l,n)=>`<div class="card stat"><b>${n}</b>${l}</div>`;
    v.innerHTML = `<div class="grid">${c('Total tickets',s.total)}${c('Normal',s.normal)}${c('Student',s.student)}${c('Senior',s.senior)}${c('Revenue (₹, demo)',s.revenue)}${c('Active student passes',s.active_students)}${c('Expired student passes',s.expired_students)}${c('Failed verifications',s.failed)}</div>`; }
  if (TAB==='buses') renderBuses(v);
  if (TAB==='routes') renderRoutes(v);
  if (TAB==='fares'){ const s=D.settings; v.innerHTML = `<div class="card"><h3>Fare rules</h3><div class="msg warn">Demo values. They are NOT official KSRTC fares. Enter real fares here.</div>
    <label>Rate per km (₹)</label><input type="number" step="0.01" id="f1" value="${s.rate_per_km}">
    <label>Minimum fare (₹)</label><input type="number" step="1" id="f2" value="${s.min_fare}">
    <label>Student concession (%)</label><input type="number" id="f3" value="${s.student_concession_pct}">
    <label>Senior citizen concession (%)</label><input type="number" id="f4" value="${s.senior_concession_pct}"><br>
    <button class="btn" onclick="saveFares()">Save</button></div>`; }
  if (TAB==='students') renderStudents(v);
  if (TAB==='seniors') renderSeniors(v);
  if (TAB==='history') v.innerHTML = `<div class="card">${table(['Ticket','Category','Passenger','Bus','From','To','Fare','Payment','Time'], D.tickets.map(t=>[t.ticket_no,t.category,esc(t.passenger_ref)+' x'+t.passengers,t.bus_id,t.board,t.dest,'₹'+t.fare,esc(t.payment_status),t.created_at]))}</div>`;
  if (TAB==='logs') v.innerHTML = `<div class="card">${table(['Time','Type','ID','Result','Reason'], D.logs.map(l=>[l.created_at,l.kind,esc(l.ref_id),l.result==='fail'?'❌ fail':'✅ pass',esc(l.reason)]))}</div>`;
  if (TAB==='account') v.innerHTML = `<div class="card"><h3>Change admin password</h3><input type="password" id="pw" placeholder="New password (min 6)"><br><br><button class="btn" onclick="api('/api/admin/password','POST',{password:val('pw')})">Change</button></div>`;
}

// ---- buses ----
function renderBuses(v){ const e = EDIT.bus || {bus_id:'',bus_number:'',route_id:D.routes[0]?.id,active:1};
  v.innerHTML = `<div class="card"><h3>${EDIT.bus?'Edit':'Add'} bus</h3><div class="row">
   <input type="text" id="b1" placeholder="Bus ID e.g. KSRTC-101" value="${esc(e.bus_id)}"><input type="text" id="b2" placeholder="Bus number" value="${esc(e.bus_number)}">
   <select id="b3">${opts(D.routes,e.route_id,r=>r.name)}</select><select id="b4"><option value="1">Active</option><option value="0" ${e.active?'':'selected'}>Inactive</option></select></div><br>
   <button class="btn" onclick="saveBus()">Save bus</button> ${EDIT.bus?'<button class="btn grey" onclick="EDIT.bus=null;render()">Cancel</button>':''}</div>
   <div class="card">${table(['Bus ID','Number','Route','Status',''], D.buses.map(b=>[b.bus_id,b.bus_number,esc(b.route_name),b.active?'Active':'Inactive',
   `<button class="btn sm" onclick="EDIT.bus=D.buses.find(x=>x.id==${b.id});render()">Edit</button> <button class="btn sm red" onclick="delBus(${b.id})">Delete</button>`]))}</div>`; }
async function saveBus(){ const b={bus_id:val('b1'),bus_number:val('b2'),route_id:+val('b3'),active:val('b4')==='1'};
  const j = EDIT.bus ? await api('/api/admin/bus/'+EDIT.bus.id,'PUT',b) : await api('/api/admin/bus','POST',b); if(j.ok){EDIT.bus=null;load();} }
async function delBus(id){ if(confirm('Delete this bus?')){ const j=await api('/api/admin/bus/'+id,'DELETE'); if(j.ok) load(); } }

// ---- routes & stops ----
let RB = [];   // route builder rows [{stop_id, dist_km}]
function renderRoutes(v){
  if (EDIT.route===undefined) EDIT.route=null;
  v.innerHTML = `<div class="card"><h3>Add stop</h3><div class="row"><input type="text" id="s1" placeholder="Name (English)"><input type="text" id="s2" placeholder="ಹೆಸರು (Kannada)">
   <input type="text" id="s3" placeholder="Voice aliases, comma separated"><input type="number" step="any" id="s4" placeholder="Latitude"><input type="number" step="any" id="s5" placeholder="Longitude"></div><br>
   <button class="btn" onclick="addStop()">Add stop</button>
   ${table(['Stop','Kannada','Lat','Lon',''], D.stops.map(s=>[esc(s.name_en),esc(s.name_kn),s.latitude,s.longitude,`<button class="btn sm red" onclick="delStop(${s.id})">Delete</button>`]))}</div>
  <div class="card"><h3>${EDIT.route?'Edit':'Add'} route</h3><input type="text" id="r1" placeholder="Route name" value="${EDIT.route?esc(EDIT.route.name):''}">
   <div id="rb"></div><button class="btn alt sm" onclick="RB.push({stop_id:D.stops[0]?.id,dist_km:RB.length?RB[RB.length-1].dist_km:0});drawRB()">+ Add stop row</button><br><br>
   <button class="btn" onclick="saveRoute()">Save route</button> ${EDIT.route?'<button class="btn grey" onclick="EDIT.route=null;RB=[];render()">Cancel</button>':''}
   <p><small class="hint">Rows are in travelling order. Distance = km from the first stop (first must be 0).</small></p></div>
  <div class="card"><h3>Routes</h3>${table(['Route','Stops (km)',''], D.routes.map(r=>[esc(r.name), r.stops.map(s=>esc(s.name_en)+' ('+s.dist_km+')').join(' → '),
   `<button class="btn sm" onclick="editRoute(${r.id})">Edit</button> <button class="btn sm red" onclick="delRoute(${r.id})">Delete</button>`]))}</div>`;
  drawRB(); }
function drawRB(){ $('rb').innerHTML = RB.map((r,i)=>`<div class="row" style="margin:4px 0"><b style="flex:0 0 28px">${i+1}</b><select onchange="RB[${i}].stop_id=+this.value">${opts(D.stops,r.stop_id,s=>s.name_en)}</select>
   <input type="number" step="any" value="${r.dist_km}" onchange="RB[${i}].dist_km=+this.value"><button class="btn sm grey" onclick="mv(${i},-1)">↑</button><button class="btn sm grey" onclick="mv(${i},1)">↓</button><button class="btn sm red" onclick="RB.splice(${i},1);drawRB()">✕</button></div>`).join(''); }
function mv(i,d){ const j=i+d; if(j<0||j>=RB.length) return; [RB[i],RB[j]]=[RB[j],RB[i]]; drawRB(); }
function editRoute(id){ EDIT.route=D.routes.find(r=>r.id==id); RB=EDIT.route.stops.map(s=>({stop_id:s.id,dist_km:s.dist_km})); render(); }
async function saveRoute(){ const b={name:val('r1'),stops:RB}; const j = EDIT.route ? await api('/api/admin/route/'+EDIT.route.id,'PUT',b) : await api('/api/admin/route','POST',b); if(j.ok){EDIT.route=null;RB=[];load();} }
async function delRoute(id){ if(confirm('Delete route?')){ const j=await api('/api/admin/route/'+id,'DELETE'); if(j.ok) load(); } }
async function addStop(){ const j=await api('/api/admin/stop','POST',{name_en:val('s1'),name_kn:val('s2'),aliases:val('s3'),latitude:val('s4'),longitude:val('s5')}); if(j.ok) load(); }
async function delStop(id){ if(confirm('Delete stop?')){ const j=await api('/api/admin/stop/'+id,'DELETE'); if(j.ok) load(); } }

async function saveFares(){ const j=await api('/api/admin/settings','POST',{rate_per_km:val('f1'),min_fare:val('f2'),student_concession_pct:val('f3'),senior_concession_pct:val('f4')}); if(j.ok) load(); }

// ---- student passes + face registration ----
const stopName = id => (D.stops.find(s=>s.id==id)||{}).name_en;
function renderStudents(v){
  const e = EDIT.stu || {student_id:'',name:'',route_id:D.routes[0]?.id,source_stop_id:D.stops[0]?.id,dest_stop_id:D.stops[0]?.id,valid_from:new Date().toISOString().slice(0,10),valid_to:'',active:1};
  v.innerHTML = `<div class="card"><h3>${EDIT.stu?'Edit':'Add'} student pass (test identities only)</h3><div class="row">
   <input type="text" id="p1" placeholder="Student ID" value="${esc(e.student_id)}" ${EDIT.stu?'disabled':''}><input type="text" id="p2" placeholder="Name" value="${esc(e.name)}"></div>
   <div class="row"><select id="p3">${opts(D.routes,e.route_id,r=>'Route: '+r.name)}</select><select id="p4">${opts(D.stops,e.source_stop_id,s=>'From: '+s.name_en)}</select><select id="p5">${opts(D.stops,e.dest_stop_id,s=>'To: '+s.name_en)}</select></div>
   <div class="row"><label>Valid from<input type="date" id="p6" value="${e.valid_from}"></label><label>Expiry<input type="date" id="p7" value="${e.valid_to}"></label>
   <select id="p8"><option value="1">Active</option><option value="0" ${e.active?'':'selected'}>Inactive</option></select></div><br>
   <button class="btn" onclick="saveStudent()">Save pass</button> ${EDIT.stu?'<button class="btn grey" onclick="EDIT.stu=null;render()">Cancel</button>':''}</div>
  <div class="card"><h3>Register face samples</h3><div class="row"><select id="fs">${D.students.map(s=>`<option value="${s.student_id}">${esc(s.student_id)} - ${esc(s.name)} (${s.faces} samples)</option>`).join('')}</select></div>
   <video id="fv" playsinline muted style="max-width:320px"></video><br>
   <button class="btn" onclick="camOn()">Start camera</button> <button class="btn alt" onclick="capFace()">Capture sample</button> <button class="btn red" onclick="clrFace()">Delete samples</button>
   <p><small class="hint">Capture at least 3 samples (slightly different angles / lighting). Face must be clearly visible.</small></p></div>
  <div class="card">${table(['ID','Name','Route','From → To','Valid','Status','Faces','QR',''], D.students.map(s=>[s.student_id,esc(s.name),esc((D.routes.find(r=>r.id==s.route_id)||{}).name),stopName(s.source_stop_id)+' → '+stopName(s.dest_stop_id),
   s.valid_from+' → '+s.valid_to, s.active?'Active':'Inactive', s.faces, `<a href="/static/qrcodes/${s.student_id}.png" target="_blank">QR</a>`,
   `<button class="btn sm" onclick="EDIT.stu=D.students.find(x=>x.student_id=='${s.student_id}');render()">Edit</button> <button class="btn sm red" onclick="delStu('${s.student_id}')">Del</button>`]))}</div>`; }
async function saveStudent(){ const b={student_id:EDIT.stu?EDIT.stu.student_id:val('p1'),name:val('p2'),route_id:+val('p3'),source_stop_id:+val('p4'),dest_stop_id:+val('p5'),valid_from:val('p6'),valid_to:val('p7'),active:val('p8')==='1'};
  const j = EDIT.stu ? await api('/api/admin/student/'+EDIT.stu.student_id,'PUT',b) : await api('/api/admin/student','POST',b); if(j.ok){EDIT.stu=null;load();} }
async function delStu(id){ if(confirm('Delete '+id+'?')){ const j=await api('/api/admin/student/'+id,'DELETE'); if(j.ok) load(); } }
async function camOn(){ try{ await Cam.start($('fv')); flash(''); }catch(e){ flash(e.message); } }
async function capFace(){ if(!Cam.stream) return flash('Start the camera first');
  const j=await api('/api/admin/face/'+val('fs'),'POST',{image:Cam.frame($('fv'))}); if(j.ok) flash('Sample saved. Total samples: '+j.count,true); }
async function clrFace(){ if(confirm('Delete all face samples for this student?')){ const j=await api('/api/admin/face/'+val('fs'),'DELETE'); if(j.ok) load(); } }

// ---- senior passes ----
function renderSeniors(v){
  const e = EDIT.sen || {pass_id:'',name:'',valid_from:new Date().toISOString().slice(0,10),valid_to:'',active:1};
  v.innerHTML = `<div class="card"><h3>${EDIT.sen?'Edit':'Add'} senior citizen pass</h3><div class="row"><input type="text" id="q1" placeholder="Pass ID" value="${esc(e.pass_id)}" ${EDIT.sen?'disabled':''}><input type="text" id="q2" placeholder="Name" value="${esc(e.name)}"></div>
   <div class="row"><label>Valid from<input type="date" id="q3" value="${e.valid_from}"></label><label>Expiry<input type="date" id="q4" value="${e.valid_to}"></label><select id="q5"><option value="1">Active</option><option value="0" ${e.active?'':'selected'}>Inactive</option></select></div><br>
   <button class="btn" onclick="saveSenior()">Save</button> ${EDIT.sen?'<button class="btn grey" onclick="EDIT.sen=null;render()">Cancel</button>':''}</div>
  <div class="card">${table(['Pass ID','Name','Valid','Status',''], D.seniors.map(s=>[s.pass_id,esc(s.name),s.valid_from+' → '+s.valid_to,s.active?'Active':'Inactive',
   `<button class="btn sm" onclick="EDIT.sen=D.seniors.find(x=>x.pass_id=='${s.pass_id}');render()">Edit</button> <button class="btn sm red" onclick="delSen('${s.pass_id}')">Del</button>`]))}</div>`; }
async function saveSenior(){ const b={pass_id:EDIT.sen?EDIT.sen.pass_id:val('q1'),name:val('q2'),valid_from:val('q3'),valid_to:val('q4'),active:val('q5')==='1'};
  const j = EDIT.sen ? await api('/api/admin/senior/'+EDIT.sen.pass_id,'PUT',b) : await api('/api/admin/senior','POST',b); if(j.ok){EDIT.sen=null;load();} }
async function delSen(id){ if(confirm('Delete '+id+'?')){ const j=await api('/api/admin/senior/'+id,'DELETE'); if(j.ok) load(); } }
load();
