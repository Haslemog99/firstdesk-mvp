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

function repository(desk, row, fields) {
  if (row.kind === 'pull') {
    const {change, reviewer, review_comment: comment, latest_build: run} = fields;
    return el('div', 'desk-section', section(fields.branch + ' → ' + fields.base, consoleOutput(change)),
      comment && section(reviewer + ' · Review', el('p', 'desk-callout', comment)), run && pipeline(desk, run));
  }
  const {file, source, guide, output, manifest} = fields;
  return section(file, manifest && el('p', '', 'Manifest · ' + manifest), consoleOutput(source),
    guide && el('p', 'desk-copy', guide), output && consoleOutput(output));
}

function build(desk, row, fields) {
  const {pipeline, log} = fields;
  return section(pipeline, consoleOutput(log || 'Running checks on ' + fields.commit + '…'));
}

function issue(desk, row, fields) {
  const {acceptance, next_step: next, log, results, query} = fields;
  if (!acceptance) return null;
  return section('Acceptance criteria', el('p', 'desk-copy', acceptance),
    next && el('p', 'desk-callout', next), log && consoleOutput(log),
    query && consoleOutput(query), results && table(['Order', 'Total (p)'],
      results.map(item => [item.order_ref, item.total_pence])));
}

function health(desk, row, fields) {
  if (!fields.trend?.length) return null;
  const {trend, sample, trace} = fields;
  return section(sample, table(trend.map(item => '+' + item.minute + ' min'),
    [trend.map(item => item.errors + ' errors')]), consoleOutput(trace));
}

export const engineering = [
  {key: 'board', name: 'Branchline', icon: 'jira', kinds: ['issue', 'support'],
    presented: ['acceptance', 'next_step', 'log', 'results', 'query'],
    header: sprint, detail: issue, subtitle: row => row.fields.priority || row.fields.source},
  {key: 'repo', name: 'Repository', icon: 'records', kinds: ['branch', 'pull'], detail: repository,
    presented: ['source', 'expression', 'output', 'guide', 'manifest', 'change', 'review_comment'],
    hint: 'Create a branch from a reproduced issue in Branchline.'},
  {key: 'ci', name: 'Build history', icon: 'activity', kinds: ['build'], detail: build,
    presented: ['log', 'pipeline'],
    subtitle: row => row.fields.branch, hint: 'Request review in Repository to start the pipeline.'},
  {key: 'ops', name: 'Operations', icon: 'service', kinds: ['monitor', 'release', 'change', 'outage', 'postmortem'],
    presented: ['trend', 'trace', 'sample', 'requests', 'recovery_errors', 'recovery_requests'],
    detail: health, hint: 'Live deployments and alerts arrive here during the release window.'},
];
