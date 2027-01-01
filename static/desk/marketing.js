import {button, el, metrics, pill, section, table} from './ui.js';

const gbp = new Intl.NumberFormat('en-GB', {style: 'currency', currency: 'GBP'});
const rows = (desk, kind) => desk.space.records.filter(item => item.kind === kind);
const linked = (desk, row, kind) => rows(desk, kind).filter(item => row.links.includes(item.id));

function briefing(desk) {
  const audience = rows(desk, 'audience')[0];
  const results = rows(desk, 'performance')[0]?.fields;
  const outcomes = rows(desk, 'deal');
  return metrics([['List size', audience?.fields.total ?? '—'], ['Delivered', results?.delivered ?? '—'],
    ['Demo requests', results?.conversions ?? '—'], ['Opportunities', outcomes.length]]);
}

function overview(desk) {
  const report = rows(desk, 'performance')[0];
  const ads = rows(desk, 'ad_set');
  const spend = ads.reduce((total, ad) => total + ad.fields.cost_pence, 0) / 100;
  const pipeline = rows(desk, 'automation')[0]?.fields.pipeline_gbp;
  return metrics([['Email clicks', report?.fields.clicks ?? '—'],
    ['MQLs', rows(desk, 'contact').filter(item => item.status === 'MQL').length],
    ['Pipeline', pipeline == null ? '—' : gbp.format(pipeline)], ['Ad spend', ads.length ? gbp.format(spend) : '—']]);
}

function artwork(fields) {
  const colour = fields.colour?.startsWith('Teal') ? 'teal' : 'indigo';
  const frame = fields.visual === 'Laptop walkthrough' ? 'wide' : 'phone';
  return el('div', 'campaign-hero ' + colour,
    el('div', '', el('strong', '', 'NovaTech'), el('p', '', fields.headline || fields.visual)),
    el('div', 'campaign-device ' + frame,
      el('span', '', 'Workflows'), el('span', '', '✓  Request'), el('span', '', '✓  Review'), el('span', '', '→  Deliver')));
}

function campaign(desk, row, fields) {
  if (row.kind === 'campaign') {
    const work = linked(desk, row, 'asset').concat(linked(desk, row, 'mailing'));
    return section('Production schedule', table(['Work', 'Owner', 'Target', 'Status'], work.map(item =>
      [desk.recordButton(item.id), desk.name(item.owner), item.fields.due, pill(item.status)])));
  }
  if (!fields.subject) return null;
  const result = section('Email preview · ' + fields.recipients + ' recipients',
    el('strong', '', fields.subject), artwork(fields), el('p', 'desk-copy', fields.url),
    el('div', 'desk-callout', fields.link_test));
  for (const field of ['subject', 'headline', 'recipients', 'url', 'link_test']) delete fields[field];
  return result;
}

function contacts(desk, row, fields) {
  if (row.kind === 'audience') {
    const contacts = rows(desk, 'contact').filter(item => item.fields.pilot_status);
    return section('Pilot list · at import', table(['Contact', 'Lifecycle', 'Email consent'], contacts.map(item =>
      [button(item.title, () => desk.openRecord(item.id), 'desk-record'), item.fields.pilot_status,
        pill(item.fields.pilot_consent)])));
  }
  if (row.kind === 'automation') {
    const enquiries = linked(desk, row, 'contact').filter(item => item.fields.intent);
    return section('Test enquiries', table(['Lead', 'Intent', 'Score', 'Stage'], enquiries.map(item =>
      [desk.recordButton(item.id), item.fields.intent, item.fields.score, pill(item.status)])));
  }
  const events = fields.history || [];
  delete fields.history;
  return section('Contact activity', el('ol', 'desk-prototype', events.map(entry => el('li', '', entry))));
}

