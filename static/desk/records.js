import {button, chooser, dialog, downloadCSV, el, empty, pill, searchBox, section, table, title, toolbar} from './ui.js';

const sterling = new Intl.NumberFormat('en-GB', {style: 'currency', currency: 'GBP'});

function valueNode(value, field = '') {
  if (typeof value === 'number' && (field.endsWith('_gbp') || field === 'dr' || field === 'cr')) {
    return sterling.format(value);
  }
  if (Array.isArray(value)) {
    if (!value.length) return el('span', 'desk-subtle', 'None');
    if (value.every(x => x && typeof x === 'object' && !Array.isArray(x) &&
        Object.values(x).every(v => v == null || typeof v !== 'object'))) {
      const columns = [...new Set(value.flatMap(x => Object.keys(x)))];
      return table(columns.map(title), value.map(row => columns.map(key =>
        row[key] == null ? '—' : valueNode(row[key], key))));
    }
    if (value.every(x => typeof x !== 'object')) return value.join(' · ');
    return el('div', 'desk-items', value.map(item => valueNode(item)));
  }
  if (value && typeof value === 'object') return properties(value);
  return value === '' || value == null ? 'Unspecified' : String(value);
}

export function properties(fields) {
  const pairs = Object.entries(fields).map(([label, value]) => {
    const full = typeof value === 'object' || String(value).length > 50;
    return el('div', full ? 'full' : '', el('dt', '', title(label)), el('dd', '', valueNode(value, label)));
  });
  return el('dl', 'desk-fields', pairs);
}

function fileContent(fields) {
  if (fields.format === 'Spreadsheet' && fields.cells?.length) {
    const [headers, ...rows] = fields.cells;
    return table(headers, rows);
  }
  if (fields.format === 'Slides') {
    return el('div', 'desk-deck', fields.content.split(/\n---\n/).map(slide => {
      const [heading, ...lines] = slide.split('\n');
      return el('article', 'desk-slide', el('h3', '', heading), lines.join('\n'));
    }));
  }
  return el('article', 'desk-document', fields.content);
}

function exportRows(label, records) {
  const columns = [...new Set(records.flatMap(row => Object.keys(row.fields)))];
  const base = ['id', 'title', 'owner', 'status', 'created_at', 'updated_at'];
  downloadCSV(label, [...base, ...columns], records.map(row =>
    [...base.map(key => row[key]), ...columns.map(key => row.fields[key])]));
}

export function recordAction(desk, row, op) {
  const request = desk.command({record_id: row.id, version: row.version, action: op.key});
  async function save(params) {
    const previous = new Set(desk.space.records.map(r => r.id));
    const result = await api.post('/api/workspace/action', {...request, params}, {silent: true});
    if (!desk.accept(result)) return;
    toast(result.message, 'success');
    const kind = op.key === 'ask' ? 'suggestion' : row.kind;
    const created = result.records.find(r => !previous.has(r.id) && r.kind === kind);
    if (created && ['new', 'create', 'ask'].includes(op.key)) desk.openRecord(created.id);
    else desk.render();
    await desk.refresh();
    uc();
  }
  if (!op.fields.length) return save({});
  const subtitle = op.key === 'ask' ? row.title + ' · ' + row.fields.source +
    ' · Use sanitised details only. Check the output before you share it.' : row.id + ' · ' + row.title;
  dialog({heading: op.label, subtitle, fields: op.fields, submit: op.label, save});
}

export function askAssistant(desk, surface) {
  const assistant = desk.space.records.find(item => item.kind === 'assistant' && item.fields.surface === surface);
  if (!assistant) return null;
  const ask = assistant.actions.find(op => op.key === 'ask');
  const trigger = button('Ask ' + assistant.fields.assistant, () => recordAction(desk, assistant, ask));
  trigger.title = assistant.title;
  return trigger;
}

