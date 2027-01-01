import {button, el, metrics, pill, section, table} from './ui.js';

const records = (desk, kind) => desk.space.records.filter(row => row.kind === kind);

function sprint(desk) {
  const issues = records(desk, 'issue').filter(row => row.task_id);
  return metrics([['Sprint', issues.at(-1)?.fields.sprint || 'Checkout'],
    ['Assigned', issues.length], ['Blocked', issues.filter(row => row.status === 'Blocked').length],
    ['Delivered', issues.filter(row => row.status === 'Done').length]]);
}

function pipeline(desk, id) {
  const run = records(desk, 'build').find(item => item.id === id);
  if (!run) return null;
  return section('Continuous integration', el('div', 'desk-line',
    button(run.id, () => desk.openRecord(run.id), 'desk-record'), pill(run.status)),
    consoleOutput(run.fields.log || run.fields.pipeline));
}

function consoleOutput(text) {
  return el('pre', 'desk-console', el('code', '', text));
}

function source(desk, row, fields) {
  if (row.kind === 'pull') {
    const {change, reviewer, review_comment: comment, latest_build: run} = fields;
    delete fields.change;
    delete fields.review_comment;
    return el('div', 'desk-section', section(fields.branch + ' → ' + fields.base, consoleOutput(change)),
      comment && section(reviewer + ' · Review', el('p', 'desk-callout', comment)), run && pipeline(desk, run));
  }
  const {file, source, guide, output, manifest} = fields;
  delete fields.source;
  delete fields.expression;
  delete fields.output;
  delete fields.guide;
  delete fields.manifest;
  return section(file, manifest && el('p', '', 'Manifest · ' + manifest), consoleOutput(source),
    guide && el('p', 'desk-copy', guide), output && consoleOutput(output));
}

function build(desk, row, fields) {
  const {pipeline, log} = fields;
  delete fields.log;
  delete fields.pipeline;
  return section(pipeline, consoleOutput(log || 'Running checks on ' + fields.commit + '…'));
}

function issue(desk, row, fields) {
  const {acceptance, next_step: next, log, results, query} = fields;
  if (!acceptance) return null;
  delete fields.acceptance;
  delete fields.next_step;
  delete fields.log;
  delete fields.results;
  delete fields.query;
  return section('Acceptance criteria', el('p', 'desk-copy', acceptance),
    next && el('p', 'desk-callout', next), log && consoleOutput(log),
    query && consoleOutput(query), results && table(['Order', 'Total (p)'],
      results.map(item => [item.order_ref, item.total_pence])));
}

function health(desk, row, fields) {
  if (!fields.trend?.length) return null;
  const {trend, sample, trace} = fields;
  delete fields.trend;
  delete fields.trace;
  delete fields.sample;
  return section(sample, table(trend.map(item => '+' + item.minute + ' min'),
    [trend.map(item => item.errors + ' errors')]), consoleOutput(trace));
}

export const engineering = [
  {key: 'board', name: 'Branchline', icon: 'jira', kinds: ['issue', 'support'],
    header: sprint, detail: issue, subtitle: row => row.fields.priority || row.fields.source},
  {key: 'repo', name: 'Repository', icon: 'records', kinds: ['branch', 'pull'], detail: source,
    hint: 'Create a branch from a reproduced issue in Branchline.'},
  {key: 'ci', name: 'Build history', icon: 'activity', kinds: ['build'], detail: build,
    subtitle: row => row.fields.branch, hint: 'Request review in Repository to start the pipeline.'},
  {key: 'ops', name: 'Operations', icon: 'service', kinds: ['monitor', 'release', 'change', 'outage', 'postmortem'],
    detail: health, hint: 'Live deployments and alerts arrive here during the release window.'},
];
