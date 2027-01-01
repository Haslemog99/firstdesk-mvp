import {avatar, button, byId, el, empty, notifyError, title} from './ui.js';
import {activity, records} from './records.js';
import {tasks} from './tasks.js';
import {chat, chatKey, chatWindow} from './chat.js';
import {mail, mailWindow} from './mail.js';
import {compliance} from './compliance.js';
import {Windows} from './windows.js';
import {Notifications} from './notifications.js';
import {legacyApps} from './legacy.js';

const careerDesks = {
  accountant: async () => (await import('./finance.js')).finance,
  procurement: async () => (await import('./procurement.js')).procurement,
  developer: async () => (await import('./engineering.js')).engineering,
  pm: async () => (await import('./product.js')).product,
  marketing: async () => (await import('./marketing.js')).marketing,
};

const applications = {
  cybersecurity: [{key: 'cases', name: 'Cases', icon: 'siem', kinds: ['investigation', 'containment', 'finding', 'exposure']}],
  grc: [{key: 'audit', name: 'Audit work', icon: 'records', kinds: ['control_test', 'sample', 'audit_return', 'audit_pack']},
        {key: 'risk', name: 'Findings & vendors', icon: 'siem', kinds: ['finding', 'vendor_risk']}],
};

const office = [
  {key: 'calendar', name: 'Calendar', icon: 'calendar', kinds: ['calendar', 'assignment', 'hr_invite']},
  {key: 'files', name: 'Files', icon: 'folder', kinds: ['document']},
  {key: 'people', name: 'Directory', icon: 'people', kinds: ['directory']},
  {key: 'self', name: 'My HR', icon: 'hr', kinds: ['profile', 'leave', 'handbook', 'conduct_case']},
  {key: 'it', name: 'Service desk', icon: 'service', kinds: ['service', 'access']},
  {key: 'ai', name: 'AI notebook', icon: 'records', kinds: ['assistant', 'suggestion']},
];

const editors = [
  {key: 'docs', name: 'Documents', icon: 'learn', format: 'Document'},
  {key: 'sheets', name: 'Sheets', icon: 'records', format: 'Spreadsheet'},
  {key: 'slides', name: 'Slides', icon: 'campaigns', format: 'Slides'},
];

const icons = {
  folder: 'M2 6a2 2 0 0 1 2-2h6l2 3h8a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2zM2 10h20',
  bell: 'M4 17h16l-2-3V9a6 6 0 1 0-12 0v5zM10 20a2.5 2.5 0 0 0 4 0',
  calendar: 'M4 5h16v16H4zM8 3v4m8-4v4M4 10h16M8 14h3m2 0h3M8 17h3',
  people: 'M15 8a3.5 3.5 0 1 1-7 0 3.5 3.5 0 0 1 7 0M5 20v-1a6.5 5 0 0 1 13 0v1M18 5a3 3 0 0 1 0 6m1 3q3 1 3 5',
  service: 'M4 16v-5a8 8 0 1 1 16 0v6q0 4-5 4h-3M4 11h4v6H4zm12 0h4v6h-4z',
  activity: 'M3 12a9 9 0 1 0 2-5l-2 2M3 4v5h5m4-2v6l3 2',
  records: 'M4 5h16v14H4zM4 10h16M4 15h16M10 10v9',
};

function icon(key) {
  const box = el('span', 'desk-icon');
  box.setAttribute('aria-hidden', 'true');
  if (Object.hasOwn(ICONS, key)) box.innerHTML = ICONS[key];
  else {
    const image = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    image.setAttribute('viewBox', '0 0 24 24');
    const path = document.createElementNS(image.namespaceURI, 'path');
    path.setAttribute('d', icons[key] || icons.records);
    image.append(path);
    box.append(image);
  }
  if (key === 'bell') return box;
  const tile = el('span', 'app-icon', box);
  tile.dataset.glyph = key;
  return tile;
}

// Resolve saved identifiers against the signed-in student's current snapshot.
function instance(key, editor) {
  if (key.startsWith('channel-') || key.startsWith('direct-')) return chatWindow(desk, key);
  if (!key.startsWith('record-')) return mailWindow(desk, key, editor);
  const row = desk.space.records.find(item => item.id === key.slice('record-'.length));
  const group = desk.owner(row);
  if (!group) return;
  return {key, name: row.id + ' · ' + row.title, icon: group.icon, width: 790,
    mount: frame => mount(frame, group, row.id)};
}

const windows = new Windows(icon, instance);
const notifications = new Notifications(windows, icon);

