import {byId, button, el, empty} from './ui.js';

const limits = (n, low, high) => Math.round(Math.min(high, Math.max(low, n)));
const stage = byId('windows');

function constrain(rect) {
  const width = limits(rect.width, 360, stage.clientWidth);
  const height = limits(rect.height, 260, stage.clientHeight);
  return {width, height, x: limits(rect.x, 0, stage.clientWidth - width),
    y: limits(rect.y, 0, stage.clientHeight - height)};
}

function snapBounds(mode) {
  const width = stage.clientWidth;
  const height = stage.clientHeight;
  const middle = Math.floor(width / 2);
  const halfway = Math.floor(height / 2);
  const x = mode.endsWith('right') ? middle : 0;
  const y = mode.startsWith('bottom') ? halfway : 0;
  return {x, y, width: mode.endsWith('left') ? middle : width - x,
    height: mode.startsWith('top') ? halfway : height - y};
}

function snapTarget(event, area) {
  const horizontal = event.clientX <= area.left + 24 ? 'left' : event.clientX >= area.right - 24 ? 'right' : '';
  if (horizontal && event.clientY <= area.top + 32) return 'top-' + horizontal;
  if (horizontal && event.clientY >= area.bottom - 32) return 'bottom-' + horizontal;
  if (event.clientY <= area.top + 8) return 'max';
  return horizontal;
}

function position(element, bounds) {
  Object.assign(element.style, {
    left: bounds.x + 'px', top: bounds.y + 'px',
    width: bounds.width + 'px', height: bounds.height + 'px',
  });
}

function place(frame) {
  const {rect, element} = frame;
  const mode = stage.clientWidth <= 640 ? 'max' : frame.mode;
  element.dataset.mode = mode;
  position(element, mode === 'float' ? constrain(rect) : snapBounds(mode));
  const label = frame.mode === 'float' ? 'Maximise' : 'Restore';
  frame.zoom.title = label;
  frame.zoom.setAttribute('aria-label', label);
}

function resize(rect, edge, dx, dy) {
  let {x, y, width, height} = rect;
  if (edge.includes('e')) width += dx;
  if (edge.includes('s')) height += dy;
  if (edge.includes('w')) {
    const left = limits(x + dx, 0, x + width - 360);
    width += x - left;
    x = left;
  }
  if (edge.includes('n')) {
    const top = limits(y + dy, 0, y + height - 260);
    height += y - top;
    y = top;
  }
  return {x, y, width: Math.min(width, stage.clientWidth - x),
    height: Math.min(height, stage.clientHeight - y)};
}

function handleDrag(handle, frame, save, edge = '') {
  handle.onpointerdown = start => {
    if (start.button !== 0 || !start.isPrimary || start.target.closest('button') || stage.clientWidth <= 640) return;
    handle.setPointerCapture(start.pointerId);
    const hint = byId('snapHint');
    const area = stage.getBoundingClientRect();
    const initial = constrain(frame.rect);
    const originalMode = frame.mode;
    const fraction = (start.clientX - frame.element.getBoundingClientRect().left) / frame.element.clientWidth;
    if (originalMode !== 'float') {
      initial.x = start.clientX - area.left - initial.width * fraction;
      initial.y = start.clientY - area.top - 16;
    }
    let snap = '';
    handle.onpointermove = event => {
      if (event.pointerId !== start.pointerId) return;
      const dx = event.clientX - start.clientX;
      const dy = event.clientY - start.clientY;
      if (Math.abs(dx) + Math.abs(dy) < 3) return;
      if (!edge) {
        snap = snapTarget(event, area);
        hint.hidden = !snap;
        if (snap) position(hint, snapBounds(snap));
      }
      frame.mode = 'float';
      frame.rect = constrain(edge ? resize(initial, edge, dx, dy) :
        {...initial, x: initial.x + dx, y: initial.y + dy});
      place(frame);
    };
    handle.onlostpointercapture = () => {
      handle.onpointermove = null;
      hint.hidden = true;
      if (snap) frame.mode = snap;
      place(frame);
      save();
    };
  };
}

function control(label, style, action) {
  const node = button('', action, style);
  node.setAttribute('aria-label', label);
  node.title = label;
  return node;
}

