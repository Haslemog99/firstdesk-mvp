// ── Auth-aware fetch (reuses the FirstDesk token) ──────────────────
const TKEY='fdToken';
async function api(path, opts){
  opts=opts||{};
  const t=localStorage.getItem(TKEY);
  opts.headers=Object.assign({'Content-Type':'application/json'}, opts.headers||{});
  if(t) opts.headers['Authorization']='Bearer '+t;
  const r=await fetch(path, opts);
  if(r.status===401){
    location.href='/?next=/interview.html';
    throw new Error('unauthorized');
  }
  const d=await r.json().catch(()=>({}));
  if(!r.ok) throw new Error(d.detail||d.error||('HTTP '+r.status));
  return d;
}

// ── State ──────────────────────────────────────────────────────────
let state={
  interviewId:null, doc:null,
  currentRound:1, currentQid:null,
  rounds:2,
  qStartTs:0, qTimerHandle:null,
  charts:{},
  answerMode:'text',
  voice:null,           // {ws, audioCtx, processor, source, stream, recording, transcript, emoSum, emoCount, fallbackSR, fallbackTranscript}
};

function showScreen(id){
  ['screenSetup','screenInterview','screenFeedback','screenReport'].forEach(s=>{
    document.getElementById(s).style.display = s===id?'block':'none';
  });
  window.scrollTo({top:0, behavior:'smooth'});
}

function setRounds(n){
  state.rounds=n;
  document.querySelectorAll('[data-rounds]').forEach(b=>{
    b.classList.toggle('primary', Number(b.dataset.rounds)===n);
    b.classList.toggle('ghost', Number(b.dataset.rounds)!==n);
  });
}
setRounds(2);

// ── Setup → Start ──────────────────────────────────────────────────
async function startInterview(){
  const jd=document.getElementById('jdText').value.trim();
  const role=document.getElementById('roleTitle').value.trim();
  const err=document.getElementById('setupErr');
  err.textContent='';
  if(!jd && !role){ err.textContent='Please paste a JD or enter a role title.'; return }
  const btn=document.getElementById('startBtn'); btn.disabled=true; const orig=btn.textContent; btn.textContent='Generating questions…';
  try{
    const d=await api('/api/interview/start', {method:'POST', body:JSON.stringify({
      job_description:jd, role_title:role, mode:'standalone', num_rounds:state.rounds,
    })});
    state.interviewId=d.id; state.doc=d; state.currentRound=1;
    const firstRound=(d.rounds||[])[0];
    if(!firstRound || !firstRound.questions || !firstRound.questions.length){
      err.textContent='Could not build interview from that input. Try a longer description.';
      return;
    }
    state.currentQid=firstRound.questions[0].id;
    renderQuestion();
    showScreen('screenInterview');
  }catch(e){
    err.textContent=e.message||'Something went wrong.';
  }finally{
    btn.disabled=false; btn.textContent=orig;
  }
}

// ── Interview screen ───────────────────────────────────────────────
function findRound(n){ return (state.doc.rounds||[]).find(r=>r.round===n) }
function findQuestion(round, qid){ return (round.questions||[]).find(q=>q.id===qid) }
function totalQuestions(){ return (state.doc.rounds||[]).reduce((s,r)=>s+(r.questions||[]).length,0) }
function answeredQuestions(){
  return (state.doc.rounds||[]).reduce((s,r)=>s+(r.questions||[]).filter(q=>q.content_score!=null).length,0);
}

