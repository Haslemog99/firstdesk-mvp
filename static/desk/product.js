import {button, el, metrics, pill, section, table} from './ui.js';

function linked(desk, row, kind) {
  return desk.space.records.filter(r => row.links.includes(r.id) && r.kind === kind);
}

function roadmap(desk) {
  const cards = desk.space.records.filter(row => row.kind === 'feature');
  const reports = desk.space.records.filter(row => row.kind === 'feedback');
  return metrics([['Ideas', cards.filter(row => row.status === 'Idea').length],
    ['In delivery', cards.filter(row => ['Planned', 'In progress', 'At risk'].includes(row.status)).length],
    ['Live', cards.filter(row => row.status === 'Launched').length],
    ['Insights linked', reports.filter(row => row.status === 'Linked').length]]);
}

function priorities(desk, row, fields) {
  const cards = row.kind === 'spec' ? linked(desk, row, 'feature') : [row];
  const options = cards.filter(card => card.fields.effort);
  if (!options.length) return null;
  const method = fields.method;
  delete fields.method;
  for (const field of ['reach', 'impact', 'confidence', 'effort', 'rice']) delete fields[field];
  return section('Opportunity scoring', method && el('p', 'desk-copy', method),
    table(['Feature', 'Reach', 'Impact', 'Confidence', 'Effort', 'RICE'], options.map(card => {
      const {reach, impact, confidence, effort, rice} = card.fields;
      return [card.id, reach, impact, confidence + '%', effort, rice ?? '—'];
    })));
}

function discovery(desk, row, fields) {
  if (row.kind === 'spec') return priorities(desk, row, fields);
  if (row.kind === 'feedback') {
    const {quote, source, segment} = fields;
    delete fields.quote;
    delete fields.source;
    delete fields.segment;
    return section(source + ' · ' + segment, el('blockquote', 'desk-callout', quote));
  }
  const steps = fields.steps || [];
  delete fields.steps;
  return section('Prototype flow', el('ol', 'desk-prototype', steps.map(step => el('li', '', step))),
    linked(desk, row, 'feedback').map(item => el('p', 'desk-copy', item.title + ' · ' + item.fields.quote)));
}

function analytics(desk, row, fields) {
  const {cohorts, replay, definition, dashboard} = fields;
  delete fields.cohorts;
  delete fields.replay;
  delete fields.definition;
  delete fields.dashboard;
  if (row.kind === 'experiment') {
    return section('Reported · ' + dashboard, el('p', 'desk-callout', definition),
      table(['Variant', 'Visitors', 'All events', 'Completed'], (cohorts || []).map(item =>
        [item.variant, item.visitors, item.combined, item.completed])));
  }
  if (cohorts) {
    return section('Payment → purchase', table(['Device', 'Visits per arm', 'Control', 'Pilot'],
      cohorts.map(item => [item.segment, item.visits, item.control, item.pilot])),
    replay && section('Session replay · ' + fields.segment, el('ol', 'desk-replay',
      replay.map(event => el('li', '', event)))));
  }
  const {signups, first_workspace: workspaces, first_workflow: workflows} = fields;
  if (!signups) return null;
  delete fields.signups;
  delete fields.first_workspace;
  delete fields.first_workflow;
  const steps = [['Sign-ups', signups], ['Workspace created', workspaces], ['First workflow', workflows]];
  return section('Trial activation', steps.map(([label, count]) => {
    const bar = el('meter');
    bar.max = signups;
    bar.value = count;
    bar.setAttribute('aria-label', label);
    return el('div', 'desk-funnel-step', label, bar, el('strong', '', count));
  }));
}

function sprint(desk, row) {
  if (!['sprint', 'slip'].includes(row.kind)) return null;
  const stories = linked(desk, row, 'story');
  return section('Engineering board', stories.map(story => el('div', 'desk-line',
    button(story.id + ' · ' + story.title, () => desk.openRecord(story.id), 'desk-record'),
    el('span', 'desk-subtle', story.fields.points + ' pts'), pill(story.status))));
}

export const product = [
  {key: 'roadmap', name: 'Trailmap', icon: 'records', kinds: ['feature'], header: roadmap,
    detail: priorities, subtitle: row => row.fields.target || row.fields.theme},
  {key: 'discovery', name: 'Discovery', icon: 'people', kinds: ['feedback', 'design', 'spec'],
    detail: discovery, subtitle: row => row.fields.source, hint: 'The research inbox opens with the next customer study.'},
  {key: 'analytics', name: 'Analytics', icon: 'activity', kinds: ['experiment', 'funnel'], detail: analytics},
  {key: 'delivery', name: 'Delivery', icon: 'jira', kinds: ['story', 'sprint', 'slip', 'rollout'],
    detail: sprint, subtitle: row => row.fields.sprint || row.fields.team,
    hint: 'Approved requirements create linked stories here.'},
];