function recordDetails(desk, row, back, config) {
  const fields = {...row.fields};
  const extra = config.detail?.(desk, row, fields);
  if (extra && config.presented) {
    for (const key of config.presented) delete fields[key];
  }
  const content = row.kind === 'document' ? fileContent(fields) : null;
  if (content) {
    delete fields.content;
    delete fields.cells;
  }
  const context = el('div', 'desk-line', el('span', 'desk-ref', row.id), pill(row.status));
  if (back) context.append(button('Open in new window', () => desk.open('record-' + row.id), 'desk-link'));
  const actions = row.actions.map((op, i) => button(op.label, () => recordAction(desk, row, op),
    i === 0 ? 'primary' : ''));
  const assistant = askAssistant(desk, row.id);
  if (assistant) actions.push(assistant);
  if (row.kind === 'investigation' || row.kind === 'containment') {
    actions.push(button('Open alert', () => openSignal(fields.alert)));
    if (fields.ticket?.startsWith('INC-')) actions.push(button('Incident board', () => openToolTab('tickets')));
  }
  if (fields.review_log) {
    actions.push(button('Review evidence', () => desk.open('compliance', Object.keys(fields.review_log)[0])));
  }
  if (row.kind === 'control_test') {
    const columns = Object.keys(fields.population[0]);
    actions.push(button('Export population', () => downloadCSV(row.id, columns,
      fields.population.map(item => columns.map(key => item[key])))));
  }
  if (row.kind === 'directory' && desk.recipients().some(([key]) => row.owner === key)) {
    actions.push(button('Message', () => desk.open('chat', row.owner), 'primary'));
  }
  if (row.kind === 'calendar' && fields.meeting_id && row.day === desk.space.day) {
    actions.push(button('Meeting room', () => openMeeting()));
  }
  if (row.task_id) actions.push(button('View task', () => desk.open('tasks', row.task_id)));
  if (desk.view === 'files' && desk.owner(row).key !== 'files') {
    const editor = desk.owner(row);
    actions.push(button('Open in ' + editor.name, () => desk.open(editor.key, row.id)));
  }
  if (row.kind === 'document' && row.fields.cells?.length) {
    const [headers, ...rows] = row.fields.cells;
    actions.push(button('Download sheet', () => downloadCSV(row.title, headers, rows)));
  }
  const linked = row.links.map(id => desk.recordButton(id));
  if (['assistant', 'suggestion'].includes(row.kind) && fields.source) {
    linked.push(desk.recordButton(fields.source));
  }
  const draft = row.kind === 'suggestion' && fields.suggestion;
  const response = draft && el('div', 'desk-comparison',
    el('section', 'desk-response', el('h3', '', fields.assistant + ' · Suggested draft'), el('div', '', draft)),
    fields.original && el('section', 'desk-source', el('h3', '', 'Original · ' + fields.source),
      properties(fields.original)));
  const coaching = draft && fields.coaching && el('p', 'desk-callout', fields.coaching);
  if (draft) {
    delete fields.suggestion;
    delete fields.original;
    delete fields.coaching;
  }
  const timeline = [...row.history].reverse().map(item =>
    el('li', '', el('span', 'desk-small', 'Day ' + item.day + ' · ' + item.time + ' · ' + desk.name(item.actor)),
      el('div', '', item.summary)));
  const changes = el('details', 'desk-history', el('summary', '', 'History · ' + row.history.length),
    el('ol', '', timeline));
  return el('article', 'desk-detail', back, context, el('h2', '', row.title),
    el('div', 'desk-subtle', 'Owner · ' + desk.name(row.owner) + '   /   Day ' + row.day + '   /   v' + row.version),
    row.review && el('p', 'desk-callout', 'Waiting for ' + desk.name(row.review.reviewer) + ' to review.'),
    row.receipt && el('p', 'desk-callout', row.receipt.summary),
    response, coaching, actions.length ? el('div', 'desk-actions', actions) : null,
    extra,
    linked.length ? section('Linked records', el('div', 'desk-links', linked)) : null,
    content, properties(fields), changes);
}

export function records(desk, config, detailId) {
  if (detailId) {
    const row = desk.space.records.find(item => item.id === detailId);
    return el('div', 'desk-reading', row ? recordDetails(desk, row, null, config) :
      empty('Record unavailable', 'This item is no longer in your workspace.'));
  }
  const rows = desk.space.records.filter(row => config.kinds.includes(row.kind) &&
    (!config.format || row.fields.format === config.format));
  rows.sort((a, b) => b.day - a.day || Number(!!b.task_id) - Number(!!a.task_id));
  const list = el('div', 'desk-list');
  const detail = el('div', 'desk-reading');
  const layout = el('div', 'desk-split', list, detail);
  let selected = desk.selection;
  const kinds = [...new Set(rows.map(row => row.kind))];
  const filter = chooser('Record type', kinds.map(k => [k, title(k)]), '', 'All types');
  let term = '';
  let visible = rows;

  function select(id, show = true) {
    selected = id;
    desk.selection = id;
    layout.classList.toggle('reading', show);
    for (const child of list.children) child.setAttribute('aria-current', child.dataset.id === id);
    const row = visible.find(item => item.id === id);
    const back = button('← ' + config.name, () => {
      layout.classList.remove('reading');
      selected = desk.selection = '';
    }, 'desk-back');
    detail.replaceChildren(row ? recordDetails(desk, row, back, config) :
      empty('No matching records', config.hint || 'Change the filter or clear the search.'));
    detail.scrollTop = 0;
  }

  function apply() {
    visible = rows.filter(row => (!filter.value || filter.value === row.kind) &&
      [row.id, row.title, row.status, desk.name(row.owner), ...Object.values(row.fields)]
        .some(text => String(text).toLowerCase().includes(term)));
    list.replaceChildren(...visible.map(row => {
      const line = el('div', 'desk-line', el('span', 'desk-ref', row.id), pill(row.status));
      const item = button([line, el('strong', '', row.title),
        el('span', 'desk-small', (config.subtitle?.(row) || (row.fields.start ? 'Day ' + (row.fields.due_day || row.day) + ' · ' + row.fields.start : title(row.kind))) +
          ' · ' + desk.name(row.owner))], () => select(row.id), 'desk-row');
      item.dataset.id = row.id;
      return item;
    }));
    const requested = visible.some(r => r.id === selected);
    if (!visible.length) {
      list.append(empty('No matching records', 'Change the filter or search.'));
    }
    select(requested ? selected : visible[0]?.id, !!requested);
  }
  const search = searchBox('Find record or owner', value => { term = value; apply(); });
  filter.onchange = apply;
  apply();
  return el('div', 'desk-page', toolbar(config.name, search, kinds.length > 1 && filter,
    askAssistant(desk, config.key),
    rows.length > 0 && button('Export CSV', () => exportRows(config.name, visible))), config.header?.(desk), layout);
}

export function activity(desk) {
  const items = desk.space.events.slice().reverse().map(event =>
    el('li', '', el('div', 'desk-small', 'Day ' + event.day + ' · ' + event.time + ' · ' + desk.name(event.actor)),
      el('p', '', event.summary), event.record_id && desk.recordButton(event.record_id)));
  return el('div', 'desk-page', toolbar('Activity'),
    el('section', 'desk-reading', el('ol', 'desk-activity', items)));
}
