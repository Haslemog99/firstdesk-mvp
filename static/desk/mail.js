import {avatar, button, byId, chooser, dialog, el, empty, markdown, pill, searchBox, toolbar} from './ui.js';

import {askAssistant} from './records.js';

function compose(desk, draft = {}) {
  const people = desk.recipients();
  const docs = desk.space.records.filter(row => row.kind === 'document' &&
    ['Team view', 'Team edit'].includes(row.fields.permission));
  const fields = [
    {label: 'From', key: 'mailbox', kind: 'select', options: ['Personal', 'Team'], default: 'Personal'},
    {label: 'To', key: 'person', kind: 'select', options: people, default: 'manager'},
    {label: 'Cc', key: 'cc', kind: 'select', options: people, optional: true},
    {label: 'Subject', key: 'subject'},
    {label: 'Attach a shared file', key: 'attachment', kind: 'select', optional: true,
      options: docs.map(row => [row.id, row.title])},
    {label: 'Message', key: 'text', kind: 'textarea', rows: 6, limit: 2000},
  ];
  for (const field of fields) field.default = draft[field.key] ?? field.default;
  const request = desk.command({draft_id: draft.id || ''});
  async function save(values, sending) {
    const path = sending ? '/api/workspace/message' : '/api/workspace/drafts';
    const result = await api.post(path, {...request, ...values}, {silent: true});
    if (!desk.accept(result)) return;
    byId('deskDialog').close();
    toast(sending ? 'Email sent' : 'Draft saved', 'success');
    await desk.refresh();
  }
  const source = chooser('Record for a suggested update', desk.space.records.filter(row =>
    !['profile','directory','employee','payroll','complaint'].includes(row.kind) &&
    row.fields.permission !== 'Private').map(row => [row.id, row.id + ' · ' + row.title]), '', 'Choose a record');
  const suggest = button('Suggest update', async () => {
    const to = form.elements.person.value;
    if (!to || !source.value) throw new Error('Choose a recipient and a record.');
    const suggestion = await api.get('/api/workspace/draft/' + encodeURIComponent(to) + '/' +
      encodeURIComponent(source.value), {silent: true});
    const copy = el('p', 'desk-document', suggestion.draft);
    const use = button('Insert draft', () => {
      form.elements.text.value = suggestion.draft;
      preview.replaceChildren();
      form.elements.text.focus();
    });
    preview.replaceChildren(copy, use);
  });
  const preview = el('div');
  const saveDraft = button('Save draft', () => {
    if (form.reportValidity()) return save(Object.fromEntries(new FormData(form)), false);
  });
  const form = dialog({heading: draft.id ? 'Edit draft' : 'New email', fields, submit: 'Send',
    extras: [saveDraft], save: values => save(values, true)});
  const suggestions = el('details', 'desk-suggestions', el('summary', '', 'Draft an update from a record'),
    el('div', 'desk-actions', source, suggest), preview);
  form.elements.text.parentElement.before(suggestions);
}

