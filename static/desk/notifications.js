import {button, byId, el, empty, notifyError} from './ui.js';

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
    byId('clearAlerts').onclick = () => this.read(true);
    this.reset();
  }

  reset() {
    this.run = null;
    this.through = null;
    this.readThrough = this.cleared = 0;
    this.history = [];
    this.render();
  }

  async read(clear = false) {
    const run = this.run;
    if (!run || (!clear && this.readThrough === this.through)) return;
    try {
      const result = await api.post('/api/workspace/notifications/read',
        {run_id: run, through: this.through, clear}, {silent: true});
      if (this.run !== run) return;
      this.readThrough = Math.max(this.readThrough, result.read);
      this.cleared = Math.max(this.cleared, result.cleared);
      this.history = this.history.filter(item => item.seq > this.cleared);
      this.render();
    } catch (error) {
      if (this.run === run) notifyError(error);
    }
  }

  link(desk, item) {
    const {kind, sender, target} = item;
    if (kind === 'inbox' || kind === 'chat') {
      const name = (kind === 'inbox' ? 'Mail' : 'Chat') + ' · ' + sender;
      return {...item, key: kind, name, open: () => desk.open(kind, target)};
    }
    const row = desk.space.records.find(r => r.id === target);
    const app = desk.owner(row);
    return {...item, key: app?.key || 'activity', name: app?.name || 'Activity',
      open: () => row ? desk.openRecord(target) : desk.open('activity')};
  }

  sync(desk, state) {
    if (!state) return;
    if (state.through === this.through && state.read <= this.readThrough && state.cleared <= this.cleared) return;
    this.run = desk.space.run_id;
    const previous = this.through ?? state.previous;
    this.through = state.through;
    this.readThrough = Math.max(this.readThrough, state.read);
    this.cleared = Math.max(this.cleared, state.cleared);
    this.history = state.history.filter(item => item.seq > this.cleared).map(item => this.link(desk, item));
    this.render();
    if (!byId('notifications').hidden) return this.read();
    const arrivals = this.history.filter(item => item.seq > Math.max(previous, this.readThrough));
    const stack = byId('incoming');
    for (const item of arrivals.slice(0, 2).reverse()) {
      const toast = this.notice(item);
      toast.dataset.seq = item.seq;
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
    const unread = this.through - this.readThrough;
    this.count.textContent = unread || '';
    this.bell.setAttribute('aria-label', 'Notification centre' + (unread ? ', ' + unread + ' new' : ''));
    for (const toast of [...byId('incoming').children]) {
      if (!this.run || Number(toast.dataset.seq) <= this.readThrough) toast.remove();
    }
    byId('clearAlerts').disabled = !this.history.length;
    const list = byId('alertHistory');
    const existing = new Map([...list.children].map(node => [node.dataset.seq, node]));
    for (const [index, item] of this.history.entries()) {
      const node = existing.get(String(item.seq)) || this.notice(item);
      node.dataset.seq = item.seq;
      if (list.children[index] !== node) list.insertBefore(node, list.children[index] || null);
      existing.delete(node.dataset.seq);
    }
    for (const stale of existing.values()) stale.remove();
    if (!this.history.length) list.append(empty('All clear', 'New notifications will appear here.'));
  }
}
