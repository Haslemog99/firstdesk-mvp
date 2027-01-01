export function metrics(values) {
  return el('div', 'desk-metrics', values.map(([label, value]) =>
    el('div', '', el('span', '', label), el('strong', '', value))));
}

// Components only accept DOM nodes and text. Templates from the API are never HTML.
export const byId = id => document.getElementById(id);

export function el(tag, style = '', ...children) {
  const node = document.createElement(tag);
  if (style) node.className = style;
  for (const child of children.flat()) {
    if (child != null && child !== false) node.append(child);
  }
  return node;
}

export function button(label, handler, style = '') {
  const node = el('button', style, label);
  node.type = 'button';
  node.addEventListener('click', async event => {
    if (node.getAttribute('aria-busy') === 'true') return;
    node.setAttribute('aria-busy', 'true');
    try {
      await handler(event);
    } catch (error) {
      notifyError(error);
    } finally {
      node.removeAttribute('aria-busy');
    }
  });
  return node;
}

export function notifyError(error) {
  const active = byId('deskDialog');
  if (active.open) {
    active.querySelector('[role=alert]').textContent = error.message;
  } else {
    toast(error.message, 'error');
  }
}

export function title(text) {
  return String(text).replaceAll('_', ' ').replace(/^\w/, first => first.toUpperCase());
}

export function avatar(name) {
  const words = String(name || '?').trim().split(/\s+/);
  const letters = (words[0][0] || '') + (words.length > 1 ? words.at(-1)[0] : '');
  const node = el('span', 'desk-avatar color-' + (letters.charCodeAt(0) % 5), letters.toUpperCase());
  node.setAttribute('aria-hidden', 'true');
  return node;
}

export function pill(text) {
  const value = title(text || 'Open');
  const good = /^(accepted|approved|available|closed|complete|completed|done|launched|merged|paid|passed|verified|active|resolved|matched|signed off)$/i;
  const risk = /failed|blocked|urgent|overdue|high|rework|reject|critical|exception|at risk|breach/i;
  const tone = good.test(value) ? 'positive' : risk.test(value) ? 'warning' : 'neutral';
  return el('span', 'desk-pill ' + tone, value);
}

export function section(heading, ...nodes) {
  return el('section', 'desk-section', el('h3', '', heading), ...nodes);
}

export function empty(heading, msg, action) {
  return el('div', 'desk-empty', el('strong', '', heading), el('p', '', msg), action);
}

export function badge(count) {
  return count ? el('span', 'desk-count', count) : null;
}

export function toolbar(name, ...actions) {
  return el('header', 'desk-toolbar', el('h1', '', name), ...actions);
}

