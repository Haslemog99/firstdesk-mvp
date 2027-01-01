import {actionForm, avatar, button, chooser, dialog, el, empty, markdown, notifyError, pill, searchBox, toolbar} from './ui.js';

import {askAssistant} from './records.js';

const SUBJECT_LIMIT = 180;
const MESSAGE_LIMIT = 2000;

export function mailWindow(desk, key, editor) {
  const match = /^(message|sentmail|reply|compose|draft)-([a-zA-Z0-9_-]+)$/.exec(key);
  if (!match) return;
  const [, kind, id] = match;
  const app = {key, icon: 'outlook', width: 660};
  if (kind === 'compose' || kind === 'draft') {
    const draft = kind === 'draft' ? desk.space.drafts.find(item => item.id === id) : {};
    if (!draft) return;
    const values = {...draft, ...editor};
    return {...app, name: values.subject || (draft.id ? 'Edit draft' : 'New email'),
      mount: frame => compose(desk, frame, values)};
  }
  const sent = kind === 'sentmail';
  const find = () => (sent ? desk.sent : desk.inbox).find(item => item.id === id);
  const item = find();
  if (!item) return;
  if (kind === 'reply') {
    return {...app, name: 'Re: ' + item.subject, mount: frame => {
      mountEditor(desk, frame, {
        heading: 'Reply to ' + item.from_name, subtitle: item.subject,
        fields: [{label: 'Message', key: 'text', kind: 'textarea', default: editor?.text, limit: MESSAGE_LIMIT, rows: 7}],
        submit: 'Send reply',
        save: async ({text}) => {
          await api.post('/api/reply', {email_id: item.id, text}, {silent: true});
          if (!frame.element.isConnected) return;
          toast('Reply sent', 'success');
          await desk.refresh().catch(notifyError);
          uc();
        },
      });
    }};
  }
  return {...app, name: item.subject, width: 780, mount: frame => {
    const reader = Object.create(desk);
    frame.refresh = () => {
      const current = find();
      reader.folder = sent ? 'sent' : current?.folder || 'inbox';
      frame.body.replaceChildren(current ? mail(reader, current) : empty('Message unavailable', 'Check Mail for updates.'));
    };
    frame.refresh();
  }};
}

function mountEditor(desk, frame, spec) {
  const form = actionForm(spec, () => desk.windows.hide(frame, true));
  form.className = 'mail-editor';
  frame.body.replaceChildren(form);
  function remember() {
    frame.editor = Object.fromEntries(new FormData(form));
    if (form.elements.subject) frame.rename(frame.editor.subject.trim() || spec.heading);
    desk.windows.save();
  }
  form.oninput = remember;
  remember();
  if (desk.windows.front === frame) form.querySelector('input,textarea').focus({preventScroll: true});
  return form;
}

function compose(desk, frame, draft) {
  const people = desk.recipients();
  const docs = desk.space.records.filter(row => row.kind === 'document' &&
    ['Team view', 'Team edit'].includes(row.fields.permission));
  const fields = [
    {label: 'From', key: 'mailbox', kind: 'select', options: ['Personal', 'Team'], default: 'Personal'},
    {label: 'To', key: 'person', kind: 'select', options: people, default: 'manager'},
    {label: 'Cc', key: 'cc', kind: 'select', options: people, optional: true},
    {label: 'Subject', key: 'subject', limit: SUBJECT_LIMIT},
    {label: 'Attach a shared file', key: 'attachment', kind: 'select', optional: true,
      options: docs.map(row => [row.id, row.title])},
    {label: 'Message', key: 'text', kind: 'textarea', rows: 6, limit: MESSAGE_LIMIT},
  ];
  for (const field of fields) field.default = draft[field.key] ?? field.default;
  const request = desk.command({draft_id: draft.id || ''});
  async function save(values, submitter) {
    const sending = submitter !== saveDraft;
    const path = sending ? '/api/workspace/message' : '/api/workspace/drafts';
    const result = await api.post(path, {...request, ...values}, {silent: true});
    if (!frame.element.isConnected || desk.space.run_id !== result.run_id) return;
    desk.accept(result);
    toast(sending ? 'Email sent' : 'Draft saved', 'success');
    await desk.refresh().catch(notifyError);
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
      form.elements.text.dispatchEvent(new Event('input', {bubbles: true}));
      preview.replaceChildren();
      form.elements.text.focus();
    });
    preview.replaceChildren(copy, use);
  });
  const preview = el('div');
  const saveDraft = el('button', '', 'Save draft');
  saveDraft.type = 'submit';
  const form = mountEditor(desk, frame, {heading: draft.id ? 'Edit draft' : 'New email',
    fields, submit: 'Send', extras: [saveDraft], save});
  const suggestions = el('details', 'desk-suggestions', el('summary', '', 'Draft an update from a record'),
    el('div', 'desk-actions', source, suggest), preview);
  form.elements.text.parentElement.before(suggestions);
}

