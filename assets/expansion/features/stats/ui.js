/**
 * T6 Statistics Observatory UI. Dependency-free SVG charts with a data table,
 * keyboard path, and Unknown / Derived / Unavailable honesty labels.
 *
 * @module assets/expansion/features/stats/ui
 */

import {
  DATA_TABLE,
  DERIVED,
  DOWNLOAD_CSV,
  DOWNLOAD_JSON,
  HOW_CALCULATED,
  TREND_CAVEAT,
  UNAVAILABLE,
  UNKNOWN,
  formatCount,
} from './copy.js';

const SVG_NS = 'http://www.w3.org/2000/svg';

/**
 * @param {HTMLElement} root
 * @param {string} message
 * @param {boolean} busy
 */
export function setStatus(root, message, busy) {
  root.setAttribute('aria-busy', busy ? 'true' : 'false');
  const status = root.querySelector('[data-stats-status]');
  if (status) status.textContent = message;
}

/**
 * @param {HTMLElement} root
 * @param {ReturnType<import('./query.js').statsViewModel>} viewModel
 * @param {{ onDownloadJson?: Function, onDownloadCsv?: Function }} [handlers]
 */
export function mountStats(root, viewModel, handlers = {}) {
  const ui = window.WreckshipUI;
  const reduced = ui && typeof ui.prefersReducedMotion === 'function'
    ? ui.prefersReducedMotion()
    : window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  root.replaceChildren();
  root.setAttribute('aria-busy', 'false');
  root.dataset.reducedMotion = reduced ? 'true' : 'false';

  root.appendChild(tileRow(viewModel));
  root.appendChild(downloadBar(handlers));

  const order = [
    'by-period',
    'by-class',
    'by-sea',
    'by-region',
    'by-ocean',
    'casualties',
    'largest-casualties',
    'geographic-concentration',
    'trends',
    'cause-unavailable',
    'conflict-unavailable',
    'country-unavailable',
  ];
  for (const id of order) {
    const section = viewModel.sections.find((item) => item.id === id);
    if (section) root.appendChild(renderSection(section, viewModel, reduced));
  }
}

function tileRow(viewModel) {
  const wrap = el('section', { class: 'stats-tiles', 'aria-label': 'Headline census' });
  const tiles = viewModel.tiles;
  wrap.appendChild(tile({
    kicker: 'Records',
    value: formatCount(tiles.records.value),
    detail: 'Every catalogue row, including Unknown year and Unknown deaths.',
    href: tiles.records.linkTo,
    test: 'tile-records',
  }));
  wrap.appendChild(tile({
    kicker: 'Known-year share',
    value: `${tiles.knownYearShare.value.toFixed(2)}%`,
    detail: `${formatCount(tiles.knownYearShare.known)} known years; ${formatCount(tiles.knownYearShare.unknown)} Unknown.`,
    href: tiles.knownYearShare.linkTo,
    test: 'tile-year-share',
  }));
  wrap.appendChild(tile({
    kicker: 'Recorded casualties',
    value: formatCount(tiles.casualties.value),
    detail: `${formatCount(tiles.casualties.value)} over ${formatCount(tiles.casualties.integers)} integers. ${formatCount(tiles.casualties.ranges)} ranges, ${formatCount(tiles.casualties.text)} text figures, ${formatCount(tiles.casualties.unknown)} Unknown. Unknown is never zero.`,
    href: tiles.casualties.linkTo,
    test: 'tile-casualties',
  }));
  return wrap;
}

function tile({ kicker, value, detail, href, test }) {
  const card = el('a', { class: 'stats-tile wx-card', href, 'data-testid': test });
  card.appendChild(el('p', { class: 'stats-tile-kicker', text: kicker }));
  card.appendChild(el('p', { class: 'stats-tile-value', text: value, 'data-stats-value': test }));
  card.appendChild(el('p', { class: 'stats-tile-detail', text: detail }));
  return card;
}