function renderQuestion(){
  const r=findRound(state.currentRound); if(!r) return;
  const q=findQuestion(r, state.currentQid); if(!q) return;
  document.getElementById('roundBadge').textContent=`Round ${r.round} · ${(r.type||'').replace(/_/g,' ')}`;
  document.getElementById('personaLine').textContent=
    r.persona && r.persona.name ? `Interviewer: ${r.persona.name} (${r.persona.role||''})` : '';
  const qIndex=(r.questions||[]).findIndex(qq=>qq.id===q.id)+1;
  document.getElementById('qMeta').textContent=`Question ${qIndex} of ${(r.questions||[]).length} · ${q.category}`;
  document.getElementById('questionText').textContent=q.text;
  speakQuestion(q.text);
  document.getElementById('answerBox').value='';
  // Reset any voice state from the previous question
  if(state.voice && state.voice.recording){ stopRecording().catch(()=>{}); }
  state.voice = {transcript:'', emoSum:{}, emoCount:0, fillerCount:0, recording:false};
  if(state.answerMode==='voice'){
    document.getElementById('voiceLive').innerHTML='<em>Your transcript will appear here…</em>';
    document.getElementById('voiceEmotions').innerHTML='';
    document.getElementById('voiceMeter').style.width='0%';
    document.getElementById('recClearBtn').style.display='none';
    setVoiceStatus('idle', "Click record to begin. We'll transcribe and analyse your delivery in real time.");
  }
  updateLiveCounter();
  // Progress bar across the entire interview
  const pct=Math.round((answeredQuestions()/Math.max(1,totalQuestions()))*100);
  document.getElementById('progressBar').style.width=pct+'%';
  // Per-question timer
  state.qStartTs=Date.now();
  if(state.qTimerHandle) clearInterval(state.qTimerHandle);
  state.qTimerHandle=setInterval(updateTimer, 500);
  updateTimer();
}

function updateTimer(){
  const sec=Math.max(0, Math.floor((Date.now()-state.qStartTs)/1000));
  const mm=String(Math.floor(sec/60)).padStart(1,'0');
  const ss=String(sec%60).padStart(2,'0');
  document.getElementById('qTimerVal').textContent=mm+':'+ss;
}

const FILLER_RE=/\b(um+|uh+|er+|ah+|like|you know|sort of|kind of|basically|literally|i mean)\b/gi;
function updateLiveCounter(){
  const t=document.getElementById('answerBox').value||'';
  const words=(t.trim().match(/\S+/g)||[]).length;
  const fillers=(t.match(FILLER_RE)||[]).length;
  document.getElementById('liveCounter').textContent = `${words} words · ${fillers} fillers`;
}
document.addEventListener('input',(e)=>{ if(e.target && e.target.id==='answerBox') updateLiveCounter() });

async function submitAnswer(){
  let transcript, emotionData=null;
  if(state.answerMode==='voice'){
    if(state.voice && state.voice.recording){ await stopRecording(); }
    transcript=(state.voice && state.voice.transcript || '').trim();
    emotionData = buildEmotionPayload();
  }else{
    transcript=document.getElementById('answerBox').value.trim();
  }
  const errEl=document.getElementById('interviewErr'); errEl.textContent='';
  if(!transcript){ errEl.textContent = state.answerMode==='voice'
    ? 'No transcript captured yet. Click record and answer the question.'
    : 'Type an answer first.'; return }
  const dur=Math.max(0, Math.floor((Date.now()-state.qStartTs)/1000));
  const btn=document.getElementById('submitAnsBtn'); btn.disabled=true; const orig=btn.textContent; btn.textContent='Evaluating…';
  if(state.qTimerHandle){ clearInterval(state.qTimerHandle); state.qTimerHandle=null }
  try{
    const d=await api('/api/interview/answer', {method:'POST', body:JSON.stringify({
      interview_id: state.interviewId,
      round: state.currentRound,
      question_id: state.currentQid,
      transcript,
      duration_sec: dur,
      emotion_data: emotionData,
      body_language: null,
    })});
    // Refresh the cached doc with the merged round
    if(d.round){
      const idx=state.doc.rounds.findIndex(r=>r.round===d.round.round);
      if(idx>=0) state.doc.rounds[idx]=d.round;
    }
    if(d.scores) state.doc.scores=d.scores;
    state._lastAdvance=d.advance;
    state._lastQuestion=findQuestion(findRound(state.currentRound), state.currentQid);
    renderFeedback(d.evaluation);
    showScreen('screenFeedback');
  }catch(e){
    errEl.textContent=e.message||'Could not submit answer.';
  }finally{
    btn.disabled=false; btn.textContent=orig;
  }
}

