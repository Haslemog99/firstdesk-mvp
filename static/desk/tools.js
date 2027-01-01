const _PHY_ICONS={agent_email:'📧',slack_message:'💬',create_jira_ticket:'🎫',tool_update:'🔄',performance_note:'★'};
function _physicsToastText(ef){
  if(ef.type==='agent_email')        return 'New email: '+(ef.subject||'check inbox');
  if(ef.type==='slack_message')      return (ef.channel||'#chan')+' · '+((ef.message||'').slice(0,72));
  if(ef.type==='create_jira_ticket') return 'Ticket: '+ef.ticket_id+' — '+(ef.title||'').slice(0,48);
  if(ef.type==='tool_update')        return (ef.tool||'tool')+' updated';
  if(ef.type==='performance_note'){
    const p=ef.points||0; const sgn=p>0?'+':''; return (p?sgn+p+' pts · ':'')+(ef.note||'');
  }
  return ef.type||'event';
}
function showPhysicsToast(ef){
  let stack=document.getElementById('physicsStack');
  if(!stack){stack=document.createElement('div');stack.id='physicsStack';stack.className='physics-stack';document.body.appendChild(stack)}
  const el=document.createElement('div');
  const cls=(ef.type==='performance_note'&&(ef.points||0)<0)?'neg':(ef.type==='performance_note'&&(ef.points||0)>0)?'pos':'';
  el.className='physics-toast'+(cls?' '+cls:'');
  el.innerHTML='<span class="pt-ico">'+(_PHY_ICONS[ef.type]||'•')+'</span><span class="pt-txt"></span>';
  el.querySelector('.pt-txt').textContent=_physicsToastText(ef);
  stack.appendChild(el);
  setTimeout(()=>{el.classList.add('out');setTimeout(()=>el.remove(),260)},4200);
}
function _refreshAfterPhysics(effects){
  const has=t=>effects.some(e=>e.type===t);
  const delay=effects.length*700+400;
  if(has('agent_email')){setTimeout(()=>{try{li&&li()}catch(e){}try{uc&&uc()}catch(e){}},delay)}
  if(has('slack_message')){setTimeout(()=>{try{window.loadSlack&&window.loadSlack();if(typeof ct==='string'&&ct==='slack'&&typeof loadTool==='function')loadTool('slack')}catch(e){}},delay)}
  if(has('create_jira_ticket')){setTimeout(()=>{try{if(typeof ct==='string'&&(ct==='jira'||ct==='tickets')&&typeof loadTool==='function')loadTool(ct)}catch(e){}},delay)}
  if(has('tool_update')){setTimeout(()=>{try{if(typeof ct==='string'&&typeof loadTool==='function')loadTool(ct)}catch(e){}},delay)}
}
function setActionBtn(){const b=document.getElementById('actionBtn');if(!b)return;const map={bank:'+ Post Journal',ledger:'+ Post Journal',tb:'+ Post Journal',pnl:'',bs:'',journals:'+ Post Journal',invoices:'',siem:'',tickets:'+ Update Ticket',jira:'+ Update Ticket',campaigns:'+ Update Campaign'};const lbl=map[ct]||'';if(lbl){b.textContent=lbl;b.style.display='inline-block'}else b.style.display='none'}
function actionForTool(){if(ct==='bank'||ct==='ledger'||ct==='tb'||ct==='journals')ojm();else if(ct==='tickets'||ct==='jira')pickJira();else if(ct==='campaigns')pickCampaign()}
async function pickCampaign(){const id=prompt('Campaign ID to update (e.g. camp_001):');if(id)ocum(id.trim())}
async function pickJira(){const id=prompt('Ticket ID to update (e.g. BUG-301, INC-XXXX):');if(id)ojum(id.trim().toUpperCase())}
function ojm(){const today=new Date().toISOString().slice(0,10);document.getElementById('jdate').value=today;document.getElementById('jacc').value='';document.getElementById('jdesc').value='';document.getElementById('jdr').value='';document.getElementById('jcr').value='';document.getElementById('jref').value='';document.getElementById('jm').classList.add('on');openModalA11y('jm')}
function cjm(){document.getElementById('jm').classList.remove('on');closeModalA11y('jm')}
async function postJournal(){const body={date:document.getElementById('jdate').value.trim(),acc:document.getElementById('jacc').value.trim(),desc:document.getElementById('jdesc').value.trim(),dr:parseFloat(document.getElementById('jdr').value)||0,cr:parseFloat(document.getElementById('jcr').value)||0,ref:document.getElementById('jref').value.trim()};if(!body.date||!body.acc||!body.desc){toast('Fill date, account, description','error');return}try{const d=await api.post('/api/sage/journal',body);cjm();if(d.matched_discrepancy)toast('Entry posted — matched discrepancy '+d.matched_discrepancy,'success');else if(d.flagged)toast('Entry posted — manager flagged it','error');else toast('Entry posted','success');loadTool('ledger');li();uc()}catch(e){}}
async function oivm(id){try{const r=await fetch(A+'/api/invoices');const d=await r.json();const inv=(d.invoices||[]).find(i=>i.id===id);if(!inv){toast('Invoice not found','error');return}document.getElementById('ivmId').textContent=id;document.getElementById('ivmCtx').textContent=`${inv.client||''} · billed £${(inv.amount||0).toLocaleString()} · PO £${(inv.po_amount||0).toLocaleString()} · ${inv.notes||''}`;document.getElementById('ivmAmt').value=inv.po_amount||inv.amount||'';document.getElementById('ivmNote').value='';document.getElementById('ivm').classList.add('on');openModalA11y('ivm');window._ivId=id}catch(e){toast('Error: '+e.message,'error')}}
function civm(){document.getElementById('ivm').classList.remove('on');closeModalA11y('ivm')}
async function resolveInvoice(){const id=window._ivId;if(!id)return;const body={resolved_amount:parseFloat(document.getElementById('ivmAmt').value)||0,note:document.getElementById('ivmNote').value};try{const d=await api.post('/api/invoice/'+id+'/resolve',body);civm();if(d.correct===true)toast('Resolved correctly — manager acknowledged','success');else if(d.correct===false)toast('Manager flagged the resolution','error');else toast('Resolved','success');loadTool('invoices');li();uc()}catch(e){}}
async function ojum(id){try{const r=await fetch(A+'/api/jira');const d=await r.json();const t=(d.tickets||[]).find(x=>x.id===id);if(!t){toast('Ticket '+id+' not found','error');return}document.getElementById('jumId').textContent=id;document.getElementById('jumCtx').textContent=`${t.title||''} · ${t.priority||''} · current: ${t.status||'open'}${t.source_alert?' · source: '+t.source_alert:''}`;if (t.handover) document.getElementById('jumCtx').textContent += ' · Handover: ' + t.handover;document.getElementById('jumStatus').value='';document.getElementById('jumRes').value='';document.getElementById('jumComment').value='';document.getElementById('jum').classList.add('on');openModalA11y('jum');window._jumId=id}catch(e){toast('Error: '+e.message,'error')}}
function cjum(){document.getElementById('jum').classList.remove('on');closeModalA11y('jum')}
async function ocum(id){try{const r=await fetch(A+'/api/campaigns');const d=await r.json();const c=(d.campaigns||[]).find(x=>x.id===id);if(!c){toast('Campaign '+id+' not found','error');return}document.getElementById('cumId').textContent=id;document.getElementById('cumCtx').textContent=`${c.name||''} · ${c.platform||''} · status: ${c.status||''} · current colour: ${c.brand_colour||'—'} · tone: ${c.tone||'—'}`;document.getElementById('cumContent').value=c.content||'';document.getElementById('cumColour').value=c.brand_colour||'';document.getElementById('cumTone').value=c.tone||'';document.getElementById('cumStatus').value='';document.getElementById('cum').classList.add('on');openModalA11y('cum');window._cumId=id}catch(e){toast('Error: '+e.message,'error')}}
function ccum(){document.getElementById('cum').classList.remove('on');closeModalA11y('cum')}
async function updateCampaign(){const id=window._cumId;if(!id)return;const body={content:document.getElementById('cumContent').value||null,brand_colour:document.getElementById('cumColour').value||null,tone:document.getElementById('cumTone').value||null,status:document.getElementById('cumStatus').value||null};try{const d=await api.post('/api/campaign/'+id+'/update',body);ccum();if(d.flagged)toast('Manager flagged the update','error');else toast('Campaign '+id+' updated','success');loadTool('campaigns');li();uc()}catch(e){}}
async function updateTicket(){const id=window._jumId;if(!id)return;const body={status:document.getElementById('jumStatus').value||null,resolution:document.getElementById('jumRes').value||null,comment:document.getElementById('jumComment').value||null};try{const d=await api.post('/api/jira/'+id+'/update',body);cjum();if(d.flagged)toast('Manager flagged the update','error');else toast('Ticket '+id+' updated','success');loadTool(ct==='jira'?'jira':'tickets');li();uc()}catch(e){}}
function closeHrPortal(){document.getElementById('hrp').classList.remove('on');closeModalA11y('hrp')}
async function openHrPortal(){
  const m=document.getElementById('hrp');if(!m)return;
  m.classList.add('on');openModalA11y('hrp');
  const done=document.getElementById('hrpDone');
  try{
    const d=await api.get('/api/hr/onboarding',{silent:true});
    if(d&&d.submitted){if(done)done.style.display='block'}
    else if(done)done.style.display='none';
  }catch(e){if(done)done.style.display='none'}
}
async function submitHrPortal(){
  const sort=document.getElementById('hrpSort').value.trim();
  const acct=document.getElementById('hrpAcct').value.trim();
  const name=document.getElementById('hrpEmerName').value.trim();
  const phone=document.getElementById('hrpEmerPhone').value.trim();
  const rtw=!!(document.getElementById('hrpRtw')||{}).checked;
  if(!sort||!acct||!name||!phone){toast('Fill every field','error');return}
  if(!rtw){toast('Confirm right to work','error');return}
  try{
    await api.post('/api/hr/onboarding',{sort_code:sort,account_number:acct,emergency_name:name,emergency_phone:phone,right_to_work:true});
    closeHrPortal();
    toast('HR checklist submitted to ' + desk.name('hr'), 'success');
    try{li()}catch(e){}
    try{if(window.loadSlack)window.loadSlack()}catch(e){}
  }catch(e){}
}
let _chkKind='training';
function closeChecklist(){document.getElementById('chk').classList.remove('on');closeModalA11y('chk')}
async function openChecklist(kind){
  _chkKind=kind||'training';
  const m=document.getElementById('chk');if(!m)return;
  m.classList.add('on');openModalA11y('chk');
  document.getElementById('chkTitle').textContent=_chkKind==='it_setup'?'IT setup':'Training';
  document.getElementById('chkSub').textContent=_chkKind==='it_setup'?'Simulation only — confirm each setup step. This is the evidence your manager can see.':'Simulation only — mark each required module. This is the evidence your manager can see.';
  const done=document.getElementById('chkDone');
  const box=document.getElementById('chkItems');
  box.innerHTML='Loading…';
  try{
    const d=await api.get('/api/checklist/'+_chkKind,{silent:true});
    if(done)done.style.display=d&&d.submitted?'block':'none';
    const items=d.items||[];
    const already=new Set(d.completed_ids||[]);
    if(!items.length){box.innerHTML='<p style="font-size:13px;color:#605e5c">No required items for this role.</p>';return}
    box.innerHTML=items.map(it=>'<label style="display:flex;align-items:flex-start;gap:8px;font-weight:400;margin:8px 0"><input type="checkbox" class="chkItem" data-id="'+esc(it.id)+'" '+(already.has(it.id)||d.submitted?'checked':'')+' style="margin-top:3px"><span>'+esc(it.title)+'</span></label>').join('');
  }catch(e){box.innerHTML='<p style="color:#a4262c">Could not load checklist.</p>'}
}
async function submitChecklist(){
  const ids=Array.from(document.querySelectorAll('#chkItems .chkItem:checked')).map(el=>el.getAttribute('data-id')).filter(Boolean);
  try{
    await api.post('/api/checklist/'+_chkKind,{completed_ids:ids});
    closeChecklist();
    toast((_chkKind==='it_setup'?'IT setup':'Training')+' submitted','success');
    try{if(window.loadSlack)window.loadSlack()}catch(e){}
  }catch(e){}
}
function closeFiles(){document.getElementById('fls').classList.remove('on');closeModalA11y('fls')}
async function openFiles(){
  const m=document.getElementById('fls');if(!m)return;
  m.classList.add('on');openModalA11y('fls');
  try{
    const d=await api.get('/api/files',{silent:true});
    document.getElementById('flsFolder').value=d.default_folder||'';
    document.getElementById('flsName').value=d.default_filename||'note.md';
    const saves=d.saves||[];
    document.getElementById('flsDone').textContent=saves.length?('Saved: '+saves.map(s=>s.folder+'/'+s.filename).join(', ')):'';
  }catch(e){}
}
async function submitFiles(){
  const folder=document.getElementById('flsFolder').value.trim();
  const filename=document.getElementById('flsName').value.trim();
  if(!folder||!filename){toast('Folder and filename required','error');return}
  try{
    await api.post('/api/files',{folder:folder,filename:filename});
    closeFiles();
    toast('Saved '+filename+' to '+folder,'success');
  }catch(e){}
}
function closeAtt(){document.getElementById('att').classList.remove('on');closeModalA11y('att')}
function _attHtml(e){
  const atts=e&&e.attachments||[];
  if(!atts.length)return '';
  return '<div style="margin-top:14px;padding-top:12px;border-top:1px solid #edebe9">'+atts.map(function(a,i){
    return '<button type="button" class="ss" style="margin:0 8px 8px 0" data-click="openAtt" data-arg="'+i+'">📎 '+esc(a.title||'Attachment')+'</button>';
  }).join('')+'</div>';
}
async function openAtt(i){
  const a=(ce&&ce.attachments||[])[i];if(!a)return;
  document.getElementById('attTitle').textContent=a.title||'Attachment';
  document.getElementById('attBody').textContent=a.body||'';
  document.getElementById('att').classList.add('on');openModalA11y('att');
  if(a.id){try{await api.post('/api/attachments/'+encodeURIComponent(a.id)+'/view',{},{silent:true})}catch(e){}}
}
function closeCiPanel(){document.getElementById('cip').classList.remove('on');closeModalA11y('cip')}
async function openCiPanel(){
  if (window.desk?.space?.role_desk && cc === 'developer') return desk.open('ci');
  const m=document.getElementById('cip');if(!m)return;
  m.classList.add('on');openModalA11y('cip');
  try{
    const d=await api.get('/api/ci',{silent:true});
    document.getElementById('ciTitle').textContent=(d.title||'CI')+' · #'+(d.run||'');
    document.getElementById('ciSum').textContent=d.summary||'';
    const runs=d.runs||[];
    document.getElementById('ciRuns').innerHTML='<table style="width:100%;font-size:12px;border-collapse:collapse">'+(runs.map(r=>'<tr><td style="padding:4px 0">#'+esc(r.id)+'</td><td style="padding:4px 0;color:'+(r.result==='fail'?'#a4262c':'#0e7a0d')+'">'+esc(r.result||'')+'</td><td style="padding:4px 0;color:#605e5c">'+esc(r.note||'')+'</td></tr>').join(''))+'</table>';
  }catch(e){}
}
// Open the legacy #w-tool window (always show, no toggle), switch to a tab,
// and load its data. Used by the desktop icons so SIEM / Jira / Sheets etc.
// always show their own tab instead of just toggling the same window.
function openToolTab(tab){
  if (window.desk?.space?.role_desk && cc === 'developer') return desk.open('board');
  if (window.desk?.space?.role_desk && cc === 'accountant') {
    const views = {bank: 'bank', invoices: 'sales', journals: 'ledger', tb: 'reports', bs: 'reports', pnl: 'reports'};
    return desk.open(views[tab] || 'ledger');
  }
  const w=document.getElementById('w-tool');
  if(!w.classList.contains('active')){w.classList.add('active','win-max');fw('tool')}
  // Highlight the matching tab inside #toolTabs
  const tabs=document.querySelectorAll('#toolTabs .tp-tab');
  tabs.forEach(el=>{el.classList.toggle('on',el.dataset.arg === tab)});
  return loadTool(tab);
}
const _SAGE_TYPES=['bank','ledger','tb','pnl','bs','journals','invoices'];
const _SAGE_LABELS={bank:'Bank Statement',ledger:'General Ledger',tb:'Trial Balance',pnl:'Profit & Loss',bs:'Balance Sheet',journals:'Journal Entries',invoices:'Accounts Receivable'};
function _applySageMode(type){const tp=document.querySelector('#w-tool .tp');if(!tp)return;const isAcc=cc==='accountant'&&_SAGE_TYPES.indexOf(type)!==-1;if(!isAcc){tp.classList.remove('sage-mode');const rb=tp.querySelector('.sage-ribbon');if(rb)rb.remove();const fb=tp.querySelector('.sage-fbar');if(fb)fb.remove();const sb=tp.querySelector('.sage-statusbar');if(sb)sb.remove();return}tp.classList.add('sage-mode');let rb=tp.querySelector('.sage-ribbon');const tabs=_SAGE_TYPES.map(t=>'<div role="button" tabindex="0" class="sg-tab '+(t===type?'on':'')+'" data-click="loadTool" data-arg="'+esc(t)+'">'+esc(_SAGE_LABELS[t])+'</div>').join('');const now=new Date();const period=now.toLocaleString('en-GB',{month:'short',year:'numeric'});const ribbonHTML='<div class="sg-logo">Tallyline Accounts</div><div class="sg-tabs">'+tabs+'</div><div class="sg-spacer"></div><div class="sg-meta">Company: Apex Financial · '+esc(period)+'</div>';if(!rb){rb=document.createElement('div');rb.className='sage-ribbon';tp.insertBefore(rb,tp.firstChild)}rb.innerHTML=ribbonHTML;let fb=tp.querySelector('.sage-fbar');const fbarHTML='<span class="nb" id="sgCell">A1</span><span class="fx">ƒx</span><div class="fxin" id="sgFxin">—</div>';if(!fb){fb=document.createElement('div');fb.className='sage-fbar';const body=tp.querySelector('.tp-body');if(body)tp.insertBefore(fb,body);else tp.appendChild(fb)}fb.innerHTML=fbarHTML;let sb=tp.querySelector('.sage-statusbar');const sbarHTML='<span>Ready</span><span>Sheet: '+esc(_SAGE_LABELS[type])+'</span><div class="sp"></div><span>Average: —</span><span>Count: <span id="sgCount">0</span></span><span>Sum: <span id="sgSum">£0.00</span></span><div class="zm"><span class="zb" title="Zoom out">−</span><span>100%</span><span class="zb" title="Zoom in">+</span></div>';if(!sb){sb=document.createElement('div');sb.className='sage-statusbar';tp.appendChild(sb)}sb.innerHTML=sbarHTML;setTimeout(_sageWireCells,40);const tbl=document.getElementById('toolTable');if(tbl&&!tbl._sageObs){const mo=new MutationObserver(()=>setTimeout(_sageWireCells,10));mo.observe(tbl,{childList:true,subtree:true});tbl._sageObs=mo}}
function _colLetter(i){let s='';i+=1;while(i>0){const r=(i-1)%26;s=String.fromCharCode(65+r)+s;i=Math.floor((i-1)/26)}return s}
function _sageWireCells(){const tbl=document.getElementById('toolTable');if(!tbl)return;const cellEl=document.getElementById('sgCell');const fxEl=document.getElementById('sgFxin');const cntEl=document.getElementById('sgCount');const sumEl=document.getElementById('sgSum');tbl.querySelectorAll('tbody td').forEach((td,k)=>{td.onclick=function(){tbl.querySelectorAll('td.sel').forEach(s=>s.classList.remove('sel'));td.classList.add('sel');const tr=td.parentElement;const cells=Array.from(tr.children);const colIdx=cells.indexOf(td);const rows=Array.from(tbl.querySelectorAll('tbody tr'));const rowIdx=rows.indexOf(tr);const isRn=td.classList.contains('rn');const col=isRn?'#':_colLetter(Math.max(0,colIdx-(cells[0]&&cells[0].classList.contains('rn')?1:0)));if(cellEl)cellEl.textContent=col+(rowIdx+1);if(fxEl){let v=td.textContent.trim();if(td.classList.contains('am')&&/^[£$€]/.test(v))v='=VALUE("'+v+'")';fxEl.textContent=v||'(empty)'}const sels=tbl.querySelectorAll('td.am.sel,td.sel.am');if(cntEl)cntEl.textContent=String(sels.length||1);if(sumEl){let s=0;sels.forEach(s2=>{const n=parseFloat((s2.textContent||'').replace(/[^0-9.\-]/g,''));if(!isNaN(n))s+=n});if(td.classList.contains('am')&&!sels.length){const n=parseFloat((td.textContent||'').replace(/[^0-9.\-]/g,''));if(!isNaN(n))s=n}sumEl.textContent='£'+s.toLocaleString('en-GB',{minimumFractionDigits:2,maximumFractionDigits:2})}}})}
async function loadTool(type){if(window._lastTool&&window._lastTool!==type){try{fetch(A+'/api/track',{method:'POST',headers:{'Content-Type':'application/json',Authorization:'Bearer '+(localStorage.getItem(TKEY)||'')},body:JSON.stringify({kind:'tool_switch',ref:type})}).catch(()=>{})}catch(e){}}window._lastTool=type;ct=type;document.querySelectorAll('.tp-tab').forEach(t=>t.classList.remove('on'));if(typeof event!=='undefined'&&event&&event.target&&event.target.classList&&event.target.classList.contains('tp-tab'))event.target.classList.add('on');else{document.querySelectorAll('#toolTabs .tp-tab').forEach(el=>{if(el.dataset.arg === type)el.classList.add('on')})}setActionBtn();
// If switching away from SIEM, restore the standard table layout
if(type!=='siem'&&type!=='edr'){if(!document.getElementById('toolTable') || document.getElementById('siemSummary')){const _body=document.querySelector('#w-tool .tp-body');if(_body)_body.innerHTML='<table class="tp-tbl" id="toolTable"></table>'}const _tp=document.querySelector('#w-tool .tp');if(_tp)_tp.classList.remove('siem-dark');}
_applySageMode(type);
const tbl=document.getElementById('toolTable');
if(type==='bank'){const r=await fetch(A+'/api/spreadsheet');const d=await r.json();if(!d.bank_statement)return;tbl.innerHTML='<thead><tr><th>#</th><th>Date</th><th>Description</th><th>Debit</th><th>Credit</th><th>Balance</th></tr></thead><tbody>'+d.bank_statement.map((r,i)=>'<tr><td class="rn">'+(i+1)+'</td><td>'+esc(r.date)+'</td><td>'+esc(r.desc)+'</td><td class="am">'+(r.dr?'£'+Number(r.dr).toLocaleString('en-GB',{minimumFractionDigits:2}):'')+'</td><td class="am">'+(r.cr?'£'+Number(r.cr).toLocaleString('en-GB',{minimumFractionDigits:2}):'')+'</td><td class="am">£'+Number(r.bal).toLocaleString('en-GB',{minimumFractionDigits:2})+'</td></tr>').join('')+'</tbody>'}
else if(type==='ledger'){const r=await fetch(A+'/api/spreadsheet');const d=await r.json();if(!d.general_ledger)return;tbl.innerHTML='<thead><tr><th>#</th><th>Date</th><th>Acc</th><th>Description</th><th>Debit</th><th>Credit</th><th>Ref</th></tr></thead><tbody>'+d.general_ledger.map((r,i)=>'<tr><td class="rn">'+(i+1)+'</td><td>'+esc(r.date)+'</td><td>'+esc(r.acc)+'</td><td>'+esc(r.desc)+'</td><td class="am">'+(r.dr?'£'+Number(r.dr).toLocaleString('en-GB',{minimumFractionDigits:2}):'')+'</td><td class="am">'+(r.cr?'£'+Number(r.cr).toLocaleString('en-GB',{minimumFractionDigits:2}):'')+'</td><td>'+esc(r.ref)+'</td></tr>').join('')+'</tbody>'}
else if(type==='tb'){const r=await fetch(A+'/api/spreadsheet');const d=await r.json();const tb=d.trial_balance||[];const period=d.period||'';let dT=0,cT=0;tb.forEach(r=>{dT+=Number(r.dr||0);cT+=Number(r.cr||0)});const fmt=v=>v?'£'+Number(v).toLocaleString('en-GB',{minimumFractionDigits:2}):'';tbl.innerHTML='<thead><tr><th colspan="4" style="background:#f3f4f6;text-align:left;font-weight:600;padding:10px">Trial Balance — '+esc(period)+'</th></tr><tr><th>Code</th><th>Account</th><th>Debit</th><th>Credit</th></tr></thead><tbody>'+tb.map(r=>'<tr><td class="mono">'+esc(r.acc||'')+'</td><td>'+esc(r.name||'')+'</td><td class="am">'+fmt(r.dr)+'</td><td class="am">'+fmt(r.cr)+'</td></tr>').join('')+'<tr style="font-weight:700;background:#f9fafb;border-top:2px solid #111"><td></td><td>TOTAL</td><td class="am">'+fmt(dT)+'</td><td class="am">'+fmt(cT)+'</td></tr>'+(Math.abs(dT-cT)<0.01?'<tr><td colspan="4" style="text-align:right;color:#059669;font-size:11px;padding:6px">✓ Trial balance balances</td></tr>':'<tr><td colspan="4" style="text-align:right;color:#dc2626;font-size:11px;padding:6px">⚠ Imbalance: '+fmt(Math.abs(dT-cT))+'</td></tr>')+'</tbody>'}
else if(type==='pnl'){const r=await fetch(A+'/api/spreadsheet');const d=await r.json();const p=d.pnl||{};const fmt=v=>'£'+Number(v||0).toLocaleString('en-GB',{minimumFractionDigits:2});const rev=p.revenue||[];const exp=p.expenses||[];tbl.innerHTML='<thead><tr><th colspan="3" style="background:#f3f4f6;text-align:left;font-weight:600;padding:10px">Profit &amp; Loss — '+esc(p.period||d.period||'')+'</th></tr></thead><tbody>'+'<tr style="background:#eef2ff;font-weight:600"><td>REVENUE</td><td></td><td class="am"></td></tr>'+rev.map(l=>'<tr><td class="mono" style="padding-left:20px">'+esc(l.acc||'')+'</td><td>'+esc(l.name||'')+'</td><td class="am">'+fmt(l.amount)+'</td></tr>').join('')+'<tr style="border-top:1px solid #d1d5db;font-weight:600"><td colspan="2">Total Revenue</td><td class="am">'+fmt(p.revenue_total||0)+'</td></tr>'+'<tr style="background:#fef3c7;font-weight:600"><td>EXPENSES</td><td></td><td class="am"></td></tr>'+exp.map(l=>'<tr><td class="mono" style="padding-left:20px">'+esc(l.acc||'')+'</td><td>'+esc(l.name||'')+'</td><td class="am">('+fmt(l.amount)+')</td></tr>').join('')+'<tr style="border-top:1px solid #d1d5db;font-weight:600"><td colspan="2">Total Expenses</td><td class="am">('+fmt(p.expenses_total||0)+')</td></tr>'+'<tr style="border-top:2px solid #111;font-weight:700;background:#ecfdf5"><td colspan="2">NET PROFIT</td><td class="am">'+fmt(p.net_profit||0)+'</td></tr></tbody>'}
else if(type==='bs'){const r=await fetch(A+'/api/spreadsheet');const d=await r.json();const b=d.balance_sheet||{};const fmt=v=>'£'+Number(v||0).toLocaleString('en-GB',{minimumFractionDigits:2});const A_=b.assets||{};const L_=b.liabilities||{};const E_=b.equity||{};const aT=A_.total||0,lT=L_.total||0,eT=E_.total||0;const line=l=>'<tr><td class="mono" style="padding-left:20px">'+esc(l.acc||'')+'</td><td>'+esc(l.name||'')+'</td><td class="am">'+fmt(l.amount)+'</td></tr>';let html='<thead><tr><th colspan="3" style="background:#f3f4f6;text-align:left;font-weight:600;padding:10px">Balance Sheet — as of '+esc(b.as_of||d.period||'')+'</th></tr></thead><tbody>';html+='<tr style="background:#dbeafe;font-weight:600"><td colspan="3">ASSETS</td></tr>';if((A_.current||[]).length){html+='<tr style="background:#eff6ff"><td colspan="3" style="padding-left:10px;font-style:italic">Current Assets</td></tr>'+A_.current.map(line).join('')+'<tr style="font-weight:600"><td colspan="2" style="padding-left:10px">Current Total</td><td class="am">'+fmt(A_.current_total||0)+'</td></tr>'}if((A_.fixed||[]).length){html+='<tr style="background:#eff6ff"><td colspan="3" style="padding-left:10px;font-style:italic">Fixed Assets</td></tr>'+A_.fixed.map(line).join('')+'<tr style="font-weight:600"><td colspan="2" style="padding-left:10px">Fixed Total</td><td class="am">'+fmt(A_.fixed_total||0)+'</td></tr>'}html+='<tr style="border-top:1px solid #d1d5db;font-weight:700"><td colspan="2">TOTAL ASSETS</td><td class="am">'+fmt(aT)+'</td></tr>';html+='<tr style="background:#fee2e2;font-weight:600"><td colspan="3">LIABILITIES</td></tr>';if((L_.current||[]).length){html+='<tr style="background:#fef2f2"><td colspan="3" style="padding-left:10px;font-style:italic">Current Liabilities</td></tr>'+L_.current.map(line).join('')+'<tr style="font-weight:600"><td colspan="2" style="padding-left:10px">Current Total</td><td class="am">'+fmt(L_.current_total||0)+'</td></tr>'}if((L_.long_term||[]).length){html+='<tr style="background:#fef2f2"><td colspan="3" style="padding-left:10px;font-style:italic">Long-term Liabilities</td></tr>'+L_.long_term.map(line).join('')+'<tr style="font-weight:600"><td colspan="2" style="padding-left:10px">Long-term Total</td><td class="am">'+fmt(L_.long_term_total||0)+'</td></tr>'}html+='<tr style="border-top:1px solid #d1d5db;font-weight:700"><td colspan="2">TOTAL LIABILITIES</td><td class="am">'+fmt(lT)+'</td></tr>';html+='<tr style="background:#dcfce7;font-weight:600"><td colspan="3">EQUITY</td></tr>'+(E_.items||[]).map(line).join('')+'<tr style="border-top:1px solid #d1d5db;font-weight:700"><td colspan="2">TOTAL EQUITY</td><td class="am">'+fmt(eT)+'</td></tr>';html+='<tr style="border-top:2px solid #111;font-weight:700;background:#f9fafb"><td colspan="2">Liabilities + Equity</td><td class="am">'+fmt(b.total_liabilities_equity||(lT+eT))+'</td></tr>';html+=(Math.abs(aT-(lT+eT))<0.01?'<tr><td colspan="3" style="text-align:right;color:#059669;font-size:11px;padding:6px">✓ Balance sheet balances</td></tr>':'<tr><td colspan="3" style="text-align:right;color:#dc2626;font-size:11px;padding:6px">⚠ Out of balance by '+fmt(Math.abs(aT-(lT+eT)))+'</td></tr>');html+='</tbody>';tbl.innerHTML=html}
else if(type==='journals'){const r=await fetch(A+'/api/spreadsheet');const d=await r.json();const js=d.journal_entries||[];const fmt=v=>v?'£'+Number(v).toLocaleString('en-GB',{minimumFractionDigits:2}):'';if(!js.length){tbl.innerHTML='<thead><tr><th>Journal Entries</th></tr></thead><tbody><tr><td style="text-align:center;color:#999;padding:20px">No journal entries.</td></tr></tbody>';return}let html='<thead><tr><th>Journal</th><th>Date</th><th>Account</th><th>Narrative</th><th>Debit</th><th>Credit</th><th>Status</th></tr></thead><tbody>';js.forEach(j=>{const lines=j.lines||[];const flagged=j.status==='flagged';lines.forEach((ln,idx)=>{html+='<tr'+(idx===0?' style="border-top:2px solid #d1d5db"':'')+(flagged?' style="background:#fef9c3"':'')+'>'+'<td class="mono">'+(idx===0?'<b>'+esc(j.id||'')+'</b>'+(j.ref?'<div style="font-size:9.5px;color:#71717a">'+esc(j.ref)+'</div>':''):'')+'</td>'+'<td>'+(idx===0?esc(j.date||''):'')+'</td>'+'<td class="mono">'+esc(ln.acc||'')+(ln.name?' <span style="color:#71717a">'+esc(ln.name)+'</span>':'')+'</td>'+'<td>'+(idx===0?esc(j.narrative||j.narration||'')+(j.note?'<div style="font-size:10px;color:#b45309;font-style:italic">⚠ '+esc(j.note)+'</div>':''):'')+'</td>'+'<td class="am">'+fmt(ln.dr||0)+'</td>'+'<td class="am">'+fmt(ln.cr||0)+'</td>'+'<td>'+(idx===0?(flagged?'<span class="sev HIGH" style="font-size:9.5px">FLAGGED</span>':esc(j.status||'posted')):'')+'</td>'+'</tr>'})});html+='</tbody>';tbl.innerHTML=html}
else if(type==='invoices'){const r=await fetch(A+'/api/invoices');const d=await r.json();tbl.innerHTML='<thead><tr><th>Invoice</th><th>Client</th><th>Amount</th><th>PO</th><th>PO Amt</th><th>Status</th><th></th></tr></thead><tbody>'+d.invoices.map(i=>'<tr'+(i.status==='queried'?' style="background:#fff3cd"':'')+'><td>'+esc(i.id)+'</td><td>'+esc(i.client)+'</td><td class="am">£'+Number(i.amount).toLocaleString('en-GB',{minimumFractionDigits:2})+'</td><td>'+esc(i.po||'')+'</td><td class="am">'+(i.po_amount?'£'+Number(i.po_amount).toLocaleString('en-GB',{minimumFractionDigits:2}):'')+'</td><td>'+(i.status==='queried'?'⚠️ QUERIED':esc(i.status))+'</td><td>'+(i.status==='queried'?'<button data-click="oivm" data-arg="'+esc(i.id)+'" style="background:#0078d4;color:#fff;border:0;padding:3px 8px;border-radius:3px;font-size:10px;cursor:pointer">Resolve</button>':'')+'</td></tr>').join('')+'</tbody>'}
else if (type === 'siem' || type === 'edr') {
  const generation = desk.generation;
  const panel = document.querySelector('#w-tool .tp-body');
  panel.innerHTML = skeletonRows(5);
  try {
    const [queue, endpoints] = await Promise.all([api.get('/api/siem'), type === 'edr' && api.get('/api/edr')]);
    if (ct !== type || generation !== desk.generation) return;
    _siemAlerts = queue.alerts;
    if (type === 'siem') renderSiem(queue.alerts);
    else renderEdr(endpoints.hosts);
  } catch (error) {
    if (ct === type && generation === desk.generation) panel.textContent = error.message;
  }
  return;
}
else if (type === 'tickets') {
  const generation = desk.generation;
  const {tickets} = await api.get('/api/jira');
  if (generation !== desk.generation || ct !== type) return;
  _jiraTickets = tickets;
  const rows = tickets.map(ticket => {
    const id = esc(ticket.id);
    return '<tr><td><button data-click="ojd" data-arg="' + id + '">' + id + '</button></td>' +
      '<td><span class="sev ' + esc(ticket.priority || 'MEDIUM') + '">' + esc(ticket.priority || '') + '</span></td>' +
      '<td>' + esc(ticket.title) + '</td><td>' + esc(ticket.assignee || 'Unassigned') + '</td>' +
      '<td>' + esc(ticket.status.replaceAll('_', ' ')) + '</td><td>' + esc(ticket.source_alert || '—') + '</td>' +
      '<td><button data-click="ojum" data-arg="' + id + '">Update</button></td></tr>';
  });
  tbl.innerHTML = '<thead><tr><th>Incident</th><th>Priority</th><th>Title</th><th>Assignee</th>' +
    '<th>Status</th><th>Source alert</th><th>Action</th></tr></thead><tbody>' +
    (rows.join('') || '<tr><td colspan="7">Escalating a signal opens an incident for Tier 2.</td></tr>') + '</tbody>';
}
else if(type==='jira'){const r=await fetch(A+'/api/jira');const d=await r.json();_jiraTickets=d.tickets||[];renderJira(_jiraTickets)}
else if(type==='campaigns'){const r=await fetch(A+'/api/campaigns');const d=await r.json();_campaigns=d.campaigns||[];renderCampaigns(_campaigns)}
else if(type==='abtests'){const r=await fetch(A+'/api/campaigns');const d=await r.json();_campaigns=d.campaigns||[];renderAbTests(_campaigns)}
else if(type==='calendar'){const r=await fetch(A+'/api/calendar');const d=await r.json();renderCalendar(d.items||[])}}
// ── SIEM dashboard ─────────────────────────────────────────────────
let _siemAlerts=[];
function _siemSlaInfo(a){
  const hrs=Number(a.sla_hours||4);
  const ts=a.timestamp?new Date(a.timestamp).getTime():null;
  if(!ts){return{label:'—',cls:'ok'}}
  const due=ts+hrs*3600*1000;
  // SLA runs on the SIM clock, not wall-clock: "now" is the current sim
  // time (HH:MM from /api/sim_clock) placed on the sim-day's fictional
  // date (day N = 2026-02-(17+N)). Comparing authored Feb-2026 timestamps
  // against real Date.now() showed every alert as BREACHED by months.
  const simHM=window._simNow||'12:00';
  const dayDate=window._curDay?('2026-02-'+String(17+Number(window._curDay)).padStart(2,'0')):(a.timestamp||'').slice(0,10);
  const now=Date.parse(dayDate+'T'+simHM+':00Z')||Date.now();
  const remMs=due-now;
  if(remMs<=0){const over=Math.round(-remMs/60000);return{label:'BREACHED -'+over+'m',cls:'breached'}}
  const remMin=Math.round(remMs/60000);
  const ratio=remMs/(hrs*3600*1000);
  let cls='ok';if(ratio<0.15)cls='crit';else if(ratio<0.4)cls='warn';
  const h=Math.floor(remMin/60),m=remMin%60;
  return{label:(h?h+'h ':'')+m+'m left',cls};
}
function _siemSummaryHTML(alerts){
  const count={CRITICAL:0,HIGH:0,MEDIUM:0,LOW:0,RESOLVED:0};
  let breaching=0;
  alerts.forEach(a=>{const s=(a.severity||'').toUpperCase();
    if((a.status||'open')!=='open'){count.RESOLVED++;return}
    if(count[s]!=null)count[s]++;
    const sla=_siemSlaInfo(a);
    if(sla.cls==='crit'||sla.cls==='breached')breaching++;
  });
  const slaTxt=breaching?('⚠ '+breaching+' alert'+(breaching>1?'s':'')+' near/breaching SLA'):'✓ All within SLA';
  const slaCls=breaching?'':'ok';
  return '<div class="sev-count critical">CRIT <span class="n">'+count.CRITICAL+'</span></div>'
    +'<div class="sev-count high">HIGH <span class="n">'+count.HIGH+'</span></div>'
    +'<div class="sev-count medium">MED <span class="n">'+count.MEDIUM+'</span></div>'
    +'<div class="sev-count low">LOW <span class="n">'+count.LOW+'</span></div>'
    +'<div class="sev-count resolved">RES <span class="n">'+count.RESOLVED+'</span></div>'
    +'<span class="sla-warning '+slaCls+'">'+slaTxt+'</span>';
}
function _fmtTime(ts){if(!ts)return '—';try{const d=new Date(ts);return d.toISOString().slice(11,16)+' UTC'}catch(e){return esc(ts)}}
function _siemSparkline(alerts){
  // 24 hourly buckets ending at the most-recent alert (or now). Colour-graded
  // by relative intensity. Inline SVG — no Chart.js dependency.
  const stamps=alerts.map(a=>a.timestamp?new Date(a.timestamp).getTime():0).filter(t=>t>0);
  if(!stamps.length)return '<div class="siem-spark-wrap"><span class="siem-spark-lbl">24h volume<b>—</b></span></div>';
  const end=Math.max.apply(null,stamps);
  const start=end-24*3600*1000;
  const bins=new Array(24).fill(0);
  alerts.forEach(a=>{
    if(!a.timestamp)return;
    const t=new Date(a.timestamp).getTime();
    if(t<start||t>end+1)return;
    const idx=Math.max(0,Math.min(23,Math.floor((t-start)/(3600*1000))));
    bins[idx]++;
  });
  const max=Math.max.apply(null,bins)||1;
  const W=130,H=30,GAP=1.2,BW=(W-GAP*23)/24;
  let svg='<svg class="siem-spark" viewBox="0 0 '+W+' '+H+'" preserveAspectRatio="none" aria-label="Alert volume — last 24 hours">';
  bins.forEach((v,i)=>{
    const bh=v?Math.max(2,Math.round((v/max)*(H-2))):2;
    const x=(i*(BW+GAP)).toFixed(2);
    const y=(H-bh).toFixed(0);
    const colour=v===0?'#475569':(v>=max*0.66?'#ef4444':(v>=max*0.33?'#f59e0b':'#22c55e'));
    const opacity=v===0?0.35:0.9;
    svg+='<rect x="'+x+'" y="'+y+'" width="'+BW.toFixed(2)+'" height="'+bh+'" fill="'+colour+'" opacity="'+opacity+'" rx="0.6"></rect>';
  });
  svg+='</svg>';
  const total=alerts.length;
  return '<div class="siem-spark-wrap" title="Alert volume — last 24 hours">'+svg+'<span class="siem-spark-lbl">24h volume<b>'+total+' alert'+(total===1?'':'s')+'</b></span></div>';
}
const _SEV_RANK={CRITICAL:0,HIGH:1,MEDIUM:2,LOW:3};
window._siemSort=window._siemSort||{key:'sev',dir:1}; // null=server order | {key:'sev'|'time',dir:1|-1}
function _siemSortBy(key){
  const s=window._siemSort;
  window._siemSort=(s&&s.key===key)?(s.dir===1?{key,dir:-1}:null):{key,dir:1};
  renderSiem(_siemAlerts);
}
function renderSiem(alerts){
  _siemAlerts=alerts.slice();
  const body=document.querySelector('#w-tool .tp-body');
  if(!body)return;
  const tp=document.querySelector('#w-tool .tp');
  if(tp)tp.classList.add('siem-dark');
  let view=alerts.slice();
  const srt=window._siemSort;
  if(srt&&srt.key==='sev')view.sort((a,b)=>srt.dir*((_SEV_RANK[(a.severity||'LOW').toUpperCase()]??9)-(_SEV_RANK[(b.severity||'LOW').toUpperCase()]??9)));
  if(srt&&srt.key==='time')view.sort((a,b)=>srt.dir*String(b.timestamp||'').localeCompare(String(a.timestamp||'')));
  const _arr=k=>srt&&srt.key===k?(srt.dir===1?' ▲':' ▼'):'';
  const rows=view.map(a=>{
    const sev=(a.severity||'LOW').toUpperCase();
    const sla=_siemSlaInfo(a);
    const status=(a.status&&a.status!=='open')?(a.status==='resolve'?'CLOSED':a.status==='escalate'?'ESCALATED':'IN PROGRESS'):(a.owned_at?'IN PROGRESS':'NEW');
    const resCls=(a.status&&a.status!=='open')?' row-resolved':'';
    const conf=Math.max(0,Math.min(100,Number(a.confidence||0)));
    const mitre=a.mitre_technique?('<span class="mitre-pill" title="'+esc(a.mitre_name||'')+'">'+esc(a.mitre_technique)+'</span>'):'—';
    const srcDst=esc((a.src_ip||'—')+(a.src_host?' ('+a.src_host+')':''))+' → '+esc((a.dst_ip||'—')+(a.dst_geo&&a.dst_geo!=='-'?' ('+a.dst_geo+')':''));
    return '<tr role="button" tabindex="0" class="alert-row" data-id="'+esc(a.id)+'" data-related="'+esc((a.related_alerts||[]).join(','))+'" data-click="osd" data-arg="'+esc(a.id)+'">'
      +'<td class="mono">'+esc(a.id)+'</td>'
      +'<td>'+_fmtTime(a.timestamp)+'</td>'
      +'<td><span class="sev '+esc(sev)+'">'+esc(sev)+'</span></td>'
      +'<td><span class="conf-bar"><i style="width:'+conf+'%"></i></span>'+conf+'</td>'
      +'<td>'+esc(a.source||'—')+(a.source_detail?'<div style="font-size:9.5px;color:#71717a">'+esc(a.source_detail)+'</div>':'')+'</td>'
      +'<td><div style="font-weight:600">'+esc(a.title||'')+'</div><div style="font-size:10px;color:#71717a">'+esc((a.description||a.details||'').slice(0,90))+'</div></td>'
      +'<td class="mono">'+srcDst+'</td>'
      +'<td>'+esc(a.affected_asset||'—')+'</td>'
      +'<td>'+mitre+'</td>'
      +'<td><span class="sla-pill '+sla.cls+'">'+sla.label+'</span></td>'
      +'<td>'+status+(a.linked_ticket?'<div style="font-size:10px;color:#0078d4;font-weight:600">'+esc(a.linked_ticket)+'</div>':'')+'</td>'
      +'</tr>';
  }).join('');
  body.innerHTML='<div class="siem-summary" id="siemSummary"><b style="font-size:10.5px;letter-spacing:0.07em;text-transform:uppercase;opacity:0.65;margin-right:6px">Alert Queue — Tier 1</b>'+_siemSummaryHTML(alerts)+_siemSparkline(alerts)+'</div>'
    +'<div style="overflow:auto;max-height:calc(100% - 40px)"><table class="siem-tbl" id="toolTable"><thead><tr>'
    +'<th>ID</th><th role="button" tabindex="0" style="cursor:pointer" data-click="_siemSortBy" data-arg="time" title="Sort by time">'+_bgTip('alerts','TIME','Time')+_arr('time')+'</th><th role="button" tabindex="0" style="cursor:pointer" data-click="_siemSortBy" data-arg="sev" title="Sort by severity">'+_bgTip('alerts','SEV','Sev')+_arr('sev')+'</th><th>Conf</th><th>'+_bgTip('alerts','SOURCE','Source')+'</th><th>'+_bgTip('alerts','TITLE','Title')+'</th><th>Src → Dst</th><th>Asset</th><th>MITRE</th><th>SLA</th><th>'+_bgTip('alerts','STATUS','Status')+'</th>'
    +'</tr></thead><tbody>'+(rows||'<tr><td colspan="11" style="text-align:center;color:#999;padding:20px">No alerts</td></tr>')+'</tbody></table></div>';
}
// ── EDR console: host-centric endpoint telemetry (standalone tab) ──
function isolationAction(alert, host, className) {
  const id = esc(alert.id);
  if (alert.containment_review) {
    return '<button class="' + className + '" data-click="openCase" data-arg="ISO-' + id +
      '">Isolation · ' + esc(alert.containment_review) + '</button>';
  }
  return '<button class="' + className + '" data-click="_containHostConsole" data-arg="' + id +
    '" data-item="' + esc(host) + '">Request isolation</button>';
}
function _edrProcTreeHTML(t){
  const pt=t.process_tree||[];const pids={};pt.forEach(p=>{pids[p.pid]=p});
  const kids={};pt.forEach(p=>{(kids[p.ppid]=kids[p.ppid]||[]).push(p)});
  const roots=pt.filter(p=>!(p.ppid in pids)).sort((x,y)=>(x.start_ts||'').localeCompare(y.start_ts||''));
  const seen={};
  function node(p,depth){
    if(seen[p.pid])return'';seen[p.pid]=1;
    const mal=!!p.malicious;
    const sign=p.signed?'<span class="edr-sign ok">signed</span>':'<span class="edr-sign bad">unsigned</span>';
    const row='<div class="edr-proc'+(mal?' mal':'')+'" style="padding-left:'+(depth*20+10)+'px"><div class="edr-proc-top">'+(mal?'<span class="edr-dot"></span>':'')
      +'<span class="edr-pname">'+esc(p.name||'?')+'</span><span class="edr-pid">pid '+esc(p.pid)+' · ppid '+esc(p.ppid)+'</span><span class="edr-puser">'+esc(p.user||'')+'</span>'+sign+'</div>'
      +'<div class="edr-cmd">'+esc(p.cmdline||'')+'</div></div>';
    return row+(kids[p.pid]||[]).slice().sort((x,y)=>(x.start_ts||'').localeCompare(y.start_ts||'')).map(c=>node(c,depth+1)).join('');
  }
  let html=roots.map(r=>node(r,0)).join('')+pt.filter(p=>!seen[p.pid]).map(p=>node(p,0)).join('');
  const ne=t.network_events||[],fe=t.file_events||[];
  if(ne.length)html+='<div class="edr-mini-tbl"><table class="edr-tbl"><thead><tr><th>Time</th><th>Src → Dst : Port</th><th>Dir</th><th>Bytes</th><th>Proto</th></tr></thead><tbody>'+ne.map(e=>'<tr><td class="mono">'+esc((e.ts||'').slice(11,19))+'</td><td class="mono">'+esc(e.src_ip||'?')+' → '+esc(e.dst_ip||'?')+':'+esc(e.dst_port||'')+'</td><td><span class="edr-dir '+(e.direction==='inbound'?'in':'out')+'">'+esc(e.direction||'')+'</span></td><td class="mono">'+esc(Number(e.bytes||0).toLocaleString())+'</td><td>'+esc(e.protocol||'')+'</td></tr>').join('')+'</tbody></table></div>';
  if(fe.length)html+='<div class="edr-mini-tbl"><table class="edr-tbl"><thead><tr><th>Time</th><th>Action</th><th>Path</th><th>Process</th></tr></thead><tbody>'+fe.map(e=>'<tr><td class="mono">'+esc((e.ts||'').slice(11,19))+'</td><td><span class="edr-fa '+esc(e.action||'')+'">'+esc(e.action||'')+'</span></td><td class="mono">'+esc(e.path||'')+'</td><td class="mono">'+esc(e.process||'')+'</td></tr>').join('')+'</tbody></table></div>';
  return html;
}
// Traffic-light health for a host — changes as the analyst triages/contains.
function _edrHealth(h){
  if(h.host_status==='contained')return{lvl:'green',txt:'Contained'};
  const open=h.detections.filter(d=>(d.status||'open')==='open');
  const critHigh=h.detections.some(d=>['CRITICAL','HIGH'].indexOf((d.severity||'').toUpperCase())>=0);
  if(open.length&&critHigh)return{lvl:'red',txt:'Active Threat'};
  if(open.length)return{lvl:'amber',txt:'Needs Review'};
  return{lvl:'green',txt:'Triaged'};
}
// One-line malicious process chain for the collapsed detection summary.
function _edrChain(t){
  const names=[];(t.process_tree||[]).forEach(p=>{if(p.malicious&&names[names.length-1]!==p.name)names.push(p.name)});
  return names.slice(0,5).join(' → ')+(names.length>5?' → …':'');
}
function renderEdr(hosts){
  const tp=document.querySelector('#w-tool .tp');if(tp)tp.classList.add('siem-dark');
  const body=document.querySelector('#w-tool .tp-body');if(!body)return;
  if(!hosts.length){body.innerHTML='<div class="edr-console"><div class="sd-empty" style="margin-top:40px">No endpoints under investigation. Endpoint telemetry appears here when a signal alert involves a host with EDR/XDR coverage.</div></div>';return}
  const totDet=hosts.reduce((n,h)=>n+h.detections.length,0);
  const health=hosts.map(_edrHealth);
  const cnt={red:0,amber:0,green:0};health.forEach(x=>cnt[x.lvl]++);
  let html='<div class="edr-console"><div class="edr-console-bar">'
    +'<b>Endpoint Detection &amp; Response</b>'
    +'<span class="edr-legend"><span class="edr-tl red"></span>'+cnt.red+' active</span>'
    +'<span class="edr-legend"><span class="edr-tl amber"></span>'+cnt.amber+' review</span>'
    +'<span class="edr-legend"><span class="edr-tl green"></span>'+cnt.green+' clear</span>'
    +'<span class="edr-sub">'+hosts.length+' host'+(hosts.length===1?'':'s')+' · '+totDet+' detection'+(totDet===1?'':'s')+'</span>'
    +'<button class="edr-xall" data-click="_edrExpandAll" data-arg="true">Expand all</button>'
    +'<button class="edr-xall" data-click="_edrExpandAll" data-arg="false">Collapse all</button>'
    +'</div>';
  hosts.forEach((h,hi)=>{
    const hl=health[hi];
    const contained=h.host_status==='contained';
    const worst=(h.detections.map(d=>(d.severity||'').toUpperCase()).sort((a,b)=>_SEV_RANK[a]-_SEV_RANK[b])[0])||'LOW';
    // green/contained hosts start collapsed so attention lands on red/amber.
    const startCollapsed=hl.lvl==='green';
    const selected = h.detections.find(d => d.containment_review === 'Pending approval') ||
      h.detections.find(d => d.status === 'escalate' && !d.containment_review) ||
      h.detections.find(d => d.status === 'escalate') || h.detections[0];
    html+='<div class="edr-host-card rail-'+hl.lvl+(startCollapsed?' collapsed':'')+'">'
      +'<div role="button" tabindex="0" class="edr-host-head" data-click="_edrToggleHost">'
        +'<span class="edr-chev">▾</span>'
        +'<span class="edr-tl '+hl.lvl+'" title="'+esc(hl.txt)+'"></span>'
        +'<span class="edr-host-name">'+esc(h.hostname)+'</span>'
        +'<span class="edr-health '+hl.lvl+'">'+esc(hl.txt)+'</span>'
        +'<span class="sev '+esc(worst)+'">'+esc(worst)+'</span>'
        +(h.os?'<span class="edr-os">'+esc(h.os)+'</span>':'')+(h.sensor?'<span class="src-pill">'+esc(h.sensor)+'</span>':'')
        +(h.affected_users&&h.affected_users.length?'<span class="edr-host-user">'+esc(h.affected_users.join(', '))+'</span>':'')
        +'<span class="edr-host-count">'+h.detections.length+' det</span>'
        +(contained?'<span class="sd-vpill st-closed">Isolated</span>':isolationAction(selected, h.hostname, 'edr-iso-btn'))
        +'</div><div class="edr-host-body">';
    h.detections.forEach(d=>{
      const sev=(d.severity||'LOW').toUpperCase();
      html+='<div class="edr-det collapsed">'
        +'<div role="button" tabindex="0" class="edr-det-head" data-click="_edrToggleDet">'
          +'<span class="edr-chev">▸</span>'
          +'<span class="sev '+esc(sev)+'">'+esc(d.severity_label||d.severity||'')+'</span>'
          +'<span class="edr-det-title">'+esc(d.rule_name||d.title||d.id)+'</span>'
          +'<span class="edr-det-chain">'+esc(_edrChain(d.edr_telemetry)||'—')+'</span>'
          +(d.verdict?'<span class="sd-vpill vd-'+(d.verdict==='True Positive'?'tp':'fp')+'">'+esc(d.verdict)+'</span>':'')
          +'<a role="button" tabindex="0" class="edr-open" data-click="osd" data-arg="'+esc(d.id)+'" title="Open full alert">Open ↗</a>'
        +'</div>'
        +'<div class="edr-det-body"><div class="edr-det-meta">'+esc(d.alert_id||d.id)+' · '+esc((d.event_time||'').replace('T',' ').replace('Z',''))+(d.day?' · Day '+d.day:'')+'</div>'+_edrProcTreeHTML(d.edr_telemetry)+'</div>'
      +'</div>';
    });
    html+='</div></div>';
  });
  html+='</div>';
  body.innerHTML=html;
}
function _edrToggleHost(el){const c=el.closest('.edr-host-card');if(c)c.classList.toggle('collapsed')}
function _edrToggleDet(el){const d=el.closest('.edr-det');if(d)d.classList.toggle('collapsed')}
function _edrExpandAll(open){document.querySelectorAll('#w-tool .edr-host-card,#w-tool .edr-det').forEach(el=>el.classList.toggle('collapsed',!open))}
async function _containHostConsole(alertId, hostname) {
  if (!confirm('Request Tier 2 approval to isolate ' + hostname + '?')) return;
  try {
    const result = await api.post('/api/siem/' + encodeURIComponent(alertId) + '/contain', {});
    if (result.record_id) {
      csd();
      await desk.refresh();
      desk.openRecord(result.record_id);
    } else {
      loadTool('edr');
    }
    toast(result.message, 'info');
  } catch (error) {
    toast(error.message, 'error');
  }
}
function _sdTab(el,name){
  const root=el.closest('#sdContent');if(!root)return;
  root.querySelectorAll('.sd-tab').forEach(t=>t.classList.toggle('on',t===el));
  root.querySelectorAll('.sd-tab-pane').forEach(p=>p.classList.toggle('on',p.dataset.pane===name));
}
function _siemTimelineHTML(a){
  // Synthesise a chronological event list from what we know about the alert.
  const events=[];
  if(a.timestamp){events.push({ts:a.timestamp,cls:'detect',title:'Alert detected by '+esc(a.source||'SIEM'),body:esc(a.title||'')})}
  (a.related_alerts||[]).forEach(rid=>{
    const r=_siemAlerts.find(x=>x.id===rid);
    if(r&&r.timestamp){events.push({ts:r.timestamp,cls:'detect',title:'Correlated alert '+esc(rid),body:esc(r.title||'')})}
  });
  if(a.analyst_notes){events.push({ts:'',cls:'note',title:'Analyst note recorded',body:esc(a.analyst_notes)})}
  if(a.status&&a.status!=='open'){
    const map={escalate:'⚠ Escalated to Tier 2 — verdict: True Positive',resolve:'✓ Closed — verdict: False Positive',investigate:'⌕ Ownership taken — investigation in progress'};
    events.push({ts:a.triaged_at||'',cls:'triage',title:map[a.status]||('Triaged: '+esc(a.status)),body:a.linked_ticket?'Linked ticket: '+esc(a.linked_ticket):''});
  }
  events.sort((x,y)=>(x.ts||'').localeCompare(y.ts||''));
  if(!events.length)return '<div class="sd-empty">No timeline events yet.</div>';
  return '<ul class="sd-tl">'+events.map(e=>'<li class="'+e.cls+'">'+(e.ts?'<span class="ts">'+esc(e.ts)+'</span>':'')+'<b>'+e.title+'</b>'+(e.body?'<div>'+e.body+'</div>':'')+'</li>').join('')+'</ul>';
}
function _edrPane(a){
  const t=a.edr_telemetry;
  if(!t||!(t.process_tree||[]).length){
    return '<div class="sd-empty">No endpoint telemetry — host not under investigation.</div>';
  }
  const hs=(t.host_status==='contained')?'contained':'active';
  const hsCls=hs==='contained'?'st-closed':'st-new';
  const head='<div class="edr-hdr">'
    +'<span class="sd-vpill '+hsCls+'" id="edrHostStatus">'+(hs==='contained'?'🔒 Contained':'● Active')+'</span>'
    +'<span class="edr-os">'+esc(t.os||'—')+'</span>'
    +(t.sensor?'<span class="src-pill">'+esc(t.sensor)+'</span>':'')
    +(a.hostname?'<span class="edr-host">'+esc(a.hostname)+'</span>':'')+'</div>';
  // Process tree — parent→child via ppid, indented, malicious branch flagged.
  const pt=t.process_tree||[];
  const pids={};pt.forEach(p=>{pids[p.pid]=p});
  const kids={};pt.forEach(p=>{(kids[p.ppid]=kids[p.ppid]||[]).push(p)});
  const roots=pt.filter(p=>!(p.ppid in pids)).sort((x,y)=>(x.start_ts||'').localeCompare(y.start_ts||''));
  const seen={};
  function node(p,depth){
    if(seen[p.pid])return'';seen[p.pid]=1;
    const mal=!!p.malicious;
    const sign=p.signed?'<span class="edr-sign ok" title="Signed binary">signed</span>':'<span class="edr-sign bad" title="Unsigned binary">unsigned</span>';
    const row='<div class="edr-proc'+(mal?' mal':'')+'" style="padding-left:'+(depth*20+10)+'px">'
      +'<div class="edr-proc-top">'+(mal?'<span class="edr-dot"></span>':'')
        +'<span class="edr-pname">'+esc(p.name||'?')+'</span>'
        +'<span class="edr-pid">pid '+esc(p.pid)+' · ppid '+esc(p.ppid)+'</span>'
        +'<span class="edr-puser">'+esc(p.user||'')+'</span>'+sign+'</div>'
      +'<div class="edr-cmd">'+esc(p.cmdline||'')+'</div></div>';
    const children=(kids[p.pid]||[]).slice().sort((x,y)=>(x.start_ts||'').localeCompare(y.start_ts||''));
    return row+children.map(c=>node(c,depth+1)).join('');
  }
  const treeHTML=roots.map(r=>node(r,0)).join('')
    +pt.filter(p=>!seen[p.pid]).map(p=>node(p,0)).join(''); // safety: any unreachable node still shown
  const tree='<div class="sd-section"><h4>Process Tree</h4><div class="edr-tree">'+treeHTML+'</div></div>';
  // Network events
  const ne=t.network_events||[];
  const net=ne.length?('<div class="sd-section"><h4>Network Events</h4><div class="edr-tblwrap"><table class="edr-tbl"><thead><tr><th>Time</th><th>Src → Dst : Port</th><th>Dir</th><th>Bytes</th><th>Proto</th></tr></thead><tbody>'
    +ne.map(e=>'<tr><td class="mono">'+esc((e.ts||'').slice(11,19))+'</td><td class="mono">'+esc(e.src_ip||'?')+' → '+esc(e.dst_ip||'?')+':'+esc(e.dst_port||'')+'</td><td><span class="edr-dir '+(e.direction==='inbound'?'in':'out')+'">'+esc(e.direction||'')+'</span></td><td class="mono">'+esc(Number(e.bytes||0).toLocaleString())+'</td><td>'+esc(e.protocol||'')+'</td></tr>').join('')
    +'</tbody></table></div></div>'):'';
  // File events
  const fe=t.file_events||[];
  const files=fe.length?('<div class="sd-section"><h4>File Events</h4><div class="edr-tblwrap"><table class="edr-tbl"><thead><tr><th>Time</th><th>Action</th><th>Path</th><th>Process</th></tr></thead><tbody>'
    +fe.map(e=>'<tr><td class="mono">'+esc((e.ts||'').slice(11,19))+'</td><td><span class="edr-fa '+esc(e.action||'')+'">'+esc(e.action||'')+'</span></td><td class="mono">'+esc(e.path||'')+'</td><td class="mono">'+esc(e.process||'')+'</td></tr>').join('')
    +'</tbody></table></div></div>'):'';
  const isolate=(hs==='contained')
    ?'<div class="edr-actions"><span class="sd-vpill st-closed">🔒 Host isolated from the network</span></div>'
    :'<div class="edr-actions">' + isolationAction(a, a.hostname, 'sd-act escalate') + '</div>';
  return head+tree+net+files+isolate;
}
async function openSignal(id) {
  await openToolTab('siem');
  if (ct === 'siem') osd(id);
}
function osd(id){
  const a=_siemAlerts.find(x=>x.id===id);if(!a){toast('Alert unavailable for this shift','info');return;}
  // correlation highlight in main table
  document.querySelectorAll('.alert-row').forEach(r=>r.classList.remove('related-hit'));
  (a.related_alerts||[]).forEach(rid=>{const tr=document.querySelector('.alert-row[data-id="'+CSS.escape(rid)+'"]');if(tr)tr.classList.add('related-hit')});
  const sev=(a.severity||'LOW').toUpperCase();
  const sla=_siemSlaInfo(a);
  const conf=Math.max(0,Math.min(100,Number(a.confidence||0)));
  const isResolved=['resolve', 'escalate'].includes(a.status);
  const caseRecord = desk.space.records.find(r => r.kind === 'investigation' && r.fields.alert === a.id);
  const fp=a.false_positive_indicators?('<div class="sd-section"><h4>False Positive Indicators</h4><div class="sd-fp">'+esc(a.false_positive_indicators)+'</div></div>'):'';
  const related=(a.related_alerts||[]).length?('<div class="sd-section"><h4>Related Alerts</h4><div class="sd-related">'+(a.related_alerts||[]).map(rid=>'<a role="button" tabindex="0" data-click="osd" data-arg="'+esc(rid)+'">'+esc(rid)+' →</a>').join('')+'</div></div>'):'';
  const _stWord={escalate:'Escalated to Tier 2 (True Positive)',resolve:'Closed — '+(a.verdict||'False Positive'),investigate:'Under investigation (ownership taken)'};
  const banner=isResolved?('<div class="sd-banner '+(a.status==='resolve'?'ok':'bad')+'">Already triaged: <b>'+esc(_stWord[a.status]||a.status)+'</b></div>'):'';
  // Tab 1 — Details. SOC-grade card: field grid + MITRE tags + trigger callout.
  // Every field falls back to the legacy name so pre-enrichment alerts render.
  const stLbl=isResolved?'Closed':(a.owned_at?'In Progress':'New');
  const stCls=stLbl==='Closed'?'st-closed':(stLbl==='In Progress'?'st-inprog':'st-new');
  const vd=a.verdict||null;
  const vdCls=vd==='True Positive'?'vd-tp':(vd?'vd-fp':'vd-null');
  const da=a.device_action||'';
  const fld=(k,v,mono,wide)=>'<div class="sd-field'+(wide?' wide':'')+'"><div class="k">'+k+'</div><div class="v'+(mono?' mono':'')+'">'+v+'</div></div>';
  const trigger=a.trigger_reason||a.description||a.details||'';
  const desc=(a.description&&a.description!==trigger)?a.description:'';
  const mitreTags=(a.mitre_tactic_full&&a.mitre_tactic_full!=='-')||(a.mitre_technique&&a.mitre_technique!=='-')
    ?'<div class="sd-section"><h4>MITRE ATT&amp;CK</h4><div class="mitre-tags">'
      +((a.mitre_tactic_full&&a.mitre_tactic_full!=='-')||(a.mitre_tactic&&a.mitre_tactic!=='-')?'<span class="mitre-pill tactic">'+esc(a.mitre_tactic_full||a.mitre_tactic)+'</span>':'')
      +((a.mitre_technique&&a.mitre_technique!=='-')?'<span class="mitre-pill technique" title="'+esc(a.mitre_name||'')+'">'+esc(a.mitre_technique_full||(a.mitre_technique+' '+(a.mitre_name||'')))+'</span>':'')
      +'</div></div>':'';
  const detailsPane=
    banner
    +(caseRecord ? '<button class="sd-act invest" data-click="openCase" data-arg="' + esc(caseRecord.id) +
      '">Open case · ' + esc(caseRecord.id) + ' · ' + esc(caseRecord.status) + '</button>' : '')
    +'<div class="sd-grid">'
    +fld('Event Time',esc(a.event_time||a.timestamp||'—'),true)
    +fld('Detection Time',esc(a.detection_time||a.timestamp||'—'),true)
    +fld('Source IP',esc(a.source_ip||a.src_ip||'—'),true)
    +fld('Destination IP',esc(a.dest_ip||a.dst_ip||'—'),true)
    +fld('Hostname',esc(a.hostname||a.src_host||'—'),true)
    +fld('Affected User',esc(a.affected_user||a.src_user||'—'),true)
    +fld('Log Source',esc(a.log_source||((a.source_detail||a.source||'—'))))
    +fld('Device Action',da?'<span class="sd-vpill da-'+esc(da.toLowerCase())+'">'+esc(da)+'</span>':'—')
    +fld('Verdict','<span class="sd-vpill '+vdCls+'">'+esc(vd||'Not set')+'</span>')
    +fld('Confidence','<span class="conf-bar"><i style="width:'+conf+'%"></i></span> '+conf+'/100')
    +fld('Threat Intel — IP Reputation',esc(a.ip_reputation||a.dst_reputation||'No threat intel match'),false,true)
    +(a.affected_asset?fld('Affected Asset',esc(a.affected_asset),false,true):'')
    +'</div>'
    +(trigger?'<div class="sd-trigger"><div class="k">⚡ Why this fired</div><div class="v">'+esc(trigger)+'</div></div>':'')
    +(a.verdict_rationale?'<div class="sd-section"><h4>Analyst Verdict — '+esc(a.verdict||'')+'</h4><div class="sd-fp">'+esc(a.verdict_rationale)+((a.verdict_iocs||[]).length?'<div class="mitre-tags" style="margin-top:6px">'+(a.verdict_iocs||[]).map(x=>'<span class="mitre-pill">'+esc(x)+'</span>').join('')+'</div>':'')+'</div></div>':'')
    +(desc?'<div class="sd-row" style="margin-top:8px"><div class="k">Description</div><div class="v">'+esc(desc)+'</div></div>':'')
    +mitreTags
    +related+fp;
  // Tab 2 — Raw Log
  const logPane=a.raw_log?('<pre class="sd-log">'+esc(a.raw_log)+'</pre>'):'<div class="sd-empty">No raw log captured for this alert.</div>';
  // Tab 3 — Playbook
  const steps = [
    'Take ownership and confirm the affected identity, time and asset.',
    'Check the raw log and related activity against the approved change calendar.',
    a.edr_telemetry?.process_tree?.length
      ? 'Inspect the endpoint process tree, network and file events before requesting isolation.'
      : 'Check the source system and correlate the report with identity or mail records.',
    'Record a verdict with your rationale. Escalate material impact to Tier 2.',
    'Send an update to the reporter or IT and document the response in the case.',
  ];
  const pbPane = '<div class="sd-section"><h4>Tier 1 response</h4><ol class="sd-pb">' +
    steps.map(step => '<li>' + esc(step) + '</li>').join('') + '</ol></div>';
  // Tab 4 — Timeline
  const tlPane=_siemTimelineHTML(a);
  // Tab 5 — EDR (endpoint telemetry) — only when the alert carries it
  const hasEdr=!!(a.edr_telemetry&&(a.edr_telemetry.process_tree||[]).length);
  const edrPane=hasEdr?_edrPane(a):'';
  document.getElementById('sdContent').innerHTML=
    '<div class="sd-head"><h3 class="sd-rulename">'+esc(a.rule_name||a.title||'')+'</h3>'
      +'<span class="sev '+esc(sev)+'">'+esc(a.severity_label||sev)+'</span>'
      +'<span class="sd-vpill '+stCls+'">'+esc(stLbl)+'</span>'
      +'<span class="src-pill">'+esc(a.log_source||((a.source||'')+(a.source_detail?' · '+a.source_detail:'')))+'</span>'
      +'<span class="sla-pill '+sla.cls+'">'+sla.label+'</span></div>'
    +'<div class="sd-subhead"><span>'+esc(a.alert_id||a.id)+'</span>'+(a.detection_time?'<span>detected '+esc(a.detection_time)+'</span>':'')+(a.title&&a.rule_name&&a.title!==a.rule_name?'<span>'+esc(a.title)+'</span>':'')+(a.owned_at&&!isResolved?'<span class="sd-vpill st-inprog" id="sdMttr">⏱ …</span>':'')+'</div>'
    +'<div class="sd-tabs">'
      +'<div role="button" tabindex="0" class="sd-tab on" data-click="_sdTab" data-arg="details">Details</div>'
      +'<div role="button" tabindex="0" class="sd-tab" data-click="_sdTab" data-arg="log">Raw Log</div>'
      +'<div role="button" tabindex="0" class="sd-tab" data-click="_sdTab" data-arg="playbook">Playbook</div>'
      +'<div role="button" tabindex="0" class="sd-tab" data-click="_sdTab" data-arg="timeline">Timeline</div>'
      +(hasEdr?'<div role="button" tabindex="0" class="sd-tab" data-click="_sdTab" data-arg="edr">EDR</div>':'')
    +'</div>'
    +'<div class="sd-tab-pane on" data-pane="details">'+detailsPane+'</div>'
    +'<div class="sd-tab-pane" data-pane="log">'+logPane+'</div>'
    +'<div class="sd-tab-pane" data-pane="playbook">'+pbPane+'</div>'
    +'<div class="sd-tab-pane" data-pane="timeline">'+tlPane+'</div>'
    +(hasEdr?'<div class="sd-tab-pane" data-pane="edr">'+edrPane+'</div>':'')
    +(isResolved&&!a.amendable?'':'<div class="sd-actions">'
      +(a.owned_at||isResolved?'':'<button class="sd-act invest" data-click="_doTriage" data-arg="'+esc(a.id)+'" data-item="investigate">⌕ Take Ownership</button>')
      +'<button class="sd-act escalate" data-click="_showVerdict" data-arg="'+esc(a.id)+'" data-item="escalate">⚠ Escalate to Tier 2</button>'
      +'<button class="sd-act resolve" data-click="_showVerdict" data-arg="'+esc(a.id)+'" data-item="resolve">Close as benign or false positive</button>'
      +'</div>'
      +'<div id="sdVerdictPanel" class="sd-section sd-verdict" style="display:none">'
        +'<h4>Documented Verdict</h4>'
        +'<div class="sd-vrow"><label>Verdict</label><select id="sdVerdict"><option>True Positive</option><option>False Positive</option><option>Benign True Positive</option></select></div>'
        +'<div class="sd-vrow"><label for="sdRationale">Rationale</label><textarea id="sdRationale" placeholder="What evidence supports this verdict?" required></textarea></div>'
        +'<div class="sd-vrow"><label>IOCs</label><input id="sdIocs" placeholder="Comma-separated — IPs, hashes, domains observed (defanged)"></div>'
        +'<div class="sd-vbtns"><button class="cc" data-click="hideVerdict">Cancel</button><button class="ss" id="sdVerdictGo" data-click="submitVerdict" data-arg="'+esc(a.id)+'">Confirm</button></div>'
      +'</div>')
    +'<div class="sd-section"><h4>Analyst Notes</h4><div class="sd-note"><textarea id="sdNote" placeholder="What did you find / why this action?">'+esc(a.analyst_notes||'')+'</textarea><button data-click="_saveNote" data-arg="'+esc(a.id)+'">Save</button></div></div>';
  const sd=document.getElementById('sd');
  sd.classList.add('on');sd.classList.add('siem-dark-modal');openModalA11y('sd');
  if(window._sdMttrTimer){clearInterval(window._sdMttrTimer);window._sdMttrTimer=null}
  if(a.owned_at&&!isResolved){_mttrTick(a.owned_at,sev);window._sdMttrTimer=setInterval(()=>_mttrTick(a.owned_at,sev),1000)}
}
function csd(){const sd=document.getElementById('sd');sd.classList.remove('on');sd.classList.remove('siem-dark-modal');closeModalA11y('sd');document.querySelectorAll('.alert-row').forEach(r=>r.classList.remove('related-hit'));if(window._sdMttrTimer){clearInterval(window._sdMttrTimer);window._sdMttrTimer=null}}
// MTTR targets per severity (minutes) — mirrors backend _SIEM_MTTR_TARGET_MIN.
const _MTTR_TARGET={CRITICAL:15,HIGH:30,MEDIUM:120,LOW:240};
function _mttrTick(ownedAt,sev){
  const el=document.getElementById('sdMttr');if(!el)return;
  const t=_MTTR_TARGET[(sev||'LOW').toUpperCase()]||240;
  const elapsed=Math.max(0,(Date.now()-Date.parse(ownedAt))/1000);
  const mm=Math.floor(elapsed/60),ss=Math.floor(elapsed%60);
  const over=elapsed>t*60;
  el.textContent='⏱ MTTR '+mm+':'+String(ss).padStart(2,'0')+' / target '+t+'m';
  el.className='sd-vpill '+(over?'vd-tp':'st-inprog');
  el.title=over?'Over the Tier-1 target for this severity':'Time since you took ownership vs the Tier-1 target';
}
function _showVerdict(id,action){
  const p=document.getElementById('sdVerdictPanel');if(!p)return;
  p.style.display='block';p.dataset.action=action;
  const sel=document.getElementById('sdVerdict');
  if(sel)sel.value=action==='escalate'?'True Positive':'False Positive';
  const cb=document.getElementById('sdVerdictGo');
  if(cb)cb.textContent=action==='escalate'?'⚠ Confirm — Escalate to Tier 2':'✓ Confirm — Close Alert';
  const ra=document.getElementById('sdRationale');if(ra)ra.focus();
}
async function _doTriage(id,action){
  const note=document.getElementById('sdNote')?document.getElementById('sdNote').value:'';
  const body={action,note};
  if(action!=='investigate'){
    const v=document.getElementById('sdVerdict'),r=document.getElementById('sdRationale'),i=document.getElementById('sdIocs');
    body.verdict=v?v.value:null;
    body.rationale=r?r.value.trim():'';
    body.iocs=i?i.value.trim():'';
    if(!body.rationale){toast('Explain what evidence supports this verdict.','error');if(r)r.focus();return}
  }
  try{
    const d=await api.post('/api/siem/'+id+'/triage',body);
    toast(d.message||'Triage submitted',d.correct===false?'error':'success');
    (d.effects||[]).forEach((ef,ix)=>setTimeout(()=>showPhysicsToast(ef),400+ix*700));
    if(d.effects&&d.effects.length&&typeof _refreshAfterPhysics==='function')_refreshAfterPhysics(d.effects);
    if(action==='investigate'){const ca=_siemAlerts.find(x=>x.id===id);if(ca&&!ca.owned_at)ca.owned_at=d.owned_at||new Date().toISOString();osd(id);if(ct==='siem')loadTool('siem');uc();return}
    csd();
    await desk.refresh();
    if(ct==='siem')loadTool('siem');
    uc();
  }catch(e){toast('Triage failed: '+(e.message||''),'error')}
}
async function _saveNote(id){
  const note=document.getElementById('sdNote').value||'';
  try{await api.post('/api/siem/'+id+'/note',{note});toast('Note saved','success');
    const a=_siemAlerts.find(x=>x.id===id);if(a)a.analyst_notes=note;
  }catch(e){toast('Save failed','error')}
}
// SLA pulse refresh every 30s while SIEM tab is visible
setInterval(()=>{if(ct==='siem'){const sb=document.getElementById('siemSummary');if(sb)sb.innerHTML=_siemSummaryHTML(_siemAlerts)+_siemSparkline(_siemAlerts);document.querySelectorAll('.alert-row').forEach(tr=>{const a=_siemAlerts.find(x=>x.id===tr.dataset.id);if(!a)return;const sla=_siemSlaInfo(a);const cell=tr.children[9];if(cell)cell.innerHTML='<span class="sla-pill '+sla.cls+'">'+sla.label+'</span>'})}},30000);
// ── Jira board ────────────────────────────────────────────────────
let _jiraTickets=[];
function renderJira(tickets){
  const body=document.querySelector('#w-tool .tp-body');if(!body)return;
  // summary by status
  const counts={open:0,in_progress:0,in_review:0,blocked:0,closed:0,resolved:0};
  let prCount=0,critical=0;
  tickets.forEach(t=>{counts[t.status]=(counts[t.status]||0)+1;prCount+=(t.linked_prs||[]).length;if((t.priority||'').toUpperCase()==='CRITICAL')critical++});
  const summary='<div class="siem-summary">'
    +'<div class="sev-count critical">CRIT <span class="n">'+critical+'</span></div>'
    +'<div class="sev-count high">OPEN <span class="n">'+(counts.open||0)+'</span></div>'
    +'<div class="sev-count medium">IN-PROG <span class="n">'+(counts.in_progress||0)+'</span></div>'
    +'<div class="sev-count low">REVIEW <span class="n">'+(counts.in_review||0)+'</span></div>'
    +'<div class="sev-count resolved">DONE <span class="n">'+((counts.closed||0)+(counts.resolved||0))+'</span></div>'
    +'<span class="sla-warning ok">'+tickets.length+' tickets · '+prCount+' open PRs</span></div>';
  const rows=tickets.map(t=>{
    const pri=(t.priority||'MEDIUM').toUpperCase();
    const labels=(t.labels||[]).map(l=>'<span class="mitre-pill">'+esc(l)+'</span>').join(' ');
    const prCnt=(t.linked_prs||[]).length;const cmCnt=(t.comments||[]).length;
    const blocked=(t.status==='blocked')?' style="background:#fef2f2"':'';
    return '<tr role="button" tabindex="0" class="alert-row"'+blocked+' data-click="ojd" data-arg="'+esc(t.id)+'">'
      +'<td class="mono"><b>'+esc(t.id)+'</b><div style="font-size:9.5px;color:#71717a">'+esc(t.type||'')+(t.sprint?' · '+esc(t.sprint):'')+'</div></td>'
      +'<td><span class="sev '+esc(pri)+'">'+esc(pri)+'</span></td>'
      +'<td><div style="font-weight:600">'+esc(t.title||'')+'</div><div style="font-size:10px;color:#71717a">'+labels+'</div></td>'
      +'<td>'+esc(t.assignee||'unassigned')+'</td>'
      +'<td><span class="sla-pill '+(t.status==='blocked'?'crit':(t.status==='in_review'?'warn':'ok'))+'">'+esc((t.status||'').replace(/_/g,' '))+'</span></td>'
      +'<td class="mono">'+(t.story_points!=null?esc(t.story_points)+'pt':'—')+'</td>'
      +'<td>'+(prCnt?'<span style="color:#0078d4;font-weight:600">'+prCnt+' PR</span>':'—')+'<div style="font-size:10px;color:#71717a">'+cmCnt+' comments</div></td>'
      +'<td><button data-click="ojum" data-arg="'+esc(t.id)+'" style="background:#0078d4;color:#fff;border:0;padding:3px 8px;border-radius:3px;font-size:10px;cursor:pointer">Update</button></td>'
      +'</tr>';
  }).join('');
  body.innerHTML=summary+'<div style="overflow:auto;max-height:calc(100% - 40px)"><table class="siem-tbl" id="toolTable"><thead><tr><th>ID</th><th>Pri</th><th>Title</th><th>Assignee</th><th>Status</th><th>Pts</th><th>Activity</th><th></th></tr></thead><tbody>'+(rows||'<tr><td colspan="8" style="text-align:center;color:#999;padding:20px">No tickets</td></tr>')+'</tbody></table></div>';
}
function ojd(id){
  const t=_jiraTickets.find(x=>x.id===id);if(!t)return;
  const pri=(t.priority||'MEDIUM').toUpperCase();
  const ciCls=cs=>cs==='passing'?'ok':(cs==='failing'?'crit':'warn');
  const prHTML=(t.linked_prs||[]).map(p=>'<div class="sd-row"><div class="k mono">'+esc(p.id)+'</div><div class="v"><b>'+esc(p.title)+'</b><div style="font-size:10px;color:#71717a">'+esc(p.branch||'')+' · '+esc(p.author||'')+(p.created?' · '+esc(p.created):'')+'</div><span class="sla-pill '+(p.status==='merged'?'ok':p.status==='draft'?'warn':'ok')+'">'+esc(p.status||'')+'</span> <span class="sla-pill '+ciCls(p.ci_status)+'">CI: '+esc(p.ci_status||'—')+'</span></div></div>').join('');
  const cmHTML=(t.comments||[]).map(c=>'<div class="sd-row"><div class="k">'+esc(c.author||'')+'<div style="font-size:10px;color:#71717a">'+esc(c.ts||'')+'</div></div><div class="v">'+esc(c.text||'').replace(/\n/g,'<br>')+'</div></div>').join('');
  const tr=t.test_results||{};
  const trBlock=Object.keys(tr).length?('<div class="sd-section"><h4>Test Results</h4>'+Object.entries(tr).map(([k,v])=>{const tot=Number(v.total)||0,p=Number(v.pass)||0,f=Number(v.fail)||0,sk=Number(v.skip)||0;const pct=tot?Math.round(p/tot*100):0;return '<div class="sd-row"><div class="k">'+esc(k)+'</div><div class="v"><span class="conf-bar"><i style="width:'+pct+'%;background:'+(f>0?'#dc2626':'#10b981')+'"></i></span> '+p+'/'+tot+' pass'+(f>0?' · <b style="color:#dc2626">'+f+' fail</b>':'')+(sk>0?' · '+sk+' skip':'')+'</div></div>'}).join('')+'</div>'):'';
  const dh=t.deployment_history||[];
  const dhBlock=dh.length?('<div class="sd-section"><h4>Deployment History</h4>'+dh.map(d=>'<div class="sd-row"><div class="k mono">'+esc(d.env||'')+'</div><div class="v"><b>'+esc(d.version||'')+'</b> <span style="color:#71717a">'+esc(d.ts||'')+'</span> <span class="sla-pill '+(d.status==='passed'?'ok':d.status==='failed'?'crit':'warn')+'">'+esc(d.status||'')+'</span>'+(d.note?'<div style="font-size:10px;color:#71717a">'+esc(d.note)+'</div>':'')+'</div></div>').join('')+'</div>'):'';
  const repro=t.steps_to_reproduce?('<div class="sd-section"><h4>Steps to Reproduce</h4><pre class="sd-log">'+esc(t.steps_to_reproduce)+'</pre>'+(t.expected||t.actual?'<div class="sd-row"><div class="k">Expected</div><div class="v">'+esc(t.expected||'—')+'</div></div><div class="sd-row"><div class="k">Actual</div><div class="v">'+esc(t.actual||'—')+'</div></div>':'')+(t.root_cause?'<div class="sd-row"><div class="k">Root Cause</div><div class="v">'+esc(t.root_cause)+'</div></div>':'')+'</div>'):'';
  document.getElementById('jdContent').innerHTML=
    '<div class="sd-head"><h3>'+esc(t.id)+' — '+esc(t.title||'')+'</h3><span class="sev '+esc(pri)+'">'+esc(pri)+'</span><span class="src-pill">'+esc(t.type||'')+'</span><span class="sla-pill '+(t.status==='blocked'?'crit':(t.status==='in_review'?'warn':'ok'))+'">'+esc((t.status||'').replace(/_/g,' '))+'</span></div>'
    +'<div class="sd-row"><div class="k">Reporter</div><div class="v">'+esc(t.reporter||'—')+'</div></div>'
    +'<div class="sd-row"><div class="k">Assignee</div><div class="v">'+esc(t.assignee||'—')+'</div></div>'
    +(t.source_alert ? '<div class="sd-row"><div class="k">Alert</div><div class="v">'+esc(t.source_alert)+'</div></div>' :
      '<div class="sd-row"><div class="k">Sprint</div><div class="v">'+esc(t.sprint||'—')+(t.story_points!=null?' · '+esc(t.story_points)+' pts':'')+'</div></div>')
    +(t.timeline ? '<div class="sd-section"><h4>Timeline</h4><p>'+esc(t.timeline)+'</p></div>' : '')
    +(t.handover ? '<div class="sd-section"><h4>Analyst handover</h4><p>'+esc(t.handover)+'</p></div>' : '')
    +(t.component?'<div class="sd-row"><div class="k">Component</div><div class="v mono">'+esc(t.component)+'</div></div>':'')
    +((t.labels||[]).length?'<div class="sd-row"><div class="k">Labels</div><div class="v">'+(t.labels||[]).map(l=>'<span class="mitre-pill">'+esc(l)+'</span>').join(' ')+'</div></div>':'')
    +(t.blocked_by?'<div class="sd-row"><div class="k">Blocked by</div><div class="v" style="color:#dc2626">'+esc(t.blocked_by)+'</div></div>':'')
    +'<div class="sd-section"><h4>Description</h4><div class="sd-fp" style="white-space:pre-wrap;background:#f9fafb;color:#111;border-color:#e5e7eb">'+esc(t.description||'')+'</div></div>'
    +repro
    +(prHTML?'<div class="sd-section"><h4>Linked PRs ('+ (t.linked_prs||[]).length+')</h4>'+prHTML+'</div>':'')
    +trBlock+dhBlock
    +(cmHTML?'<div class="sd-section"><h4>Comments ('+(t.comments||[]).length+')</h4>'+cmHTML+'</div>':'')
    +'<div class="sd-actions"><button class="sd-act invest" data-click="editTicket" data-arg="'+esc(t.id)+'">✎ Update Ticket</button></div>';
  document.getElementById('jd').classList.add('on');openModalA11y('jd');
}
function cjd(){document.getElementById('jd').classList.remove('on');closeModalA11y('jd')}
// ── Marketing: campaigns / A/B / calendar ────────────────────────
let _campaigns=[];
function _fmtNum(n){if(n==null||n==='')return '—';if(typeof n==='string')return esc(n);if(n>=1e6)return (n/1e6).toFixed(2)+'M';if(n>=1e3)return (n/1e3).toFixed(1)+'k';return Number(n).toLocaleString()}
function _fmtPct(n){if(n==null||n==='')return '—';if(typeof n==='string'&&n.endsWith('%'))return esc(n);return Number(n).toFixed(2)+'%'}
function _fmtMoney(n){if(n==null||n==='')return '—';return '£'+Number(n).toLocaleString('en-GB',{maximumFractionDigits:0})}
function renderCampaigns(camps){
  const body=document.querySelector('#w-tool .tp-body');if(!body)return;
  // summary
  const counts={in_progress:0,scheduled:0,completed:0,paused:0,draft:0};
  let totSpend=0,totBudget=0,totConv=0;
  camps.forEach(c=>{counts[c.status]=(counts[c.status]||0)+1;totSpend+=c.spend||0;totBudget+=c.budget||0;totConv+=Number((c.metrics||{}).conversions)||0});
  const summary='<div class="siem-summary">'
    +'<div class="sev-count critical">LIVE <span class="n">'+(counts.in_progress||0)+'</span></div>'
    +'<div class="sev-count high">SCHED <span class="n">'+(counts.scheduled||0)+'</span></div>'
    +'<div class="sev-count medium">DRAFT <span class="n">'+((counts.draft||0)+(counts.paused||0))+'</span></div>'
    +'<div class="sev-count resolved">DONE <span class="n">'+(counts.completed||0)+'</span></div>'
    +'<span class="sla-warning ok">'+_fmtMoney(totSpend)+' / '+_fmtMoney(totBudget)+' · '+totConv+' conv</span></div>';
  const rows=camps.map(c=>{
    const m=c.metrics||{};
    const flag=c.approval_status==='flagged';
    const rowStyle=flag?' style="background:#fef2f2"':'';
    const cnt=(c.ab_tests||[]).length;
    return '<tr role="button" tabindex="0" class="alert-row"'+rowStyle+' data-click="ocd" data-arg="'+esc(c.id)+'">'
      +'<td class="mono"><b>'+esc(c.id)+'</b></td>'
      +'<td><div style="font-weight:600">'+esc(c.name||'')+'</div><div style="font-size:10px;color:#71717a">'+esc(c.platform||'')+(c.tone?' · '+esc(c.tone):'')+'</div></td>'
      +'<td>'+(c.brand_colour?'<span style="display:inline-block;width:10px;height:10px;background:'+esc(c.brand_colour)+';border:1px solid #999;margin-right:4px;vertical-align:middle"></span><span class="mono">'+esc(c.brand_colour)+'</span>':'—')+'</td>'
      +'<td><span class="sla-pill '+(c.status==='in_progress'?'ok':c.status==='paused'||c.status==='draft'?'warn':c.status==='completed'?'ok':'warn')+'">'+esc((c.status||'').replace(/_/g,' '))+'</span>'+(flag?'<div style="font-size:10px;color:#dc2626;font-weight:600">⚠ flagged</div>':'')+'</td>'
      +'<td class="am">'+_fmtNum(m.impressions)+'</td>'
      +'<td class="am">'+_fmtPct(m.ctr)+'</td>'
      +'<td class="am">'+(m.cpa?_fmtMoney(m.cpa):'—')+'</td>'
      +'<td class="am">'+(m.roas!=null?Number(m.roas).toFixed(1)+'x':'—')+'</td>'
      +'<td class="am">'+_fmtMoney(c.spend||0)+(c.budget?'<div style="font-size:9.5px;color:#71717a">/ '+_fmtMoney(c.budget)+'</div>':'')+'</td>'
      +'<td>'+(cnt?'<span class="mitre-pill">'+cnt+' A/B</span>':'')+'<button data-click="ocum" data-arg="'+esc(c.id)+'" style="margin-left:4px;background:#0078d4;color:#fff;border:0;padding:3px 8px;border-radius:3px;font-size:10px;cursor:pointer">Update</button></td>'
      +'</tr>';
  }).join('');
  body.innerHTML=summary+'<div style="overflow:auto;max-height:calc(100% - 40px)"><table class="siem-tbl" id="toolTable"><thead><tr><th>ID</th><th>Campaign</th><th>Brand</th><th>Status</th><th>Impressions</th><th>CTR</th><th>CPA</th><th>ROAS</th><th>Spend</th><th></th></tr></thead><tbody>'+(rows||'<tr><td colspan="10" style="text-align:center;color:#999;padding:20px">No campaigns</td></tr>')+'</tbody></table></div>';
}
function renderAbTests(camps){
  const body=document.querySelector('#w-tool .tp-body');if(!body)return;
  const tests=[];camps.forEach(c=>(c.ab_tests||[]).forEach(t=>tests.push({...t,campaign_id:c.id,campaign_name:c.name,platform:c.platform})));
  if(!tests.length){body.innerHTML='<div style="padding:20px;text-align:center;color:#999">No A/B tests configured. Create variants on a campaign to start testing.</div>';return}
  // group by campaign
  const groups={};tests.forEach(t=>{groups[t.campaign_id]=groups[t.campaign_id]||{name:t.campaign_name,platform:t.platform,variants:[]};groups[t.campaign_id].variants.push(t)});
  let html='<div style="overflow:auto;padding:8px"><table class="siem-tbl" id="toolTable" style="margin:0"><thead><tr><th>Variant</th><th>Impr/Sent</th><th>Clicks/Opens</th><th>CTR/OR</th><th>Conv</th><th>Status</th></tr></thead><tbody>';
  Object.entries(groups).forEach(([cid,g])=>{
    html+='<tr style="background:#f3f4f6;font-weight:600"><td colspan="6" style="padding:8px"><span class="mono">'+esc(cid)+'</span> · '+esc(g.name)+' · '+esc(g.platform||'')+'</td></tr>';
    const winner=g.variants.reduce((w,v)=>(((v.ctr||0)>(w?.ctr||-1)||(v.open_rate||0)>(w?.open_rate||-1))?v:w),null);
    g.variants.forEach(v=>{
      const isWin=winner&&v.id===winner.id&&((v.ctr||0)>0||(v.open_rate||0)>0);
      html+='<tr'+(isWin?' style="background:#ecfdf5"':'')+'>'
        +'<td>'+esc(v.variant||v.id||'')+(isWin?' <span class="mitre-pill" style="background:#10b981;color:#fff">WINNER</span>':'')+'</td>'
        +'<td class="am">'+_fmtNum(v.impressions||v.sent||0)+'</td>'
        +'<td class="am">'+_fmtNum(v.clicks||v.opens||0)+'</td>'
        +'<td class="am">'+_fmtPct(v.ctr||v.open_rate)+'</td>'
        +'<td class="am">'+_fmtNum(v.conversions||0)+'</td>'
        +'<td><span class="sla-pill '+(v.winner_status==='winner_pending_significance'?'ok':'warn')+'">'+esc((v.winner_status||'pending').replace(/_/g,' '))+'</span></td>'
        +'</tr>';
    });
  });
  html+='</tbody></table></div>';
  body.innerHTML=html;
}
function renderCalendar(items){
  const body=document.querySelector('#w-tool .tp-body');if(!body)return;
  if(!items.length){body.innerHTML='<div style="padding:20px;text-align:center;color:#999">No content calendar items.</div>';return}
  // group by date
  const byDate={};items.forEach(it=>{byDate[it.date]=byDate[it.date]||[];byDate[it.date].push(it)});
  const dates=Object.keys(byDate).sort();
  const channelColour={LinkedIn:'#0a66c2',Twitter:'#1da1f2',Instagram:'#e1306c',TikTok:'#000',YouTube:'#ff0000',Email:'#10b981','On-site':'#64748b',Webinar:'#8b5cf6'};
  let html='<div style="overflow:auto;padding:8px"><table class="siem-tbl" id="toolTable" style="margin:0"><thead><tr><th>Date</th><th>Channel</th><th>Type</th><th>Title</th><th>Status</th><th>Owner</th><th>Campaign</th></tr></thead><tbody>';
  dates.forEach(d=>{
    byDate[d].forEach((it,idx)=>{
      const col=channelColour[it.channel]||'#64748b';
      const flag=it.status==='flagged';
      html+='<tr'+(flag?' style="background:#fef2f2"':'')+'>'
        +'<td class="mono">'+(idx===0?esc(d):'')+'</td>'
        +'<td><span class="mitre-pill" style="background:'+col+';color:#fff;border:0">'+esc(it.channel||'')+'</span></td>'
        +'<td>'+esc(it.asset_type||'')+'</td>'
        +'<td>'+esc(it.title||'')+'</td>'
        +'<td><span class="sla-pill '+(it.status==='published'?'ok':it.status==='flagged'?'crit':it.status==='scheduled'?'ok':'warn')+'">'+esc((it.status||'').replace(/_/g,' '))+'</span></td>'
        +'<td>'+esc(it.assignee||'unassigned')+'</td>'
        +'<td class="mono">'+esc(it.campaign_id||'—')+'</td>'
        +'</tr>';
    });
  });
  html+='</tbody></table></div>';
  body.innerHTML=html;
}
function ocd(id){
  const c=_campaigns.find(x=>x.id===id);if(!c)return;
  const m=c.metrics||{};
  const ab=(c.ab_tests||[]).map(v=>'<div class="sd-row"><div class="k">'+esc(v.variant||v.id||'')+'</div><div class="v">Impr/Sent: '+_fmtNum(v.impressions||v.sent||0)+' · CTR/OR: '+_fmtPct(v.ctr||v.open_rate)+' · Conv: '+_fmtNum(v.conversions||0)+' <span class="sla-pill warn">'+esc((v.winner_status||'pending').replace(/_/g,' '))+'</span></div></div>').join('');
  const cb=(c.creator_briefs||[]).map(b=>'<div class="sd-row"><div class="k">'+esc(b.creator||'')+'</div><div class="v">'+esc(b.platform||'')+' · '+_fmtNum(b.followers||0)+' followers · '+_fmtMoney(b.fee||0)+' · <span class="sla-pill '+(b.status==='signed'?'ok':b.status==='declined'?'crit':'warn')+'">'+esc((b.status||'').replace(/_/g,' '))+'</span><div style="font-size:10px;color:#71717a">'+esc(b.deliverable||'')+'</div></div></div>').join('');
  const flagBanner=c.approval_status==='flagged'?'<div class="sd-banner bad">⚠ Flagged'+(c.approval_note?': '+esc(c.approval_note):'')+'</div>':'';
  document.getElementById('jdContent').innerHTML=
    '<div class="sd-head"><h3>'+esc(c.id)+' — '+esc(c.name||'')+'</h3><span class="src-pill">'+esc(c.platform||'')+'</span><span class="sla-pill '+(c.status==='in_progress'?'ok':c.status==='completed'?'ok':'warn')+'">'+esc((c.status||'').replace(/_/g,' '))+'</span></div>'
    +flagBanner
    +'<div class="sd-row"><div class="k">Tone</div><div class="v">'+esc(c.tone||'—')+'</div></div>'
    +'<div class="sd-row"><div class="k">Audience</div><div class="v">'+esc(c.target_audience||'—')+'</div></div>'
    +'<div class="sd-row"><div class="k">Schedule</div><div class="v">'+esc(c.scheduled||c.launch_date||'—')+(c.end_date?' → '+esc(c.end_date):'')+'</div></div>'
    +'<div class="sd-row"><div class="k">Budget</div><div class="v">'+_fmtMoney(c.spend||0)+' / '+_fmtMoney(c.budget||0)+(c.budget?' ('+Math.round(((c.spend||0)/c.budget)*100)+'%)':'')+'</div></div>'
    +'<div class="sd-row"><div class="k">Approval</div><div class="v">'+esc(c.approval_status||'—')+(c.approver?' · '+esc(c.approver):'')+'</div></div>'
    +'<div class="sd-section"><h4>Performance</h4>'
    +'<div class="sd-row"><div class="k">Impressions</div><div class="v">'+_fmtNum(m.impressions)+'</div></div>'
    +'<div class="sd-row"><div class="k">Clicks</div><div class="v">'+_fmtNum(m.clicks)+'</div></div>'
    +'<div class="sd-row"><div class="k">CTR</div><div class="v">'+_fmtPct(m.ctr)+'</div></div>'
    +'<div class="sd-row"><div class="k">Conversions</div><div class="v">'+_fmtNum(m.conversions||0)+'</div></div>'
    +(m.cpa?'<div class="sd-row"><div class="k">CPA</div><div class="v">'+_fmtMoney(m.cpa)+'</div></div>':'')
    +(m.roas!=null?'<div class="sd-row"><div class="k">ROAS</div><div class="v">'+Number(m.roas).toFixed(2)+'x</div></div>':'')
    +(m.engagement_rate?'<div class="sd-row"><div class="k">Engagement</div><div class="v">'+_fmtPct(m.engagement_rate)+'</div></div>':'')
    +'</div>'
    +(ab?'<div class="sd-section"><h4>A/B Variants ('+(c.ab_tests||[]).length+')</h4>'+ab+'</div>':'')
    +(cb?'<div class="sd-section"><h4>Creator Briefs</h4>'+cb+'</div>':'')
    +'<div class="sd-actions"><button class="sd-act invest" data-click="editCampaign" data-arg="'+esc(c.id)+'">✎ Update Campaign</button></div>';
  document.getElementById('jd').classList.add('on');openModalA11y('jd');
}