function downloadBar(handlers) {
  const bar = el('div', { class: 'stats-downloads' });
  const jsonBtn = el('button', { type: 'button', class: 'wx-btn wx-btn-primary', text: DOWNLOAD_JSON });
  const csvBtn = el('button', { type: 'button', class: 'wx-btn wx-btn-secondary', text: DOWNLOAD_CSV });
  jsonBtn.addEventListener('click', () => handlers.onDownloadJson && handlers.onDownloadJson());
  csvBtn.addEventListener('click', () => handlers.onDownloadCsv && handlers.onDownloadCsv());
  bar.appendChild(jsonBtn);
  bar.appendChild(csvBtn);
  return bar;
}

function renderSection(section, viewModel, reduced) {
  const article = el('section', {
    class: 'stats-section wx-panel',
    id: section.id,
    'aria-labelledby': `${section.id}-title`,
  });
  const heading = el('h2', { id: `${section.id}-title`, class: 'wx-panel-title' });
  heading.appendChild(document.createTextNode(section.title.replace(' (Derived)', '')));
  if (section.derived) {
    heading.appendChild(el('span', { class: 'wx-badge wx-badge-derived', text: DERIVED }));
  }
  if (section.unavailable) {
    heading.appendChild(el('span', { class: 'wx-badge wx-badge-unavailable', text: UNAVAILABLE }));
  }
  article.appendChild(heading);

  if (section.unavailable) {
    article.appendChild(el('p', { class: 'stats-unavailable', text: section.reason || section.methodology }));
    article.appendChild(methodology(section));
    return article;
  }

  if (section.id === 'trends') {
    article.appendChild(el('p', { class: 'stats-caveat', text: TREND_CAVEAT }));
  }

  if (section.id === 'geographic-concentration') {
    article.appendChild(gridChart(section, reduced));
  } else if (section.id === 'trends') {
    article.appendChild(trendChart(section, reduced));
  } else {
    article.appendChild(barChart(section, reduced));
  }

  if (section.id === 'casualties') {
    article.appendChild(casualtyLinks(section));
  }

  article.appendChild(dataTable(section));
  article.appendChild(methodology(section));
  if (section.linkTo) {
    const more = el('p', { class: 'stats-more' });
    more.appendChild(el('a', { href: section.linkTo, text: 'Open matching Discover records' }));
    article.appendChild(more);
  }
  void viewModel;
  return article;
}

function casualtyLinks(section) {
  const list = el('ul', { class: 'stats-casualty-kinds' });
  for (const item of section.values) {
    const li = el('li');
    const link = el('a', { href: item.linkTo || '/discover/' });
    link.appendChild(document.createTextNode(`${item.label}: `));
    const strong = el('strong', { text: formatCount(item.value) });
    if (item.id === 'unknown') strong.className = 'wx-badge wx-badge-unknown';
    link.appendChild(strong);
    li.appendChild(link);
    list.appendChild(li);
  }
  return list;
}

