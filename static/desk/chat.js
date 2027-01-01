import {avatar, button, el, empty, notifyError, pill, toolbar} from './ui.js';
import {askAssistant} from './records.js';

function timeOf(item) {
  if (item.time) return item.time;
  return (item.ts || item.timestamp)?.slice(11, 16) || '';
}

export function chatKey(thread) {
  return thread.startsWith('#') ? 'channel-' + thread.slice(1) : 'direct-' + thread;
}

export function chatWindow(desk, key) {
  const threads = ['team', ...desk.recipients().map(([id]) => id), ...desk.channels];
  const thread = threads.find(id => chatKey(id) === key);
  if (!thread) return;
  const name = desk.space.people[thread]?.name || (thread === 'team' ? 'Ask the team' : thread);
  return {key, name, icon: 'slack', width: 540, mount: frame => {
    const app = Object.create(desk);
    if (!frame.chatDraft && desk.writing.has(thread)) {
      frame.chatDraft = desk.writing.get(thread);
      desk.windows.save();
    }
    frame.body.replaceChildren(chat(app, thread));
    frame.refresh = app.updateView;
  }};
}

export function chat(desk, pinnedThread) {
  const thread = pinnedThread || desk.selection || 'team';
  // A restored conversation can still be minimised when the main composer opens.
  const savedDraft = desk.windows.frames.get(chatKey(thread))?.chatDraft;
  if (savedDraft) desk.writing.set(thread, savedDraft);
  const channel = thread.startsWith('#');
  const person = desk.space.people[thread];
  const label = person?.name || (channel ? thread : 'Ask the team');
  const sidebar = el('div', 'desk-list');
  const messages = el('div', 'desk-messages');
  messages.tabIndex = 0;
  messages.setAttribute('role', 'log');
  messages.setAttribute('aria-label', label);
  const reply = el('div', 'desk-reply');
  const input = el('textarea');
  input.rows = 2;
  input.maxLength = 2000;
  input.setAttribute('aria-label', 'Message ' + label);
  input.placeholder = 'Message ' + label;
  input.required = true;
  let history = [];
  function showDraft() {
    const draft = desk.writing.get(thread);
    const text = draft?.text || '';
    if (input.value !== text) input.value = text;
    reply.replaceChildren();
    if (!draft?.parent_id) return;
    const original = history.find(item => item.id === draft.parent_id);
    const label = original ? (original.author || original.sender) + ' · ' + original.text.slice(0, 70) : 'channel message';
    reply.append(el('p', '', 'Replying to ' + label), button('Cancel', () => setParent(null)));
  }
  function updateDraft(text, parent_id) {
    const draft = text || parent_id ? {text, parent_id} : undefined;
    if (draft) desk.writing.set(thread, draft);
    else desk.writing.delete(thread);
    const pinned = desk.windows.frames.get(chatKey(thread));
    if (pinned) {
      pinned.chatDraft = draft;
      desk.windows.save();
    }
    for (const frame of [desk.windows.frames.get('chat'), pinned]) {
      const form = frame?.body.querySelector('.desk-compose');
      if (form?.dataset.conversation === thread) form.showDraft();
    }
  }
  input.oninput = () => updateDraft(input.value, desk.writing.get(thread)?.parent_id);
  const send = el('button', 'primary', 'Send');
  const compose = el('form', 'desk-compose', input, send);
  compose.dataset.conversation = thread;
  compose.showDraft = showDraft;
  showDraft();
  const back = button('← Conversations', () => layout.classList.remove('reading'), 'desk-back');
  const header = el('div', 'desk-contact', !pinnedThread && back, avatar(label),
    el('div', '', el('strong', '', label), el('div', 'desk-small', person?.role ||
      (channel ? 'Shared channel' : 'Mention a colleague by name or ask a workplace question.'))),
    person && pill(person.presence),
    !pinnedThread && button('Open in new window', () => desk.open(chatKey(thread)), 'desk-link'));
  const pending = el('div', 'desk-small');
  const pane = el('section', 'desk-chat', header, messages, pending, reply, compose);
  const layout = el('div', 'desk-split', sidebar, pane);
  if (desk.selection) layout.classList.add('reading');
  let last = '';

  function choose(key, caption, detail) {
    const node = button([el('strong', '', caption), detail && el('div', 'desk-small', detail)],
      () => desk.open('chat', key), 'desk-row conversation');
    node.setAttribute('aria-current', thread === key);
    node.dataset.thread = key;
    return node;
  }
  sidebar.append(choose('team', 'Ask the team'), el('h3', '', 'Direct messages'));
  for (const [key] of desk.recipients()) {
    const member = desk.space.people[key];
    sidebar.append(choose(key, member.name, member.presence + ' · ' + member.role));
  }
  const channels = el('div');
  sidebar.append(el('h3', '', 'Channels'), channels);

  function updateChannels() {
    const existing = new Map([...channels.children].map(node => [node.dataset.thread, node]));
    for (const [index, key] of desk.channels.entries()) {
      const node = existing.get(key) || choose(key, key);
      if (channels.children[index] !== node) channels.insertBefore(node, channels.children[index] || null);
      existing.delete(key);
    }
    for (const node of existing.values()) node.remove();
  }

  function setParent(message) {
    updateDraft(input.value, message?.id);
    input.focus();
  }

  async function display() {
    updateChannels();
    const items = channel ?
      (await api.get('/api/slack/' + encodeURIComponent(thread.slice(1)), {silent: true})).messages :
      desk.space.messages.filter(m => (m.person || 'team') === thread);
    pending.textContent = desk.space.pending_replies.includes(thread) ?
      'Delivered · awaiting a reply' : '';
    const signature = JSON.stringify(items);
    if (signature === last) return;
    last = signature;
    history = items;
    showDraft();
    const atEnd = messages.scrollTop + messages.clientHeight >= messages.scrollHeight - 40;
    messages.replaceChildren(...items.map(item => {
      const own = item.role === 'human' || item.author === 'you';
      const sender = own ? 'You' : item.author || item.sender || desk.name(item.speaker || item.person || 'manager');
      const original = channel && item.parent_id && items.find(entry => entry.id === item.parent_id);
      return el('article', 'desk-turn', avatar(sender), el('div', '',
        el('div', 'desk-line', el('strong', '', sender), el('span', 'desk-small', timeOf(item))),
        original && el('div', 'desk-quote', (original.author || original.sender) + ' · ' + original.text.slice(0, 150)),
        el('p', 'desk-copy', item.content || item.text),
        item.record_id && desk.recordButton(item.record_id),
        channel && item.id && button('Reply in thread', () => setParent(item), 'desk-link')));
    }));
    if (!items.length) messages.append(empty('Start a conversation', channel ?
      'Your team can see posts in this channel.' : 'Send a message to ' + label + '.'));
    if (atEnd) requestAnimationFrame(() => { messages.scrollTop = messages.scrollHeight; });
  }

  compose.onsubmit = async event => {
    event.preventDefault();
    const text = input.value.trim();
    if (!text || send.disabled) return;
    send.disabled = true;
    input.readOnly = true;
    const draft = desk.writing.get(thread);
    try {
      if (channel) {
        await api.post('/api/slack/post', {channel: thread, text, parent_id: draft?.parent_id}, {silent: true});
      } else if (thread === 'team') {
        await api.post('/api/chat', {message: text}, {silent: true});
      } else {
        const updated = await api.post('/api/workspace/message', desk.command({person: thread, text}), {silent: true});
        desk.accept(updated);
      }
      if (desk.writing.get(thread) === draft) updateDraft('');
      await desk.refresh();
      uc();
      await display();
      if (compose.contains(document.activeElement)) input.focus();
    } catch (error) {
      notifyError(error);
    } finally {
      send.disabled = false;
      input.readOnly = false;
    }
  };
  input.onkeydown = event => {
    if (event.key === 'Enter' && !event.shiftKey && !event.isComposing) {
      event.preventDefault();
      compose.requestSubmit();
    }
  };
  desk.updateView = display;
  display().catch(notifyError);
  return pinnedThread ? pane : el('div', 'desk-page', toolbar('Relay', askAssistant(desk, 'chat')), layout);
}
