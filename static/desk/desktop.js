import {avatar, badge, button, byId, el, empty, notifyError, title} from './ui.js';
import {activity, records} from './records.js';
import {tasks} from './tasks.js';
import {chat} from './chat.js';
import {mail} from './mail.js';
import {compliance} from './compliance.js';
import {finance} from './finance.js';
import {procurement} from './procurement.js';
import {engineering} from './engineering.js';
import {product} from './product.js';

const careerDesks = {accountant: finance, procurement, developer: engineering, pm: product};

const applications = {
  cybersecurity: [{key: 'cases', name: 'Cases', icon: 'siem', kinds: ['investigation', 'containment', 'finding', 'exposure']}],
  grc: [{key: 'audit', name: 'Audit work', icon: 'records', kinds: ['control_test', 'sample', 'audit_return', 'audit_pack']},
        {key: 'risk', name: 'Findings & vendors', icon: 'siem', kinds: ['finding', 'vendor_risk']}],
};

const office = [
  {key: 'calendar', name: 'Calendar', icon: 'calendar', kinds: ['calendar', 'assignment', 'hr_invite']},
  {key: 'files', name: 'Files', icon: 'learn', kinds: ['document']},
  {key: 'people', name: 'Directory', icon: 'people', kinds: ['directory']},
  {key: 'self', name: 'My HR', icon: 'hr', kinds: ['profile', 'leave', 'handbook', 'conduct_case']},
  {key: 'it', name: 'Service desk', icon: 'service', kinds: ['service', 'access']},
  {key: 'ai', name: 'AI notebook', icon: 'records', kinds: ['assistant', 'suggestion']},
];

const suites = {
  accountant: ['Tallyline', 'sage', 'bank'],
  cybersecurity: ['Signalwatch', 'siem', 'siem'],
  marketing: ['Fieldnote', 'campaigns', 'campaigns'],
  developer: ['Branchline', 'jira', 'jira'],
};

const icons = {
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
  return box;
}