function costTable(sets) {
  const costs = sets.map(({id, title, status, fields}) => {
    const pounds = fields.cost_pence / 100;
    const ctr = fields.impressions ? (100 * fields.clicks / fields.impressions).toFixed(2) + '%' : '—';
    return {id, title, status, ...fields, ctr, spend: gbp.format(pounds),
      cpc: fields.clicks ? gbp.format(pounds / fields.clicks) : '—',
      cpa: fields.cost_per_demo ?? (fields.conversions ? gbp.format(pounds / fields.conversions) : '—')};
  });
  return section('Spend and efficiency',
    table(['Ad set', 'Impressions', 'Clicks', 'CTR', 'CPC'], costs.map(ad =>
      [ad.title, ad.impressions.toLocaleString('en-GB'), ad.clicks, ad.ctr, ad.cpc])),
    table(['Reference', 'Spend', 'Demos', 'CPA', 'Status'], costs.map(ad =>
      [ad.id, ad.spend, ad.conversions, ad.cpa, pill(ad.status)])));
}

function analytics(desk, row, fields) {
  if (row.kind === 'media') return costTable(linked(desk, row, 'ad_set'));
  if (row.kind === 'ad_set') {
    for (const field of ['impressions', 'clicks', 'cost_pence', 'conversions', 'cost_per_demo']) delete fields[field];
    return costTable([row]);
  }
  if (row.kind === 'web_form') {
    const history = fields.metrics || [];
    delete fields.metrics;
    return section('Paid traffic · demo form', table(['Day', 'Ad clicks', 'Form events', 'CRM writes'],
      history.map(item => [item.window, item.clicks, item.submissions, item.leads])),
      fields.trace && el('p', 'desk-callout', fields.trace));
  }
  if (row.kind === 'performance') {
    const results = metrics([['Delivered', fields.delivered], ['Opened', fields.opens], ['Clicked', fields.clicks],
      ['Requested demo', fields.conversions]]);
    for (const field of ['delivered', 'opens', 'clicks', 'conversions']) delete fields[field];
    return results;
  }
  if (row.kind === 'attribution') {
    return section('First hour', table(['Source', 'Reference', 'Visits'], linked(desk, row, 'channel_post').map(item =>
      [item.title, desk.recordButton(item.id), item.fields.visits])));
  }
  return null;
}

function publishing(desk, row, fields) {
  if (row.kind === 'asset') return fields.visual ? artwork(fields) : null;
  if (row.kind === 'channel_post' && fields.search_title) {
    const result = section('Search preview', el('p', 'desk-copy', fields.canonical),
      el('strong', '', fields.search_title), el('p', 'desk-copy', fields.message),
      el('div', 'desk-callout', fields.seo_brief));
    for (const field of ['canonical', 'search_title', 'message', 'seo_brief']) delete fields[field];
    return result;
  }
  if (row.kind === 'publication') {
    return section('Release calendar', table(['Placement', 'Slot', 'State'], linked(desk, row, 'channel_post').map(item =>
      [button(item.title, () => desk.openRecord(item.id), 'desk-record'), item.fields.slot, pill(item.status)])),
      el('p', 'desk-callout', fields.guidance));
  }
  const entries = ['comment', 'reply', 'response', 'message'].filter(key => fields[key]).map(key => {
    const message = fields[key];
    delete fields[key];
    return el('blockquote', 'desk-callout', el('strong', '', key === 'reply' ? 'You' : row.title),
      el('p', 'desk-copy', message));
  });
  return section(row.kind === 'comment' ? 'Public thread' : 'Post preview', ...entries);
}

export const marketing = [
  {key: 'campaigns', name: 'Fieldnote', icon: 'campaigns', kinds: ['campaign', 'mailing'],
    header: briefing, detail: campaign},
  {key: 'contacts', name: 'Contacts', icon: 'people', kinds: ['contact', 'audience', 'automation'],
    detail: contacts, subtitle: row => row.fields.company},
  {key: 'insights', name: 'Insights', icon: 'activity',
    kinds: ['performance', 'web_form', 'deal', 'media', 'ad_set', 'media_cost', 'attribution'], detail: analytics,
    header: overview,
    hint: 'The first delivery report appears when the email pilot goes out.'},
  {key: 'publisher', name: 'Publisher', icon: 'calendar', kinds: ['asset', 'publication', 'channel_post', 'comment'],
    detail: publishing, subtitle: row => row.fields.slot || row.fields.due},
];
