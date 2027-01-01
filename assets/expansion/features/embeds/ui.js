/**
 * First-party /shipwreck-map/ boot. Uses shared index, URL keys, and the tile-free canvas.
 */

import { deathsLabel, loadIndex } from '../../data.js';
import { COAST_CREDIT, PRECISION_NOTE, precisionLabel } from './copy.js';
import { createMap } from './map-engine.js';
import { embedQuery } from './query.js';
import { MAP_KEYS, patchMapState, readMapState, writeMapState } from './url.js';

const ORIGIN = 'https://www.wreckship.me';
const TABLE_CAP = 40;

function $(id) {
  return document.getElementById(id);
}

function reducedMotion() {
  return window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
}

function setText(node, value) {
  if (node) node.textContent = value == null ? '' : String(value);
}

function wreckHref(slug) {
  return '/wreck/' + encodeURIComponent(slug) + '/';
}

function fillCard(card, row) {
  if (!card) return;
  if (!row) {
    card.hidden = true;
    return;
  }
  card.hidden = false;
  const link = card.querySelector('[data-map-card-link]');
  setText(card.querySelector('[data-map-card-name]'), row.name);
  setText(card.querySelector('[data-map-card-year]'), row.year == null ? 'Unknown' : String(row.year));
  setText(card.querySelector('[data-map-card-cls]'), row.cls || 'Unknown');
  setText(card.querySelector('[data-map-card-deaths]'), deathsLabel(row));
  setText(card.querySelector('[data-map-card-precision]'), precisionLabel(row.precision));
  if (link) {
    link.setAttribute('href', wreckHref(row.slug));
    link.setAttribute('rel', 'noopener');
  }
}

function renderTable(tbody, rows) {
  if (!tbody) return;
  tbody.replaceChildren();
  const slice = rows.slice(0, TABLE_CAP);
  for (const row of slice) {
    const tr = document.createElement('tr');
    const name = document.createElement('td');
    name.setAttribute('data-label', 'Name');
    const a = document.createElement('a');
    a.href = wreckHref(row.slug);
    a.textContent = row.name;
    name.appendChild(a);
    const year = document.createElement('td');
    year.setAttribute('data-label', 'Year');
    year.textContent = row.year == null ? 'Unknown' : String(row.year);
    const cls = document.createElement('td');
    cls.setAttribute('data-label', 'Class');
    cls.textContent = row.cls || 'Unknown';
    const deaths = document.createElement('td');
    deaths.setAttribute('data-label', 'Casualties');
    deaths.textContent = deathsLabel(row);
    const precision = document.createElement('td');
    precision.setAttribute('data-label', 'Precision');
    precision.textContent = precisionLabel(row.precision);
    tr.append(name, year, cls, deaths, precision);
    tbody.appendChild(tr);
  }
}

