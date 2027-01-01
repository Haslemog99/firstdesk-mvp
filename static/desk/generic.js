function toolFrame(id) {
  return desk.windows.frames.get('tool-' + id);
}

async function openGenericTool(toolId, frame) {
  const {tool} = await api.get('/api/tool/' + encodeURIComponent(toolId));
  if (!frame.element.isConnected) return;
  if (!tool) throw new Error('Tool not found');
  frame.body.innerHTML = '<div class="gt-shell"><div class="gt-toolbar"><span class="nm"></span>' +
    '<span class="pill"></span><span class="prog"></span></div><div class="gt-body"></div></div>';
  frame.body.querySelector('.nm').textContent = tool.name;
  frame.body.querySelector('.pill').textContent = tool.tool_type;
  renderGenericTool(tool);
}

function _gtFlash(frame, message, kind = '') {
  const flash = document.createElement('div');
  flash.className = 'gt-flash ' + kind;
  flash.textContent = message;
  frame.body.append(flash);
  setTimeout(() => flash.remove(), 2200);
}

async function gtAction(toolId, action, params) {
  const frame = toolFrame(toolId);
  if (!frame) return;
  const data = await api.post('/api/tool/' + encodeURIComponent(toolId) + '/action', {action, params})
    .catch(() => null);
  if (!data || !frame.element.isConnected) return;
  if (data.tool) renderGenericTool(data.tool);
  const result = data.result || {};
  const points = result.points_delta || 0;
  const delta = points ? ' (' + (points > 0 ? '+' : '') + points + 'pts)' : '';
  _gtFlash(frame, (result.message || 'Saved').slice(0, 160) + delta, points < 0 ? 'err' : 'ok');
  if (result.manager_feedback) toast('Manager flagged your edit — check Mail', 'error');
  if (points) uc();
  li();
  return data;
}