function renderFeedback(ev){
  document.getElementById('fbQuestion').textContent = (state._lastQuestion && state._lastQuestion.text) || '';
  const score = Number(ev.content_score||0);
  const cls = score>=7.5 ? 'ok' : (score>=5 ? 'warn' : 'err');
  document.getElementById('fbScore').textContent = score.toFixed(1);
  const bar=document.getElementById('fbBar');
  bar.className='bar '+cls;
  bar.firstElementChild.style.width = Math.round(score*10) + '%';

  const list=document.getElementById('fbList');
  list.innerHTML='';
  (ev.strengths||[]).forEach(s=>{
    list.insertAdjacentHTML('beforeend', `<li><span class="ic">✅</span><span>${escapeHtml(s)}</span></li>`);
  });
  (ev.improvements||[]).forEach(s=>{
    list.insertAdjacentHTML('beforeend', `<li><span class="ic">⚠️</span><span>${escapeHtml(s)}</span></li>`);
  });
  if(ev.consistency_flag){
    list.insertAdjacentHTML('beforeend', `<li><span class="ic">🚩</span><span><b>Consistency:</b> ${escapeHtml(ev.consistency_flag)}</span></li>`);
  }
  const tipEl=document.getElementById('fbTip');
  if(ev.coaching_tip){
    tipEl.style.display='block';
    tipEl.innerHTML='<b>💡 Coaching tip — </b>'+escapeHtml(ev.coaching_tip);
  }else{ tipEl.style.display='none' }

  const adv=state._lastAdvance||{};
  const cb=document.getElementById('continueBtn');
  if(adv.next==='question') cb.textContent='Next question →';
  else if(adv.next==='round') cb.textContent=`Begin round ${adv.round} →`;
  else cb.textContent='See report →';
}

async function advance(){
  const adv=state._lastAdvance||{next:'done'};
  if(adv.next==='question'){
    state.currentQid=adv.question_id;
    // Sync the round in case the server filled in scores we should reflect
    if(adv.round) state.currentRound=adv.round;
    renderQuestion();
    showScreen('screenInterview');
    return;
  }
  if(adv.next==='round'){
    state.currentRound=adv.round;
    state.currentQid=(adv.round_data.questions||[])[0]?.id || null;
    if(!state.currentQid){ await finishAndShowReport(); return }
    renderQuestion();
    showScreen('screenInterview');
    return;
  }
  await finishAndShowReport();
}

async function finishAndShowReport(){
  try{
    await api('/api/interview/'+state.interviewId+'/complete', {method:'POST'});
    const rep=await api('/api/interview/'+state.interviewId+'/report');
    renderReport(rep);
    showScreen('screenReport');
  }catch(e){
    document.getElementById('interviewErr').textContent='Could not load report: '+(e.message||'unknown error');
    showScreen('screenInterview');
  }
}

function renderReport(rep){
  const s=rep.scores||{};
  const emp=Number(s.employability_score||0);
  document.getElementById('empScore').textContent=emp;
  document.getElementById('empBar').style.width=emp+'%';
  document.getElementById('kpiContent').textContent=s.content||0;
  document.getElementById('kpiDelivery').textContent=s.delivery||0;
  document.getElementById('kpiBody').textContent=s.body_language||0;
  document.getElementById('reportSub').textContent =
    `${rep.role_title||'Interview'} · ${rep.mode==='post_sim'?'post-simulation':'standalone'} · ${(rep.rounds||[]).length} round${(rep.rounds||[]).length===1?'':'s'}`;

  // Build top-strengths / improvements lists
  const sList=document.getElementById('strengthsList'); sList.innerHTML='';
  (rep.top_strengths||[]).forEach(t=>sList.insertAdjacentHTML('beforeend',`<li><span class="ic">✅</span><span>${escapeHtml(t)}</span></li>`));
  if(!sList.children.length) sList.innerHTML='<li class="muted">No strengths captured.</li>';

  const iList=document.getElementById('improvementsList'); iList.innerHTML='';
  (rep.top_improvements||[]).forEach(t=>iList.insertAdjacentHTML('beforeend',`<li><span class="ic">⚠️</span><span>${escapeHtml(t)}</span></li>`));
  if(!iList.children.length) iList.innerHTML='<li class="muted">No improvements captured.</li>';

  drawCharts(rep);
}

