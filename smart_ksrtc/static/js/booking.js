/* Booking flow for normal / student / senior tickets. */
const L = localStorage.getItem('lang') || 'en', KN = L === 'kn';
const TX = {
 en:{bus:'Select your bus',next:'Next',home:'Home',board:'Where are you boarding?',detect:'📍 Detect my location',manualB:'Or choose boarding stop:',
  detecting:'Detecting location…',nearest:'Nearest stop',away:'km away',yes:'Yes, correct',no:'No, choose manually',
  student:'Scan student QR pass',scanStart:'Start camera',scanNow:'Scan QR now',qrManual:'Camera not working? Type the QR text here:',send:'Check',
  face:'Face verification',faceBtn:'Capture face and verify',tries:'tries left',senior:'Senior citizen pass',senBtn:'Verify pass',senHint:'Enter pass ID',
  dest:'Where do you want to go?',micHint:'Press the microphone and say, for example: "Mysuru ge two tickets kodi"',vlang:'Voice language',manualD:'Or tap your destination:',
  count:'Number of tickets:',heard:'I heard',confirmQ:'Is this correct?',pay:'Fare and payment',cash:'Cash',upi:'Demo UPI',
  confirm:'Confirm and print ticket',back:'Back',simfail:'Test: make this UPI payment fail',
  summary:'Journey',tickets:'ticket(s)',noPay:'No payment needed',demo:'Demo fares only - not official KSRTC fares.',listening:'Listening…',
  verified:'Verified',expires:'Valid till',noFaces:'No face samples are registered for this student. Ask the admin to register them.',
  speakDest:'Destination',speakPick:'Please choose your destination',speakBoard:'Please confirm your boarding stop',
  alertVoiceKn:'Kannada voice output is not installed on this computer. Instructions are shown as text only.'},
 kn:{bus:'ನಿಮ್ಮ ಬಸ್ ಆಯ್ಕೆ ಮಾಡಿ',next:'ಮುಂದೆ',home:'ಮುಖಪುಟ',board:'ನೀವು ಎಲ್ಲಿ ಹತ್ತುತ್ತಿದ್ದೀರಿ?',detect:'📍 ನನ್ನ ಸ್ಥಳ ಪತ್ತೆ ಮಾಡಿ',manualB:'ಅಥವಾ ಹತ್ತುವ ನಿಲ್ದಾಣ ಆಯ್ಕೆ ಮಾಡಿ:',
  detecting:'ಸ್ಥಳ ಪತ್ತೆ ಮಾಡಲಾಗುತ್ತಿದೆ…',nearest:'ಹತ್ತಿರದ ನಿಲ್ದಾಣ',away:'ಕಿ.ಮೀ ದೂರ',yes:'ಹೌದು, ಸರಿ',no:'ಇಲ್ಲ, ಕೈಯಾರೆ ಆಯ್ಕೆ',
  student:'ವಿದ್ಯಾರ್ಥಿ QR ಪಾಸ್ ಸ್ಕ್ಯಾನ್ ಮಾಡಿ',scanStart:'ಕ್ಯಾಮೆರಾ ಆರಂಭಿಸಿ',scanNow:'QR ಸ್ಕ್ಯಾನ್ ಮಾಡಿ',qrManual:'ಕ್ಯಾಮೆರಾ ಕೆಲಸ ಮಾಡುತ್ತಿಲ್ಲವೇ? QR ಪಠ್ಯ ಟೈಪ್ ಮಾಡಿ:',send:'ಪರಿಶೀಲಿಸಿ',
  face:'ಮುಖ ಪರಿಶೀಲನೆ',faceBtn:'ಮುಖ ಸೆರೆಹಿಡಿದು ಪರಿಶೀಲಿಸಿ',tries:'ಪ್ರಯತ್ನಗಳು ಉಳಿದಿವೆ',senior:'ಹಿರಿಯ ನಾಗರಿಕ ಪಾಸ್',senBtn:'ಪಾಸ್ ಪರಿಶೀಲಿಸಿ',senHint:'ಪಾಸ್ ಐಡಿ ನಮೂದಿಸಿ',
  dest:'ನೀವು ಎಲ್ಲಿಗೆ ಹೋಗಬೇಕು?',micHint:'ಮೈಕ್ ಒತ್ತಿ ಹೇಳಿ, ಉದಾ: "ಮೈಸೂರಿಗೆ ಎರಡು ಟಿಕೆಟ್ ಕೊಡಿ"',vlang:'ಧ್ವನಿ ಭಾಷೆ',manualD:'ಅಥವಾ ನಿಮ್ಮ ಗಮ್ಯಸ್ಥಾನ ಒತ್ತಿ:',
  count:'ಟಿಕೆಟ್ ಸಂಖ್ಯೆ:',heard:'ನಾನು ಕೇಳಿದ್ದು',confirmQ:'ಇದು ಸರಿಯೇ?',pay:'ಪ್ರಯಾಣ ದರ ಮತ್ತು ಪಾವತಿ',cash:'ನಗದು',upi:'ಡೆಮೊ UPI',
  confirm:'ದೃಢೀಕರಿಸಿ, ಟಿಕೆಟ್ ಪಡೆಯಿರಿ',back:'ಹಿಂದೆ',simfail:'ಪರೀಕ್ಷೆ: ಈ UPI ಪಾವತಿ ವಿಫಲಗೊಳಿಸಿ',
  summary:'ಪ್ರಯಾಣ',tickets:'ಟಿಕೆಟ್',noPay:'ಪಾವತಿ ಬೇಕಿಲ್ಲ',demo:'ಡೆಮೊ ದರಗಳು ಮಾತ್ರ - ಅಧಿಕೃತ ಕೆಎಸ್‌ಆರ್‌ಟಿಸಿ ದರಗಳಲ್ಲ.',listening:'ಕೇಳುತ್ತಿದೆ…',
  verified:'ಪರಿಶೀಲಿಸಲಾಗಿದೆ',expires:'ಮಾನ್ಯತೆ',noFaces:'ಈ ವಿದ್ಯಾರ್ಥಿಯ ಮುಖದ ಮಾದರಿ ನೋಂದಣಿಯಾಗಿಲ್ಲ. ಅಡ್ಮಿನ್ ಬಳಿ ನೋಂದಾಯಿಸಿ.',
  speakDest:'ಗಮ್ಯಸ್ಥಾನ',speakPick:'ದಯವಿಟ್ಟು ಗಮ್ಯಸ್ಥಾನ ಆಯ್ಕೆ ಮಾಡಿ',speakBoard:'ದಯವಿಟ್ಟು ಹತ್ತುವ ನಿಲ್ದಾಣ ಖಚಿತಪಡಿಸಿ',
  alertVoiceKn:'ಈ ಕಂಪ್ಯೂಟರ್‌ನಲ್ಲಿ ಕನ್ನಡ ಧ್ವನಿ ಇಲ್ಲ. ಸೂಚನೆಗಳು ಪಠ್ಯದಲ್ಲಿ ಮಾತ್ರ ತೋರಿಸಲಾಗುತ್ತದೆ.'}
}[L];
const $ = id => document.getElementById(id);
const S = {bus:null, buses:[], board:null, dest:null, count:1, fare:null};
const name = s => (KN && s.name_kn) ? s.name_kn : s.name_en;
const say = t => Voice.speak(t, L);
function note(msg, kind){ $('alerts').innerHTML = msg ? `<div class="msg ${kind||'err'}">${msg}</div>` : ''; }
function errMsg(r){ return (r.message ? r.message[L] : 'Error') + (r.stop ? ' (' + name(r.stop) + ')' : ''); }
function step(id){ document.querySelectorAll('.step').forEach(e => e.classList.remove('on')); $('s-'+id).classList.add('on'); window.scrollTo(0,0); }
async function post(url, body){
  try { const r = await fetch(url, {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(body)}); return await r.json(); }
  catch(e){ return {ok:false, message:{en:'Server not reachable',kn:'ಸರ್ವರ್ ಸಂಪರ್ಕವಿಲ್ಲ'}}; }
}
function stopButtons(el, stops, onPick){
  el.innerHTML=''; stops.forEach(s => { const b=document.createElement('button'); b.className='btn'; b.textContent=name(s)+(KN?'':'  ('+s.name_kn+')'); b.onclick=()=>onPick(s); el.appendChild(b); });
}
// static text
const set = (id,t)=>{ $(id).textContent=t; };
set('h-bus',TX.bus); set('bus-next',TX.next); set('home1',TX.home); set('h-board',TX.board); set('detect',TX.detect); set('manual-l',TX.manualB);
set('h-student',TX.student); set('scan-start',TX.scanStart); set('scan-now',TX.scanNow); set('qr-manual-l',TX.qrManual); set('qr-send',TX.send);
set('h-face',TX.face); set('face-btn',TX.faceBtn); set('h-senior',TX.senior); set('sen-btn',TX.senBtn); $('sen-id').placeholder=TX.senHint;
set('h-dest',TX.dest); set('mic-hint',TX.micHint); set('vl-l',TX.vlang); set('manual-d',TX.manualD); set('cnt-l',TX.count);
set('h-pay',TX.pay); set('pm-cash',TX.cash); set('pm-upi',TX.upi); set('confirm',TX.confirm); set('back-dest',TX.back); set('simfail-l',TX.simfail); set('demo-note',TX.demo);
$('vlang').value = L;
if (CATEGORY !== 'normal') $('cnt-wrap').style.display = 'none';