function barChart(section, reduced) {
  const values = (section.values || []).filter((item) => typeof item.value === 'number');
  const max = Math.max(1, ...values.map((item) => item.value));
  const width = 640;
  const rowH = 28;
  const labelW = 168;
  const chartW = width - labelW - 72;
  const height = Math.max(rowH, values.length * rowH + 8);
  const figure = el('figure', { class: 'stats-chart' });
  const svg = document.createElementNS(SVG_NS, 'svg');
  svg.setAttribute('viewBox', `0 0 ${width} ${height}`);
  svg.setAttribute('role', 'img');
  svg.setAttribute('aria-labelledby', `${section.id}-chart-title`);
  svg.classList.add('stats-svg');
  if (reduced) svg.classList.add('is-static');
  const title = document.createElementNS(SVG_NS, 'title');
  title.id = `${section.id}-chart-title`;
  title.textContent = `${section.title}. ${values.map((item) => `${item.label} ${item.value}`).join('; ')}`;
  svg.appendChild(title);

  values.forEach((item, i) => {
    const y = 6 + i * rowH;
    const barW = Math.max(2, (item.value / max) * chartW);
    const group = document.createElementNS(SVG_NS, 'a');
    group.setAttribute('href', item.linkTo || section.linkTo || '/discover/');
    group.setAttribute('tabindex', '0');
    const label = document.createElementNS(SVG_NS, 'text');
    label.setAttribute('x', '0');
    label.setAttribute('y', String(y + 16));
    label.setAttribute('class', item.id === 'unknown' ? 'stats-svg-label is-unknown' : 'stats-svg-label');
    label.textContent = truncate(item.label, 22);
    const rect = document.createElementNS(SVG_NS, 'rect');
    rect.setAttribute('x', String(labelW));
    rect.setAttribute('y', String(y + 4));
    rect.setAttribute('width', String(barW));
    rect.setAttribute('height', '16');
    rect.setAttribute('rx', '2');
    rect.setAttribute('class', item.id === 'unknown' ? 'stats-bar is-unknown' : 'stats-bar');
    const value = document.createElementNS(SVG_NS, 'text');
    value.setAttribute('x', String(labelW + barW + 8));
    value.setAttribute('y', String(y + 16));
    value.setAttribute('class', 'stats-svg-value');
    value.textContent = formatCount(item.value);
    group.appendChild(label);
    group.appendChild(rect);
    group.appendChild(value);
    svg.appendChild(group);
  });
  figure.appendChild(svg);
  figure.appendChild(el('figcaption', { class: 'wx-sr-only', text: title.textContent }));
  return figure;
}

function trendChart(section, reduced) {
  const values = (section.values || []).filter((item) => typeof item.value === 'number');
  const max = Math.max(1, ...values.map((item) => item.value));
  const width = 640;
  const height = 220;
  const pad = { l: 36, r: 12, t: 16, b: 48 };
  const innerW = width - pad.l - pad.r;
  const innerH = height - pad.t - pad.b;
  const figure = el('figure', { class: 'stats-chart' });
  const svg = document.createElementNS(SVG_NS, 'svg');
  svg.setAttribute('viewBox', `0 0 ${width} ${height}`);
  svg.setAttribute('role', 'img');
  svg.classList.add('stats-svg');
  if (reduced) svg.classList.add('is-static');
  const title = document.createElementNS(SVG_NS, 'title');
  title.textContent = `${section.title}. ${TREND_CAVEAT} ${values.map((item) => `${item.label} ${item.value}`).join('; ')}`;
  svg.appendChild(title);
  const step = values.length > 1 ? innerW / (values.length - 1) : innerW;
  const points = values.map((item, i) => {
    const x = pad.l + i * step;
    const y = pad.t + innerH - (item.value / max) * innerH;
    return { ...item, x, y };
  });
  if (points.length) {
    const path = document.createElementNS(SVG_NS, 'polyline');
    path.setAttribute('fill', 'none');
    path.setAttribute('class', 'stats-trend-line');
    path.setAttribute('points', points.map((p) => `${p.x},${p.y}`).join(' '));
    svg.appendChild(path);
  }
  points.forEach((point) => {
    const link = document.createElementNS(SVG_NS, 'a');
    link.setAttribute('href', point.linkTo || '/discover/');
    const circle = document.createElementNS(SVG_NS, 'circle');
    circle.setAttribute('cx', String(point.x));
    circle.setAttribute('cy', String(point.y));
    circle.setAttribute('r', '5');
    circle.setAttribute('class', 'stats-trend-dot');
    const label = document.createElementNS(SVG_NS, 'text');
    label.setAttribute('x', String(point.x));
    label.setAttribute('y', String(height - 18));
    label.setAttribute('text-anchor', 'middle');
    label.setAttribute('class', 'stats-svg-label');
    label.textContent = truncate(point.label, 10);
    link.appendChild(circle);
    link.appendChild(label);
    svg.appendChild(link);
  });
  figure.appendChild(svg);
  figure.appendChild(el('figcaption', { class: 'wx-sr-only', text: title.textContent }));
  return figure;
}

