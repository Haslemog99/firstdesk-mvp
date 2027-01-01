import {button, downloadCSV, el, section, table, toolbar} from './ui.js';

const currency = new Intl.NumberFormat('en-GB', {style: 'currency', currency: 'GBP'});
const money = value => currency.format(value);
const total = (rows, field) => rows.reduce((sum, row) => sum + Math.round(100 * row[field]), 0) / 100;
const items = (desk, kind) => desk.space.records.filter(row => row.kind === kind);

function amount(row) {
  const value = row.fields.balance_gbp ?? row.fields.amount_gbp ?? row.fields.gross_gbp ?? row.fields.debits_gbp;
  return value == null ? '' : money(value);
}

function strip(metrics) {
  return el('div', 'desk-metrics', metrics.map(([label, value]) =>
    el('div', '', el('span', '', label), el('strong', '', value))));
}

function payables(desk) {
  const bills = items(desk, 'bill');
  const released = bills.filter(row => row.status === 'Paid');
  const queued = bills.filter(row => ['Awaiting payment', 'Awaiting release'].includes(row.status));
  return strip([['Accounts payable', 'April 2026'], ['To review', bills.length - released.length - queued.length -
    bills.filter(row => row.status === 'Void').length], ['Approved', money(total(queued.map(r => r.fields), 'gross_gbp'))],
    ['BACS released', money(total(released.map(r => r.fields), 'gross_gbp'))]]);
}

function bank(desk) {
  const lines = items(desk, 'bank');
  const control = desk.space.finance.trial_balance.find(r => r.acc === '1001');
  return strip([['Operating account', '1001 · GBP'], ['Book balance', money(control.balance)],
    ['Statement balance', money(desk.space.finance.statement_balance)],
    ['Unmatched', lines.filter(row => row.status === 'Unmatched').length + ' of ' + lines.length]]);
}

function matchPanel(desk, row) {
  if (row.fields.amount_gbp <= 0 || row.status !== 'Unmatched') return null;
  const open = items(desk, 'invoice').filter(item => ['Overdue', 'Chased'].includes(item.status));
  return section('Open customer items', table(['Invoice', 'Customer', 'Outstanding'], open.map(item =>
    [button(item.id, () => desk.openRecord(item.id), 'desk-record'), item.title, amount(item)])));
}

function age(desk) {
  const invoices = items(desk, 'invoice').filter(item => item.status !== 'Paid');
  const bands = [0, 0, 0, 0];
  for (const item of invoices) {
    const days = (Date.parse(desk.space.finance.date) - Date.parse(item.fields.date)) / 86400000;
    const band = days <= 30 ? 0 : days <= 60 ? 1 : days <= 90 ? 2 : 3;
    bands[band] += item.fields.balance_gbp ?? item.fields.amount_gbp;
  }
  return strip(['0–30 days', '31–60 days', '61–90 days', 'Over 90 days'].map((label, i) => [label, money(bands[i])]));
}

function checklist(desk, row) {
  if (row.kind !== 'close') return null;
  const outstanding = desk.space.finance.outstanding;
  return section('Open controls', outstanding.length
    ? el('div', 'desk-links', outstanding.map(id => desk.recordButton(id)))
    : el('p', 'desk-callout', 'All controls to date have cleared.'),
    button('View trial balance', () => desk.open('reports')));
}

function reports(desk) {
  const {trial_balance: trial, profit_loss: income, balance_sheet: sheet, date} = desk.space.finance;
  const columns = ['Account', 'Description', 'Opening', 'Debit', 'Credit', 'Balance'];
  const totals = ['Total', '', ...['opening', 'dr', 'cr', 'balance'].map(key => total(trial, key))];
  const rows = trial.map(r => [r.acc, r.name, r.opening, r.dr, r.cr, r.balance]);
  rows.push(totals);
  const close = desk.space.records.find(row => row.id === 'CLOSE-04');
  const values = rows.map(([code, name, ...figures]) => [code, name, ...figures.map(money)]);
  return el('div', 'desk-page', toolbar('Tallyline · Reports',
    button('Download trial balance', () => downloadCSV('April trial balance', columns, rows)),
    button('Close checklist', () => desk.openRecord(close.id))),
    strip([['Period to', date], ['Ledger', close.status], ['April debits', money(totals[3])], ['April credits', money(totals[4])]]),
    el('div', 'desk-reading', el('div', 'finance-reports',
      el('div', 'finance-summaries',
        table(['Profit & loss', 'GBP'], [['Revenue', money(income.revenue)], ['Expenses', money(income.expenses)],
          ['Net profit', money(income.net_profit)]]),
        table(['Balance sheet', 'GBP'], [['Assets', money(sheet.assets)], ['Liabilities', money(sheet.liabilities)],
          ['Capital and earnings', money(sheet.capital + sheet.earnings)]])),
      el('h2', '', 'Trial balance'), table(columns, values))));
}

export const finance = [
  {key: 'bills', name: 'Tallyline', icon: 'sage', kinds: ['bill', 'supplier', 'expense'],
    header: payables, subtitle: amount},
  {key: 'sales', name: 'Receivables', icon: 'records', kinds: ['invoice'], header: age, subtitle: amount},
  {key: 'bank', name: 'Bank feed', icon: 'bank', kinds: ['bank'], header: bank, detail: matchPanel, subtitle: amount,
    hint: 'The statement imports on day two. Use Tallyline to prepare the payment run.'},
  {key: 'ledger', name: 'General ledger', icon: 'records', kinds: ['journal', 'feed'], subtitle: amount},
  {key: 'reports', name: 'Reports', icon: 'activity', kinds: [], render: reports},
  {key: 'close', name: 'Month end', icon: 'calendar', kinds: ['accrual', 'close'], detail: checklist},
];