// The map is kept in stacking order. A focus change only raises a frame;
// no document, editor or conversation is remounted when switching apps.
export class Windows {
  frames = new Map();
  pending = null;
  saving = null;
  constructor(icon, instance) {
    this.icon = icon;
    this.instance = instance;
    window.addEventListener('pagehide', () => this.flush(true));
    document.addEventListener('visibilitychange', () => {
      if (document.hidden) this.flush(true);
    });
    new ResizeObserver(() => this.frames.forEach(place)).observe(stage);
    document.addEventListener('keydown', event => this.keyboard(event));
    document.addEventListener('keyup', event => {
      if (this.cycling && ['Alt', 'Meta'].includes(event.key)) this.choose();
    });
    window.addEventListener('blur', () => { if (this.cycling) this.dismiss(); });
    document.addEventListener('pointerdown', event => {
      if (this.panel && !event.target.closest('.flyout,#bell,#viewKey,#startKey')) this.dismiss();
    });
    byId('showDesktop').onclick = () => this.showDesktop();
    byId('startKey').onclick = () => this.toggle('startMenu', 'startKey');
    byId('viewKey').onclick = () => {
      this.populateSwitcher();
      this.toggle('switcher', 'viewKey');
    };
    byId('findApp').oninput = () => this.filter();
    byId('findApp').onkeydown = event => {
      if (event.key === 'Enter') byId('deskNav').querySelector('button:not([hidden])')?.click();
    };
  }

  get front() {
    return [...this.frames.values()].reverse().find(frame => !frame.element.hidden);
  }

  restore(runId, layout) {
    this.runId = runId;
    for (const item of layout || []) {
      if (this.frames.has(item.key)) continue;
      const app = this.apps.get(item.key) || this.instance(item.key, item.editor);
      if (app?.mount) this.create(app, item);
    }
    this.paint();
    this.savedLayout = layout ? JSON.stringify(this.layout()) : null;
    if (!layout) this.open('inbox');
    else (this.front?.body || byId('startKey')).focus({preventScroll: true});
  }

  reset() {
    this.flush();
    this.dismiss();
    this.runId = null;
    this.savedLayout = null;
    this.shown = null;
    for (const frame of this.frames.values()) frame.dispose?.();
    this.frames.clear();
    this.apps = null;
    stage.replaceChildren();
    byId('snapHint').hidden = true;
    for (const id of ['running','shortcuts','deskNav','switcher']) byId(id).replaceChildren();
  }

  layout() {
    const windows = [...this.frames.values()].map(({key, rect, mode, element, editor, chatDraft}) =>
      ({key, ...rect, mode, minimized: element.hidden, editor, chat_draft: chatDraft}));
    return {run_id: this.runId, windows};
  }

  save() {
    if (!this.runId) return;
    clearTimeout(this.saveTimer);
    this.saveTimer = setTimeout(() => this.flush(), 500);
  }

  flush(leaving = false) {
    if (this.saveTimer) {
      clearTimeout(this.saveTimer);
      this.saveTimer = null;
      this.pending = this.layout();
    }
    // During navigation the browser can finish a keepalive request but
    // cannot run a promise callback to start the next queued save.
    if (!this.pending || (this.saving && !leaving)) return this.saving;
    const layout = this.pending;
    this.pending = null;
    const serialized = JSON.stringify(layout);
    if (!this.saving && serialized === this.savedLayout) return;
    // A large set of drafts can exceed the browser's 64 KiB keepalive quota.
    const keepalive = new Blob([serialized]).size <= (leaving ? 65536 : 32768);
    const request = api.post('/api/workspace/layout', layout, {silent: true, keepalive})
      .then(() => {
        if (this.saving === request && this.runId === layout.run_id) this.savedLayout = serialized;
      }).catch(() => {
        if (this.saving === request && this.runId === layout.run_id) {
          toast('Could not save the window layout.', 'error');
        }
      }).finally(() => {
        if (this.saving !== request) return;
        this.saving = null;
        if (this.pending) return this.flush();
      });
    this.saving = request;
    return request;
  }

  configure(apps) {
    const changed = !this.apps || [...this.apps.keys()].join('|') !== apps.map(app => app.key).join('|');
    this.apps = new Map(apps.map(app => [app.key, app]));
    if (changed) {
      const shortcut = app => {
        const node = button([this.icon(app.icon), el('span', '', app.name), el('span', 'app-counter')],
          () => this.open(app.key));
        node.dataset.page = app.key;
        node.title = app.name;
        return node;
      };
      byId('deskNav').replaceChildren(...apps.map(shortcut));
      byId('shortcuts').replaceChildren(...apps.filter(app => app.shortcut).map(shortcut));
      byId('running').replaceChildren();
      this.filter();
    }
    this.paint();
  }

  filter() {
    const term = byId('findApp').value.toLowerCase().trim();
    for (const node of byId('deskNav').children) node.hidden = !node.title.toLowerCase().includes(term);
  }

