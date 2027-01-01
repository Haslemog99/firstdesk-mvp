import {button, chooser, el, empty, markdown, pill, searchBox, section, toolbar} from './ui.js';

const actions = {
  hr_onboarding: ['HR portal', openHrPortal],
  training: ['Training', () => openChecklist('training')],
  it_setup: ['IT setup', () => openChecklist('it_setup')],
  files: ['Shared drive', openFiles],
  attachment_opened: ['Inbox', () => desk.open('inbox')],
  email_reply: ['Inbox', () => desk.open('inbox')],
  slack_post: ['Chat', () => desk.open('chat')],
  siem_triage: ['Alert queue', () => openToolTab('siem')],
  jira_comment: ['Tickets', () => openToolTab(cc === 'cybersecurity' ? 'tickets' : 'jira')],
  discrepancy_flagged: ['Bank statements', () => openToolTab('bank')],
  journal_posted: ['Journals', () => openToolTab('journals')],
  meeting_attended: ['Meeting room', () => openMeeting()],
};

function taskView(desk, task, back, evidence) {
  const state = task.review_status || task.status;
  const pending = !['approved', 'pending_review', 'reviewing'].includes(state) && task.status !== 'done';
  const attach = chooser('Shared file', desk.space.records
    .filter(r => r.kind === 'document' && r.fields.permission.startsWith('Team'))
    .map(r => [r.id, r.title + ' · v' + r.fields.version]), evidence, 'Choose a shared file');
  const submit = button('Submit for review', async () => {
    const query = task.needs_document ? '?document=' + encodeURIComponent(attach.value) : '';
    const result = await api.post('/api/task/' + encodeURIComponent(task.id) + '/complete' + query, {}, {silent: true});
    if (result.error) throw new Error('This task was already reviewed.');
    toast(result.message, 'success');
    await desk.refresh();
    uc();
  }, 'primary');
  const steps = (task.tool_workflow || []).map(step => {
    const item = el('div', 'desk-step', el('span', '', step.tool + ' · ' + step.action));
    if (step.done) item.append(pill('Done'));
    else item.append(button('Confirm work', async () => {
      await api.post('/api/task/' + encodeURIComponent(task.id) + '/step', {step: step.step}, {silent: true});
      await desk.refresh();
    }));
    return item;
  });
  const links = (task.evidence || []).map(kind => actions[kind]).filter(Boolean);
  return el('article', 'desk-detail', back, el('div', 'desk-line', pill(state), pill(task.priority)),
    el('h2', '', task.title), el('div', 'desk-subtle',
      'Day ' + (task.due_day || task.day || 1) + ' · Due ' + (task.deadline || 'by close') + ' · ' +
      (task.follow_up ? 'From ' + task.requested_by + ' · Owner ' + desk.name(task.owner) :
        (task.awarded_points || 0) + ' points earned')),
    markdown(task.description), task.record_id && desk.recordButton(task.record_id), ...steps,
    links.length ? el('div', 'desk-links', links.map(([label, run]) => button(label, run))) : null,
    task.feedback && section('Manager feedback', el('p', 'desk-callout', task.feedback)),
    task.needs_document && pending ? section('Your evidence',
      el('p', 'desk-small', 'Attach your work from Files. Share it with the team before submitting.'),
      el('div', 'desk-actions', attach, button('Files', () => desk.open('files')))) : null,
    pending && !task.follow_up ? el('div', 'desk-actions', submit) : null);
}

export function tasks(desk) {
  const list = el('div', 'desk-list');
  const detail = el('div', 'desk-reading');
  const layout = el('div', 'desk-split', list, detail);
  const filter = chooser('Task status', [['all', 'All assignments'], ['open', 'Open'], ['done', 'Submitted']], 'all');
  let term = '';
  function select(task, show = true) {
    // Reuse the selection only for this assignment. chooser drops a file
    // automatically if it is no longer shared with the team.
    const evidence = desk.selection === task.id ? detail.querySelector('select')?.value : '';
    desk.selection = task.id;
    layout.classList.toggle('reading', show);
    for (const child of list.children) child.setAttribute('aria-current', child.dataset.id === task.id);
    const back = button('← Assignments', () => layout.classList.remove('reading'), 'desk-back');
    detail.replaceChildren(taskView(desk, task, back, evidence));
    detail.scrollTop = 0;
  }
  function render() {
    const items = desk.tasks.filter(task => (filter.value === 'all' || (filter.value === 'done') === (task.status === 'done')) &&
      (task.title + ' ' + (task.record_id || '')).toLowerCase().includes(term));
    items.sort((a, b) => (b.day || 1) - (a.day || 1) || Number(!!b.daily) - Number(!!a.daily));
    list.replaceChildren(...items.map(task => {
      const node = button([
        el('div', 'desk-line', el('span', 'desk-small', 'Day ' + (task.due_day || task.day || 1) + ' · ' + (task.deadline || 'Close')),
          pill(task.review_status || task.status)),
        el('strong', '', task.title),
        el('div', 'desk-small', task.record_id || task.priority, task.overdue && task.status !== 'done' ? ' · Overdue' : ''),
      ], () => select(task), 'desk-row');
      node.dataset.id = task.id;
      return node;
    }));
    const selected = items.find(task => task.id === desk.selection);
    if (items.length) select(selected || items[0], !!selected);
    else {
      layout.classList.remove('reading');
      list.append(empty('All clear', 'No assignments match this view.'));
      detail.replaceChildren();
    }
  }
  const search = searchBox('Find assignment', value => { term = value; render(); });
  filter.onchange = render;
  desk.updateView = background => {
    // Replacing an open native picker also dismisses its keyboard menu.
    if (background && detail.querySelector('select:focus')) return;
    render();
  };
  render();
  return el('div', 'desk-page', toolbar('Tasks', search, filter), layout);
}