const desk = {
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
    this.selection = this.updateChat = null;
    this.view = 'inbox';
    this.folder = 'inbox';
    byId('deskDialog').close();
    for (const name of ['deskDialog','deskNav','deskMain','deskUser','deskCompany','deskRole','gtBody']) {
      byId(name).replaceChildren();
    }
    const table = el('table', 'tp-tbl');
    table.id = 'toolTable';
    document.querySelector('#w-tool .tp-body').replaceChildren(table);
    for (const field of document.querySelectorAll('.mo input,.mo textarea')) {
      if (field.type === 'checkbox') field.checked = false;
      else field.value = '';
    }
    for (const item of document.querySelectorAll('.window')) cw(item);
    _genericToolsCache = {};
    _siemAlerts = [];
    _jiraTickets = [];
    _campaigns = [];
    ce = ds = ct = null;
    byId('tbsc').textContent = '0 pts';
    byId('tmc').textContent = '';
    document.title = 'FirstDesk';
    this.loaded = 0;
  },
  async start() {
    this.stop();
    this.active = true;
    const main = byId('deskMain');
    main.innerHTML = skeletonRows(6);
    try {
      await this.refresh();
      if (!this.active) return;
      uc();
      this.poll = setInterval(() => {
        if (!document.hidden && !byId('deskDialog').open) this.refresh(true).catch(notifyError);
      }, 6500);
    } catch (error) {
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
    const space = await api.post('/api/workspace/tick', {}, {silent: true});
    if (version !== this.refreshToken || generation !== this.generation) return;
    if (previous && previous.run_id !== space.run_id) {
      this.stop();
      showLanding();
      toast('The simulation changed in another tab. Reopen your desk.', 'info');
      return;
    }
    const changed = !previous || this.displayedRevision !== space.revision;
    if (background && !changed && Date.now() - this.loaded < 30000) {
      if (this.updateChat) await this.updateChat();
      return;
    }
    const requests = ['inbox', 'tasks', 'sent', 'slack', 'tools'];
    if (space.career === 'grc') requests.push('grc');
    const [inbox, tasks, sent, channels, tools, audit] = await Promise.all(
      requests.map(key => api.get('/api/' + key, {silent: true})));
    if (version !== this.refreshToken || generation !== this.generation || !this.accept(space)) return;
    this.loaded = Date.now();
    this.inbox = inbox.emails;
    this.sent = sent.sent;
    this.tasks = tasks.tasks;
    this.channels = channels.channels;
    this.tools = tools.tools || [];
    this.audit = audit;
    if (!previous) {
      byId('deskCompany').textContent = this.space.company;
      byId('deskRole').textContent = this.space.title;
      byId('deskUser').replaceChildren(avatar(this.name('you')), el('strong', '', this.name('you')));
    }
    this.updateCounts();
    if (this.updateChat) {
      this.displayedRevision = this.space.revision;
      await this.updateChat();
    } else if (!background || (changed && !document.activeElement.matches('input,select,textarea') && !byId('deskDialog').open)) {
      this.render();
    }
  },
  updateCounts() {
    const unread = this.inbox.filter(m => !m.read && (m.folder || 'inbox') === 'inbox').length;
    byId('tmc').textContent = unread || '';
    const main = byId('deskNav');
    const nav = [];
    const add = (key, label, glyph, action, count) => {
      const node = button([icon(glyph), el('span', '', label), badge(count)], action || (() => this.open(key)));
      node.dataset.page = key;
      if (this.view === key) node.setAttribute('aria-current', 'page');
      nav.push(node);
    };
    add('inbox', 'Mail', 'outlook', null, unread);
    add('chat', 'Chat', 'slack');
    add('tasks', 'Tasks', 'tasks', null, this.tasks.filter(t => t.status !== 'done').length);
    add('calendar', 'Calendar', 'calendar');
    add('files', 'Files', 'learn');
    nav.push(el('h2', '', 'Applications'));
    const role = this.space.role_desk && careerDesks[this.space.career];
    const suite = !role && suites[this.space.career];
    if (suite) add('suite', suite[0], suite[1], () => openToolTab(suite[2]));
    if (!role && this.space.career === 'developer') add('ci', 'Build history', 'activity', openCiPanel);
    if (this.audit) add('compliance', 'ComplianceHub', 'records');
    this.groups = [...office, ...(role || applications[this.space.career] || [])];
    const extra = new Set(this.space.records.map(r => r.kind));
    for (const group of this.groups) {
      for (const kind of group.kinds) extra.delete(kind);
      if (!office.includes(group)) add(group.key, group.name, group.icon);
    }
    if (extra.size) {
      this.groups.push({key: 'register', name: 'Records', kinds: [...extra]});
      add('register', 'Records', 'records');
    }
    for (const tool of this.tools) {
      add('tool-' + tool.tool_id, tool.name, 'records', () => openGenericTool(tool.tool_id));
    }
    nav.push(el('h2', '', 'Company'));
    for (const group of office.slice(2)) add(group.key, group.name, group.icon);
    add('activity', 'Activity', 'activity');
    nav.push(el('h2', '', 'Onboarding'));
    add('forms', 'New starter', 'hr', openHrPortal);
    if (this.space.records.some(row => row.id === 'POL-03')) {
      add('conduct', 'Code of conduct', 'learn', () => this.openRecord('POL-03'));
    }
    if (this.space.records.some(row => row.id === 'POL-04')) {
      add('aiPolicy', 'AI acceptable use', 'learn', () => this.openRecord('POL-04'));
    }
    add('training', 'Training', 'learn', () => openChecklist('training'));
    add('setup', 'IT setup', 'service', () => openChecklist('it_setup'));
    add('drive', 'Shared drive', 'records', openFiles);
    if (this.navSignature !== nav.map(n => n.outerHTML).join('') || !main.childElementCount) {
      this.navSignature = nav.map(n => n.outerHTML).join('');
      main.replaceChildren(...nav);
    }
  },
  open(key, id) {
    if (!this.active || !this.space) return;
    for (const item of document.querySelectorAll('.window')) cw(item);
    this.view = key;
    this.selection = id || '';
    if (key === 'inbox') this.folder = 'inbox';
    this.updateCounts();
    this.render();
    byId('deskMain').focus({preventScroll: true});
  },
  openRecord(id) {
    const row = this.space.records.find(record => record.id === id);
    const group = this.groups.find(item => item.kinds.includes(row?.kind));
    if (group) this.open(group.key, id);
    else throw new Error('Refresh to open this record.');
  },
  recordButton(id) {
    const record = this.space.records.find(row => row.id === id);
    return button(id + (record ? ' · ' + record.title : '') + ' →', () => this.openRecord(id), 'desk-record');
  },
  render() {
    this.updateChat = null;
    this.displayedRevision = this.space.revision;
    const page = {inbox: mail, tasks, chat, activity, compliance}[this.view];
    const group = this.groups.find(item => item.key === this.view);
    const render = page || group?.render || records;
    byId('deskMain').replaceChildren(render(this, group));
  },
};

byId('deskRefresh').onclick = () => desk.refresh().catch(notifyError);
window.desk = desk;