  paint() {
    const front = this.front;
    let z = 1;
    for (const frame of this.frames.values()) {
      frame.element.classList.toggle('is-front', frame === front);
      frame.element.style.zIndex = z++;
    }
    const bar = byId('running');
    for (const node of [...bar.children]) {
      const key = node.dataset.page;
      if (!this.apps.get(key)?.pin && !this.frames.has(key)) node.remove();
    }
    const entries = new Map(this.apps);
    for (const frame of this.frames.values()) entries.set(frame.key, frame.app);
    for (const app of entries.values()) {
      const running = this.frames.has(app.key);
      if (!app.pin && !running) continue;
      let node = [...bar.children].find(item => item.dataset.page === app.key);
      if (!node) {
        node = button([this.icon(app.icon), el('span', 'app-counter')], () => {
          if (this.front?.key === app.key) this.hide(this.front);
          else return this.open(app.key);
        });
        node.dataset.page = app.key;
        bar.append(node);
      }
      node.setAttribute('aria-label', app.name);
      node.title = app.name;
      node.toggleAttribute('data-open', running);
      node.setAttribute('aria-pressed', String(front?.key === app.key));
    }
    for (const node of document.querySelectorAll('[data-page] > .app-counter')) {
      node.textContent = this.apps.get(node.parentElement.dataset.page)?.count || '';
    }
  }

  create(app, saved) {
    const key = app.key;
    const offset = (this.frames.size % 5) * 28;
    const rect = saved ? {x: saved.x, y: saved.y, width: saved.width, height: saved.height} : constrain({
      x: 122 + offset, y: 28 + offset,
      width: Math.min(app.width || 1110, stage.clientWidth - 160),
      height: Math.min(798, stage.clientHeight - 86),
    });
    const body = el('div', 'app-content');
    body.tabIndex = -1;
    const caption = el('header', 'os-caption', this.icon(app.icon), el('strong', '', app.name));
    const element = el('section', 'os-window', caption, body);
    element.setAttribute('aria-label', app.name);
    element.dataset.app = key;
    element.hidden = !!saved?.minimized;
    const frame = {key, app, element, body, rect, mode: saved?.mode || 'float',
      editor: saved?.editor, chatDraft: saved?.chat_draft};
    frame.rename = name => {
      if (name === app.name) return;
      app.name = name;
      caption.querySelector('strong').textContent = name;
      element.setAttribute('aria-label', name);
      this.paint();
    };
    this.frames.set(key, frame);
    const zoom = () => this.arrange(frame, frame.mode === 'float' ? 'max' : 'float');
    frame.zoom = control('Maximise', 'wdot x', zoom);
    caption.append(control('Snap left', 'snap', () => this.arrange(frame, 'left')),
      control('Snap right', 'snap right', () => this.arrange(frame, 'right')),
      control('Minimise', 'wdot m', () => this.hide(frame)), frame.zoom,
      control('Close', 'wdot c', () => this.hide(frame, true)));
    caption.ondblclick = event => { if (!event.target.closest('button')) zoom(); };
    const save = () => this.save();
    handleDrag(caption, frame, save);
    for (const edge of ['n','e','s','w','ne','nw','se','sw']) {
      const grip = el('span', 'os-grip ' + edge);
      handleDrag(grip, frame, save, edge);
      element.append(grip);
    }
    element.addEventListener('pointerdown', () => this.raise(frame), true);
    element.addEventListener('focusin', event => {
      this.raise(frame);
      if (body.contains(event.target)) frame.lastFocus = event.target;
    });
    stage.append(element);
    place(frame);
    if (!element.hidden) this.mount(frame);
    return frame;
  }

  mount(frame) {
    frame.ready = Promise.resolve().then(() => {
      if (frame.element.isConnected) return frame.app.mount(frame);
    }).catch(error => {
      if (!frame.element.isConnected) return;
      frame.dispose?.();
      frame.body.replaceChildren(empty('Could not load this app', error.message,
        button('Retry', () => this.mount(frame))));
    });
    return frame.ready;
  }

  async open(key, id, editor) {
    if (!this.apps) return;
    const app = this.frames.get(key)?.app || this.apps.get(key) || this.instance(key, editor);
    if (!app) return;
    this.dismiss();
    if (app.action) return app.action();
    if (!this.frames.has(key) && this.frames.size >= 64) {
      toast('Close a window to open another one.', 'info');
      return;
    }
    const frame = this.frames.get(key) || this.create(app);
    this.raise(frame, true);
    if (!frame.ready) this.mount(frame);
    await frame.ready;
    if (frame.element.isConnected && id !== undefined) return frame.select?.(id);
  }

  raise(frame, focus = false) {
    if (!frame.element.isConnected) return;
    if (frame !== this.front || focus) {
      // A new window is already last in the map before its first paint.
      if (!frame.element.classList.contains('is-front')) frame.app.activate?.();
      this.shown = null;
      this.frames.delete(frame.key);
      this.frames.set(frame.key, frame);
      frame.element.hidden = false;
      this.paint();
      this.save();
    }
    if (focus) {
      const target = frame.body.contains(frame.lastFocus) ? frame.lastFocus : frame.body;
      target.focus({preventScroll: true});
      byId('running').querySelector('[aria-pressed=true]')?.scrollIntoView({block:'nearest', inline:'nearest'});
    }
  }