// ---- 1. bus ----
fetch('/api/buses').then(r=>r.json()).then(list=>{
  S.buses=list; const sel=$('bus'); sel.innerHTML='';
  list.forEach(b=>{ const o=document.createElement('option'); o.value=b.id; o.textContent=b.bus_id+' ('+b.bus_number+') — '+b.route_name; sel.appendChild(o); });
  if (!list.length) note(KN?'ಬಸ್ ಲಭ್ಯವಿಲ್ಲ':'No buses configured. Ask admin.');
  if (list.length===1) pickBus(); else step('bus');
  if (KN && !Voice.hasKannadaVoice() && 'speechSynthesis' in window) setTimeout(()=>{ if(!Voice.hasKannadaVoice()) note(TX.alertVoiceKn,'warn'); }, 800);
});
$('bus-next').onclick = pickBus;
function pickBus(){ S.bus = S.buses.find(b=>b.id==$('bus').value) || S.buses[0]; if(!S.bus) return; note(''); showBoardList(); step('board'); say(TX.speakBoard); }

// ---- 2. boarding ----
function chooseBoard(s){
  // boarding cannot be the final stop
  if (s.seq === S.bus.stops[S.bus.stops.length-1].seq){ note(KN?'ಇದು ಕೊನೆಯ ನಿಲ್ದಾಣ':'This is the last stop of the route.'); return; }
  S.board = s; note(''); nextAfterBoard();
}
function nextAfterBoard(){
  if (CATEGORY==='student'){ step('student'); startScan(); }
  else if (CATEGORY==='senior') step('senior');
  else gotoDest();
}
function showBoardList(){ stopButtons($('board-list'), S.bus.stops.slice(0,-1), chooseBoard); }
$('detect').onclick = async ()=>{
  $('det-result').innerHTML = '<p>'+TX.detecting+'</p>';
  try{
    const p = await getLocation();
    const r = await post('/api/location', {bus_id:S.bus.id, lat:p.lat, lon:p.lon, accuracy:p.accuracy});
    if(!r.ok){ $('det-result').innerHTML=''; return note(errMsg(r)); }
    let html = `<div class="msg ok"><b>${TX.nearest}: ${name(r.stop)}</b> (${r.distance_km} ${TX.away}; ±${Math.round(p.accuracy)} m)</div>`;
    if (r.warn) html += `<div class="msg warn">${r.warn_message[L]}</div>`;
    html += `<button class="btn" id="loc-yes">${TX.yes}</button> <button class="btn grey" id="loc-no">${TX.no}</button>`;
    $('det-result').innerHTML = html;
    say(TX.speakBoard+': '+name(r.stop));
    $('loc-yes').onclick = ()=>chooseBoard(S.bus.stops.find(s=>s.id===r.stop.id));
    $('loc-no').onclick = ()=>{ $('det-result').innerHTML=''; };
  }catch(e){ $('det-result').innerHTML=''; note(locationErrorText(e.code, KN),'warn'); }
};

