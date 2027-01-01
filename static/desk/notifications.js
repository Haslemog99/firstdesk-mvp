import {button, byId, el, empty} from './ui.js';

export class Notifications {
  constructor(windows, icon) {
    this.windows = windows;
    this.icon = icon;
    this.bell = byId('bell');
    this.count = el('span', 'app-counter');
    this.bell.append(icon('bell'), this.count);
    this.bell.onclick = () => {
      windows.toggle('notifications', 'bell');
      this.read();
    };
    byId('clearAlerts').onclick = () => {
      this.history = [];
      this.read();
      this.render();
    };
    this.reset();
  }

  read() {
    this.unread = 0;
    this.count.textContent = '';
    this.bell.setAttribute('aria-label', 'Notification centre');
    byId('incoming').replaceChildren();
  }

  reset() {
    this.history = [];
    this.seen = new Set();
    this.read();
    this.render();
  }

  sync(desk, channels, initial) {
    const arrivals = [];
    const current = new Set();
    const add = (key, id, name, body, open) => {
      const identity = key + ':' + id;
      current.add(identity);
      if (this.seen.has(identity)) return;
      arrivals.push({key, name, body: String(body).slice(0, 128), open});
    };
    for (const event of desk.space.events) {
      if (event.topic === 'work.recorded') continue;
      const row = desk.space.records.find(r => r.id === event.record_id);
      const app = desk.owner(row);
      add(app?.key || 'activity', event.id, app?.name || 'Activity', event.summary,
        () => row ? desk.openRecord(row.id) : desk.open('activity'));
    }
    for (const mail of desk.inbox) {
      if (mail.read || !['inbox', undefined].includes(mail.folder)) continue;
      add('inbox', mail.id, 'Mail · ' + mail.from_name, mail.subject, () => desk.open('inbox', mail.id));
    }
    for (const message of [...channels, ...desk.space.messages]) {
      if (message.role === 'human' || message.author === 'you') continue;
      const thread = message.channel || message.person || 'team';
      const sender = message.author || desk.name(message.speaker || message.person || 'manager');
      const text = message.content || message.text;
      add('chat', message.id || [thread, message.ts, text].join(':'), 'Chat · ' + sender, text,
        () => desk.open('chat', thread));
    }
    this.seen = current;
    if (!arrivals.length) return;
    this.history = [...arrivals.reverse(), ...this.history].slice(0, 30);
    this.render();
    if (initial || !byId('notifications').hidden) return;
    this.unread += arrivals.length;
    this.count.textContent = this.unread;
    this.bell.setAttribute('aria-label', 'Notification centre, ' + this.unread + ' new');
    const stack = byId('incoming');
    for (const item of arrivals.slice(0, 2).reverse()) {
      const toast = this.notice(item);
      stack.prepend(toast);
      if (stack.children.length > 2) stack.lastElementChild.remove();
      setTimeout(() => toast.remove(), 5000);
    }
  }

  notice(item) {
    const glyph = this.windows.apps.get(item.key)?.icon || 'activity';
    return button([this.icon(glyph), el('span', '', el('strong', '', item.name),
      el('span', '', item.body))], () => {
      this.read();
      return item.open();
    }, 'notice');
  }

  render() {
    byId('clearAlerts').disabled = !this.history.length;
    byId('alertHistory').replaceChildren(...(this.history.length ?
      this.history.map(item => this.notice(item)) : [empty('All clear', 'New notifications will appear here.')]));
  }
}
