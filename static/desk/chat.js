import {avatar, button, el, empty, notifyError, pill, toolbar} from './ui.js';
import {askAssistant} from './records.js';

function timeOf(item) {
  if (item.time) return item.time;
  return (item.ts || item.timestamp)?.slice(11, 16) || '';
}

export function chat(desk) {
  const thread = desk.selection || 'team';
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
  input.value = desk.writing.get(thread) || '';
  input.oninput = () => desk.writing.set(thread, input.value);
  const send = el('button', 'primary', 'Send');
  const compose = el('form', 'desk-compose', input, send);
  const back = button('← Conversations', () => layout.classList.remove('reading'), 'desk-back');
  const header = el('div', 'desk-contact', back, avatar(label),
    el('div', '', el('strong', '', label), el('div', 'desk-small', person?.role ||
      (channel ? 'Shared channel' : 'Mention a colleague by name or ask a workplace question.'))),
    person && pill(person.presence));
  const pending = el('div', 'desk-small');
  const pane = el('section', 'desk-chat', header, messages, pending, reply, compose);
  const layout = el('div', 'desk-split', sidebar, pane);
  if (desk.selection) layout.classList.add('reading');
  let parent = null;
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
    parent = message?.id || null;
    reply.replaceChildren();
    if (message) {
      reply.append(el('p', '', 'Replying to ' + (message.author || message.sender) + ' · ' + message.text.slice(0, 70)),
        button('Cancel', () => setParent(null)));
      input.focus();
    }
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
    try {
      if (channel) {
        await api.post('/api/slack/post', {channel: thread, text, parent_id: parent}, {silent: true});
        setParent(null);
      } else if (thread === 'team') {
        await api.post('/api/chat', {message: text}, {silent: true});
      } else {
        const updated = await api.post('/api/workspace/message', desk.command({person: thread, text}), {silent: true});
        desk.accept(updated);
      }
      input.value = '';
      desk.writing.delete(thread);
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
  return el('div', 'desk-page', toolbar('Relay', askAssistant(desk, 'chat')), layout);
}