// ---- 3a. student QR + face ----
async function startScan(){
  try{ await Cam.start($('vid'), KN); note(''); }catch(e){ note(e.message,'warn'); }
}
$('scan-start').onclick = startScan;
async function studentCheck(body){
  const r = await post('/api/student/scan', Object.assign({bus_id:S.bus.id}, body));
  if(!r.ok){ note(errMsg(r)); say(r.message[L]); return; }
  note(''); $('student-info').innerHTML = `<div class="msg ok">✔ ${TX.verified}: <b>${r.name}</b> (${r.student_id}) — ${TX.expires} ${r.valid_to}</div>`;
  if(!r.face_registered){ note(TX.noFaces); return; }
  Cam.stop(); $('face-box').style.display='block';
  try{ await Cam.start($('fvid'), KN); }catch(e){ note(e.message,'warn'); }
}
$('scan-now').onclick = ()=>{ if(!Cam.stream) return startScan(); studentCheck({image:Cam.frame($('vid'))}); };
$('qr-send').onclick = ()=>studentCheck({code:$('qr-code').value.trim()});
$('face-btn').onclick = async ()=>{
  const r = await post('/api/face/verify', {image:Cam.frame($('fvid'))});
  if(!r.ok){ note(errMsg(r)+(r.tries_left!==undefined?' ('+r.tries_left+' '+TX.tries+')':'')); $('face-left').textContent=''; say(r.message[L]); return; }
  Cam.stop(); note('✔ '+TX.verified,'ok'); gotoDest();
};