function snippetFor(state) {
  const attrs = ['data-wreckship-map', 'data-height="420"', 'data-theme="dark"'];
  for (const key of MAP_KEYS) {
    const value = state[key];
    if (value == null || value === '') continue;
    const encoded = Array.isArray(value) ? value.join(',') : String(value);
    const attr = 'data-' + key.replace(/[A-Z]/g, (ch) => '-' + ch.toLowerCase());
    attrs.push(attr + '="' + encoded.replace(/"/g, '') + '"');
  }
  return '<div ' + attrs.join(' ') + '></div>\n<script src="' + ORIGIN + '/embeds/map.js" defer></script>';
}

function applyForm(state) {
  const q = $('map-q');
  if (q) q.value = state.q || '';
  const yearFrom = $('map-year-from');
  if (yearFrom) yearFrom.value = state.yearFrom || '';
  const yearTo = $('map-year-to');
  if (yearTo) yearTo.value = state.yearTo || '';
  document.querySelectorAll('[data-filter-cls]').forEach((btn) => {
    const on = Array.isArray(state.cls) ? state.cls.includes(btn.getAttribute('data-filter-cls')) : state.cls === btn.getAttribute('data-filter-cls');
    btn.setAttribute('aria-pressed', on ? 'true' : 'false');
  });
  document.querySelectorAll('[data-filter-deaths]').forEach((btn) => {
    const token = btn.getAttribute('data-filter-deaths');
    const on = Array.isArray(state.deaths) ? state.deaths.includes(token) : state.deaths === token;
    btn.setAttribute('aria-pressed', on ? 'true' : 'false');
  });
  document.querySelectorAll('[data-filter-region]').forEach((btn) => {
    const token = btn.getAttribute('data-filter-region');
    const on = Array.isArray(state.region) ? state.region.includes(token) : state.region === token;
    btn.setAttribute('aria-pressed', on ? 'true' : 'false');
  });
}

async function loadCoast() {
  try {
    const res = await fetch('/data/expansion/ne-110m-coastline.json');
    if (!res.ok) return [];
    const doc = await res.json();
    return Array.isArray(doc.lines) ? doc.lines : [];
  } catch {
    return [];
  }
}

async function boot() {
  const canvas = $('wreck-map-canvas');
  if (!canvas) return;
  const status = $('map-status');
  setText(status, 'Loading catalogue index…');

  let index;
  try {
    index = await loadIndex();
  } catch (err) {
    setText(status, 'The catalogue index could not be loaded.');
    return;
  }

  const coast = await loadCoast();
  let state = readMapState(window.location.search);
  applyForm(state);

  const card = $('map-hover-card');
  const tbody = $('map-visible-body');
  const snippet = $('embed-snippet');
  let visible = [];

  const map = createMap(canvas, {
    coast,
    reducedMotion: reducedMotion(),
    onHover(row) {
      fillCard(card, row);
    },
    onSelect(row, cluster) {
      if (row) fillCard(card, row);
      else if (cluster && cluster.count > 1) {
        fillCard(card, cluster.items[0]);
      }
    },
    onView(rows) {
      visible = rows;
      renderTable(tbody, rows);
      setText($('map-visible-count'), String(rows.length));
    },
  });

  function refresh(push) {
    const result = embedQuery(index, state);
    map.setPoints(result.points);
    setText(status, result.plotted.toLocaleString('en-US') + ' plotted of ' + result.total.toLocaleString('en-US') + ' matching records. ' + PRECISION_NOTE);
    setText($('map-match-count'), String(result.total));
    if (snippet) snippet.value = snippetFor(state);
    const query = writeMapState(state);
    const next = query ? window.location.pathname + '?' + query : window.location.pathname;
    if (push) history.replaceState(null, '', next);
  }

  function update(patch) {
    state = readMapState('?' + writeMapState(patchMapState(state, patch)));
    applyForm(state);
    refresh(true);
  }

  $('map-q')?.addEventListener('input', (event) => update({ q: event.target.value }));
  $('map-year-from')?.addEventListener('change', (event) => update({ yearFrom: event.target.value }));
  $('map-year-to')?.addEventListener('change', (event) => update({ yearTo: event.target.value }));
  $('map-reset')?.addEventListener('click', () => {
    state = readMapState('');
    applyForm(state);
    refresh(true);
  });

  document.querySelectorAll('[data-filter-cls]').forEach((btn) => {
    btn.addEventListener('click', () => {
      const token = btn.getAttribute('data-filter-cls');
      const current = Array.isArray(state.cls) ? state.cls.slice() : state.cls ? [state.cls] : [];
      const next = current.includes(token) ? current.filter((item) => item !== token) : current.concat(token);
      update({ cls: next });
    });
  });
  document.querySelectorAll('[data-filter-deaths]').forEach((btn) => {
    btn.addEventListener('click', () => {
      const token = btn.getAttribute('data-filter-deaths');
      const current = Array.isArray(state.deaths) ? state.deaths.slice() : state.deaths ? [state.deaths] : [];
      const next = current.includes(token) ? current.filter((item) => item !== token) : current.concat(token);
      update({ deaths: next });
    });
  });
  document.querySelectorAll('[data-filter-region]').forEach((btn) => {
    btn.addEventListener('click', () => {
      const token = btn.getAttribute('data-filter-region');
      const current = Array.isArray(state.region) ? state.region.slice() : state.region ? [state.region] : [];
      const next = current.includes(token) ? current.filter((item) => item !== token) : current.concat(token);
      update({ region: next });
    });
  });

  $('embed-copy')?.addEventListener('click', async () => {
    if (!snippet) return;
    try {
      await navigator.clipboard.writeText(snippet.value);
      setText($('embed-copy-status'), 'Snippet copied.');
    } catch {
      snippet.select();
      setText($('embed-copy-status'), 'Select the snippet and copy it.');
    }
  });

  setText($('map-coast-credit'), coast.length ? COAST_CREDIT : 'Equirectangular plot of catalogue coordinates. No basemap tiles.');
  refresh(false);
  canvas.dataset.points = String(embedQuery(index, state).plotted);
  canvas.dataset.ready = canvas.dataset.painted === '1' ? '1' : '0';
  if (canvas.dataset.ready !== '1') {
    requestAnimationFrame(() => {
      canvas.dataset.ready = '1';
    });
  }
}

if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', boot);
} else {
  boot();
}
