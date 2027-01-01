const A='';let ce=null,ds=null,cc=null,ct=null,currentUser=null;
// ── AUTH ──────────────────────────────────────────────
const TKEY='fdToken';
// Auto-attach Authorization header to all /api/* requests except auth endpoints
const _origFetch=window.fetch.bind(window);
window.fetch=function(url,opts){
  opts=opts||{};
  const isApi=typeof url==='string'&&url.startsWith('/api/');
  const isAuth=typeof url==='string'&&url.indexOf('/api/auth/')!==-1;
  if(isApi&&!isAuth){
    const t=localStorage.getItem(TKEY);
    if(t){opts.headers=opts.headers||{};opts.headers['Authorization']='Bearer '+t}
  }
  return _origFetch(url,opts).then(r=>{
    if(r.status===401&&isApi&&!isAuth){localStorage.removeItem(TKEY);showAuth()}
    return r;
  });
};
function showAuth(){window.desk?.stop();try{closeAllModals()}catch(e){}document.body.classList.remove('desk-mode');document.getElementById('authScreen').classList.add('on');document.getElementById('careerSelect').classList.remove('on');document.getElementById('desktop').classList.remove('active');document.getElementById('taskbar').classList.remove('active');document.querySelector('.brand').style.display='flex';const gb=document.getElementById('guestBanner');if(gb)gb.classList.remove('on');try{_stopSimClockPoll()}catch(e){}try{_resetBeginnerAids()}catch(e){}window.scrollTo(0,0)}
function showLanding(){try{closeAllModals()}catch(e){}window.desk?.stop();document.body.classList.remove('desk-mode');document.getElementById('authScreen').classList.remove('on');document.getElementById('careerSelect').classList.add('on');document.getElementById('desktop').classList.remove('active');document.getElementById('taskbar').classList.remove('active');document.querySelector('.brand').style.display='flex';try{_stopSimClockPoll()}catch(e){}try{_resetBeginnerAids()}catch(e){}window.scrollTo(0,0);backToChooser();loadDashboard();try{_syncPaidUI()}catch(e){}}
const _PAID_PLANS=['pro','premium','team','enterprise'];
function _isPaidUser(){return !!(currentUser&&currentUser.plan&&_PAID_PLANS.indexOf(currentUser.plan)>=0)}
function openPaywall(){const m=document.getElementById('paywall');if(m)m.classList.add('on')}
function closePaywall(){const m=document.getElementById('paywall');if(m)m.classList.remove('on')}
function goUpgrade(){window.location.href='/pricing.html'}
function _syncPaidUI(){const paid=_isPaidUser();document.querySelectorAll('.path-card[data-paid="1"]').forEach(c=>{const badge=c.querySelector('.path-pro');if(paid){c.classList.remove('locked');if(badge)badge.style.display='none'}else{c.classList.add('locked');if(badge)badge.style.display='inline-block'}})}
function choosePath(p){const ch=document.getElementById('pathChooser');const st=document.getElementById('simStage');const pill=document.getElementById('simModePill');if((p==='interview'||p==='combo')&&!_isPaidUser()){openPaywall();return}if(p==='interview'){window.location.href='/interview.html';return}if(p==='combo'){try{localStorage.setItem('fdComboMode','1')}catch(e){}pill.textContent='Combo · interview will follow';pill.style.display='inline-flex'}else{try{localStorage.removeItem('fdComboMode')}catch(e){}pill.style.display='none'}ch.style.display='none';st.style.display='block';window.scrollTo(0,0)}
function backToChooser(){const ch=document.getElementById('pathChooser');const st=document.getElementById('simStage');if(ch)ch.style.display='block';if(st)st.style.display='none';try{localStorage.removeItem('fdComboMode')}catch(e){}window.scrollTo(0,0)}
function showDesktop(){document.body.classList.add('desk-mode');document.getElementById('authScreen').classList.remove('on');document.getElementById('careerSelect').classList.remove('on');document.getElementById('desktop').classList.add('active');document.getElementById('taskbar').classList.add('active');document.querySelector('.brand').style.display='none';_syncGuestBanner();try{_startSimClockPoll()}catch(e){}}
function _syncGuestBanner(){const b=document.getElementById('guestBanner');if(!b)return;const isGuest=!!(currentUser&&currentUser.is_guest);const isDesktop=document.body.classList.contains('desk-mode');b.classList.toggle('on',isGuest&&isDesktop)}
let authMode='signin';
function _errMsg(d){if(!d)return'';const x=d.detail!==undefined?d.detail:(d.message||d.error);if(!x)return'';if(typeof x==='string')return x;if(Array.isArray(x))return x.map(v=>(v&&(v.msg||v.message))||'').filter(Boolean).join('; ')||'';if(typeof x==='object')return x.message||x.error||x.msg||(d.message||d.error||'');return String(x)}
let resetToken='';
const AUTH_COPY={
  signin:['Welcome back','Sign in to continue your training.','Sign in'],
  signup:['Create your desk','Start your training. We save your progress.','Create account'],
  forgot:['Reset your password','Enter your email and we will send you a reset link.','Send reset link'],
  reset:['Choose a new password','Pick something at least 8 characters long.','Save password']
};
function setAuthMode(m){
  authMode=m;
  const isIn=m==='signin',isUp=m==='signup',isForgot=m==='forgot',isReset=m==='reset';
  const show=(id,on,disp)=>{const el=document.getElementById(id);if(el)el.style.display=on?(disp||'block'):'none'};
  show('authTabs',isIn||isUp,'flex');
  document.getElementById('tabSignin').classList.toggle('on',isIn);
  document.getElementById('tabSignup').classList.toggle('on',isUp);
  show('nameField',isUp);
  show('emailField',!isReset);
  show('pwdField',!isForgot);
  show('pwd2Field',isUp||isReset);
  show('consentField',isUp);
  show('forgotRow',isIn);
  show('authAlt',isIn||isUp);
  show('backToSigninRow',isForgot||isReset);
  // A hidden input that is still `required` blocks submit with an unfocusable
  // validation error, so the flag has to move with the field.
  const iEmail=document.getElementById('iEmail'),iPwd=document.getElementById('iPwd');
  iEmail.required=!isReset;iPwd.required=!isForgot;
  const copy=AUTH_COPY[m]||AUTH_COPY.signin;
  document.getElementById('authTitle').textContent=copy[0];
  document.getElementById('authSub').textContent=copy[1];
  const btn=document.getElementById('authBtn');btn.style.display='';btn.disabled=false;btn.textContent=copy[2];
  document.getElementById('authErr').textContent='';
  document.getElementById('authNote').textContent='';
  const lbl=document.getElementById('pwdLabel');if(lbl)lbl.textContent=isReset?'New password':'Password';
  iPwd.setAttribute('autocomplete',(isUp||isReset)?'new-password':'current-password');
  const p2=document.getElementById('iPwd2');if(p2)p2.value='';
  if(isReset)iPwd.value='';
}
async function _submitForgot(){
  const email=document.getElementById('iEmail').value.trim();
  const btn=document.getElementById('authBtn'),err=document.getElementById('authErr'),note=document.getElementById('authNote');
  err.textContent='';note.textContent='';
  btn.disabled=true;const orig=btn.textContent;btn.textContent='…';
  try{
    await _origFetch(A+'/api/auth/forgot-password',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({email})});
    // The server answers identically whether or not the account exists, so the
    // wording here must not imply anything either.
    note.textContent='If an account exists for '+email+', a reset link is on its way. It expires in 60 minutes. Check your spam folder if it does not arrive.';
    document.getElementById('emailField').style.display='none';
    btn.style.display='none';
  }catch(ex){err.textContent='Network error. Please try again.'}
  finally{btn.disabled=false;btn.textContent=orig}
}
async function _submitReset(){
  const pwd=document.getElementById('iPwd').value;
  const pwd2=(document.getElementById('iPwd2')||{}).value||'';
  const btn=document.getElementById('authBtn'),err=document.getElementById('authErr');
  err.textContent='';
  if(pwd.length<8){err.textContent='Password must be at least 8 characters.';return}
  if(pwd!==pwd2){err.textContent='Passwords do not match.';return}
  btn.disabled=true;const orig=btn.textContent;btn.textContent='…';
  try{
    const r=await _origFetch(A+'/api/auth/reset-password',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({token:resetToken,password:pwd})});
    const d=await r.json();
    if(!r.ok){err.textContent=_errMsg(d)||'That reset link is no longer valid. Request a new one.';return}
    resetToken='';
    localStorage.setItem(TKEY,d.token);currentUser=d.user;
    showLanding();
  }catch(ex){err.textContent='Network error. Please try again.'}
  finally{btn.disabled=false;btn.textContent=orig}
}
async function submitAuth(e){
  e.preventDefault();
  if(authMode==='forgot')return _submitForgot();
  if(authMode==='reset')return _submitReset();
  const email=document.getElementById('iEmail').value.trim();
  const pwd=document.getElementById('iPwd').value;
  const name=document.getElementById('iName').value.trim();
  const consent=(document.getElementById('iConsent')||{}).checked;
  const btn=document.getElementById('authBtn'),err=document.getElementById('authErr');
  err.textContent='';
  if(authMode==='signup'){
    if(pwd.length<8){err.textContent='Password must be at least 8 characters.';return}
    const pwd2=(document.getElementById('iPwd2')||{}).value||'';
    if(pwd!==pwd2){err.textContent='Passwords do not match.';return}
    if(!consent){err.textContent='Please agree to the Privacy Policy to create an account.';return}
  }
  btn.disabled=true;const orig=btn.textContent;btn.textContent='…';
  try{
    const body=authMode==='signup'?{email,password:pwd,name,consent:true}:{email,password:pwd};
    const r=await _origFetch(A+'/api/auth/'+authMode,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
    const d=await r.json();
    if(!r.ok){err.textContent=_errMsg(d)||'Something went wrong';btn.disabled=false;btn.textContent=orig;return}
    localStorage.setItem(TKEY,d.token);currentUser=d.user;
    showLanding();
  }catch(ex){err.textContent='Network error';btn.disabled=false;btn.textContent=orig}
  finally{btn.disabled=false;btn.textContent=orig}
}
async function tryAsGuest(){
  const err=document.getElementById('authErr');if(err)err.textContent='';
  try{
    const r=await _origFetch(A+'/api/auth/guest',{method:'POST',headers:{'Content-Type':'application/json'},body:'{}'});
    const d=await r.json();
    if(!r.ok){if(err)err.textContent=_errMsg(d)||'Could not start guest session';return}
    localStorage.setItem(TKEY,d.token);currentUser=d.user;
    showLanding();
  }catch(ex){if(err)err.textContent='Network error'}
}
async function signout(){localStorage.removeItem(TKEY);currentUser=null;cc=null;showAuth()}
async function deleteAccount(){
  if(!confirm('Delete your FirstDesk account and ALL your data permanently? This cannot be undone.'))return;
  try{
    const r=await api.del('/api/auth/account');
    if(r&&r.ok){localStorage.removeItem(TKEY);currentUser=null;cc=null;toast('Account deleted','success');showAuth()}
  }catch(e){toast('Could not delete account','error')}
}
async function loadDashboard(){
  const host=document.getElementById('userDashboard');if(!host)return;
  if(!currentUser){host.style.display='none';return}
  try{
    const d=await api.get('/api/profile/history',{silent:true});
    const name=esc((currentUser&&currentUser.name)||'there');
    const sims=(d.simulations||[]).slice(0,5).map(s=>'<div class="hist-row"><span class="hist-ic">📊</span><span class="hist-t">'+esc((s.career||'').replace(/^./,c=>c.toUpperCase()))+' simulation</span><span class="hist-s">'+esc(s.score)+'/100</span><span class="hist-d">'+esc(s.date||'')+'</span></div>').join('');
    const ints=(d.interviews||[]).slice(0,5).map(i=>'<div class="hist-row"><span class="hist-ic">🎤</span><span class="hist-t">'+esc(i.role||'')+' interview</span><span class="hist-s">'+esc(i.score)+'/100</span><span class="hist-d">'+esc(i.date||'')+'</span></div>').join('');
    const histBlock=(sims||ints)?('<div class="hist-list">'+sims+ints+'</div>'):'<div class="hist-empty">No history yet — start your first simulation or interview below.</div>';
    const isGuest=currentUser.is_guest||d.is_guest;
    _inProgress=d.in_progress||null;
    _markCareerResume();
    const guestNote=isGuest?'<div class="guest-cta">You\'re in guest mode. Progress can drift. <button data-click="signout" class="guest-cta-btn">Register to keep Day 2 →</button></div>':'';
    const cont=_inProgress?('<div class="dash-continue"><button type="button" class="dash-cta" data-click="continueDesk">Continue Day '+esc((_inProgress.current_day||1))+' · '+esc(_inProgress.title||_inProgress.career)+'</button></div>'):'';
    host.innerHTML='<div class="dash-card"><div class="dash-h"><div><div class="dash-eyebrow">Welcome back</div><h2 class="dash-name">'+name+'</h2></div><div class="dash-emp"><div class="dash-emp-num">'+esc((d.employability_score||0))+'</div><div class="dash-emp-lbl">Employability</div></div></div>'+guestNote+cont+'<div class="dash-sub">Your history</div>'+histBlock+(isGuest?'':'<div class="dash-actions"><button class="dash-link" data-click="deleteAccount">Delete account &amp; data</button></div>')+'</div>';
    host.style.display='block';
  }catch(e){host.style.display='none'}
}
function useDemo(){setAuthMode('signin');document.getElementById('iEmail').value='demo@firstdesk.app';document.getElementById('iPwd').value='firstdesk2026';document.getElementById('authForm').requestSubmit()}
async function checkAuth(){
  const rt=new URLSearchParams(location.search).get('reset');
  if(rt){
    resetToken=rt;
    // Strip the token before anything else so it cannot leak through browser
    // history, a bookmark, or a Referer header on the next request.
    history.replaceState(null,'',location.pathname);
    showAuth();setAuthMode('reset');
    return;
  }
  const t=localStorage.getItem(TKEY);
  if(!t){showAuth();const mode=new URLSearchParams(location.search).get('mode');if(mode==='signup'||mode==='forgot')setAuthMode(mode);return}
  try{
    const r=await _origFetch(A+'/api/auth/me',{headers:{'Authorization':'Bearer '+t}});
    if(!r.ok){localStorage.removeItem(TKEY);showAuth();return}
    const d=await r.json();currentUser=d.user;
    showLanding();
  }catch(e){showAuth()}
}
window.addEventListener('DOMContentLoaded',checkAuth);
// ── UI HELPERS ────────────────────────────────────────────────
function showLoader(msg,sub){const l=document.getElementById('loader');document.getElementById('loMsg').textContent=msg||'Loading…';document.getElementById('loSub').textContent=sub||'';l.classList.add('on')}
function hideLoader(){document.getElementById('loader').classList.remove('on')}

// Toast queue — bounded to 4 visible at a time; oldest auto-dismisses early when full.
const _TOAST_MAX=4;
function toast(msg,kind){
  const c=document.getElementById('toasts');if(!c)return;
  const live=c.querySelectorAll('.toast:not(.out)');
  if(live.length>=_TOAST_MAX){live[0].classList.add('out');setTimeout(()=>live[0].remove(),200)}
  const t=document.createElement('div');
  t.className='toast '+(kind||'');t.setAttribute('role',kind==='error'?'alert':'status');
  t.setAttribute('aria-live',kind==='error'?'assertive':'polite');
  t.textContent=msg;c.appendChild(t);
  setTimeout(()=>{t.classList.add('out');setTimeout(()=>t.remove(),250)},kind==='error'?5500:3500);
}

// ── API CLIENT ────────────────────────────────────────────────
// Single source of truth for backend calls. Parses JSON, surfaces backend
// error envelopes ({error:{code,message,request_id}}) consistently, and toasts
// on network/server failures so individual call sites don't reimplement it.
const api={
  async _req(method,path,body,opts){
    const headers={'Accept':'application/json'};
    const init={method,headers,...(opts||{})};
    if(body!==undefined&&body!==null){headers['Content-Type']='application/json';init.body=JSON.stringify(body)}
    let r;
    try{r=await fetch(A+path,init)}
    catch(netErr){toast('Network error. Check your connection.','error');throw new ApiError('network_error','Network error',null,0)}
    let data=null;const ct=r.headers.get('content-type')||'';
    if(ct.includes('application/json')){try{data=await r.json()}catch(_){}}
    if(!r.ok){
      const env=(data&&data.error)||{};
      const code=env.code||('http_'+r.status);
      const msg=env.message||(data&&data.detail)||'Request failed';
      const rid=env.request_id||r.headers.get('X-Request-Id')||null;
      // 401 is handled by the global fetch interceptor (redirects to auth).
      if(r.status!==401&&!(opts&&opts.silent)){toast(msg,'error')}
      throw new ApiError(code,msg,rid,r.status,data);
    }
    return data;
  },
  get(path,opts){return this._req('GET',path,null,opts)},
  post(path,body,opts){return this._req('POST',path,body,opts)},
  del(path,opts){return this._req('DELETE',path,null,opts)},
};
class ApiError extends Error{
  constructor(code,message,requestId,status,body){super(message);this.code=code;this.requestId=requestId;this.status=status;this.body=body}
}

// ── MODAL ACCESSIBILITY ───────────────────────────────────────
// Wraps an existing modal element with: focus trap, ESC-to-close, return focus
// to the trigger on close, ARIA role/labelling. Call once per modal at boot.
const _modalRegistry=new Map();
function registerModal(modalId,closeFn){
  const m=document.getElementById(modalId);if(!m)return;
  m.setAttribute('role','dialog');m.setAttribute('aria-modal','true');
  if(!m.getAttribute('aria-labelledby')){
    const h=m.querySelector('h1,h2,h3,.modal-title');
    if(h){if(!h.id)h.id=modalId+'-title';m.setAttribute('aria-labelledby',h.id)}
  }
  _modalRegistry.set(modalId,{close:closeFn||(()=>m.classList.remove('on'))});
}
function openModalA11y(modalId){
  const m=document.getElementById(modalId);if(!m)return;
  const reg=_modalRegistry.get(modalId);if(reg)reg.lastFocus=document.activeElement;
  setTimeout(()=>{
    const focusable=m.querySelectorAll('input,textarea,select,button,[tabindex]:not([tabindex="-1"])');
    if(focusable.length)focusable[0].focus();
  },10);
}
function closeModalA11y(modalId){
  const reg=_modalRegistry.get(modalId);
  if(reg&&reg.lastFocus&&reg.lastFocus.focus)reg.lastFocus.focus();
}
// Dismiss every open overlay. Used on screen transitions so a fixed-position
// modal can never survive into the next screen.
function closeAllModals(){
  document.querySelectorAll('[role="dialog"].on,.mo.on').forEach(m=>{
    const reg=_modalRegistry.get(m.id);
    if(reg&&reg.close){try{reg.close()}catch(e){m.classList.remove('on')}}
    else m.classList.remove('on');
  });
}
// Backdrop click closes the modal — matches #paywall and #guideOverlay.
document.addEventListener('click',(e)=>{
  const t=e.target;
  if(!t.classList||!t.classList.contains('mo')||!t.classList.contains('on'))return;
  const reg=_modalRegistry.get(t.id);
  if(reg&&reg.close)reg.close();else{t.classList.remove('on');closeModalA11y(t.id)}
});
document.addEventListener('keydown',(e)=>{
  if(e.key!=='Escape')return;
  // Find topmost open modal (last .on element with role=dialog)
  const opens=Array.from(document.querySelectorAll('[role="dialog"].on'));
  if(!opens.length)return;
  const top=opens[opens.length-1];
  const reg=_modalRegistry.get(top.id);
  if(reg)reg.close();else top.classList.remove('on');
  closeModalA11y(top.id);
});
// Focus trap: keep Tab within open modal
document.addEventListener('keydown',(e)=>{
  if(e.key!=='Tab')return;
  const opens=Array.from(document.querySelectorAll('[role="dialog"].on'));
  if(!opens.length)return;
  const m=opens[opens.length-1];
  const f=Array.from(m.querySelectorAll('input,textarea,select,button,a[href],[tabindex]:not([tabindex="-1"])')).filter(el=>!el.disabled&&el.offsetParent!==null);
  if(!f.length)return;
  const first=f[0],last=f[f.length-1];
  if(e.shiftKey&&document.activeElement===first){e.preventDefault();last.focus()}
  else if(!e.shiftKey&&document.activeElement===last){e.preventDefault();first.focus()}
});

// ── ICON SYSTEM (monochrome SVG glyphs) ───────────────────────
const ICONS={
  outlook:'<svg viewBox="0 0 24 24"><rect x="3" y="5.5" width="18" height="13" rx="2"/><path d="M3.5 7l8.5 6 8.5-6"/></svg>',
  tasks:'<svg viewBox="0 0 24 24"><path d="M9 6h11M9 12h11M9 18h11"/><path d="m3.5 5.5 1.5 1.5L7 5"/><path d="m3.5 11.5 1.5 1.5L7 11"/><path d="m3.5 17.5 1.5 1.5L7 17"/></svg>',
  slack:'<svg viewBox="0 0 24 24"><path d="M5 13c0 4 3.6 7 8 7 1 0 1.9-.1 2.8-.4L20 21l-1-3.5C20.3 16 21 14.6 21 13c0-3.9-3.6-7-8-7s-8 3.1-8 7z"/><path d="M9 12h.01M13 12h.01M17 12h.01"/></svg>',
  sage:'<svg viewBox="0 0 24 24"><path d="M3.5 20h17"/><rect x="6" y="11" width="3" height="8" rx="0.5"/><rect x="11" y="6.5" width="3" height="12.5" rx="0.5"/><rect x="16" y="13.5" width="3" height="5.5" rx="0.5"/></svg>',
  siem:'<svg viewBox="0 0 24 24"><path d="M12 3.5 4.5 6.2v5.6c0 4.3 3.2 8.2 7.5 8.7 4.3-.5 7.5-4.4 7.5-8.7V6.2L12 3.5z"/><path d="m9.5 12 2 2 3.5-4"/></svg>',
  campaigns:'<svg viewBox="0 0 24 24"><path d="M3.5 10.5v3l11 5V5.5l-11 5z"/><path d="M14.5 8v8"/><path d="M18 9.5l3-1.5v8l-3-1.5"/><path d="M7 14v3.5"/></svg>',
  jira:'<svg viewBox="0 0 24 24"><path d="m9 17-5-5 5-5"/><path d="m15 7 5 5-5 5"/></svg>',
  hr:'<svg viewBox="0 0 24 24"><rect x="5" y="3.5" width="14" height="17" rx="2"/><path d="M8 8h8M8 12h8M8 16h5"/></svg>',
  learn:'<svg viewBox="0 0 24 24"><path d="M4 19V6.5c0-.8.7-1.5 1.6-1.5H12v14H5.6C4.7 19 4 19.7 4 20.5"/><path d="M12 5h6.4c.9 0 1.6.7 1.6 1.5V19"/><path d="M12 19h6.4c.9 0 1.6.7 1.6 1.5"/></svg>'
};
function mdStrip(text){return String(text||'').replace(/`([^`]+)`/g,'$1').replace(/\*\*([^*]+)\*\*/g,'$1').replace(/(^|[\s(])\*([^*]+)\*/g,'$1$2').replace(/\[([^\]]+)\]\((?:https?:\/\/[^\s)]+|firstdesk:\/\/[^\s)]+)\)/g,'$1')}
// Smooth integer count-up (respects reduced-motion)
function animateCount(elId,target,durationMs){
  const el=document.getElementById(elId);if(!el)return;
  const reduce=window.matchMedia&&matchMedia('(prefers-reduced-motion: reduce)').matches;
  if(reduce||!durationMs){el.textContent=target;return}
  const start=performance.now();const from=parseInt(el.textContent,10)||0;
  function step(now){
    const t=Math.min(1,(now-start)/durationMs);
    const eased=1-Math.pow(1-t,3); // easeOutCubic
    el.textContent=Math.round(from+(target-from)*eased);
    if(t<1)requestAnimationFrame(step);
  }
  requestAnimationFrame(step);
}

// ── SKELETON LOADERS ──────────────────────────────────────────
function skeletonRows(n){
  let html='';for(let i=0;i<(n||5);i++){
    const w=60+Math.floor(Math.random()*30);
    html+='<div class="sk-row" aria-hidden="true"><div class="sk-bar" style="width:'+w+'%"></div><div class="sk-bar sk-sm" style="width:'+(w-20)+'%"></div></div>';
  }
  return '<div class="sk-list" role="status" aria-label="Loading">'+html+'</div>';
}
let _inProgress=null;        // {career, current_day, ...} from profile
let _pendingReset=false;     // true only when the user chose Start over
let _pendingResume=null;     // session snapshot while the Continue overlay is open
// Career start — first show experience-level picker, then POST /api/start.
let _pendingCareer=null;       // career chosen but level not yet picked
let _pendingJDBody=null;       // JD-mode body waiting for level pick (null in hard-coded mode)
let _isBeginner=false;         // session.experience_level === 'beginner'
let _tipsByType={};            // {tool_type: {col_key: tooltip_text}}
function showLevelPicker(){const ov=document.getElementById('levelSelect');if(ov){ov.style.display='flex'}}
function hideLevelPicker(){const ov=document.getElementById('levelSelect');if(ov){ov.style.display='none'}}
function showResumePicker(){const ov=document.getElementById('resumeSelect');if(ov){ov.style.display='flex'}}
function hideResumePicker(){const ov=document.getElementById('resumeSelect');if(ov){ov.style.display='none'}}
function cancelLevel(){_pendingCareer=null;_pendingJDBody=null;_pendingReset=false;hideLevelPicker()}
function cancelResume(){_pendingCareer=null;_pendingResume=null;hideResumePicker()}
function _markCareerResume(){
  document.querySelectorAll('.career-card').forEach(card=>{
    const career = card.dataset.arg;
    if (!career) return;
    const go=card.querySelector('.go');if(!go)return;
    if(_inProgress&&_inProgress.career===career){
      card.classList.add('resume');
      go.innerHTML='Continue Day '+esc((_inProgress.current_day||1))+' <span class="arr">→</span>';
    }else{
      card.classList.remove('resume');
      go.innerHTML='Begin <span class="arr">→</span>';
    }
  });
}
async function startCareer(career){
_pendingCareer=career;
_pendingJDBody=null;
_pendingReset=false;
try{
  const sr=await fetch(A+'/api/session');
  if(sr.ok){
    const sd=await sr.json();
    if(sd&&sd.career===career&&sd.sim_id){
      _pendingResume=sd;
      const day=Number(sd.current_day)||1;
      const sub=document.getElementById('resumeSub');
      const desc=document.getElementById('resumeDesc');
      if(sub)sub.textContent='You already have a '+career+' desk on day '+day+'. Continue compounds. Start over wipes it.';
      if(desc)desc.textContent='Day '+day+' · same inbox, same tools. This is not a new attempt.';
      showResumePicker();
      return;
    }
  }
}catch(e){}
showLevelPicker();
}
async function confirmResume(){
hideResumePicker();
const career=_pendingCareer;const snap=_pendingResume;
_pendingCareer=null;_pendingResume=null;_pendingReset=false;
if(!career){toast('No career selected','error');return}
const lvl=(snap&&snap.experience_level)||'studied';
cc=career;
showLoader('Opening your desk…','Picking up day '+(Number(snap&&snap.current_day)||1));
let d;
try{const r=await fetch(A+'/api/start',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({career,experience_level:lvl,reset:false})});d=await r.json()}
catch(e){hideLoader();toast('Could not resume. Try again.','error');return}
await _bootSimulation(d, career);
}
function confirmStartOver(){
hideResumePicker();
_pendingReset=true;
showLevelPicker();
}
async function continueDesk(){
if(!_inProgress||!_inProgress.career)return;
choosePath('simulation');
_pendingCareer=_inProgress.career;
_pendingResume=_inProgress;
await confirmResume();
}
async function confirmLevel(level){
hideLevelPicker();
const career=_pendingCareer;const jd=_pendingJDBody;
_pendingCareer=null;_pendingJDBody=null;
if(!career){toast('No career selected','error');return}
cc=career;
if(jd){
  // JD-mode flow
  showLoader('Reading the job description…','Extracting tasks, NPCs, tool workflows. This usually takes 5–15 seconds.');
  jd.experience_level=level;
  let d;
  try{
    const r=await fetch(A+'/api/scenario/from-jd',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(jd)});
    d=await r.json();
    if(!r.ok){const msg=(d&&d.error&&d.error.message)||(d&&d.error)||'Could not generate scenario.';hideLoader();toast(msg,'error');return}
  }catch(e){hideLoader();toast('Network error. Try again.','error');return}
  // If user picked auto-detect, surface what the backend resolved to
  if(d&&d.career_auto_detected&&d.career){
    const _careerLabels={accountant:'Accountant',cybersecurity:'Cybersecurity Analyst',marketing:'Marketing / Growth',developer:'Software Engineer',procurement:'Procurement / Ops',hr:'L&D / People',pm:'Product Manager'};
    toast('Detected role: '+(_careerLabels[d.career]||d.career),'success');
  }
  await _bootSimulation(d, (d&&d.career)||career);
  return;
}
// Hard-coded career flow
showLoader('Starting your first day at '+({accountant:'Apex Financial',cybersecurity:'ShieldWall',marketing:'BrightPath',developer:'CodeCraft Labs',procurement:'TechStack Procurement',hr:'Helix People Co.',pm:'Northwind Cloud',grc:'Halcyon Health'})[career]+'…','Hiring AI coworkers, seeding your inbox, opening your tools');
let d;
try{const r=await fetch(A+'/api/start',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({career,experience_level:level,reset:!!_pendingReset})});d=await r.json();_pendingReset=false}
catch(e){hideLoader();toast('Could not start session. Is the backend running?','error');return}
await _bootSimulation(d, career);
}
// JD-input → adaptive scenario (paste URL or text)
function jdSwitch(mode){
const tu=document.getElementById('jdTabUrl'),tt=document.getElementById('jdTabText');
const ru=document.getElementById('jdRowUrl'),rt=document.getElementById('jdRowText');
if(mode==='url'){tu.classList.add('on');tt.classList.remove('on');ru.style.display='grid';rt.style.display='none'}
else{tt.classList.add('on');tu.classList.remove('on');rt.style.display='grid';ru.style.display='none'}
document.getElementById('jdErr').textContent='';
}
async function startFromJD(){
const career=document.getElementById('jdCareer').value;
const usingUrl=document.getElementById('jdTabUrl').classList.contains('on');
const url=document.getElementById('jdUrl').value.trim();
const text=document.getElementById('jdText').value.trim();
const company=document.getElementById('jdCompany').value.trim();
const errEl=document.getElementById('jdErr');errEl.textContent='';
if(usingUrl && !url){errEl.textContent='Paste a job listing URL or switch to "Paste text".';return}
if(!usingUrl && text.length<120){errEl.textContent='Paste the full job description (at least a few sentences).';return}
const body={career, company:company||undefined};
if(usingUrl)body.url=url;else body.text=text;
// Defer the actual POST until the level picker resolves.
_pendingCareer=career;
_pendingJDBody=body;
showLevelPicker();
}
// Shared boot path used by both startCareer (hard-coded) and startFromJD (adaptive)
async function _bootSimulation(d, career) {
  if (!d?.career || d.error) {
    hideLoader();
    toast(_errMsg(d) || 'Could not open your desk. Please try again.', 'error');
    return;
  }
  cc = career;
  ct = null;
  showDesktop();
  const brand = {
    accountant: 'Tallyline', cybersecurity: 'Signalwatch',
    marketing: 'Fieldnote', developer: 'Branchline'
  }[career];
  document.getElementById('toolTitle').textContent = brand || 'Workspace';
  document.getElementById('toolName').textContent = brand || 'Workspace';
if(career==='accountant'){
document.getElementById('toolTabs').innerHTML='<div role="button" tabindex="0" class="tp-tab on" data-click="loadTool" data-arg="bank">Bank Statement</div><div role="button" tabindex="0" class="tp-tab" data-click="loadTool" data-arg="ledger">General Ledger</div><div role="button" tabindex="0" class="tp-tab" data-click="loadTool" data-arg="tb">Trial Balance</div><div role="button" tabindex="0" class="tp-tab" data-click="loadTool" data-arg="pnl">P&amp;L</div><div role="button" tabindex="0" class="tp-tab" data-click="loadTool" data-arg="bs">Balance Sheet</div><div role="button" tabindex="0" class="tp-tab" data-click="loadTool" data-arg="journals">Journals</div><div role="button" tabindex="0" class="tp-tab" data-click="loadTool" data-arg="invoices">Invoices</div>';
document.getElementById('flagBtn').style.display='block';
document.getElementById('flagBtn').textContent='🚩 Flag Discrepancy';
document.getElementById('flagBtn').onclick=ofm;
}else if(career==='cybersecurity'){
document.getElementById('toolTabs').innerHTML='<div role="button" tabindex="0" class="tp-tab on" data-click="loadTool" data-arg="siem">Alert Queue</div><div role="button" tabindex="0" class="tp-tab" data-click="loadTool" data-arg="edr">Endpoints</div><div role="button" tabindex="0" class="tp-tab" data-click="loadTool" data-arg="tickets">Cases</div>';
document.getElementById('flagBtn').style.display='none';
}else if(career==='marketing'){
document.getElementById('toolTabs').innerHTML='<div role="button" tabindex="0" class="tp-tab on" data-click="loadTool" data-arg="campaigns">Campaigns</div><div role="button" tabindex="0" class="tp-tab" data-click="loadTool" data-arg="abtests">A/B Tests</div><div role="button" tabindex="0" class="tp-tab" data-click="loadTool" data-arg="calendar">Content Calendar</div>';
document.getElementById('flagBtn').style.display='none';
}else if(career==='developer'){
document.getElementById('toolTabs').innerHTML='<div role="button" tabindex="0" class="tp-tab on" data-click="loadTool" data-arg="jira">Ticket board</div>';
document.getElementById('flagBtn').style.display='none';
 } else {
    document.getElementById('toolTabs').replaceChildren();
    document.getElementById('flagBtn').style.display = 'none';
  }
  try {
    await Promise.all([desk.start(), _loadLevelMeta(career)]);
    if (d.auto_ended) ed();
  } catch (error) {
    toast(error.message, 'error');
  } finally {
    hideLoader();
  }
}
// ── EXPERIENCE LEVEL + DAY CURSOR ────────────────────────────
async function _loadLevelMeta(career){
  try{
    const sr=await fetch(A+'/api/session');
    if(sr.ok){
      const sd=await sr.json();
      const lvl=(sd&&sd.experience_level)||'studied';
      _isBeginner=(lvl==='beginner');
      const cur=Number(sd&&sd.current_day)||1;
      _updateDayPill(career, cur);
    }
  }catch(e){console.warn('session meta load failed',e)}
  // Tooltips only matter in beginner mode — fetch the relevant types on demand.
  if(_isBeginner){
    const types=career==='cybersecurity'?['alerts','kanban']:career==='accountant'?['table']:career==='marketing'?['campaigns','calendar']:career==='developer'?['kanban']:career==='procurement'?['kanban','table']:career==='hr'?['kanban','table']:career==='pm'?['kanban','table']:career==='grc'?['kanban','table']:[];
    for(const t of types){
      try{const r=await fetch(A+'/api/tooltips?tool_type='+encodeURIComponent(t));const d=await r.json();if(d&&d.tooltips){_tipsByType[t]=d.tooltips}}catch(e){}
    }
    await _loadStudyGuide(career);
  }else{
    const gb=document.getElementById('tbGuide');if(gb)gb.style.display='none';
    const hn=document.getElementById('hintNote');if(hn)hn.classList.remove('on');
  }
}

// ── BEGINNER STUDY GUIDE + HINTS ─────────────────────────────
// Both are beginner(easy)-mode only. The guide is a reference primer for the
// role; the hint note is a rotating next-step nudge pinned above the taskbar.
let _guide=null,_hints=[],_hintIdx=0,_hintOff=false,_sgTab='overview';
async function _loadStudyGuide(career){
  try{
    const r=await fetch(A+'/api/study_guide?career='+encodeURIComponent(career||''));
    if(!r.ok)return;
    const d=await r.json();
    if(!d||!d.available)return;
    _guide=d;_hints=d.hints||[];_hintIdx=0;
    const gb=document.getElementById('tbGuide');if(gb)gb.style.display='inline-flex';
    if(_hints.length&&!_hintOff)_renderHint();
  }catch(e){console.warn('study guide load failed',e)}
}
function openGuide(){
  if(!_guide)return;
  const t=document.getElementById('sgTitle'),s=document.getElementById('sgSub');
  if(t)t.textContent=(_guide.title||'Study Guide');
  if(s)s.textContent=(_guide.company||'')+' · read this before you start, and whenever you get stuck.';
  _sgTab='overview';_renderGuide();
  document.getElementById('guideOverlay').classList.add('on');
}
function closeGuide(){document.getElementById('guideOverlay').classList.remove('on')}
function sgTab(name){_sgTab=name;_renderGuide()}
function _renderGuide(){
  if(!_guide||!_guide.guide)return;
  const g=_guide.guide;
  const tabs=[['overview','Overview'],['concepts','Key concepts'],['tools','Your tools'],['dayone','Day 1'],['mistakes','Common mistakes'],['glossary','Glossary']];
  document.getElementById('sgTabs').innerHTML=tabs.map(function(t){
    return '<button class="sg-tab'+(_sgTab===t[0]?' on':'')+'" data-click="sgTab" data-arg="'+esc(t[0])+'">'+esc(t[1])+'</button>';
  }).join('');
  let h='';
  if(_sgTab==='overview'){
    h+='<div class="sg-mission"><b>Your job:</b> '+esc(g.mission||'')+'</div>';
    h+='<div class="sg-item"><div class="sg-term">How to use this guide</div><div class="sg-what">Skim <b>Day 1</b> first — that is your running order. Dip into <b>Key concepts</b> when a term is unfamiliar, and read <b>Common mistakes</b> before you make a decision you cannot undo.</div></div>';
    if((g.day_one||[]).length){
      h+='<div class="sg-item"><div class="sg-term">Start here</div><ol class="sg-ol">'+g.day_one.slice(0,3).map(function(x){return '<li>'+esc(x)+'</li>'}).join('')+'</ol></div>';
    }
  }else if(_sgTab==='concepts'){
    h+=(g.concepts||[]).map(function(c){
      return '<div class="sg-item"><div class="sg-term">'+esc(c.term)+'</div>'
        +'<div class="sg-what">'+esc(c.what)+'</div>'
        +'<div class="sg-why"><b>Why it matters:</b> '+esc(c.why)+'</div></div>';
    }).join('')||'<div class="sg-why">No concepts listed.</div>';
  }else if(_sgTab==='tools'){
    h+=(g.tools||[]).map(function(t){
      return '<div class="sg-item"><div class="sg-term">'+esc(t.name)+'</div>'
        +'<div class="sg-what">'+esc(t.what)+'</div>'
        +'<div class="sg-why"><b>Your job here:</b> '+esc(t.your_job)+'</div></div>';
    }).join('')||'<div class="sg-why">No tools listed.</div>';
  }else if(_sgTab==='dayone'){
    h+='<div class="sg-mission">Work these in order. Finishing one properly beats starting all four.</div>';
    h+='<ol class="sg-ol">'+(g.day_one||[]).map(function(x){return '<li>'+esc(x)+'</li>'}).join('')+'</ol>';
  }else if(_sgTab==='mistakes'){
    h+=(g.mistakes||[]).map(function(m){
      return '<div class="sg-item"><div class="sg-term sg-bad">✗ '+esc(m.mistake)+'</div>'
        +'<div class="sg-good">✓ '+esc(m.instead)+'</div></div>';
    }).join('')||'<div class="sg-why">No mistakes listed.</div>';
  }else if(_sgTab==='glossary'){
    const gl=g.glossary||{};const ks=Object.keys(gl);
    h+=ks.length?('<dl class="sg-gl">'+ks.map(function(k){return '<dt>'+esc(k)+'</dt><dd>'+esc(gl[k])+'</dd>'}).join('')+'</dl>'):'<div class="sg-why">No glossary.</div>';
  }
  document.getElementById('sgBody').innerHTML=h;
}
function _renderHint(){
  if(_hintOff||!_hints.length)return;
  const n=document.getElementById('hintNote');if(!n)return;
  if(_hintIdx<0)_hintIdx=0;
  if(_hintIdx>=_hints.length)_hintIdx=_hints.length-1;
  document.getElementById('hnText').textContent=_hints[_hintIdx];
  document.getElementById('hnIdx').textContent=(_hintIdx+1)+'/'+_hints.length;
  n.classList.add('on');
}
function hintNext(){if(_hintIdx<_hints.length-1){_hintIdx++;_renderHint()}}
function hintPrev(){if(_hintIdx>0){_hintIdx--;_renderHint()}}
function dismissHint(){_hintOff=true;const n=document.getElementById('hintNote');if(n)n.classList.remove('on')}
// Clear beginner scaffolding when leaving the desktop (role switch / logout).
function _resetBeginnerAids(){
  _guide=null;_hints=[];_hintIdx=0;_hintOff=false;
  const n=document.getElementById('hintNote');if(n)n.classList.remove('on');
  const o=document.getElementById('guideOverlay');if(o)o.classList.remove('on');
  const b=document.getElementById('tbGuide');if(b)b.style.display='none';
}
function _updateDayPill(career, day){
  if(day)window._curDay=Number(day)||1;
  const pill=document.getElementById('dayPill');if(!pill)return;
  if(!career){pill.style.display='none';return}
  pill.style.display='inline-flex';
  pill.textContent='Day '+day+'/5';
  pill.title='Open end-of-day review — days advance from there, not here';
  pill.disabled=false;
}
// ── SIMULATION CLOCK ─────────────────────────────────────
let _simClockTimer=null, _simClockEnded=false;
function _fmtRemaining(sec){const m=Math.max(0,Math.floor(sec/60));const h=Math.floor(m/60);const mm=m%60;return h>0?(h+'h '+String(mm).padStart(2,'0')+'m'):(mm+'m '+String(Math.max(0,sec%60)).padStart(2,'0')+'s')}
async function _pollSimClock(){
  const el=document.getElementById('simClock');if(!el)return;
  if(!document.body.classList.contains('desk-mode')){el.style.display='none';return}
  try{
    const r=await fetch(A+'/api/sim_clock');
    if(!r.ok)return;
    const d=await r.json();
    window._simNow=d.sim_time||window._simNow;
    el.style.display='inline-flex';
    el.textContent=(d.sim_time||'09:00')+' · '+_fmtRemaining(d.remaining_real_sec||0);
    if((d.remaining_real_sec||0)<=15*60)el.classList.add('urgent');else el.classList.remove('urgent');
    if(d.ended&&!_simClockEnded){
      _simClockEnded=true;
      try{toast('Day complete — your performance review is ready','info')}catch(e){}
      try{ed()}catch(e){}
    }
    try{_syncMeetings(d.meetings||[])}catch(e){}
  }catch(e){}
}

// ── TIMED MEETINGS ───────────────────────────────────────────────
// State arrives on the existing 10s sim-clock poll. The pill mirrors it; the
// scene auto-opens once when the meeting goes live.
let _mtg=null,_mtgAutoOpened={},_mtgBusy=false;
function _syncMeetings(list){
  const pill=document.getElementById('mtgPill');if(!pill)return;
  const m=(list||[])[0];
  _mtg=m||null;
  if(!m){pill.classList.remove('on');return}
  pill.className='mtg-pill on';
  const label=(m.title||'Meeting').replace(/^Morning /,'');
  if(m.state==='pending'){pill.classList.add('soon');pill.textContent='📅 '+label+' '+m.sim_time}
  else if(m.state==='notified'){pill.classList.add('soon');pill.textContent='⏰ '+label+' in '+_fmtRemaining(m.opens_in_real_sec)}
  else if(m.state==='open'){pill.classList.add('live');pill.textContent='🔴 '+label+' — join now ('+_fmtRemaining(m.closes_in_real_sec)+')'}
  else if(m.state==='attended'){pill.classList.add('done');pill.textContent='✓ '+label+' done'+(m.score!=null?' · '+(m.score>0?'+':'')+m.score+'pts':'')}
  else if(m.state==='missed'){pill.classList.add('gone');pill.textContent='✕ '+label+' missed'}
  // auto-open once when it goes live and hasn't been answered
  if(m.state==='open'&&!m.submitted&&!_mtgAutoOpened[m.id]){
    _mtgAutoOpened[m.id]=true;openMeeting();
  }
  const ov=document.getElementById('mtgOverlay');
  if(ov&&ov.classList.contains('on')){
    const t=document.getElementById('mtgTimer');
    if(t)t.textContent=m.state==='open'?_fmtRemaining(m.closes_in_real_sec)+' left':'closed';
    if(m.state==='missed'){toast('The meeting ended without your update.','error');closeMeeting()}
  }
}
async function openMeeting(){
  if(!_mtg){toast('No meeting is on the clock right now.','info');return;}
  if(_mtg.state!=='open'){
    toast(_mtg.state==='missed'?'That meeting is over.':'Not started yet — '+_mtg.title+' at '+_mtg.sim_time,'info');
    return;
  }
  try{
    const r=await fetch(A+'/api/meetings/'+encodeURIComponent(_mtg.id));
    if(!r.ok)return;
    const d=await r.json();
    document.getElementById('mtgTitle').textContent=d.meeting.title+' · '+d.meeting.sim_time;
    document.getElementById('mtgSub').textContent=(d.people&&d.people.manager?d.people.manager.name:'')+' · '+(d.people&&d.people.teammate?d.people.teammate.name:'')+' · you';
    document.getElementById('mtgTimer').textContent=_fmtRemaining(d.meeting.closes_in_real_sec)+' left';
    document.getElementById('mtgAsk').innerHTML='<b>The ask:</b> '+esc(d.meeting.ask||'');
    const prep=document.getElementById('mtgPrep');
    if(_isBeginner&&(d.meeting.prep||[]).length){
      prep.style.display='block';
      prep.innerHTML='A good update covers:<ul>'+d.meeting.prep.map(function(p){return '<li>'+esc(p)+'</li>'}).join('')+'</ul>';
    }else{prep.style.display='none'}
    const done=d.meeting.submitted||(d.transcript||[]).length>0;
    document.getElementById('mtgBody').innerHTML='';
    document.getElementById('mtgVerdict').textContent='';
    document.getElementById('mtgOverlay').classList.add('on');
    if(done){
      (d.transcript||[]).forEach(function(t){_mtgTurn(t.who,t.name,t.text)});
      _mtgLock('You’ve already given your update.');
    }else{
      await _mtgPlay(d.opening||[]);
      const ta=document.getElementById('mtgInput');if(ta){ta.disabled=false;ta.focus()}
    }
  }catch(e){console.warn('meeting open failed',e)}
}
// Play the scripted opening with realistic beats so it feels synchronous.
async function _mtgPlay(beats){
  const body=document.getElementById('mtgBody');
  for(const b of beats){
    const t=document.createElement('div');t.className='mtg-typing';
    t.textContent=b.name+' is speaking…';body.appendChild(t);body.scrollTop=body.scrollHeight;
    await new Promise(function(r){setTimeout(r,700+Math.min(1400,(b.text||'').length*12))});
    t.remove();_mtgTurn(b.who,b.name,b.text,b.role);
  }
}
function _mtgTurn(who,name,text,role){
  const body=document.getElementById('mtgBody');if(!body)return;
  const initials=(name||'?').split(/\s+/).map(function(x){return x[0]}).join('').slice(0,2).toUpperCase();
  const d=document.createElement('div');
  d.className='mtg-turn'+(who==='you'?' you':'');
  d.innerHTML='<div class="mtg-av">'+esc(initials)+'</div><div><div class="mtg-who">'+esc(name||'')
    +(role?' <span>'+esc(role)+'</span>':'')+'</div><div class="mtg-text">'+esc(text||'')+'</div></div>';
  body.appendChild(d);body.scrollTop=body.scrollHeight;
}
function _mtgLock(msg){
  const ta=document.getElementById('mtgInput'),s=document.getElementById('mtgSend');
  if(ta){ta.disabled=true;ta.placeholder=msg||'Closed.';ta.value=''}
  if(s)s.disabled=true;
}
async function submitMeeting(){
  if(_mtgBusy||!_mtg)return;
  const ta=document.getElementById('mtgInput');
  const txt=(ta&&ta.value||'').trim();
  if(txt.length<10){toast('Give them something to work with — a sentence or two at least.','error');return}
  _mtgBusy=true;
  const btn=document.getElementById('mtgSend');if(btn){btn.disabled=true;btn.textContent='Speaking…'}
  _mtgTurn('you','You',txt);
  if(ta){ta.value='';ta.disabled=true}
  const body=document.getElementById('mtgBody');
  const ind=document.createElement('div');ind.className='mtg-typing';ind.textContent='The room is responding…';
  body.appendChild(ind);body.scrollTop=body.scrollHeight;
  try{
    const r=await fetch(A+'/api/meetings/'+encodeURIComponent(_mtg.id)+'/submit',
      {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({summary:txt})});
    const d=await r.json();
    ind.remove();
    if(!r.ok){toast(_errMsg(d)||'Could not submit','error');if(btn){btn.disabled=false;btn.textContent='Give update'}_mtgBusy=false;return}
    for(const t of (d.turns||[])){
      await new Promise(function(x){setTimeout(x,600)});
      _mtgTurn(t.who,t.name,t.text);
    }
    const v=document.getElementById('mtgVerdict');
    const acc=d.accuracy||'vague';
    v.className='mtg-verdict '+(acc==='accurate'?'good':acc==='overstated'?'bad':'mid');
    v.textContent=(acc==='accurate'?'Accurate':acc==='overstated'?'Overstated':acc==='incomplete'?'Incomplete':'Vague')
      +' · '+(d.points>0?'+':'')+d.points+' pts'+(d.late?' (late)':'');
    _mtgLock('Update given.');
    if(btn)btn.textContent='Done';
    try{uc()}catch(e){}
    try{lt()}catch(e){}
  }catch(e){
    ind.remove();toast('Network error giving your update','error');
    if(btn){btn.disabled=false;btn.textContent='Give update'}
    if(ta)ta.disabled=false;
  }
  _mtgBusy=false;
}
function closeMeeting(){document.getElementById('mtgOverlay').classList.remove('on')}
function _startSimClockPoll(){if(_simClockTimer)return;_simClockEnded=false;_pollSimClock();_simClockTimer=setInterval(_pollSimClock,10000)}
function _stopSimClockPoll(){if(_simClockTimer){clearInterval(_simClockTimer);_simClockTimer=null}const el=document.getElementById('simClock');if(el){el.style.display='none';el.classList.remove('urgent')}}
async function advanceDay(){
  const pill=document.getElementById('dayPill');if(pill)pill.disabled=true;
  try{
    const r=await fetch(A+'/api/advance_day',{method:'POST',headers:{'Content-Type':'application/json'}});
    const d=await r.json();
    if(!r.ok){toast((d&&d.error)||'Could not advance day','error');if(pill)pill.disabled=false;return}
    const cur=Number(d&&d.current_day)||1;
    _updateDayPill(cc, cur);
    const revealed=Number(d&&d.revealed||0);
    const label=cc==='cybersecurity'?' new alerts':' new items';
    toast('Day '+cur+' begins'+(revealed?' · '+revealed+label:''),'success');
    // Refresh whichever tab is active so newly-inserted artefacts surface.
    try{if(typeof li==='function')li()}catch(e){}
    try{if(typeof lt==='function')lt()}catch(e){}
    try{if(typeof uc==='function')uc()}catch(e){}
    if(ct){try{loadTool(ct)}catch(e){}}
  }catch(e){toast('Network error advancing day','error');if(pill)pill.disabled=false}
}
function _bgTip(toolType, key, label){
  if(!_isBeginner)return label;
  const tips=_tipsByType[toolType]||{};
  const t=tips[key];if(!t)return label;
  return label+'<span class="bg-tt" tabindex="0">?<span class="bg-tt-pop">'+esc(t)+'</span></span>';
}

// Window mgmt
// Window controls: resolve the target window from a name ('outlook') OR the
// clicked dot element, so every window shares identical dot markup.
function _winEl(x){return typeof x==='string'?document.getElementById('w-'+x):(x&&x.closest?x.closest('.window'):null)}
function cw(n){const w=_winEl(n);if(w)w.classList.remove('active','win-min','win-max')}      // red — close
function mw(x){const w=_winEl(x);if(!w)return;w.classList.remove('active','win-min','win-max')} // minimize — hide to taskbar
function xw(x){const w=_winEl(x);if(!w)return;w.classList.remove('win-min');w.classList.toggle('win-max')} // green — zoom (fill)
// Double-click the title bar to zoom (standard macOS behaviour). Restore a
// rolled-up window on a single header click so it never feels stuck.
document.addEventListener('dblclick',function(e){const h=e.target.closest('.wh');if(h&&!e.target.closest('.wd')&&h.parentElement&&h.parentElement.classList.contains('window'))xw(h.parentElement)});
document.addEventListener('mousedown',function(e){const h=e.target.closest('.wh');if(h&&!e.target.closest('.wd')){const w=h.parentElement;if(w&&w.classList.contains('win-min'))w.classList.remove('win-min')}},true);
function fw(n){document.querySelectorAll('.window').forEach(w=>w.classList.remove('focused'));document.getElementById('w-'+n).classList.add('focused')}
function sd(e,id){const w=document.getElementById(id);fw(id.replace('w-',''));const r=w.getBoundingClientRect();ds={el:w,ox:e.clientX-r.left,oy:e.clientY-r.top};document.addEventListener('mousemove',od);document.addEventListener('mouseup',su)}
function od(e){if(!ds)return;const el=ds.el;const par=el.parentElement;const maxL=Math.max(0,(par?par.clientWidth:window.innerWidth)-el.offsetWidth);const maxT=Math.max(0,(par?par.clientHeight:window.innerHeight-56)-el.offsetHeight);el.style.left=Math.min(maxL,Math.max(0,e.clientX-ds.ox))+'px';el.style.top=Math.min(maxT,Math.max(0,e.clientY-ds.oy))+'px'}
function su(){ds=null;document.removeEventListener('mousemove',od);document.removeEventListener('mouseup',su)}
function ofm(){document.getElementById('fm').classList.add('on');openModalA11y('fm')}
function cfm(){document.getElementById('fm').classList.remove('on');closeModalA11y('fm')}
async function sf() {
  const date = document.getElementById('fd');
  const description = document.getElementById('fdesc');
  const issue_type = document.getElementById('ft').value;
  try {
    const result = await api.post('/api/reconciliation/flag', {
      date: date.value.trim(), description: description.value.trim(), issue_type
    });
    cfm();
    toast(result.message);
    date.value = '';
    description.value = '';
    uc();
    li();
  } catch (error) {
    toast(error.message, 'error');
  }
}
// End day
const _DIM_MAX={task_execution:25,communication:20,prioritisation:20,independence:15,pushback_judgment:10,speed_efficiency:10};
const _DIM_LABEL={task_execution:'Task Execution',communication:'Communication',prioritisation:'Prioritisation',independence:'Independence',pushback_judgment:'Pushback & Judgment',speed_efficiency:'Speed & Efficiency'};
async function ed(){const eod=document.getElementById('eod');document.getElementById('eodNum').textContent='…';document.getElementById('eodLvl').textContent='Calculating';document.getElementById('eodLvl').className='eod-level';document.getElementById('eodBd').innerHTML='';const dimEl0=document.getElementById('eodDims');if(dimEl0)dimEl0.innerHTML='';const metaEl0=document.getElementById('eodMeta');if(metaEl0)metaEl0.textContent='';const gp=document.getElementById('eodGrade');if(gp){gp.style.display='none';gp.textContent=''}document.getElementById('eodNotes').style.display='none';eod.classList.add('on');openModalA11y('eod');try{const d=await api.post('/api/simulation/review',{});const score=d.total_score||0;const lvl=d.label||(score>=85?'Excellent':score>=70?'Good':score>=50?'Satisfactory':'Needs work');const lvlCls=score>=80?'Excellent':score>=60?'Good':score>=40?'Satisfactory':'Needs';animateCount('eodNum',score,800);document.getElementById('eodLvl').textContent=lvl;document.getElementById('eodLvl').className='eod-level '+lvlCls;if(d.grade&&gp){gp.textContent=d.grade;gp.style.display='inline-flex'}document.getElementById('tbsc').textContent=score+' pts';const meta=[];if(d.experience_level)meta.push(d.experience_level+' mode');if(typeof d.time_taken_minutes==='number')meta.push(d.time_taken_minutes+' min real');if(d.sim_time_at_review)meta.push('sim '+d.sim_time_at_review);if(d.auto_ended)meta.push('auto-ended');const metaEl=document.getElementById('eodMeta');if(metaEl)metaEl.textContent=meta.join(' · ');const dims=d.dimensions||{};const br=d.breakdown||{};const dimEl=document.getElementById('eodDims');if(dimEl)dimEl.innerHTML=Object.keys(_DIM_MAX).map(k=>{const v=Math.max(0,Math.min(_DIM_MAX[k],dims[k]||0));const pct=Math.round((v/_DIM_MAX[k])*100);const desc=br[k]||'';return `<div class="eod-dim"><div class="top"><div class="name">${esc(_DIM_LABEL[k])}</div><div class="pts">${v}/${_DIM_MAX[k]}</div></div><div class="bar"><div class="fill" style="width:${pct}%"></div></div>${desc?`<div class="desc">${esc(desc)}</div>`:''}</div>`}).join('');const bd=document.getElementById('eodBd');const rows=[['Tasks','tasks_completed'],['Emails replied','emails_replied'],['Discrepancies','discrepancies_found'],['Alerts triaged','alerts_correct']];bd.innerHTML=rows.map(([l,k])=>{const v=d[k];if(v===undefined)return'';return`<div class="row"><div class="l">${l}</div><div class="v">${Array.isArray(v)?v.length:v}</div></div>`}).join('')+(d.reputation?`<div class="row"><div class="l">Conduct</div><div class="v">${esc(d.reputation.status||'good_standing').replace(/_/g,' ')}</div></div>`:'');const notes=d.manager_notes||d.notes||[];if(notes&&notes.length){document.getElementById('eodNotes').style.display='block';document.getElementById('eodNotesList').innerHTML=notes.map(n=>'<li>'+esc(n)+'</li>').join('')}// Continue-to-Day-N button (only show if not yet on Day 5)
try{const sess=await(await fetch(A+'/api/session')).json();const curDay=Number(sess&&sess.current_day)||1;const btn=document.getElementById('eodNextDayBtn');if(btn){if(curDay<5){btn.textContent='Continue to Day '+(curDay+1)+' →';btn.style.display='inline-flex';btn.disabled=false}else{btn.style.display='none'}}}catch(e){}}catch(e){document.getElementById('eodNum').textContent='—';toast('Could not load score','error')}}
async function startNextDay(){
  const btn=document.getElementById('eodNextDayBtn');if(btn){btn.disabled=true;btn.textContent='Loading…'}
  try{
    const r=await fetch(A+'/api/simulation/next-day',{method:'POST',headers:{'Content-Type':'application/json'},body:'{}'});
    const d=await r.json();
    if(!r.ok){toast((d&&d.error)||'Could not start next day','error');if(btn){btn.disabled=false;btn.textContent='Continue →'}return}
    // Close EOD modal
    try{ceod()}catch(e){}
    // Reset sim clock state so the poller picks up the new timer cleanly
    _simClockEnded=false;
    const sc=document.getElementById('simClock');if(sc)sc.classList.remove('urgent');
    try{_pollSimClock()}catch(e){}
    _updateDayPill(cc, d.current_day);
    const score=(d.eod&&d.eod.total_score)||0;
    const grade=(d.eod&&d.eod.grade)||'';
    toast('Day '+d.current_day+' begins · yesterday: '+grade+' ('+score+'/100)','success');
    // Refresh all tabs so the manager email + new pack surface
    await desk.start();
    uc();
  }catch(e){toast('Network error starting next day','error');if(btn){btn.disabled=false;btn.textContent='Continue →'}}
}
function ceod(){document.getElementById('eod').classList.remove('on');closeModalA11y('eod')}
// Back to role selection
function bh() {
  if (!confirm('Return to role selection? Your desk stays saved.')) return;
  ceod();
  showLanding();
}
function li(){ return window.desk?.refresh(); }
function lt(){ return window.desk?.refresh(); }
// Utils
function esc(s){if(s==null||s==='')return'';return String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;').replace(/'/g,'&#39;')}
async function uc(){try{const s=await(await fetch(A+'/api/score')).json();document.getElementById('tbsc').textContent=(s.total_score||0)+' pts'}catch(e){}ur()}
async function ur(){try{const r=await(await fetch(A+'/api/reputation')).json();const el=document.getElementById('tbrep');const map={good_standing:{t:'✓ Good Standing',bg:'#059669'},note_on_file:{t:'⚠ Note on File',bg:'#D97706'},manager_concern:{t:'⚠ Manager Concern',bg:'#D97706'},hr_meeting:{t:'🚩 HR Meeting',bg:'#DC2626'},final_warning:{t:'🛑 Final Warning',bg:'#7f1d1d'}};const m=map[r.status]||map.good_standing;el.textContent=m.t;el.style.background=m.bg;el.title='Conduct: '+(r.status||'good_standing')+(r.hr_warnings?' · HR warnings: '+r.hr_warnings:'')}catch(e){}}
// Auto-wrap modal content in .mod-body for proper sheet layout
window.addEventListener('DOMContentLoaded',()=>{
  document.querySelectorAll('.mod').forEach(m=>{
    if(m.querySelector(':scope > .mod-body'))return;
    const body=document.createElement('div');body.className='mod-body';
    const btns=m.querySelector(':scope > .mod-btns');
    Array.from(m.children).forEach(c=>{
      if(c.tagName==='H3'||c.classList.contains('mod-btns'))return;
      body.appendChild(c);
    });
    if(btns)m.insertBefore(body,btns);else m.appendChild(body);
  });
});
// Register modals for ESC-to-close, focus trap, ARIA, focus return
window.addEventListener('DOMContentLoaded',()=>{
  registerModal('jm',cjm);
  registerModal('ivm',civm);
  registerModal('jum',cjum);
  registerModal('hrp',closeHrPortal);
  registerModal('chk',closeChecklist);
  registerModal('fls',closeFiles);
  registerModal('att',closeAtt);
  registerModal('cip',closeCiPanel);
  registerModal('sd',csd);
  registerModal('jd',cjd);
  registerModal('cum',ccum);
  registerModal('fm',cfm);
  registerModal('eod',ceod);
  // Non-.mo overlays — register so ESC and the focus trap see the whole stack.
  registerModal('mtgOverlay',closeMeeting);
  registerModal('guideOverlay',closeGuide);
});
// Offline detection — fixed banner toggles on connection loss.
(function(){
  const bar=document.createElement('div');
  bar.id='offlineBanner';
  bar.style.cssText='position:fixed;top:0;left:0;right:0;z-index:99999;background:#dc2626;color:#fff;text-align:center;padding:8px 12px;font:600 13px/1.4 Inter,Arial,sans-serif;display:none;box-shadow:0 1px 3px rgba(0,0,0,.2)';
  bar.textContent='You are offline. Some actions may not work until you reconnect.';
  document.addEventListener('DOMContentLoaded',()=>document.body.appendChild(bar));
  const sync=()=>{ if(!document.body) return; bar.style.display=navigator.onLine?'none':'block'; };
  window.addEventListener('online',sync);
  window.addEventListener('offline',sync);
  window.addEventListener('DOMContentLoaded',sync);
})();
// Dynamic page title — reflects unread inbox count.
(function(){
  const base='FirstDesk — Your First Job, Before Your First Job';
  const obs=()=>{ const el=document.getElementById('tmc'); const n=el?parseInt(el.textContent,10)||0:0; document.title=n>0?'('+n+') Inbox — FirstDesk':base; };
  window.addEventListener('DOMContentLoaded',()=>{ const el=document.getElementById('tmc'); if(!el) return; new MutationObserver(obs).observe(el,{childList:true,characterData:true,subtree:true}); obs(); });
})();