function drawCharts(rep){
  const tlLabels=(rep.timeline||[]).map((t,i)=>`Q${i+1}`);
  const tlData=(rep.timeline||[]).map(t=>Number(t.content_score||0));
  const confData=(rep.confidence_series||[]).map(v=>Math.round(Number(v||0)*100));

  if(state.charts.timeline) state.charts.timeline.destroy();
  state.charts.timeline=new Chart(document.getElementById('chartTimeline'), {
    type:'bar',
    data:{labels:tlLabels, datasets:[{label:'Content (0-10)', data:tlData, backgroundColor:'#2563EB'}]},
    options:{plugins:{legend:{display:false}}, scales:{y:{beginAtZero:true,max:10}}}
  });

  if(state.charts.conf) state.charts.conf.destroy();
  state.charts.conf=new Chart(document.getElementById('chartConfidence'), {
    type:'line',
    data:{labels:tlLabels, datasets:[{label:'Confidence %', data:confData, borderColor:'#7c3aed', backgroundColor:'rgba(124,58,237,0.15)', tension:0.3, fill:true}]},
    options:{plugins:{legend:{display:false}}, scales:{y:{beginAtZero:true,max:100}}}
  });
}

function resetAndStartOver(){
  state={interviewId:null, doc:null, currentRound:1, currentQid:null, rounds:state.rounds, qStartTs:0, qTimerHandle:null, charts:{}};
  showScreen('screenSetup');
}

// ── Helpers ────────────────────────────────────────────────────────
function escapeHtml(s){
  s=String(s==null?'':s);
  return s.replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
}

// ── Interviewer voice (TTS via Web Speech Synthesis) ───────────────
function isMuted(){ try{ return localStorage.getItem('fdMute')==='1' }catch(e){ return false } }
function toggleMute(){
  const m = !isMuted();
  try{ localStorage.setItem('fdMute', m?'1':'0') }catch(e){}
  const btn=document.getElementById('muteBtn'); if(btn) btn.textContent = m ? '🔇' : '🔊';
  if(m && 'speechSynthesis' in window) window.speechSynthesis.cancel();
}
let _ttsVoice=null;
function _pickVoice(){
  if(_ttsVoice) return _ttsVoice;
  if(!('speechSynthesis' in window)) return null;
  const voices = window.speechSynthesis.getVoices() || [];
  // Prefer a natural-sounding English voice; fall back to any en voice.
  _ttsVoice = voices.find(v => /en-(GB|US|AU)/i.test(v.lang) && /samantha|google|natural|neural|enhanced/i.test(v.name))
           || voices.find(v => /^en/i.test(v.lang))
           || voices[0] || null;
  return _ttsVoice;
}
if('speechSynthesis' in window){
  // Voice list often arrives async on Chrome.
  window.speechSynthesis.onvoiceschanged = () => { _ttsVoice=null; _pickVoice(); };
}
function speakQuestion(text){
  if(isMuted()) return;
  if(!('speechSynthesis' in window)) return;
  try{
    window.speechSynthesis.cancel();
    const u = new SpeechSynthesisUtterance(String(text||''));
    u.rate = 0.98; u.pitch = 1.0; u.volume = 1.0;
    const v = _pickVoice(); if(v) u.voice = v;
    window.speechSynthesis.speak(u);
  }catch(e){}
}
function replayQuestion(){
  const r=findRound(state.currentRound); if(!r) return;
  const q=findQuestion(r, state.currentQid); if(!q) return;
  speakQuestion(q.text);
}

// ── Voice mode (Hume EVI via backend proxy + Web Speech fallback) ──
function setAnswerMode(m){
  state.answerMode=m;
  document.getElementById('modeTextBtn').classList.toggle('on', m==='text');
  document.getElementById('modeVoiceBtn').classList.toggle('on', m==='voice');
  document.getElementById('textPanel').style.display = m==='text' ? 'block' : 'none';
  document.getElementById('voicePanel').style.display = m==='voice' ? 'block' : 'none';
  if(m!=='voice' && state.voice && state.voice.recording){ stopRecording().catch(()=>{}); }
}

function setVoiceStatus(cls, text){
  const el=document.getElementById('voiceStatus');
  el.className='voice-status '+cls;
  document.getElementById('voiceStatusText').textContent=text;
}

function clearVoiceAnswer(){
  state.voice = state.voice || {};
  state.voice.transcript=''; state.voice.emoSum={}; state.voice.emoCount=0;
  state.voice.fillerCount=0; state.voice.fallbackTranscript='';
  document.getElementById('voiceLive').innerHTML='<em>Your transcript will appear here…</em>';
  document.getElementById('voiceEmotions').innerHTML='';
  document.getElementById('voiceMeter').style.width='0%';
  document.getElementById('recClearBtn').style.display='none';
  updateLiveCounter();
}

