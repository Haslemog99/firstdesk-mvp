import {button, empty, metrics, section, table} from './ui.js';

const gbp = new Intl.NumberFormat('en-GB', {style: 'currency', currency: 'GBP'});
const money = amount => gbp.format(amount);
const amount = row => row.fields.total_gbp == null ? '' : money(row.fields.total_gbp);
const items = (desk, kind) => desk.space.records.filter(row => row.kind === kind);
const link = (desk, row) => button(row.id, () => desk.openRecord(row.id), 'desk-record');

function overview(desk) {
  const [request] = items(desk, 'requisition');
  if (!request) return empty('No requisition available', 'Refresh Orderwell or ask your manager for a purchasing brief.');
  const [commitment] = items(desk, 'commitment');
  return metrics([['Engineering', request.fields.cost_centre], ['Budget', money(request.fields.budget_gbp)],
    ['Quotes in', items(desk, 'quote').length], ['Available', money(commitment?.fields.remaining_gbp ?? request.fields.budget_gbp)]]);
}

function comparison(desk, row) {
  if (row.kind !== 'requisition') return null;
  const quotes = items(desk, 'quote').filter(bid => row.links.includes(bid.id));
  if (!quotes.length) return null;
  const sheet = desk.space.records.find(item => item.id === 'XL-2401');
  return section('Supplier responses', table(['Quote', 'Supplier', 'Unit', 'Freight', 'Delivery'],
    quotes.map(q => [link(desk, q), q.title, money(q.fields.unit_gbp), money(q.fields.freight_gbp), q.fields.delivery])),
    sheet && button('Open comparison sheet', () => desk.openRecord(sheet.id)));
}

function matching(desk, row) {
  if (row.kind !== 'payable') return null;
  const order = items(desk, 'order').find(po => po.id === row.fields.po);
  if (!order) return empty('Purchase order unavailable', 'Keep the invoice on hold and ask Finance for the matching order.');
  const receipts = items(desk, 'goods').filter(r => row.links.includes(r.id));
  return section('Three-way match', table(['Source', 'Reference', 'Units', 'Delivered total'],
    [['Purchase order', link(desk, order), order.fields.quantity, amount(order)],
      ...receipts.map(r => ['Goods In', link(desk, r), r.fields.quantity, r.status]),
      ['Supplier invoice', row.id, row.fields.quantity, amount(row)]]));
}

function supplier(desk, row) {
  if (row.kind !== 'vendor') return null;
  const checks = items(desk, 'clearance').filter(item => row.links.includes(item.id));
  if (!checks.length) return null;
  return section('Risk reviews', table(['Team', 'Review', 'Result'], checks.map(item =>
    [item.fields.team, link(desk, item), item.status])));
}

export const procurement = [
  {key: 'buying', name: 'Orderwell', icon: 'records', kinds: ['requisition', 'order', 'quote', 'exception'],
    header: overview, detail: comparison, subtitle: amount},
  {key: 'suppliers', name: 'Supplier register', icon: 'people', kinds: ['vendor', 'clearance'], detail: supplier},
  {key: 'matching', name: 'Invoice matching', icon: 'bank', kinds: ['payable', 'goods'], detail: matching,
    subtitle: amount, hint: 'Goods In posts the first delivery on Tuesday. Orders and quotes are in Orderwell.'},
  {key: 'spend', name: 'Spend ledger', icon: 'activity', kinds: ['commitment', 'posting'], subtitle: amount,
    hint: 'Approval reserves the cost against the budget. Finance posts the payment after matching.'},
];
