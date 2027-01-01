import {button, el, empty, section, toolbar} from './ui.js';

// Older simulations keep the same evidence endpoints as the original desk.
// Build the forms per window so Training and IT setup can be open together.
function form(frame, heading, content, label, submit) {
  const actions = el('div', 'desk-actions', button(label, async () => {
    await submit();
    if (!frame.element.isConnected) return;
    desk.windows.hide(frame, true);
    await desk.refresh();
  }, 'primary'));
  frame.body.replaceChildren(toolbar(heading), el('div', 'desk-reading', ...content, actions));
}

function input(label, value = '') {
  const node = el('input');
  node.autocomplete = 'off';
  node.value = value;
  const field = el('label', 'starter-field', label, node);
  return {field, node};
}

async function starter(frame) {
  const data = await api.get('/api/hr/onboarding');
  const fields = {
    sort_code: input('Sort code'), account_number: input('Account number'),
    emergency_name: input('Emergency contact name'), emergency_phone: input('Emergency contact phone'),
  };
  const confirm = el('input');
  confirm.type = 'checkbox';
  form(frame, 'New starter', [
    section('Payroll and emergency contact',
      el('p', '', 'Use fictional UK details for this simulation.'),
      data.submitted && el('p', '', 'HR received your last submission.'),
      ...Object.values(fields).map(item => item.field),
      el('label', 'starter-check', confirm, 'I confirm I have the right to work in the UK')),
  ], 'Submit checklist', async () => {
    const values = {};
    for (const [key, {node}] of Object.entries(fields)) {
      values[key] = node.value.trim();
      if (!values[key]) {
        node.focus();
        throw new Error('Complete every field.');
      }
    }
    if (!confirm.checked) throw new Error('Confirm right to work.');
    await api.post('/api/hr/onboarding', {...values, right_to_work: true});
    toast('Checklist submitted to ' + desk.name('hr'), 'success');
  });
}

async function checklist(frame, kind, title) {
  const url = '/api/checklist/' + kind;
  const data = await api.get(url);
  if (!data.items.length) {
    frame.body.replaceChildren(empty(title, 'No steps required for your role.'));
    return;
  }
  const rows = data.items.map(item => {
    const box = el('input');
    box.type = 'checkbox';
    box.checked = data.submitted || data.completed_ids?.includes(item.id);
    box.value = item.id;
    return el('label', 'starter-check', box, item.title);
  });
  form(frame, title, [section(data.submitted ? 'Already submitted' : 'Confirm completed steps', ...rows)],
    'Mark complete', async () => {
      const selected = frame.body.querySelectorAll('input:checked');
      await api.post(url, {completed_ids: Array.from(selected, node => node.value)});
      toast(title + ' submitted', 'success');
    });
}

async function drive(frame) {
  const data = await api.get('/api/files');
  const folder = input('Folder', data.default_folder);
  const name = input('Filename', data.default_filename || 'note.md');
  const files = data.saves.map(file => el('li', '', file.folder + '/' + file.filename));
  form(frame, 'Shared drive', [
    files.length > 0 && section('Saved', el('ul', '', ...files)),
    section('File a copy', folder.field, name.field),
  ], 'Save', async () => {
    const details = {folder: folder.node.value.trim(), filename: name.node.value.trim()};
    if (!details.folder || !details.filename) throw new Error('Folder and filename required.');
    await api.post('/api/files', details);
    toast('Saved ' + details.filename + ' to ' + details.folder, 'success');
  });
}

async function history(frame) {
  const data = await api.get('/api/ci');
  frame.body.replaceChildren(toolbar(data.title + ' · #' + data.run),
    el('div', 'desk-reading', section('Builds', el('p', '', data.summary),
      ...data.runs.map(run => el('p', '', el('strong', '', '#' + run.id + ' · ' + run.result), ' ', run.note)))));
}

function tool(key, name, icon) {
  return {
    key, name, icon, shortcut: true,
    activate() {
      api.post('/api/track', {kind: 'tool_switch', ref: key}, {silent: true}).catch(() => {});
    },
    mount(frame) {
      const panel = el('div', 'tp-body');
      const actions = [];
      if (_SAGE_TYPES.includes(key)) {
        actions.push(button('Flag discrepancy', ofm));
        if (['bank', 'ledger', 'tb', 'journals'].includes(key)) actions.push(button('Post journal', ojm, 'primary'));
      }
      const root = el('div', 'tp', panel);
      frame.body.append(el('div', 'wb', toolbar(name, ...actions), root));
      if (key === 'siem') {
        frame.sort = {key: 'sev', dir: 1};
        frame.slaTimer = setInterval(() => refreshSignalTimes(frame), 30000);
        frame.dispose = () => {
          clearInterval(frame.slaTimer);
          clearInterval(frame.mttrTimer);
        };
      }
      frame.refresh = () => loadTool(key);
      return frame.refresh();
    },
  };
}

export function legacyApps(desk) {
  const apps = [
    {key: 'forms', name: 'New starter', icon: 'hr', mount: starter},
    {key: 'training', name: 'Training', icon: 'learn', mount: frame => checklist(frame, 'training', 'Training')},
    {key: 'setup', name: 'IT setup', icon: 'service', mount: frame => checklist(frame, 'it_setup', 'IT setup')},
    {key: 'drive', name: 'Shared drive', icon: 'folder', mount: drive},
  ];
  if (desk.space.career === 'cybersecurity') {
    apps.push(tool('siem', 'Signalwatch SIEM', 'siem'), tool('edr', 'Endpoints', 'service'),
      tool('tickets', 'Incident board', 'records'));
  } else if (!desk.role) {
    if (desk.space.career === 'developer') {
      apps.push(tool('jira', 'Ticket board', 'records'),
        {key: 'ci', name: 'Build history', icon: 'activity', mount: history});
    } else if (desk.space.career === 'accountant') {
      for (const key of _SAGE_TYPES) apps.push(tool(key, _SAGE_LABELS[key], 'records'));
    } else if (desk.space.career === 'marketing') {
      apps.push(tool('campaigns', 'Campaigns', 'campaigns'), tool('abtests', 'A/B tests', 'records'),
        tool('contentCalendar', 'Content calendar', 'calendar'));
    }
  }
  return apps;
}