export function markdown(value) {
  const node = el('div', 'desk-copy');
  const text = String(value ?? '');
  const tokens = /\[([^\]\n]+)\]\(((?:https?:\/\/|firstdesk:\/\/)[^\s)]+)\)|`([^`\n]+)`|\*\*([^*\n]+)\*\*|\*([^*\n]+)\*/g;
  let cursor = 0;
  for (const match of text.matchAll(tokens)) {
    node.append(text.slice(cursor, match.index));
    const [token, label, url, code, bold, italic] = match;
    if (url) node.append(link(label, url));
    else node.append(el(code ? 'code' : bold ? 'strong' : 'em', '', code || bold || italic));
    cursor = match.index + token.length;
  }
  node.append(text.slice(cursor));
  return node;
}

function link(label, url) {
  if (/^https?:\/\//.test(url)) {
    const anchor = el('a', '', label);
    anchor.href = url;
    anchor.target = '_blank';
    anchor.rel = 'noopener noreferrer';
    return anchor;
  }
  const actions = new Map([
    ['hr-onboarding', openHrPortal], ['training', () => openChecklist('training')],
    ['it-setup', () => openChecklist('it_setup')], ['files', openFiles],
    ['ci', openCiPanel], ['meeting', () => openMeeting()],
  ]);
  const key = url.slice('firstdesk://'.length);
  const ticket = key.match(/^(?:incidents|jira)\/([a-zA-Z0-9_-]{1,40})$/);
  const run = ticket ? async () => {
    if (cc === 'developer' && window.desk?.space?.role_desk) return desk.openRecord(ticket[1]);
    if (cc !== 'cybersecurity') return ojum(ticket[1]);
    await openToolTab('tickets');
    ojd(ticket[1]);
  } : actions.get(key);
  return run ? button(label, run, 'desk-link') : label;
}

export function chooser(label, choices, selected = '', hint = '') {
  const input = el('select');
  input.setAttribute('aria-label', label);
  if (hint) input.add(new Option(hint, ''));
  for (const choice of choices) {
    const [key, caption] = Array.isArray(choice) ? choice : [choice, choice];
    input.add(new Option(caption, key, false, key === selected));
  }
  return input;
}

export function control(spec) {
  const initial = spec.default ?? '';
  let node;
  if (spec.kind === 'select') {
    node = chooser(spec.label, spec.options, initial, spec.optional ? 'None' : 'Choose…');
  } else {
    node = el(spec.kind === 'textarea' ? 'textarea' : 'input');
    if (node.tagName === 'INPUT') {
      if (spec.kind === 'percent') {
        node.type = 'text';
        node.inputMode = 'decimal';
      } else {
        node.type = spec.kind === 'money' ? 'number' : spec.kind || 'text';
      }
      if (node.type === 'number') {
        node.min = 0;
        node.step = spec.kind === 'money' ? '0.01' : '1';
      }
    } else {
      node.rows = spec.rows || 4;
    }
    node.maxLength = spec.limit || 180;
    node.value = initial;
    node.placeholder = spec.placeholder || '';
  }
  node.name = spec.key;
  node.required = !spec.optional;
  return el('label', 'desk-field', spec.label, node);
}

export function actionForm({heading, subtitle, fields, submit, save, extras = []}, close) {
  const caption = el('h2', '', heading);
  const error = el('div', 'desk-error');
  error.setAttribute('role', 'alert');
  const confirm = el('button', 'primary', submit);
  confirm.type = 'submit';
  // Enter in a text input activates the first submit button in document order.
  const actions = el('footer', 'desk-actions', button('Cancel', close), confirm, ...extras);
  const form = el('form', '', caption, subtitle && el('p', 'desk-subtle', subtitle),
    fields.map(control), error, actions);
  form.onsubmit = async event => {
    event.preventDefault();
    if (confirm.disabled) return;
    for (const node of actions.children) node.disabled = true;
    error.textContent = '';
    try {
      await save(Object.fromEntries(new FormData(form)), event.submitter);
      close();
    } catch (problem) {
      error.textContent = problem.message;
      error.scrollIntoView({block: 'nearest'});
    } finally {
      for (const node of actions.children) node.disabled = false;
    }
  };
  return form;
}

// A native dialog traps focus and restores it to the calling control on Escape.
export function dialog(spec) {
  const modal = byId('deskDialog');
  const form = actionForm(spec, () => {
    if (modal.contains(form)) modal.close();
  });
  form.querySelector('h2').id = 'formTitle';
  modal.replaceChildren(form);
  modal.showModal();
  return form;
}

export function searchBox(label, apply) {
  const input = el('input', 'desk-search');
  input.type = 'search';
  input.setAttribute('aria-label', label);
  input.placeholder = label;
  input.oninput = () => apply(input.value.toLowerCase().trim());
  return input;
}

export function table(headers, rows) {
  const head = el('tr', '', headers.map(text => el('th', '', text)));
  const body = el('tbody', '', rows.map(row => el('tr', '', row.map(item => el('td', '', item)))));
  const wrapper = el('div', 'desk-table', el('table', '', el('thead', '', head), body));
  wrapper.tabIndex = 0;
  return wrapper;
}

export function downloadCSV(name, columns, rows) {
  function quote(value) {
    const text = typeof value === 'object' ? JSON.stringify(value) : String(value ?? '');
    const safe = typeof value === 'string' && /^[\s\u0000]*[=+\-@]/.test(text) ? "'" + text : text;
    return '"' + safe.replaceAll('"', '""') + '"';
  }
  const csv = [columns, ...rows].map(row => row.map(quote).join(',')).join('\r\n');
  const url = URL.createObjectURL(new Blob(['\uFEFF', csv], {type: 'text/csv;charset=utf-8'}));
  const a = el('a');
  a.href = url;
  a.download = name + '.csv';
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