// ---- 3b. senior ----
$('sen-btn').onclick = async ()=>{
  const r = await post('/api/senior/verify', {pass_id:$('sen-id').value});
  if(!r.ok){ note(errMsg(r)); return say(r.message[L]); }
  note('✔ '+TX.verified+': '+r.name,'ok'); gotoDest();
};

// ---- 4. destination ----
function gotoDest(){
  step('dest'); const after = S.bus.stops.filter(s=>s.seq>S.board.seq);
  stopButtons($('dest-list'), after, s=>{ S.dest=s; toPay(); });
  say(TX.speakPick);
  if (new URLSearchParams(location.search).get('voice')) $('mic').click();
}
$('mic').onclick = ()=>{
  $('mic').classList.add('live'); $('voice-result').innerHTML='<p>'+TX.listening+'</p>';
  Voice.listen(async alts=>{
    $('mic').classList.remove('live');
    const r = await post('/api/voice', {bus_id:S.bus.id, texts:alts});
    if(!r.ok){ $('voice-result').innerHTML=`<div class="msg err">${TX.heard}: “${r.heard||alts[0]}”<br>${errMsg(r)}</div>`; say(r.message[L]); return; }
    const after = S.bus.stops.find(s=>s.id===r.stop.id);
    if (after.seq <= S.board.seq){ $('voice-result').innerHTML=`<div class="msg err">${config_dest_behind()}</div>`; return; }
    if (CATEGORY==='normal') $('count').value = r.count;
    $('voice-result').innerHTML=`<div class="msg ok">${TX.heard}: “${r.heard}”<br><b>${name(after)}</b>${CATEGORY==='normal'?' × '+r.count:''} — ${TX.confirmQ}</div>
      <button class="btn" id="v-yes">${TX.yes}</button> <button class="btn grey" id="v-no">${TX.no}</button>`;
    say(TX.speakDest+': '+name(after)+(CATEGORY==='normal'?', '+r.count:'')+'. '+TX.confirmQ);
    $('v-yes').onclick=()=>{ S.dest=after; toPay(); };
    $('v-no').onclick=()=>{ $('voice-result').innerHTML=''; };
  }, e=>{ $('mic').classList.remove('live'); $('voice-result').innerHTML=`<div class="msg warn">${Voice.errorText(e)}</div>`; }, $('vlang').value);
};
function config_dest_behind(){ return KN?'ಗಮ್ಯಸ್ಥಾನ ಹತ್ತಿದ ನಿಲ್ದಾಣದ ಹಿಂದೆ ಇದೆ':'Destination is behind the boarding stop'; }

// ---- 5. fare + payment ----
async function toPay(){
  S.count = CATEGORY==='normal' ? Math.max(1, Math.min(10, parseInt($('count').value)||1)) : 1;
  const r = await post('/api/fare', {bus_id:S.bus.id, category:CATEGORY, board_stop_id:S.board.id, dest_stop_id:S.dest.id, count:S.count});
  if(!r.ok){ note(errMsg(r)); return; }
  S.fare=r; note(''); step('pay');
  $('summary').innerHTML = `<p><b>${name(S.board)} → ${name(S.dest)}</b><br>${r.distance_km} km · ${r.count} ${TX.tickets}</p>`;
  $('fare').textContent = r.total>0 ? '₹ '+r.total : TX.noPay;
  $('fare-detail').textContent = r.concession_pct ? (KN?'ರಿಯಾಯಿತಿ: ':'Concession: ')+r.concession_pct+'%' : '';
  $('pay-opts').style.display = r.total>0 ? 'block':'none';
  say((KN?'ಒಟ್ಟು ದರ ':'Total fare ')+r.total+(KN?' ರೂಪಾಯಿ':' rupees'));
}
$('back-dest').onclick = gotoDest;
$('confirm').onclick = async ()=>{
  $('confirm').disabled = true;
  const pm = document.querySelector('input[name=pm]:checked').value;
  const r = await post('/api/book', {bus_id:S.bus.id, category:CATEGORY, board_stop_id:S.board.id, dest_stop_id:S.dest.id,
    count:S.count, payment_method:pm, simulate_fail:$('simfail').checked});
  $('confirm').disabled = false;
  if(!r.ok){ note(errMsg(r)); say(r.message[L]); return; }
  location.href = r.url;
};
