import {button, chooser, dialog, downloadCSV, el, empty, pill, searchBox, section, table, title, toolbar} from './ui.js';
import {properties} from './records.js';

const reasons = [
  ['wrong_period', 'Wrong period'],
  ['missing_approver', 'Missing approver'],
  ['insufficient_source', 'Insufficient source context'],
  ['wrong_scope', 'Wrong scope'],
];

function artifact(item) {
  const {columns, rows, ...details} = item.artifact;
  if (columns && rows) {
    return section(details.filename,
      table(columns.map(title), rows),
      button('Export evidence', () => downloadCSV(item.ev_id, columns, rows)));
  }
  return section(title(details.type) + ' · Submitted copy', properties(details));
}

async function update(desk, path, body = {}) {
  const result = await api.post('/api/grc/' + path, body, {silent: true});
  toast(result.message || 'Request recorded', 'success');
  await desk.refresh();
  uc();
}

function review(desk, item, accept) {
  const fields = [
    {key: 'rationale', kind: 'textarea', label: 'Checks performed and rationale · at least 20 characters', limit: 2000},
  ];
  if (!accept) fields.unshift({key: 'reason', label: 'Reason for return', kind: 'select', options: reasons});
  const label = accept ? 'Accept evidence' : 'Return to owner';
  dialog({
    heading: label, subtitle: item.ev_id + ' · ' + item.label, fields, submit: label,
    save: values => update(desk, item.control_id + '/evidence/' + item.ev_id + '/verdict', {
      verdict: accept ? 'accept' : 'reject', rationale: values.rationale, reject_reason: values.reason,
    }),
  });
}

function showRequest(desk, item) {
  const step = item.chase_state || 0;
  const buttons = ['Send request', 'Send reminder', 'Escalate to manager'];
  const open = ['not_started', 'requested', 'chasing'].includes(item.status);
  const record = desk.space.records.find(r => r.id === 'RETURN-' + item.pbc_id);
  return [
    el('p', 'desk-subtle', item.owner + ' · Due day ' + item.due_day),
    section('Controls', el('div', 'desk-links', item.control_ids.map(key =>
      button(key, () => desk.open('compliance', key))))),
    section('Correspondence', table(['Day', 'Action'], item.chase_log.map(entry => [entry.day, title(entry.action)]))),
    record && desk.recordButton(record.id),
    open && step < 3 && button(buttons[step], () => update(desk, item.pbc_id + '/' +
      ['request', 'remind', 'escalate'][step]), 'primary'),
    open && step === 3 && el('p', 'desk-callout', 'Escalated · Waiting for the control owner.'),
  ];
}

function showControl(desk, item) {
  const {owner, framework_refs, frequency, evidence_due_day, in_scope_systems, last_tested} = item;
  return [
    el('p', 'desk-copy', item.description),
    properties({owner, frequency, framework_refs, in_scope_systems, last_tested,
      evidence_due: evidence_due_day ? 'Day ' + evidence_due_day : 'Continuous monitoring'}),
    item.evidence_items.length > 0 && section('Evidence', item.evidence_items.map(e =>
      button(e.ev_id + ' · ' + e.label + ' →', () => desk.open('compliance', e.ev_id), 'desk-record'))),
    section('Test history', table(['Period', 'Result'], item.test_history.map(h => [h.period, pill(h.result)]))),
    ...desk.space.records.filter(r => r.fields.control === item.control_id).map(r => desk.recordButton(r.id)),
  ];
}

function showEvidence(desk, item) {
  const buttons = el('div', 'desk-actions',
    button('Accept evidence', () => review(desk, item, true), 'primary'),
    button('Return to owner', () => review(desk, item, false)));
  return [
    el('p', 'desk-subtle', item.submitted_by + ' · Submitted day ' + item.submitted_day),
    button(item.control_id + ' · ' + item.controlTitle, () => desk.open('compliance', item.control_id), 'desk-record'),
    el('p', 'desk-callout', item.description),
    artifact(item),
    item.status === 'awaiting_review' ? buttons : section('Review · Day ' + item.verdict_day,
      item.verdict_reason && pill(item.verdict_reason), el('p', 'desk-copy', item.verdict_rationale)),
    item.replaced_by && button('Open replacement ' + item.replaced_by, () => desk.open('compliance', item.replaced_by)),
  ];
}