function renderGenericTool(t) {
  const frame = toolFrame(t.tool_id);
  if (!frame) return;
  frame.tool = t;
  const b = frame.body.querySelector('.gt-body');
  const p=t.tool_type;
  const prog=_progressFromData(t);
  frame.body.querySelector('.prog').textContent=prog.total?`${prog.done}/${prog.total} resolved`:'';
  if(p==='table')return renderTable(t,b);
  if(p==='sql')return renderSQL(t,b);
  if(p==='kanban')return renderKanban(t,b);
  if(p==='dashboard')return renderDashboard(t,b);
  if(p==='alerts')return renderAlerts(t,b);
  if(p==='editor')return renderEditor(t,b);
  if(p==='terminal')return renderTerminal(t,b);
  if(p==='crm')return renderCRM(t,b);
  b.innerHTML=`<div class="gt-empty">Unknown tool type: ${esc(p)}</div>`;
}
function _progressFromData(t){const d=t.data||{};const p=t.tool_type;
  if(p==='table'){const ec=d.expected_corrections||[];return{done:ec.filter(c=>c.done).length,total:ec.length}}
  if(p==='sql'){const ch=d.challenges||[];return{done:ch.filter(c=>c.done).length,total:ch.length}}
  if(p==='kanban'){const cs=(d.cards||[]).filter(c=>c.expected_column);return{done:cs.filter(c=>c.column===c.expected_column).length,total:cs.length}}
  if(p==='dashboard'){const qs=d.questions||[];return{done:qs.filter(q=>q.done).length,total:qs.length}}
  if(p==='alerts'){const al=d.alerts||[];return{done:al.filter(a=>a.status&&a.status!=='open').length,total:al.length}}
  if(p==='editor'||p==='terminal')return{done:d.solved?1:0,total:1}
  if(p==='crm'){const cs=(d.contacts||[]).filter(c=>c.expected_stage);return{done:cs.filter(c=>c.stage===c.expected_stage).length,total:cs.length}}
  return{done:0,total:0}
}
function renderTable(t,b){
  const d=t.data||{};const cols=d.columns||[];const rows=d.rows||[];
  const ec=d.expected_corrections||[];
  const cellExp=(r,c)=>ec.find(x=>x.row===r&&x.column===c);
  let html='<div class="gt-section"><table class="gt-table"><thead><tr><th>#</th>'+cols.map(c=>`<th>${esc(c)}</th>`).join('')+'</tr></thead><tbody>';
  rows.forEach((row,ri)=>{
    html+=`<tr><td class="fixed">${ri+1}</td>`;
    cols.forEach((c,ci)=>{
      const v=row[ci]==null?'':row[ci];const x=cellExp(ri,c);
      const cls=x?(x.done?'fixed':''):'';
      const tooltip=x?` title="Expected: ${esc(String(x.expected_value))}"`:'';
      html+=`<td class="${cls}"${tooltip}><input value="${esc(String(v))}" data-row="${ri}" data-col="${esc(c)}" data-change="tgTableUpd" data-arg="${esc(t.tool_id)}" ${x&&x.done?'disabled':''}></td>`;
    });
    html+='</tr>';
  });
  html+='</tbody></table></div>';
  if(ec.length){const open=ec.filter(c=>!c.done);html+='<div class="gt-section"><h4>Open corrections</h4>'+
    (open.length?open.map(c=>`<div style="font-size:11px;color:#52525b;margin-bottom:3px">• Row ${Number(c.row)+1}, ${esc(c.column)} — <i>${esc(c.label||'')}</i></div>`).join(''):'<div class="gt-empty">All corrections applied. Nice work.</div>')+'</div>'}
  b.innerHTML=html;
}
window.tgTableUpd=function(toolId,inp){
  const r=parseInt(inp.dataset.row,10);const c=inp.dataset.col;let v=inp.value;
  if(v!==''&&!isNaN(parseFloat(v))&&isFinite(v))v=parseFloat(v);
  gtAction(toolId,'update_cell',{row:r,column:c,value:v});
}
function renderSQL(t,b){
  const d=t.data||{};
  const sch=(d.schema||[]).map(tab=>`<div class="t">${esc(tab.name)}</div>`+(tab.columns||[]).map(c=>`<div class="c">${esc(c.name)} <span style="color:#999">${esc(c.type)}</span></div>`).join('')).join('');
  const ch=(d.challenges||[]).map(c=>`<div class="ch ${c.done?'done':''}">${esc(c.prompt)}${c.hint?` <span style="color:#999">— ${esc(c.hint)}</span>`:''} <b>(${esc(c.points)}pts)</b></div>`).join('');
  b.innerHTML=`<div class="gt-sql"><div class="schema"><div style="font-weight:700;text-transform:uppercase;font-size:10px;letter-spacing:0.06em;color:#52525b;margin-bottom:6px">${esc(d.engine||'sql')}</div>${sch||'<div style="color:#999">no schema</div>'}</div>
  <div class="editor"><textarea data-field="gtSqlIn" aria-label="Query" placeholder="SELECT * FROM ...">${esc(((t.data||{}).last_query)||'')}</textarea>
  <div style="display:flex;gap:6px;align-items:center"><button class="gt-btn pri" data-click="tgSqlRun" data-arg="${esc(t.tool_id)}">Run query</button><span style="font-size:10px;color:#71717A">Read-only sandbox</span></div>
  ${ch?`<div class="gt-section"><h4>Challenges</h4>${ch}</div>`:''}
  <div class="out" data-field="gtSqlOut" aria-label="Query output">-- query output appears here --</div></div></div>`;
}
window.tgSqlRun=async function(toolId){
  const q=(toolFrame(toolId)?.body.querySelector('[data-field=gtSqlIn]')||{}).value||'';
  const out=toolFrame(toolId)?.body.querySelector('[data-field=gtSqlOut]');if(out)out.textContent='running...';
  const d=await gtAction(toolId,'run_query',{query:q});
  const output = toolFrame(toolId)?.body.querySelector('[data-field=gtSqlOut]');
  if (output) output.textContent = d?.result?.message || 'No output';
}
function _kbColKind(name){const n=String(name||'').toLowerCase().replace(/[^a-z]/g,'');if(n.includes('backlog')||n.includes('triage')||n.includes('intake'))return'backlog';if(n.includes('todo')||n==='open'||n.includes('next')||n.includes('selected')||n.includes('queued'))return'todo';if(n.includes('progress')||n.includes('doing')||n.includes('active')||n.includes('wip'))return'inprogress';if(n.includes('review')||n.includes('qa')||n.includes('test')||n.includes('approval')||n.includes('blocked'))return'review';if(n.includes('done')||n.includes('closed')||n.includes('complete')||n.includes('shipped')||n.includes('live'))return'done';return'backlog'}
function _kbKey(id,i){const s=String(id||'').toUpperCase().replace(/[^A-Z0-9]/g,'');if(/^[A-Z]+-?\d+$/.test(s))return s.replace(/^([A-Z]+)/,'$1-');return 'CARD-'+String(i+1).padStart(3,'0')}
function _kbInitials(name){if(!name)return'';const parts=String(name).trim().split(/\s+/);return((parts[0]||'')[0]||'').toUpperCase()+((parts[1]||'')[0]||'').toUpperCase()}
function renderKanban(t,b){
  const d=t.data||{};const cols=d.columns||[];const cards=d.cards||[];const wipLimit=d.wip_limit||5;
  let html='<div class="gt-kanban">';
  cards.forEach((c,i)=>{if(!c._k)c._k=_kbKey(c.id,i)});
  cols.forEach(c=>{
    const kind=_kbColKind(c);
    const colCards=cards.filter(x=>x.column===c);
    const overWip=kind==='inprogress'&&colCards.length>wipLimit;
    html+=`<div class="gt-kcol" data-col="${esc(c)}" data-col-kind="${kind}" data-dragover="dragStyle" data-dragleave="dragStyle" data-drop="tgKanbanDrop" data-arg="${esc(t.tool_id)}" data-item="${esc(c)}"><h5><span>${esc(c)}</span><span class="ct">${colCards.length}</span>${overWip?'<span class="wip">⚠ WIP</span>':''}</h5>`;
    if(!colCards.length){html+='<div class="gt-kcol-empty">Drop cards here</div>'}
    colCards.forEach((card,idx)=>{
      const correct=card.expected_column&&card.column===card.expected_column;
      const pri=String(card.priority||'').toLowerCase();
      const isDone=kind==='done';
      const pts=card.story_points||card.points||card.sp;
      const owner=card.owner||card.assignee||card.assigned_to;
      html+=`<div class="gt-kcard pri-${esc(pri)} ${isDone?'done':''}" draggable="true" data-dragstart="tgKanbanDrag" data-arg="${esc(card.id)}" data-dragend="dragStyle">${correct?'<span class="ok" title="Correct column">✓</span>':''}<div class="row1"><div class="t">${esc(card.title||card.id)}</div>${pts?`<span class="sp" title="Story points">${esc(String(pts))}</span>`:''}</div>${card.desc?`<div class="d">${esc(card.desc)}</div>`:''}<div class="ftr">${pri?`<span class="pr ${esc(pri)}">${esc(pri)}</span>`:''}<span class="key">${esc(card._k)}</span>${owner?`<span class="as" title="${esc(owner)}">${esc(_kbInitials(owner))}</span>`:''}</div></div>`;
    });
    html+='</div>';
  });
  html+='</div>';b.innerHTML=html;
}
window.tgKanbanDrag=function(ev,id,el){ev.dataTransfer.setData('text/plain',id);if(el)setTimeout(()=>el.classList.add('dragging'),0)}
window.tgKanbanDrop=function(ev,toolId,toCol){ev.preventDefault();document.querySelectorAll('.gt-kcol-drop-target').forEach(el=>el.classList.remove('gt-kcol-drop-target'));document.querySelectorAll('.gt-kcard.dragging').forEach(el=>el.classList.remove('dragging'));const id=ev.dataTransfer.getData('text/plain');if(id)gtAction(toolId,'move_card',{card_id:id,to_column:toCol})}
function renderDashboard(t,b){
  const d=t.data||{};
  const metrics=(d.metrics||[]).map(m=>`<div class="gt-metric"><div class="l">${esc(m.label||'')}</div><div class="v">${esc(String(m.value))}</div>${m.trend?`<div class="tr">${esc(m.trend)}</div>`:''}</div>`).join('');
  const chartHtml=(d.charts||[]).map(ch=>{const max=Math.max(1,...(ch.series||[]).map(s=>+s.value||0));return `<div class="chart"><h5>${esc(ch.title||'')}</h5>`+(ch.series||[]).map(s=>`<div class="row"><div class="lbl">${esc(s.label)}</div><div class="gt-bar" style="flex:1;width:${Math.round((+s.value||0)/max*100)}%;max-width:60%"></div><div class="val">${esc(String(s.value))}</div></div>`).join('')+'</div>'}).join('');
  const qs=(d.questions||[]).map(q=>`<div class="gt-q ${q.done?'done':''}"><div class="pr">${esc(q.prompt)}${q.points?` <span style="color:#71717A;font-weight:500">(+${esc(q.points)}pts)</span>`:''}</div>${q.done?'<div style="font-size:10.5px;color:#16A34A">resolved</div>':`<form data-submit="tgDashAns" data-arg="${esc(t.tool_id)}" data-item="${esc(q.id)}"><input placeholder="Your answer" required><button class="gt-btn pri" type="submit">Submit</button></form>`}</div>`).join('');
  b.innerHTML=`<div class="gt-section"><div class="gt-dash">${metrics||'<div class="gt-empty">No metrics</div>'}</div></div>${chartHtml?`<div class="gt-section gt-charts">${chartHtml}</div>`:''}${qs?`<div class="gt-section"><h4>Questions</h4>${qs}</div>`:''}`;
}
window.tgDashAns=function(toolId,qid,form){const inp=form.querySelector('input');let v=inp.value;if(v!==''&&!isNaN(parseFloat(v))&&isFinite(v))v=parseFloat(v);gtAction(toolId,'answer_question',{question_id:qid,answer:v})}
function renderAlerts(t,b){
  const d=t.data||{};const alerts=d.alerts||[];
  let html='<div class="gt-alerts">';
  alerts.forEach(a=>{
    const done=a.status&&a.status!=='open';
    html+=`<div class="a ${esc(a.severity||'')} ${done?'done':''}"><div class="meta"><span>${esc(a.severity||'')}</span><span>${esc(a.id)}</span><span style="margin-left:auto">${esc(a.status||'open')}</span></div><div class="ttl">${esc(a.title||'')}</div><div class="det">${esc((a.details||'').slice(0,240))}</div>${done?'':`<div class="acts"><button class="gt-btn" data-click="tgAlertAct" data-arg="${esc(t.tool_id)}" data-item="${esc(a.id)}" data-option="investigate">Take Ownership</button><button class="gt-btn pri" data-click="tgAlertAct" data-arg="${esc(t.tool_id)}" data-item="${esc(a.id)}" data-option="escalate">Escalate to Tier 2</button><button class="gt-btn danger" data-click="tgAlertAct" data-arg="${esc(t.tool_id)}" data-item="${esc(a.id)}" data-option="resolve">Close — False Positive</button></div>`}</div>`;
  });
  if(!alerts.length)html+='<div class="gt-empty">No alerts</div>';
  html+='</div>';b.innerHTML=html;
}
window.tgAlertAct=function(toolId,id,action){gtAction(toolId,'triage',{alert_id:id,action})}
function renderEditor(t,b){
  const d=t.data||{};const files=d.files||[];const cur=files.find(f=>f.name===t._activeFile)||files[0];
  if(!cur){b.innerHTML='<div class="gt-empty">No files</div>';return}
  const fileList=files.map(f=>`<div role="button" tabindex="0" class="f ${cur===f?'on':''}" data-click="tgEditorPick" data-arg="${esc(t.tool_id)}" data-item="${esc(f.name)}">${esc(f.name)}${f.readonly?' 🔒':''}</div>`).join('');
  b.innerHTML=`<div class="gt-editor"><div class="files">${fileList}</div><div class="pane">${d.instructions?`<div class="ins">${esc(d.instructions)}</div>`:''}<textarea data-field="gtEdTa" aria-label="Source code" ${cur.readonly?'readonly':''}>${esc(cur.content||'')}</textarea><div style="display:flex;gap:6px;align-items:center"><button class="gt-btn pri" data-click="tgEditorSubmit" data-arg="${esc(t.tool_id)}" data-item="${esc(cur.name)}" ${d.solved?'disabled':''}>${d.solved?'Submitted ✓':'Submit for review'}</button><span style="font-size:10px;color:#71717A">Language: ${esc(d.language||'plain')}</span></div></div></div>`;
}
window.tgEditorPick=function(toolId,name){const t=toolFrame(toolId)?.tool;if(t){t._activeFile=name;renderGenericTool(t)}}
window.tgEditorSubmit=function(toolId,fname){const ta=toolFrame(toolId)?.body.querySelector('[data-field=gtEdTa]');const c=ta?ta.value:'';gtAction(toolId,'submit_code',{file:fname,content:c})}
function renderTerminal(t,b){
  const d=t.data||{};
  const sb=(d.scrollback||[]).map(e=>esc(e.output||'')).join('\n');
  b.innerHTML=`<div class="gt-term">${d.challenge?`<div class="ch">Challenge: ${esc(d.challenge)}</div>`:''}<div class="scrl" data-field="gtTermSc" aria-label="Output">${sb||'(no commands run yet)'}</div><div class="input-row"><span>$</span><input data-field="gtTermIn" aria-label="Command" placeholder="${esc(d.shell||'bash')} command..." data-keydown="tgTermRun" data-arg="${esc(t.tool_id)}"></div></div>`;
  const sc=b.querySelector('[data-field=gtTermSc]');if(sc)sc.scrollTop=sc.scrollHeight;
}
window.tgTermRun=async function(toolId){const inp=toolFrame(toolId)?.body.querySelector('[data-field=gtTermIn]');const c=(inp&&inp.value||'').trim();if(!c)return;if(inp)inp.value='';await gtAction(toolId,'run_command',{command:c})}
function renderCRM(t,b){
  const d=t.data||{};const stages=d.stages||[];const contacts=d.contacts||[];
  const stalled=d.stalled_threshold_days||14;
  let html=`<div class="gt-crm"><div class="stages">${stages.map(s=>esc(s)).join(' → ')}</div>`;
  contacts.forEach(c=>{
    const isStalled=(c.last_contact_days||0)>stalled;
    const expectedMet=c.expected_stage&&c.stage===c.expected_stage;
    html+=`<div class="c ${isStalled?'stalled':''} ${expectedMet?'expected-met':''}"><div><div class="nm">${esc(c.name||'')}</div><div class="co">${esc(c.company||'')} · last touched ${esc(c.last_contact_days||0)}d ago${c.value?' · £'+(+c.value).toLocaleString():''}</div></div><div class="stage"><select data-change="tgCrmAdv" data-arg="${esc(t.tool_id)}" data-item="${esc(c.id)}">${stages.map(s=>`<option value="${esc(s)}" ${s===c.stage?'selected':''}>${esc(s)}</option>`).join('')}</select></div><div style="font-size:10px;color:#71717A">${esc(c.owner||'')}</div></div>`;
  });
  if(!contacts.length)html+='<div class="gt-empty">No contacts</div>';
  html+='</div>';b.innerHTML=html;
}
window.tgCrmAdv=function(toolId,cid,stage){gtAction(toolId,'advance_stage',{contact_id:cid,stage})}