  arrange(frame, mode) {
    frame.mode = mode;
    place(frame);
    this.save();
  }

  hide(frame, close = false) {
    if (this.frames.get(frame.key) !== frame) return;
    if (close) {
      frame.dispose?.();
      this.frames.delete(frame.key);
      frame.element.remove();
    } else frame.element.hidden = true;
    this.paint();
    if (this.front) this.raise(this.front, true);
    else {
      this.save();
      byId('startKey').focus();
    }
  }

  showDesktop() {
    if (this.shown) {
      for (const frame of this.shown) frame.element.hidden = false;
      this.shown = null;
    } else {
      this.shown = [...this.frames.values()].filter(frame => !frame.element.hidden);
      for (const frame of this.shown) frame.element.hidden = true;
    }
    this.paint();
    this.save();
    (this.front?.body || byId('startKey')).focus();
  }

  toggle(id, trigger) {
    const panel = byId(id);
    const wasOpen = this.panel === panel;
    this.dismiss();
    if (wasOpen) return;
    this.panel = panel;
    this.trigger = byId(trigger);
    this.trigger.setAttribute('aria-expanded', 'true');
    panel.hidden = false;
    if (id === 'startMenu') {
      byId('findApp').value = '';
      this.filter();
      byId('findApp').focus();
    } else (panel.querySelector('button') || panel).focus();
  }

  dismiss(restore = false) {
    if (!this.panel) return;
    this.panel.hidden = true;
    this.trigger.setAttribute('aria-expanded', 'false');
    if (restore) this.trigger.focus();
    this.panel = null;
    this.cycling = false;
  }

  populateSwitcher() {
    const list = [...this.frames.keys()].reverse();
    const panel = byId('switcher');
    panel.replaceChildren(...list.map(key => {
      const app = this.frames.get(key).app;
      const item = button([this.icon(app.icon), app.name], () => this.open(key));
      item.dataset.key = key;
      return item;
    }));
    if (!list.length) panel.append(el('p', '', 'No open windows'));
  }

  choose() {
    const selected = byId('switcher').querySelector('[aria-current]');
    if (selected) this.open(selected.dataset.key);
  }

  keyboard(event) {
    if (!this.runId || document.querySelector('dialog[open],.mo.on,#guideOverlay.on')) return;
    const key = event.key;
    if (this.panel && key === 'Escape') {
      event.preventDefault();
      this.dismiss(true);
      return;
    }
    if (!event.altKey && !event.metaKey) return;
    if (key === 'Tab' || key === '`' || event.code === 'Backquote') {
      event.preventDefault();
      if (!this.frames.size) return;
      if (!this.cycling) {
        this.dismiss();
        this.populateSwitcher();
        this.toggle('switcher', 'viewKey');
        this.cycling = true;
      }
      const items = [...byId('switcher').children];
      const index = items.indexOf(document.activeElement);
      const item = items[(index + (event.shiftKey ? -1 : 1) + items.length) % items.length];
      for (const choice of items) choice.removeAttribute('aria-current');
      item.setAttribute('aria-current', 'true');
      item.focus();
      return;
    }
    const frame = this.front;
    if (!frame || !frame.element.contains(event.target)) return;
    if (event.target.isContentEditable || event.target.matches('input,textarea,select')) return;
    const directions = {ArrowLeft: 'left', ArrowRight: 'right', ArrowUp: 'max', ArrowDown: 'float'};
    if (!Object.hasOwn(directions, key)) return;
    event.preventDefault();
    if (event.ctrlKey || event.shiftKey) {
      const dx = key === 'ArrowLeft' ? -24 : key === 'ArrowRight' ? 24 : 0;
      const dy = key === 'ArrowUp' ? -24 : key === 'ArrowDown' ? 24 : 0;
      const {x, y, width, height} = frame.rect;
      frame.rect = constrain(event.shiftKey ? resize(frame.rect, 'se', dx, dy) :
        {x: x + dx, y: y + dy, width, height});
      this.arrange(frame, 'float');
    } else if (['left', 'right'].includes(frame.mode) && ['ArrowUp', 'ArrowDown'].includes(key)) {
      this.arrange(frame, (key === 'ArrowUp' ? 'top-' : 'bottom-') + frame.mode);
    } else if (key === 'ArrowDown' && frame.mode === 'float') this.hide(frame);
    else this.arrange(frame, directions[key]);
  }
}