// Window-local navigation, shared workspace and revision checks.
function mount(frame, group, detailId) {
  const app = Object.create(desk);
  app.view = group?.key || frame.key;
  app.selection = '';
  app.folder = 'inbox';
  const page = detailId ? records :
    {inbox: mail, tasks, chat, activity, compliance}[frame.key] || group?.render || records;
  app.render = () => {
    if (frame.element.isConnected) frame.body.replaceChildren(page(app, group, detailId));
  };
  frame.select = id => {
    app.selection = id;
    if (frame.key === 'inbox') {
      const item = desk.inbox.find(m => m.id === id);
      app.folder = item?.folder && item.folder !== 'inbox' ? item.folder : item?.mailbox === 'Team' ? 'team' : 'inbox';
    }
    app.render();
  };
  frame.refresh = background => {
    if (app.updateView) return app.updateView(background);
    if (background && frame.body.contains(document.activeElement) &&
        document.activeElement.matches('input,select,textarea')) return;
    app.render();
  };
  app.render();
}

const desk = {
  windows,
  generation: 0,
  refreshToken: 0,
  writing: new Map(),
  active: false,
  name(key) { return this.space.people[key]?.name || title(key); },
  recipients() {
    return ['manager', 'teammate', 'it', 'hr', 'director', 'client'].map(key =>
      [key, this.name(key) + ' · ' + this.space.people[key].role]);
  },
  command(data) {
    return {run_id: this.space.run_id, request_id: crypto.randomUUID(), ...data};
  },
  accept(data) {
    if (!this.active || (this.space && (this.space.run_id !== data.run_id || this.space.revision > data.revision))) return false;
    this.space = data;
    return true;
  },
  stop() {
    this.generation++;
    this.active = false;
    clearInterval(this.poll);
    this.writing.clear();
    this.space = null;
    this.audit = null;
    this.inbox = this.tasks = this.sent = this.channels = this.tools = [];
    this.role = null;
    windows.reset();
    notifications.reset();
    byId('deskDialog').close();
    for (const name of ['deskDialog','deskUser','deskCompany','deskRole','deskLoading']) {
      byId(name).replaceChildren();
    }
    for (const field of document.querySelectorAll('.mo input,.mo textarea')) {
      if (field.type === 'checkbox') field.checked = false;
      else field.value = '';
    }
    _jiraTickets = [];
    _campaigns = [];
    ce = null;
    byId('tbsc').textContent = '0 pts';
    byId('tmc').textContent = '';
    document.title = 'FirstDesk';
    this.loaded = 0;
  },
  async start() {
    this.stop();
    const generation = this.generation;
    this.active = true;
    const main = byId('deskLoading');
    main.innerHTML = skeletonRows(6);
    try {
      await this.refresh();
      if (generation !== this.generation) return;
      main.replaceChildren();
      uc();
      this.poll = setInterval(() => {
        if (!document.hidden && !byId('deskDialog').open) this.refresh(true).catch(notifyError);
      }, 6500);
    } catch (error) {
      if (generation !== this.generation) return;
      main.replaceChildren(empty('Could not load your desk', error.message, button('Retry', () => this.start())));
    }
  },
  async refresh(background = false) {
    if (!this.active || (background && this.loading)) return;
    const version = ++this.refreshToken;
    const generation = this.generation;
    this.loading = version;
    try {
      await this.load(version, generation, background);
    } finally {
      if (this.loading === version) this.loading = null;
    }
  },
  async load(version, generation, background) {
    const previous = this.space;
    const url = '/api/workspace/tick?desktop=true' + (previous ? '' : '&include_layout=true');
    const space = await api.post(url, {}, {silent: true});
    if (version !== this.refreshToken || generation !== this.generation) return;
    if (previous && previous.run_id !== space.run_id) {
      this.stop();
      showLanding();
      toast('The simulation changed in another tab. Reopen your desk.', 'info');
      return;
    }
    const changed = !previous || this.displayedRevision !== space.revision;
    if (background && !changed && space.notices?.through === notifications.through && Date.now() - this.loaded < 30000) {
      notifications.sync(this, space.notices);
      const chats = [...windows.frames.values()].filter(frame => frame.key === 'chat' || frame.key.startsWith('channel-'));
      await Promise.all(chats.map(frame => frame.refresh?.(true)));
      return;
    }
    const requests = ['inbox', 'tasks', 'sent', 'slack', 'tools'];
    const career = !previous && space.role_desk ? careerDesks[space.career]?.() : null;
    if (space.career === 'grc') requests.push('grc');
    const [role, inbox, tasks, sent, channels, tools, audit] = await Promise.all([
      career, ...requests.map(key => api.get('/api/' + key, {silent: true})),
    ]);
    if (version !== this.refreshToken || generation !== this.generation || !this.accept(space)) return;
    this.loaded = Date.now();
    this.inbox = inbox.emails;
    this.sent = sent.sent;
    this.tasks = tasks.tasks;
    this.channels = channels.channels;
    this.tools = tools.tools || [];
    this.audit = audit;
    if (!previous) {
      this.role = role;
      byId('deskCompany').textContent = this.space.company;
      byId('deskRole').textContent = this.space.title;
      byId('deskUser').replaceChildren(avatar(this.name('you')), el('strong', '', this.name('you')));
    }
    this.updateCounts();
    this.displayedRevision = this.space.revision;
    if (!previous) windows.restore(space.run_id, space.window_layout);
    else await Promise.all([...windows.frames.values()].map(frame => frame.refresh?.(background)));
    if (version === this.refreshToken && generation === this.generation) {
      notifications.sync(this, space.notices);
    }
  },
  updateCounts() {
    const unread = this.inbox.filter(m => !m.read && (m.folder || 'inbox') === 'inbox').length;
    byId('tmc').textContent = unread || '';
    const apps = [];
    function add(key, name, icon, options = {}) {
      apps.push({key, name, icon, mount: frame => mount(frame), ...options});
    }
    const primary = {pin: true, shortcut: true};
    add('inbox', 'Mail', 'outlook', {...primary, count: unread});
    add('chat', 'Chat', 'slack', primary);
    add('tasks', 'Tasks', 'tasks', {...primary, count: this.tasks.filter(t => t.status !== 'done').length});
    const roles = this.role || applications[this.space.career] || [];
    this.groups = [...office, ...roles];
    const extra = new Set(this.space.records.map(r => r.kind));
    for (const group of this.groups) {
      for (const kind of group.kinds) extra.delete(kind);
    }
    if (extra.size) this.groups.push({key: 'register', name: 'Records', icon: 'records', kinds: [...extra]});
    for (const group of this.groups) {
      const pin = group === roles[0] || ['files', 'calendar'].includes(group.key);
      const shortcut = pin || group.key === 'it' || roles.includes(group);
      add(group.key, group.name, group.icon, {pin, shortcut, mount: frame => mount(frame, group)});
    }
    for (const group of editors) {
      add(group.key, group.name, group.icon, {mount: frame => mount(frame, {...group, kinds: ['document']})});
    }
    if (this.audit) add('compliance', 'ComplianceHub', 'records', primary);
    apps.push(...legacyApps(this));
    for (const tool of this.tools) {
      add('tool-' + tool.tool_id, tool.name, 'records', {mount: frame => openGenericTool(tool.tool_id, frame)});
    }
    add('activity', 'Activity', 'activity');
    for (const [id, key, label] of [['POL-03','conduct','Code of conduct'],['POL-04','aiPolicy','AI acceptable use']]) {
      if (this.space.records.some(row => row.id === id)) {
        add(key, label, 'learn', {action: () => this.openRecord(id)});
      }
    }
    windows.configure(apps);
  },
  open(key, id) {
    if (key === 'inbox' && id && windows.frames.has('message-' + id)) return windows.open('message-' + id);
    if (key === 'chat' && id && windows.frames.has(chatKey(id))) return windows.open(chatKey(id));
    if (this.active && this.space) return windows.open(key, id);
  },
  owner(row) {
    if (row?.kind === 'document') {
      const editor = editors.find(item => item.format === row.fields.format);
      if (editor) return editor;
    }
    return this.groups.find(item => item.kinds.includes(row?.kind));
  },
  openRecord(id) {
    if (windows.frames.has('record-' + id)) return this.open('record-' + id);
    const row = this.space.records.find(record => record.id === id);
    const group = this.owner(row);
    if (group) return this.open(group.key, id);
    throw new Error('Refresh to open this record.');
  },
  recordButton(id) {
    const record = this.space.records.find(row => row.id === id);
    return button(id + (record ? ' · ' + record.title : '') + ' →', () => this.openRecord(id), 'desk-record');
  },
};

for (const method of ['accept', 'refresh', 'updateCounts']) desk[method] = desk[method].bind(desk);
byId('deskRefresh').onclick = () => desk.refresh().catch(notifyError);
window.desk = desk;