// Map Hume's broad prosody scores down to the compact engine schema
// {confidence, anxiety, enthusiasm, dominant_emotion}.
function buildEmotionPayload(){
  if(!state.voice || !state.voice.emoCount) return null;
  const avg={};
  for(const k in state.voice.emoSum){ avg[k] = state.voice.emoSum[k] / state.voice.emoCount; }
  // Hume taxonomy mapping
  const PICK = (keys, def)=>{ for(const k of keys){ if(avg[k]!=null) return avg[k]; } return def; };
  const confidence = Math.max(0, Math.min(1,
    PICK(['Confidence','Determination','Pride','Calmness'], 0.5)
  ));
  const anxiety = Math.max(0, Math.min(1,
    PICK(['Anxiety','Distress','Awkwardness','Confusion'], 0.3)
  ));
  const enthusiasm = Math.max(0, Math.min(1,
    PICK(['Excitement','Joy','Enthusiasm','Interest'], 0.5)
  ));
  let topName='Neutral', topVal=-1;
  for(const k in avg){ if(avg[k]>topVal){ topVal=avg[k]; topName=k; } }
  const dur=Math.max(1, Math.floor((Date.now()-state.qStartTs)/1000));
  const words=(state.voice.transcript.trim().match(/\S+/g)||[]).length;
  const wpm=Math.round((words / dur) * 60);
  return {
    confidence: Number(confidence.toFixed(3)),
    anxiety: Number(anxiety.toFixed(3)),
    enthusiasm: Number(enthusiasm.toFixed(3)),
    dominant_emotion: topName,
    filler_words: state.voice.fillerCount || 0,
    speaking_pace_wpm: wpm,
  };
}

function ingestUserMessage(d){
  const msg=(d && d.message && d.message.content) || '';
  const interim = d && d.interim;
  if(!msg) return;
  state.voice = state.voice || {};
  if(!interim){
    state.voice.transcript = ((state.voice.transcript||'') + ' ' + msg).trim();
    state.voice.fillerCount = (state.voice.transcript.match(FILLER_RE)||[]).length;
  }
  // Emotions arrive on every user_message; keep accumulating
  const scores = d && d.models && d.models.prosody && d.models.prosody.scores;
  if(scores && !interim){
    state.voice.emoSum = state.voice.emoSum||{};
    state.voice.emoCount = (state.voice.emoCount||0)+1;
    for(const k in scores){ state.voice.emoSum[k] = (state.voice.emoSum[k]||0) + scores[k]; }
    renderTopEmotions(scores);
  }
  // Render live transcript: prior finals + (current interim)
  const live = state.voice.transcript + (interim ? ' '+msg : '');
  document.getElementById('voiceLive').textContent = live || '…';
  document.getElementById('recClearBtn').style.display='inline-flex';
  updateLiveCounter();
}

function renderTopEmotions(scores){
  const arr=Object.entries(scores).sort((a,b)=>b[1]-a[1]).slice(0,4);
  document.getElementById('voiceEmotions').innerHTML =
    arr.map(([k,v])=>`<span>${escapeHtml(k)} ${(v*100).toFixed(0)}%</span>`).join('');
}

async function toggleRecording(){
  if(state.voice && state.voice.recording){ await stopRecording(); return; }
  await startRecording();
}