export function mail(desk) {
  const list = el('div', 'desk-list');
  const detail = el('div', 'desk-reading');
  const layout = el('div', 'desk-split', list, detail);
  const folders = [['inbox', 'Inbox'], ['team', 'Team mailbox'], ['sent', 'Sent'],
    ['drafts', 'Drafts'], ['archive', 'Archive'], ['trash', 'Deleted']];
  let filter = '';
  const folder = chooser('Mailbox folder', folders, desk.folder);
  const back = button('← Messages', () => layout.classList.remove('reading'), 'desk-back');
  const actions = el('div', 'desk-actions');
  function recipient(mail) {
    if (mail.person) return desk.name(mail.person);
    return mail.to_name || mail.from_name || 'Colleague';
  }
  const key = message => message.thread_id || message.orig_email_id || message.id;
  async function move(item, destination) {
    await api.post('/api/email/' + encodeURIComponent(item.id) + '/folder', {folder: destination});
    desk.selection = '';
    await desk.refresh();
  }
  async function open(item, userClick) {
    ce = item;
    // An automatic preview must never mark mail read on a later refresh.
    desk.selection = userClick ? item.id : '';
    layout.classList.toggle('reading', userClick);
    for (const child of list.children) {
      child.setAttribute('aria-current', child.dataset.id === item.id);
      if (userClick && child.dataset.id === item.id) child.classList.remove('unread');
    }
    actions.replaceChildren();
    const sent = desk.folder === 'sent';
    const draft = desk.folder === 'drafts';
    const body = item.body || item.text;
    const header = el('div', 'desk-contact', avatar(recipient(item)),
      el('div', '', el('strong', '', (sent || draft ? 'To · ' : '') + recipient(item)),
        el('div', 'desk-small', item.from_role || item.to_role, ' · ', item.from_email || item.to_email || desk.space.people[item.person]?.email)),
      el('span', 'desk-small', item.time));
    const thread = [...desk.inbox, ...desk.sent].filter(m => m.id !== item.id && key(m) === key(item));
    const history = thread.length ? el('details', 'desk-history',
      el('summary', '', 'Conversation · ' + thread.length + ' other messages'),
      thread.map(m => el('div', 'desk-quote', el('strong', '', m.from_name || 'You', ' · ', m.time), markdown(m.body)))) : null;
    const record = item.record_id || item.attachment;
    detail.replaceChildren(el('article', 'desk-detail mail', back,
      el('div', 'desk-line', el('h2', '', item.subject), item.priority === 'high' && pill('High')),
      header, item.cc && el('p', 'desk-small', 'Cc · ' + (desk.space.people[item.cc]?.email || item.cc)),
      history, markdown(body), record && desk.recordButton(record),
      el('div', 'desk-links', (item.attachments || []).map((file, i) => button(file.title || 'Attachment', () => openAtt(i)))),
      item.replied && el('div', 'desk-quote', el('strong', '', 'Your reply'), el('p', 'desk-copy', item.reply_text)),
      actions));
    detail.scrollTop = 0;
    if (draft) {
      actions.append(button('Edit draft', () => compose(desk, item), 'primary'),
        button('Discard', async () => {
          await api.del('/api/workspace/drafts/' + encodeURIComponent(item.id) + '?run_id=' + encodeURIComponent(desk.space.run_id));
          await desk.refresh();
        }));
    } else if (!sent && item.category !== 'agent_comm') {
      actions.append(button('Reply', () => {
        dialog({heading: 'Reply to ' + item.from_name, subtitle: item.subject,
          fields: [{label: 'Message', key: 'text', kind: 'textarea', limit: 2000, rows: 7}],
          submit: 'Send reply', save: async ({text}) => {
            await api.post('/api/reply', {email_id: item.id, text}, {silent: true});
            toast('Reply sent', 'success');
            await desk.refresh();
            uc();
          }});
      }, 'primary'));
      if (desk.folder === 'archive' || desk.folder === 'trash') {
        actions.append(button('Restore', () => move(item, 'inbox')));
      } else {
        actions.append(button('Archive', () => move(item, 'archive')));
      }
      if (desk.folder !== 'trash') actions.append(button('Delete', () => move(item, 'trash')));
      if (!item.read && userClick) {
        await api.post('/api/email/' + encodeURIComponent(item.id) + '/read', {});
        item.read = true;
        desk.updateCounts();
      }
    }
    if (!draft) actions.append(button('Forward', () => compose(desk,
      {subject: 'Fwd: ' + item.subject, text: '\n\n— ' + recipient(item) + ' —\n' + body})));
  }
  function render() {
    const source = desk.folder === 'sent' ? desk.sent : desk.folder === 'drafts' ? desk.space.drafts :
      desk.inbox.filter(msg => {
        const location = msg.folder || 'inbox';
        return (location === 'inbox' && msg.mailbox === 'Team' ? 'team' : location) === desk.folder;
      });
    const items = source.filter(msg => [recipient(msg), msg.subject, msg.body, msg.text].join(' ').toLowerCase().includes(filter));
    items.sort((a, b) => (b.day || 1) - (a.day || 1) || (b.time || '').localeCompare(a.time || ''));
    list.replaceChildren(...items.map(item => {
      const node = button([
        el('div', 'desk-line', el('strong', '', recipient(item)), el('span', 'desk-small', item.time)),
        el('div', 'mail-subject', item.subject),
        el('div', 'mail-preview', item.priority === 'high' ? el('b', 'mail-high', 'High · ') : null,
          mdStrip(item.body || item.text)),
      ], () => open(item, true), 'desk-row' + (item.read === false ? ' unread' : ''));
      node.dataset.id = item.id;
      return node;
    }));
    const selected = items.find(msg => msg.id === desk.selection);
    const first = selected || items.find(msg => msg.record_id && msg.priority === 'high') ||
      items.find(msg => msg.priority === 'high' && !msg.read) || items[0];
    if (first) open(first, !!selected);
    else {
      ce = null;
      layout.classList.remove('reading');
      list.append(empty('No messages', filter ? 'Try another search.' : 'This folder is empty.'));
      detail.replaceChildren();
    }
  }
  folder.onchange = () => {
    desk.folder = folder.value;
    desk.selection = '';
    render();
  };
  const search = searchBox('Search messages', value => { filter = value; render(); });
  render();
  return el('div', 'desk-page', toolbar('Postroom', folder, search,
    askAssistant(desk, 'inbox'),
    button('New email', () => compose(desk), 'primary')), layout);
}