function forward(desk, subject, text) {
  const open = values => desk.windows.open('compose-' + crypto.randomUUID(), undefined, values);
  const fits = values => values.subject.length <= SUBJECT_LIMIT && values.text.length <= MESSAGE_LIMIT;
  if (fits({subject, text})) return open({subject, text});

  // Quoting can push an otherwise valid email over the editor and layout limits.
  const guidance = 'Shorten the subject to 180 characters and the message to 2,000 characters or fewer.';
  const form = dialog({
    heading: 'Edit the forwarded email', subtitle: guidance,
    fields: [
      {label: 'Subject', key: 'subject', default: subject, limit: SUBJECT_LIMIT},
      {label: 'Message', key: 'text', kind: 'textarea', default: text, limit: MESSAGE_LIMIT, rows: 10},
    ],
    submit: 'Continue to email',
    save: values => {
      if (!fits(values)) throw new Error(guidance);
      // Let the dialog restore focus to Mail before raising the new editor.
      form.closest('dialog').close();
      return open(values);
    },
  });
}

export function mail(desk, message) {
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
    if (!message) ce = item;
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
    detail.replaceChildren(el('article', 'desk-detail mail', !message && back,
      el('div', 'desk-line', el('h2', '', item.subject), item.priority === 'high' && pill('High')),
      !message && !draft && button('Open in new window',
        () => desk.open((sent ? 'sentmail-' : 'message-') + item.id), 'desk-link'),
      header, item.cc && el('p', 'desk-small', 'Cc · ' + (desk.space.people[item.cc]?.email || item.cc)),
      history, markdown(body), record && desk.recordButton(record),
      el('div', 'desk-links', (item.attachments || []).map((file, i) => button(file.title || 'Attachment', () => openAtt(i, item)))),
      item.replied && el('div', 'desk-quote', el('strong', '', 'Your reply'), el('p', 'desk-copy', item.reply_text)),
      actions));
    detail.scrollTop = 0;
    if (draft) {
      actions.append(button('Edit draft', () => desk.open('draft-' + item.id), 'primary'),
        button('Discard', async () => {
          await api.del('/api/workspace/drafts/' + encodeURIComponent(item.id) + '?run_id=' + encodeURIComponent(desk.space.run_id));
          const editor = desk.windows.frames.get('draft-' + item.id);
          if (editor) desk.windows.hide(editor, true);
          await desk.refresh();
        }));
    } else if (!sent && item.category !== 'agent_comm') {
      actions.append(button('Reply', () => desk.open('reply-' + item.id), 'primary'));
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
    if (!draft) actions.append(button('Forward', () =>
      forward(desk, 'Fwd: ' + item.subject, '\n\n— ' + recipient(item) + ' —\n' + body)));
  }
  if (message) {
    open(message, true).catch(notifyError);
    return detail;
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
    button('New email', () => desk.open('compose-' + crypto.randomUUID()), 'primary')), layout);
}