async function startRecording(){
  state.voice = state.voice || {};
  state.voice.transcript=''; state.voice.emoSum={}; state.voice.emoCount=0;
  state.voice.fillerCount=0; state.voice.fallbackTranscript=''; state.voice.recording=true;
  document.getElementById('voiceLive').innerHTML='<em>Listening…</em>';
  document.getElementById('voiceEmotions').innerHTML='';
  document.getElementById('recBtn').textContent='■ Stop & save';
  setVoiceStatus('connecting', 'Requesting microphone…');

  // Stop the interviewer mid-question if it's still speaking — we want
  // the mic to capture the user, not the synthesised question audio.
  try{ if('speechSynthesis' in window) window.speechSynthesis.cancel(); }catch(e){}

  // Prefer the browser's native speech recognition — it's free, instant,
  // and reliable in Chrome/Edge/Safari. We only fall back to the Hume EVI
  // proxy if the browser has no SpeechRecognition (e.g. Firefox).
  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  if(SR){
    try{
      // Surface mic-permission denials clearly; SR itself doesn't always do this.
      const stream = await navigator.mediaDevices.getUserMedia({audio:{echoCancellation:true,noiseSuppression:true}});
      state.voice.stream = stream;
    }catch(e){
      setVoiceStatus('idle', 'Microphone permission denied. You can switch back to Type mode.');
      state.voice.recording=false;
      document.getElementById('recBtn').textContent='● Start recording';
      return;
    }
    startWebSpeechFallback();
    return;
  }

  let stream;
  try{
    stream = await navigator.mediaDevices.getUserMedia({audio:{echoCancellation:true,noiseSuppression:true}});
  }catch(e){
    setVoiceStatus('idle', 'Microphone permission denied. You can switch back to Type mode.');
    state.voice.recording=false;
    document.getElementById('recBtn').textContent='● Start recording';
    return;
  }
  state.voice.stream = stream;

  const tok = localStorage.getItem(TKEY);
  const wsProto = location.protocol==='https:' ? 'wss:' : 'ws:';
  const wsUrl = `${wsProto}//${location.host}/ws/interview/voice?token=${encodeURIComponent(tok||'')}`;

  // Connect to Hume proxy with a short timeout — fallback to Web Speech on failure
  let connected = false;
  const ws = new WebSocket(wsUrl);
  ws.binaryType='arraybuffer';
  state.voice.ws = ws;

  const fallbackTimer = setTimeout(()=>{
    if(!connected){
      try{ ws.close(); }catch(e){}
      startWebSpeechFallback();
    }
  }, 2500);

  ws.onopen = () => {
    connected = true;
    clearTimeout(fallbackTimer);
    setVoiceStatus('live', 'Recording — speak naturally. Click stop when finished.');
    // Tell EVI the audio format we're about to send
    const audioCtx = new (window.AudioContext||window.webkitAudioContext)();
    state.voice.audioCtx = audioCtx;
    const sampleRate = audioCtx.sampleRate;
    ws.send(JSON.stringify({
      type:'session_settings',
      audio:{channels:1, sample_rate:sampleRate, encoding:'linear16'}
    }));
    const source = audioCtx.createMediaStreamSource(stream);
    state.voice.source = source;
    const processor = audioCtx.createScriptProcessor(4096, 1, 1);
    state.voice.processor = processor;
    processor.onaudioprocess = (ev) => {
      if(ws.readyState !== 1) return;
      const f32 = ev.inputBuffer.getChannelData(0);
      // Volume meter
      let peak=0; for(let i=0;i<f32.length;i++){ const a=Math.abs(f32[i]); if(a>peak) peak=a; }
      document.getElementById('voiceMeter').style.width = Math.min(100, Math.round(peak*180))+'%';
      const i16 = new Int16Array(f32.length);
      for(let i=0;i<f32.length;i++){
        let s=Math.max(-1, Math.min(1, f32[i]));
        i16[i] = s<0 ? s*0x8000 : s*0x7fff;
      }
      ws.send(i16.buffer);
    };
    source.connect(processor);
    processor.connect(audioCtx.destination);
  };

  ws.onmessage = (ev) => {
    if(typeof ev.data !== 'string') return; // ignore upstream audio_output binary
    let d; try{ d=JSON.parse(ev.data); }catch(e){ return; }
    if(d.type==='user_message'){ ingestUserMessage(d); }
    else if(d.type==='error'){ console.warn('Hume error:', d); }
  };

  ws.onerror = () => {
    if(!connected){ clearTimeout(fallbackTimer); startWebSpeechFallback(); }
  };
  ws.onclose = () => {
    if(state.voice && state.voice.recording && !connected){
      clearTimeout(fallbackTimer);
      startWebSpeechFallback();
    }
  };
}