const views = {
  controls: ['Controls', showControl],
  evidence: ['Evidence', showEvidence],
  requests: ['Audit requests', showRequest],
};

function overview(data, day) {
  const audit = data.audit;
  const pending = data.evidence.filter(r => r.status === 'awaiting_review').length;
  const late = data.requests.filter(r => r.due_day < day && ['requested', 'chasing', 'not_started'].includes(r.status)).length;
  const values = [
    [audit.audit_name, 'Fieldwork in ' + audit.days_to_fieldwork + ' days'],
    [audit.readiness_pct + '%', 'Readiness'],
    [data.controls.filter(r => r.status === 'passing').length + ' / ' + data.controls.length, 'Passing controls'],
    [pending, 'Awaiting review'], [late, 'Overdue requests'],
  ];
  return el('div', 'desk-metrics', values.map(([value, label]) =>
    el('div', '', el('strong', '', value), el('span', '', label))));
}

export function compliance(desk) {
  const {audit, controls, pbc_items} = desk.audit;
  const data = {
    audit,
    controls: controls.map(c => ({...c, key: c.control_id})),
    evidence: controls.flatMap(c => c.evidence_items.map(e => ({
      ...e, control_id: c.control_id, key: e.ev_id, title: e.label, owner: e.submitted_by,
      description: c.description, controlTitle: c.title,
    }))),
    requests: pbc_items.map(r => ({...r, title: r.request, key: r.pbc_id})),
  };
  const view = Object.keys(views).find(k => data[k].some(item => item.key === desk.selection)) || 'controls';
  const tabs = Object.entries(views).map(([key, [label]]) => {
    const tab = button(label, () => desk.open('compliance', data[key][0]?.key));
    if (key === view) tab.setAttribute('aria-current', 'page');
    return tab;
  });
  const list = el('div', 'desk-list');
  const details = el('div', 'desk-reading');
  const layout = el('div', 'desk-split', list, details);
  let term = '';
  const status = chooser('Filter by status', [...new Set(data[view].map(r => r.status))].map(s => [s, title(s)]),
    '', 'All statuses');
  const search = searchBox('Find ID, title or owner', text => { term = text; render(); });
  const back = button('← ' + views[view][0], () => layout.classList.remove('reading'), 'desk-back');
  function select(item, show) {
    desk.selection = item.key;
    for (const child of list.children) child.setAttribute('aria-current', child.dataset.id === item.key);
    layout.classList.toggle('reading', show);
    details.replaceChildren(el('article', 'desk-detail', back,
      el('div', 'desk-line', el('span', 'desk-ref', item.key), pill(item.status)),
      el('h2', '', item.title), ...views[view][1](desk, item)));
    details.scrollTop = 0;
  }
  function render() {
    const rows = data[view].filter(item => (!status.value || status.value === item.status) &&
      [item.key, item.title, item.owner].join(' ').toLowerCase().includes(term));
    list.replaceChildren(...rows.map(item => {
      const option = button([el('div', 'desk-line', el('span', 'desk-ref', item.key), pill(item.status)),
        el('strong', '', item.title), el('span', 'desk-small', item.owner)], () => select(item, true), 'desk-row');
      option.dataset.id = item.key;
      return option;
    }));
    const selected = rows.find(item => item.key === desk.selection);
    if (rows.length) select(selected || rows[0], !!selected);
    else {
      layout.classList.remove('reading');
      list.append(empty('No results', 'Try another ID or filter.'));
      details.replaceChildren();
    }
  }
  status.onchange = render;
  render();
  return el('div', 'desk-page', toolbar('ComplianceHub', ...tabs, search, status),
    overview(data, desk.space.day), layout);
}