function gridChart(section, reduced) {
  const cells = (section.values || []).filter((item) => item.id !== 'unknown' && typeof item.value === 'number');
  const max = Math.max(1, ...cells.map((item) => item.value));
  const figure = el('figure', { class: 'stats-chart stats-grid-chart' });
  const svg = document.createElementNS(SVG_NS, 'svg');
  svg.setAttribute('viewBox', '0 0 720 360');
  svg.setAttribute('role', 'img');
  svg.classList.add('stats-svg');
  if (reduced) svg.classList.add('is-static');
  const title = document.createElementNS(SVG_NS, 'title');
  title.textContent = `Derived 10-degree density grid with ${cells.length} occupied cells.`;
  svg.appendChild(title);
  for (const cell of cells) {
    const [south, west] = String(cell.id).split(',').map(Number);
    if (!Number.isFinite(south) || !Number.isFinite(west)) continue;
    const x = ((west + 180) / 360) * 720;
    const y = ((90 - (south + 10)) / 180) * 360;
    const link = document.createElementNS(SVG_NS, 'a');
    link.setAttribute('href', cell.linkTo || '/discover/');
    const rect = document.createElementNS(SVG_NS, 'rect');
    rect.setAttribute('x', String(x));
    rect.setAttribute('y', String(y));
    rect.setAttribute('width', String((10 / 360) * 720));
    rect.setAttribute('height', String((10 / 180) * 360));
    rect.setAttribute('class', 'stats-grid-cell');
    const opacity = 0.18 + 0.82 * (cell.value / max);
    rect.setAttribute('opacity', String(opacity));
    const tip = document.createElementNS(SVG_NS, 'title');
    tip.textContent = `${cell.label}: ${cell.value}`;
    rect.appendChild(tip);
    link.appendChild(rect);
    svg.appendChild(link);
  }
  figure.appendChild(svg);
  figure.appendChild(el('figcaption', { class: 'wx-sr-only', text: title.textContent }));
  return figure;
}

function dataTable(section) {
  const details = el('details', { class: 'stats-table-disclosure' });
  details.appendChild(el('summary', { text: DATA_TABLE }));
  const wrap = el('div', { class: 'wx-table-wrap' });
  const table = el('table', { class: 'wx-table' });
  const thead = el('thead');
  const headRow = el('tr');
  for (const label of ['Label', 'Value', 'Discover']) {
    headRow.appendChild(el('th', { text: label, scope: 'col' }));
  }
  thead.appendChild(headRow);
  table.appendChild(thead);
  const tbody = el('tbody');
  const rows = section.values && section.values.length
    ? section.values
    : [{ label: section.title, value: section.value, linkTo: section.linkTo }];
  for (const item of rows) {
    const tr = el('tr');
    const label = el('td', { 'data-label': 'Label' });
    if (item.id === 'unknown') {
      label.appendChild(el('span', { class: 'wx-badge wx-badge-unknown', text: UNKNOWN }));
    } else {
      label.textContent = item.label;
    }
    const value = el('td', {
      'data-label': 'Value',
      text: typeof item.value === 'number' ? formatCount(item.value) : String(item.value),
    });
    const linkCell = el('td', { 'data-label': 'Discover' });
    if (item.linkTo) {
      linkCell.appendChild(el('a', { href: item.linkTo, text: item.linkTo.startsWith('/wreck/') ? 'Wreck record' : 'Discover' }));
    } else {
      linkCell.textContent = '—';
    }
    tr.appendChild(label);
    tr.appendChild(value);
    tr.appendChild(linkCell);
    tbody.appendChild(tr);
  }
  table.appendChild(tbody);
  wrap.appendChild(table);
  details.appendChild(wrap);
  return details;
}

function methodology(section) {
  const details = el('details', { class: 'stats-method' });
  details.appendChild(el('summary', { text: HOW_CALCULATED }));
  details.appendChild(el('p', { text: section.methodology }));
  return details;
}

function el(tag, attrs = {}) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(attrs)) {
    if (value == null || value === false) continue;
    if (key === 'text') node.textContent = String(value);
    else if (key === 'class') node.setAttribute('class', String(value));
    else node.setAttribute(key, String(value));
  }
  return node;
}

function truncate(text, max) {
  const raw = String(text || '');
  return raw.length > max ? `${raw.slice(0, max - 1)}…` : raw;
}