function startWebSpeechFallback(){
  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  if(!SR){
    setVoiceStatus('idle', 'Voice transcription not available in this browser. Switch to Type mode.');
    state.voice.recording=false;
    document.getElementById('recBtn').textContent='● Start recording';
    return;
  }
  setVoiceStatus('live', 'Recording — speak naturally. Click stop when finished.');
  const rec = new SR();
  rec.continuous = true;
  rec.interimResults = true;
  rec.lang = 'en-US';
  state.voice.fallbackSR = rec;
  rec.onresult = (e) => {
    let interim='', finalText='';
    for(let i=e.resultIndex; i<e.results.length; i++){
      const r=e.results[i];
      if(r.isFinal) finalText += r[0].transcript + ' ';
      else interim += r[0].transcript;
    }
    if(finalText){
      state.voice.transcript = ((state.voice.transcript||'') + ' ' + finalText).trim();
      state.voice.fillerCount = (state.voice.transcript.match(FILLER_RE)||[]).length;
    }
    document.getElementById('voiceLive').textContent = (state.voice.transcript||'') + (interim?' '+interim:'') || '…';
    document.getElementById('recClearBtn').style.display='inline-flex';
    updateLiveCounter();
  };
  rec.onerror = (e) => {
    // 'no-speech' / 'aborted' are routine — surface clearer errors only.
    const reason=e&&e.error||'';
    if(reason==='not-allowed' || reason==='service-not-allowed'){
      setVoiceStatus('idle', 'Microphone permission denied.');
      state.voice.recording=false;
      document.getElementById('recBtn').textContent='● Start recording';
    }
  };
  rec.onend = () => {
    // Chrome ends recognition after a few seconds of silence — restart while
    // the user is still recording so longer answers don't get cut off.
    if(state.voice && state.voice.recording){
      try{ rec.start(); }catch(e){}
    }
  };
  try{ rec.start(); }catch(e){}
}

async function stopRecording(){
  if(!state.voice) return;
  state.voice.recording=false;
  document.getElementById('recBtn').textContent='● Start recording';
  setVoiceStatus('idle', 'Recording stopped. Review the transcript or submit.');
  document.getElementById('voiceMeter').style.width='0%';
  // Tear down audio graph
  try{ if(state.voice.processor) state.voice.processor.disconnect(); }catch(e){}
  try{ if(state.voice.source) state.voice.source.disconnect(); }catch(e){}
  try{ if(state.voice.audioCtx) await state.voice.audioCtx.close(); }catch(e){}
  try{ if(state.voice.stream) state.voice.stream.getTracks().forEach(t=>t.stop()); }catch(e){}
  try{ if(state.voice.ws && state.voice.ws.readyState<=1) state.voice.ws.close(); }catch(e){}
  try{ if(state.voice.fallbackSR) state.voice.fallbackSR.stop(); }catch(e){}
  state.voice.processor=null; state.voice.source=null; state.voice.audioCtx=null; state.voice.stream=null;
}

// When transcript-text needs counter update for voice mode too
const origUpdateCounter = updateLiveCounter;
updateLiveCounter = function(){
  let t='', words=0, fillers=0;
  if(state.answerMode==='voice'){
    t = (state.voice && state.voice.transcript) || '';
  }else{
    t = document.getElementById('answerBox').value || '';
  }
  words = (t.trim().match(/\S+/g)||[]).length;
  fillers = (t.match(FILLER_RE)||[]).length;
  const el=document.getElementById('liveCounter');
  if(el) el.textContent = `${words} words · ${fillers} fillers`;
};

// On load: if no token, send to login.
(function init(){
  if(!localStorage.getItem(TKEY)){
    location.href='/?next=/interview.html';
    return;
  }
  // Restore mute state from prior session
  const btn=document.getElementById('muteBtn');
  if(btn) btn.textContent = isMuted() ? '🔇' : '🔊';
  // Warm up the voice list (Chrome populates asynchronously)
  if('speechSynthesis' in window){ try{ window.speechSynthesis.getVoices(); _pickVoice(); }catch(e){} }
})();

// Only these functions may be called from rendered controls.
(() => {
  const click = {
    advance,
    clearVoiceAnswer,
    replayQuestion,
    resetAndStartOver,
    setAnswerMode: node => setAnswerMode(node.dataset.arg),
    setRounds: node => setRounds(Number(node.dataset.arg)),
    startInterview,
    submitAnswer,
    toggleMute,
    toggleRecording,
  };

  const handlers = {click};
  for (const [type, actions] of Object.entries(handlers)) {
    document.addEventListener(type, event => {
      const control = event.target.closest('[data-' + type + ']');
      if (!control || control.disabled) return;
      const key = control.getAttribute('data-' + type);
      if (Object.hasOwn(actions, key)) actions[key](control, event);
    });
  }
})();
